from __future__ import annotations
import sqlite3
from typing import Optional
from loguru import logger


FUNNEL_STAGES = [
    {"name": "曝光", "type": "view", "order": 1},
    {"name": "点击", "type": "click", "order": 2},
    {"name": "互动", "type": "interact", "order": 3},
    {"name": "咨询", "type": "inquire", "order": 4},
    {"name": "购买", "type": "purchase", "order": 5},
]


class FunnelAnalyzer:
    def __init__(self, db_conn: sqlite3.Connection):
        self.db = db_conn

    def get_overall_funnel(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[dict]:
        funnel_data = []
        prev_count = None
        for stage in FUNNEL_STAGES:
            query = """SELECT COUNT(*) FROM patient_touchpoints WHERE touchpoint_type = ?"""
            params: list = [stage["type"]]
            if start_date:
                query += " AND timestamp >= ?"
                params.append(start_date)
            if end_date:
                query += " AND timestamp <= ?"
                params.append(end_date)
            cursor = self.db.execute(query, params)
            count = cursor.fetchone()[0]
            conversion_rate = (count / prev_count * 100) if prev_count and prev_count > 0 else 0
            overall_rate = (count / funnel_data[0]["count"] * 100) if funnel_data and funnel_data[0]["count"] > 0 else 0
            funnel_data.append({
                "stage": stage["name"],
                "type": stage["type"],
                "order": stage["order"],
                "count": count,
                "conversion_rate": round(conversion_rate, 2),
                "overall_rate": round(overall_rate, 2),
            })
            prev_count = count
        return funnel_data

    def get_funnel_by_channel(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict[str, list[dict]]:
        cursor = self.db.execute("SELECT DISTINCT channel FROM patient_touchpoints WHERE channel IS NOT NULL")
        channels = [row[0] for row in cursor.fetchall()]
        result = {}
        for channel in channels:
            result[channel] = self._get_funnel_for_filter(start_date, end_date, channel=channel)
        return result

    def get_funnel_by_content_type(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict[str, list[dict]]:
        cursor = self.db.execute(
            """SELECT DISTINCT COALESCE(cm.format, 'unknown') as content_type
               FROM patient_touchpoints pt
               LEFT JOIN content_scripts cs ON pt.content_id = CAST(cs.id AS TEXT)
               LEFT JOIN content_metrics cm ON cm.campaign_id = cs.topic_id"""
        )
        content_types = [row[0] for row in cursor.fetchall()]
        result = {}
        for ct in content_types:
            result[ct] = self._get_funnel_for_filter(start_date, end_date)
        return result

    def get_funnel_by_patient_segment(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict[str, list[dict]]:
        cursor = self.db.execute("SELECT DISTINCT patient_id FROM patient_touchpoints")
        patient_ids = [row[0] for row in cursor.fetchall()]
        segments = {"high_frequency": [], "medium_frequency": [], "low_frequency": []}
        for pid in patient_ids:
            q = "SELECT COUNT(*) FROM patient_touchpoints WHERE patient_id = ?"
            params: list = [pid]
            if start_date:
                q += " AND timestamp >= ?"
                params.append(start_date)
            if end_date:
                q += " AND timestamp <= ?"
                params.append(end_date)
            count = self.db.execute(q, params).fetchone()[0]
            if count >= 10:
                segments["high_frequency"].append(pid)
            elif count >= 3:
                segments["medium_frequency"].append(pid)
            else:
                segments["low_frequency"].append(pid)
        result = {}
        for segment, pids in segments.items():
            result[segment] = self._get_funnel_for_patient_ids(pids, start_date, end_date)
        return result

    def identify_bottlenecks(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[dict]:
        funnel = self.get_overall_funnel(start_date, end_date)
        bottlenecks = []
        for i, stage in enumerate(funnel):
            if i < len(funnel) - 1:
                drop_off = 100 - stage["conversion_rate"]
                bottlenecks.append({
                    "stage": stage["stage"],
                    "next_stage": funnel[i + 1]["stage"],
                    "drop_off_rate": round(drop_off, 2),
                    "count": stage["count"],
                    "next_count": funnel[i + 1]["count"],
                })
        bottlenecks.sort(key=lambda x: x["drop_off_rate"], reverse=True)
        return bottlenecks

    def _get_funnel_for_filter(
        self,
        start_date: Optional[str],
        end_date: Optional[str],
        channel: Optional[str] = None,
        content_id: Optional[str] = None,
    ) -> list[dict]:
        funnel_data = []
        prev_count = None
        for stage in FUNNEL_STAGES:
            query = """SELECT COUNT(*) FROM patient_touchpoints WHERE touchpoint_type = ?"""
            params: list = [stage["type"]]
            if start_date:
                query += " AND timestamp >= ?"
                params.append(start_date)
            if end_date:
                query += " AND timestamp <= ?"
                params.append(end_date)
            if channel:
                query += " AND channel = ?"
                params.append(channel)
            if content_id:
                query += " AND content_id = ?"
                params.append(content_id)
            count = self.db.execute(query, params).fetchone()[0]
            conversion_rate = (count / prev_count * 100) if prev_count and prev_count > 0 else 0
            overall_rate = (count / funnel_data[0]["count"] * 100) if funnel_data and funnel_data[0]["count"] > 0 else 0
            funnel_data.append({
                "stage": stage["name"],
                "type": stage["type"],
                "order": stage["order"],
                "count": count,
                "conversion_rate": round(conversion_rate, 2),
                "overall_rate": round(overall_rate, 2),
            })
            prev_count = count
        return funnel_data

    def _get_funnel_for_patient_ids(
        self,
        patient_ids: list[str],
        start_date: Optional[str],
        end_date: Optional[str],
    ) -> list[dict]:
        if not patient_ids:
            return []
        funnel_data = []
        prev_count = None
        for stage in FUNNEL_STAGES:
            placeholders = ",".join(["?" for _ in patient_ids])
            query = f"""SELECT COUNT(*) FROM patient_touchpoints
                       WHERE touchpoint_type = ? AND patient_id IN ({placeholders})"""
            params: list = [stage["type"]] + patient_ids
            if start_date:
                query += " AND timestamp >= ?"
                params.append(start_date)
            if end_date:
                query += " AND timestamp <= ?"
                params.append(end_date)
            count = self.db.execute(query, params).fetchone()[0]
            conversion_rate = (count / prev_count * 100) if prev_count and prev_count > 0 else 0
            overall_rate = (count / funnel_data[0]["count"] * 100) if funnel_data and funnel_data[0]["count"] > 0 else 0
            funnel_data.append({
                "stage": stage["name"],
                "type": stage["type"],
                "order": stage["order"],
                "count": count,
                "conversion_rate": round(conversion_rate, 2),
                "overall_rate": round(overall_rate, 2),
            })
            prev_count = count
        return funnel_data
