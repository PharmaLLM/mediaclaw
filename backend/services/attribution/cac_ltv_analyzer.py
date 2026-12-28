from __future__ import annotations
import sqlite3
from typing import Optional
from loguru import logger


class CacLtvAnalyzer:
    def __init__(self, db_conn: sqlite3.Connection):
        self.db = db_conn

    def calculate_cac(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        channel: Optional[str] = None,
    ) -> list[dict]:
        query = """SELECT ca.channel, SUM(ca.revenue_attributed) as total_spend
                   FROM content_attribution ca WHERE ca.channel IS NOT NULL"""
        params: list = []
        if start_date:
            query += " AND ca.created_at >= ?"
            params.append(start_date)
        if end_date:
            query += " AND ca.created_at <= ?"
            params.append(end_date)
        query += " GROUP BY ca.channel"
        cursor = self.db.execute(query, params)
        cost_by_channel = {row[0]: row[1] for row in cursor.fetchall()}
        query2 = """SELECT attributed_channel, COUNT(DISTINCT patient_id) as new_patients
                    FROM conversion_events WHERE conversion_type IN ('registration', 'first_purchase')"""
        params2: list = []
        if start_date:
            query2 += " AND timestamp >= ?"
            params2.append(start_date)
        if end_date:
            query2 += " AND timestamp <= ?"
            params2.append(end_date)
        query2 += " GROUP BY attributed_channel"
        cursor2 = self.db.execute(query2, params2)
        patients_by_channel = {row[0]: row[1] for row in cursor2.fetchall()}
        results = []
        all_channels = set(list(cost_by_channel.keys()) + list(patients_by_channel.keys()))
        for ch in all_channels:
            if channel and ch != channel:
                continue
            total_spend = cost_by_channel.get(ch, 0)
            new_patients = patients_by_channel.get(ch, 0)
            cac = total_spend / new_patients if new_patients > 0 else 0
            results.append({
                "channel": ch,
                "total_spend": round(total_spend, 2),
                "new_patients": new_patients,
                "cac": round(cac, 2),
            })
        results.sort(key=lambda x: x["cac"])
        return results

    def calculate_ltv(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict:
        query = """SELECT patient_id, SUM(value) as total_value, COUNT(*) as purchase_count,
                          MIN(timestamp) as first_purchase, MAX(timestamp) as last_purchase
                   FROM conversion_events WHERE conversion_type IN ('first_purchase', 'repeat_purchase')"""
        params: list = []
        if start_date:
            query += " AND timestamp >= ?"
            params.append(start_date)
        if end_date:
            query += " AND timestamp <= ?"
            params.append(end_date)
        query += " GROUP BY patient_id"
        cursor = self.db.execute(query, params)
        patient_values = []
        for row in cursor.fetchall():
            patient_values.append({
                "patient_id": row[0],
                "total_value": row[1],
                "purchase_count": row[2],
                "first_purchase": row[3],
                "last_purchase": row[4],
            })
        if not patient_values:
            return {"avg_ltv": 0, "median_ltv": 0, "total_patients": 0, "avg_purchase_count": 0, "ltv_distribution": {}}
        ltvs = [pv["total_value"] for pv in patient_values]
        ltvs_sorted = sorted(ltvs)
        n = len(ltvs_sorted)
        avg_ltv = sum(ltvs) / n
        median_ltv = ltvs_sorted[n // 2] if n % 2 == 1 else (ltvs_sorted[n // 2 - 1] + ltvs_sorted[n // 2]) / 2
        avg_purchase_count = sum(pv["purchase_count"] for pv in patient_values) / n
        distribution = {"0-100": 0, "100-500": 0, "500-1000": 0, "1000-5000": 0, "5000+": 0}
        for ltv in ltvs:
            if ltv <= 100:
                distribution["0-100"] += 1
            elif ltv <= 500:
                distribution["100-500"] += 1
            elif ltv <= 1000:
                distribution["500-1000"] += 1
            elif ltv <= 5000:
                distribution["1000-5000"] += 1
            else:
                distribution["5000+"] += 1
        return {
            "avg_ltv": round(avg_ltv, 2),
            "median_ltv": round(median_ltv, 2),
            "total_patients": n,
            "avg_purchase_count": round(avg_purchase_count, 2),
            "ltv_distribution": distribution,
        }

    def get_ltv_cac_ratio(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        channel: Optional[str] = None,
    ) -> list[dict]:
        cac_results = self.calculate_cac(start_date, end_date, channel)
        ltv_data = self.calculate_ltv(start_date, end_date)
        avg_ltv = ltv_data.get("avg_ltv", 0)
        results = []
        for cac_item in cac_results:
            cac = cac_item["cac"]
            ratio = avg_ltv / cac if cac > 0 else 0
            cac_item["avg_ltv"] = avg_ltv
            cac_item["ltv_cac_ratio"] = round(ratio, 2)
            results.append(cac_item)
        return results

    def get_payback_period(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict:
        query = """SELECT pt.patient_id, MIN(pt.timestamp) as first_touch,
                          (SELECT MIN(ce2.timestamp) FROM conversion_events ce2
                           WHERE ce2.patient_id = pt.patient_id
                           AND ce2.conversion_type IN ('first_purchase', 'repeat_purchase')) as first_purchase
                   FROM patient_touchpoints pt
                   WHERE EXISTS (SELECT 1 FROM conversion_events ce WHERE ce.patient_id = pt.patient_id)"""
        params: list = []
        if start_date:
            query += " AND pt.timestamp >= ?"
            params.append(start_date)
        if end_date:
            query += " AND pt.timestamp <= ?"
            params.append(end_date)
        query += " GROUP BY pt.patient_id HAVING first_purchase IS NOT NULL"
        cursor = self.db.execute(query, params)
        payback_days = []
        for row in cursor.fetchall():
            try:
                from datetime import datetime
                first_touch = datetime.fromisoformat(row[1])
                first_purchase = datetime.fromisoformat(row[2])
                days = (first_purchase - first_touch).days
                payback_days.append({"patient_id": row[0], "payback_days": days})
            except Exception:
                continue
        if not payback_days:
            return {
                "avg_payback_days": 0,
                "median_payback_days": 0,
                "total_patients": 0,
                "distribution": {"0-7_days": 0, "7-30_days": 0, "30-90_days": 0, "90+_days": 0}
            }
        payback_days.sort(key=lambda x: x["payback_days"])
        n = len(payback_days)
        avg_payback = sum(p["payback_days"] for p in payback_days) / n
        median_payback = payback_days[n // 2]["payback_days"] if n % 2 == 1 else (payback_days[n // 2 - 1]["payback_days"] + payback_days[n // 2]["payback_days"]) / 2
        return {
            "avg_payback_days": round(avg_payback, 1),
            "median_payback_days": median_payback,
            "total_patients": n,
            "distribution": {
                "0-7_days": sum(1 for p in payback_days if p["payback_days"] <= 7),
                "7-30_days": sum(1 for p in payback_days if 7 < p["payback_days"] <= 30),
                "30-90_days": sum(1 for p in payback_days if 30 < p["payback_days"] <= 90),
                "90+_days": sum(1 for p in payback_days if p["payback_days"] > 90),
            }
        }
