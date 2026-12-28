import math
import sqlite3
from datetime import datetime, timedelta
from typing import Optional
from loguru import logger
from services.attribution.shapley_calculator import calculate_shapley_weights, compute_shapley_with_confidence


class AttributionModel:
    FIRST_TOUCH = "first_touch"
    LAST_TOUCH = "last_touch"
    LINEAR = "linear"
    TIME_DECAY = "time_decay"
    POSITION_BASED = "position_based"
    DATA_DRIVEN = "data_driven"


SUPPORTED_MODELS = [
    AttributionModel.FIRST_TOUCH,
    AttributionModel.LAST_TOUCH,
    AttributionModel.LINEAR,
    AttributionModel.TIME_DECAY,
    AttributionModel.POSITION_BASED,
    AttributionModel.DATA_DRIVEN,
]


def calculate_first_touch_weights(touchpoints: list[dict]) -> list[float]:
    if not touchpoints:
        return []
    return [1.0] + [0.0] * (len(touchpoints) - 1)


def calculate_last_touch_weights(touchpoints: list[dict]) -> list[float]:
    if not touchpoints:
        return []
    return [0.0] * (len(touchpoints) - 1) + [1.0]


def calculate_linear_weights(touchpoints: list[dict]) -> list[float]:
    if not touchpoints:
        return []
    weight = 1.0 / len(touchpoints)
    return [weight] * len(touchpoints)


def calculate_time_decay_weights(touchpoints: list[dict]) -> list[float]:
    if not touchpoints:
        return []
    if len(touchpoints) == 1:
        return [1.0]
    now = datetime.now()
    decay_half_life = timedelta(hours=24)
    weights = []
    for tp in touchpoints:
        ts_str = tp.get("timestamp", now.isoformat())
        try:
            ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
        except Exception:
            ts = now
        hours_diff = max(0, (now - ts).total_seconds() / 3600)
        weight = 0.5 ** (hours_diff / 24)
        weights.append(weight)
    total = sum(weights)
    if total == 0:
        return [1.0 / len(weights)] * len(weights)
    return [w / total for w in weights]


def calculate_position_based_weights(touchpoints: list[dict]) -> list[float]:
    n = len(touchpoints)
    if n == 0:
        return []
    if n == 1:
        return [1.0]
    if n == 2:
        return [0.5, 0.5]
    first_last_weight = 0.4
    middle_weight = (1.0 - 2 * first_last_weight) / (n - 2)
    weights = [middle_weight] * n
    weights[0] = first_last_weight
    weights[-1] = first_last_weight
    return weights


def calculate_data_driven_weights(touchpoints: list[dict], db_conn: sqlite3.Connection) -> list[float]:
    if not touchpoints:
        return []
    if len(touchpoints) == 1:
        return [1.0]
    return calculate_shapley_weights(touchpoints)


class AttributionEngine:
    def __init__(self, db_conn: sqlite3.Connection):
        self.db = db_conn

    def calculate_weights(
        self,
        model: str,
        touchpoints: list[dict],
    ) -> list[float]:
        if model == AttributionModel.FIRST_TOUCH:
            return calculate_first_touch_weights(touchpoints)
        elif model == AttributionModel.LAST_TOUCH:
            return calculate_last_touch_weights(touchpoints)
        elif model == AttributionModel.LINEAR:
            return calculate_linear_weights(touchpoints)
        elif model == AttributionModel.TIME_DECAY:
            return calculate_time_decay_weights(touchpoints)
        elif model == AttributionModel.POSITION_BASED:
            return calculate_position_based_weights(touchpoints)
        elif model == AttributionModel.DATA_DRIVEN:
            return calculate_data_driven_weights(touchpoints, self.db)
        else:
            logger.warning(f"Unknown attribution model: {model}, falling back to last_touch")
            return calculate_last_touch_weights(touchpoints)

    def run_attribution(
        self,
        model: str,
        patient_id: str,
        conversion_value: float = 0.0,
        conversion_id: Optional[str] = None,
    ) -> list[dict]:
        cursor = self.db.execute(
            """SELECT id, content_id, kol_id, channel, platform, touchpoint_type, timestamp, session_id, metadata
               FROM patient_touchpoints
               WHERE patient_id = ?
               ORDER BY timestamp ASC""",
            (patient_id,)
        )
        columns = ["id", "content_id", "kol_id", "channel", "platform", "touchpoint_type", "timestamp", "session_id", "metadata"]
        touchpoints = [dict(zip(columns, row)) for row in cursor.fetchall()]
        if not touchpoints:
            return []
        weights = self.calculate_weights(model, touchpoints)
        results = []
        for i, tp in enumerate(touchpoints):
            weight = weights[i] if i < len(weights) else 0
            result = {
                "touchpoint_id": tp["id"],
                "content_id": tp["content_id"],
                "kol_id": tp["kol_id"],
                "channel": tp["channel"],
                "platform": tp["platform"],
                "touchpoint_type": tp["touchpoint_type"],
                "timestamp": tp["timestamp"],
                "attribution_model": model,
                "touchpoint_order": i,
                "attribution_weight": round(weight, 4),
                "revenue_attributed": round(weight * conversion_value, 2),
                "patient_id": patient_id,
            }
            results.append(result)
        return results

    def compute_shapley_attribution(
        self,
        patient_id: str,
        conversion_value: float = 0.0,
        confidence_level: float = 0.95,
    ) -> dict:
        cursor = self.db.execute(
            """SELECT id, content_id, kol_id, channel, platform, touchpoint_type, timestamp, session_id, metadata
               FROM patient_touchpoints
               WHERE patient_id = ?
               ORDER BY timestamp ASC""",
            (patient_id,)
        )
        columns = ["id", "content_id", "kol_id", "channel", "platform", "touchpoint_type", "timestamp", "session_id", "metadata"]
        touchpoints = [dict(zip(columns, row)) for row in cursor.fetchall()]
        if not touchpoints:
            return {"patient_id": patient_id, "channels": {}, "confidence_level": confidence_level}

        channel_revenues = {}
        for tp in touchpoints:
            ch = tp.get("channel", "unknown")
            channel_revenues[ch] = channel_revenues.get(ch, 0) + (conversion_value / len(touchpoints))

        channels = list(channel_revenues.keys())
        shapley_results = compute_shapley_with_confidence(
            channels, channel_revenues, confidence_level=confidence_level
        )

        total_shapley = sum(r["shapley_value"] for r in shapley_results.values())
        if total_shapley == 0:
            total_shapley = 1

        result = {
            "patient_id": patient_id,
            "conversion_value": conversion_value,
            "confidence_level": confidence_level,
            "channels": {},
        }
        for ch, data in shapley_results.items():
            weight = data["shapley_value"] / total_shapley
            result["channels"][ch] = {
                "shapley_value": data["shapley_value"],
                "attribution_weight": round(weight, 4),
                "revenue_attributed": round(weight * conversion_value, 2),
                "confidence_interval": data["confidence_interval"],
            }

        return result

    def save_attribution(self, attribution_results: list[dict]):
        for result in attribution_results:
            self.db.execute(
                """INSERT INTO content_attribution
                   (content_id, campaign_id, kol_id, attribution_model, touchpoint_order, attribution_weight,
                    conversions_attributed, revenue_attributed, patient_id, channel)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    result["content_id"],
                    None,
                    result.get("kol_id"),
                    result["attribution_model"],
                    result["touchpoint_order"],
                    result["attribution_weight"],
                    1,
                    result["revenue_attributed"],
                    result["patient_id"],
                    result["channel"],
                )
            )
        self.db.commit()

    def get_content_attribution(
        self,
        model: str = AttributionModel.LAST_TOUCH,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        channel: Optional[str] = None,
        content_type: Optional[str] = None,
    ) -> list[dict]:
        query = """SELECT ca.content_id, ca.channel, ca.attribution_model,
                          SUM(ca.conversions_attributed) as total_conversions,
                          SUM(ca.revenue_attributed) as total_revenue,
                          COUNT(DISTINCT ca.patient_id) as unique_patients,
                          AVG(ca.attribution_weight) as avg_weight
                   FROM content_attribution ca
                   WHERE ca.attribution_model = ?"""
        params: list = [model]
        if start_date:
            query += " AND ca.created_at >= ?"
            params.append(start_date)
        if end_date:
            query += " AND ca.created_at <= ?"
            params.append(end_date)
        if channel:
            query += " AND ca.channel = ?"
            params.append(channel)
        query += " GROUP BY ca.content_id, ca.channel, ca.attribution_model ORDER BY total_revenue DESC"
        cursor = self.db.execute(query, params)
        columns = ["content_id", "channel", "attribution_model", "total_conversions", "total_revenue", "unique_patients", "avg_weight"]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def get_channel_attribution(
        self,
        model: str = AttributionModel.LAST_TOUCH,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[dict]:
        query = """SELECT ca.channel,
                          SUM(ca.conversions_attributed) as total_conversions,
                          SUM(ca.revenue_attributed) as total_revenue,
                          COUNT(DISTINCT ca.patient_id) as unique_patients,
                          COUNT(*) as total_touchpoints
                   FROM content_attribution ca
                   WHERE ca.attribution_model = ? AND ca.channel IS NOT NULL"""
        params: list = [model]
        if start_date:
            query += " AND ca.created_at >= ?"
            params.append(start_date)
        if end_date:
            query += " AND ca.created_at <= ?"
            params.append(end_date)
        query += " GROUP BY ca.channel ORDER BY total_revenue DESC"
        cursor = self.db.execute(query, params)
        columns = ["channel", "total_conversions", "total_revenue", "unique_patients", "total_touchpoints"]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def get_attribution_comparison(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict[str, list[dict]]:
        comparison = {}
        for model in SUPPORTED_MODELS:
            comparison[model] = self.get_channel_attribution(model, start_date, end_date)
        return comparison

    def compare_models(self, start_date: Optional[str] = None, end_date: Optional[str] = None) -> list[dict]:
        results = []
        for model in SUPPORTED_MODELS:
            channels = self.get_channel_attribution(model, start_date, end_date)
            total_revenue = sum(ch.get("total_revenue", 0) for ch in channels)
            total_conversions = sum(ch.get("total_conversions", 0) for ch in channels)
            results.append({
                "model": model,
                "total_revenue": round(total_revenue, 2),
                "total_conversions": total_conversions,
                "channels_count": len(channels),
            })
        return results
