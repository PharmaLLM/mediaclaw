from __future__ import annotations
import sqlite3
from typing import Optional
from loguru import logger


class KolAttributionAnalyzer:
    def __init__(self, db_conn: sqlite3.Connection):
        self.db = db_conn

    def track_kol_performance(
        self,
        kol_id: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[dict]:
        query = """SELECT pt.kol_id, COUNT(*) as total_touchpoints, COUNT(DISTINCT pt.patient_id) as unique_patients
                   FROM patient_touchpoints pt WHERE pt.kol_id IS NOT NULL"""
        params: list = []
        if kol_id:
            query += " AND pt.kol_id = ?"
            params.append(kol_id)
        if start_date:
            query += " AND pt.timestamp >= ?"
            params.append(start_date)
        if end_date:
            query += " AND pt.timestamp <= ?"
            params.append(end_date)
        query += " GROUP BY pt.kol_id"
        cursor = self.db.execute(query, params)
        columns = ["kol_id", "total_touchpoints", "unique_patients"]
        kol_stats = {}
        for row in cursor.fetchall():
            kol_stats[row[0]] = dict(zip(columns, row))
            kol_stats[row[0]]["total_conversions"] = 0
            kol_stats[row[0]]["total_revenue"] = 0
        for kid in kol_stats:
            cursor2 = self.db.execute(
                """SELECT SUM(ca.conversions_attributed), SUM(ca.revenue_attributed)
                   FROM content_attribution ca WHERE ca.patient_id IN 
                   (SELECT DISTINCT patient_id FROM patient_touchpoints WHERE kol_id = ?)""",
                (kid,)
            )
            row2 = cursor2.fetchone()
            kol_stats[kid]["total_conversions"] = row2[0] or 0
            kol_stats[kid]["total_revenue"] = row2[1] or 0
        cursor3 = self.db.execute(
            """SELECT kol_id, SUM(budget) as total_budget
               FROM kol_contracts WHERE kol_id IN ({})
               GROUP BY kol_id""".format(",".join(["?" for _ in kol_stats.keys()])),
            list(kol_stats.keys()) if kol_stats else [""]
        )
        for row in cursor3.fetchall():
            if row[0] in kol_stats:
                kol_stats[row[0]]["total_budget"] = row[1]
        results = []
        for kid, stats in kol_stats.items():
            budget = stats.get("total_budget", 0)
            revenue = stats.get("total_revenue", 0)
            roi = (revenue / budget) if budget > 0 else 0
            stats["roi"] = round(roi, 2)
            stats["kol_id"] = kid
            results.append(stats)
        results.sort(key=lambda x: x["total_revenue"], reverse=True)
        return results

    def get_kol_attribution_report(
        self,
        kol_id: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict:
        touchpoints_query = """SELECT touchpoint_type, COUNT(*) as count
                               FROM patient_touchpoints WHERE kol_id = ?"""
        params: list = [kol_id]
        if start_date:
            touchpoints_query += " AND timestamp >= ?"
            params.append(start_date)
        if end_date:
            touchpoints_query += " AND timestamp <= ?"
            params.append(end_date)
        touchpoints_query += " GROUP BY touchpoint_type"
        cursor = self.db.execute(touchpoints_query, params)
        touchpoint_breakdown = {row[0]: row[1] for row in cursor.fetchall()}
        cursor2 = self.db.execute(
            """SELECT SUM(ca.conversions_attributed), SUM(ca.revenue_attributed), COUNT(DISTINCT ca.patient_id)
               FROM content_attribution ca WHERE ca.patient_id IN 
               (SELECT DISTINCT patient_id FROM patient_touchpoints WHERE kol_id = ?)""",
            (kol_id,)
        )
        row2 = cursor2.fetchone()
        total_conversions = row2[0] or 0
        total_revenue = row2[1] or 0
        unique_patients = row2[2] or 0
        cursor3 = self.db.execute(
            "SELECT SUM(budget) FROM kol_contracts WHERE kol_id = ?", (kol_id,)
        )
        total_budget = cursor3.fetchone()[0] or 0
        roi = (total_revenue / total_budget) if total_budget > 0 else 0
        return {
            "kol_id": kol_id,
            "total_touchpoints": sum(touchpoint_breakdown.values()),
            "touchpoint_breakdown": touchpoint_breakdown,
            "total_conversions": total_conversions,
            "total_revenue": round(total_revenue, 2),
            "unique_patients": unique_patients,
            "total_budget": total_budget,
            "roi": round(roi, 2),
        }

    def calculate_kol_roi(
        self,
        kol_id: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict:
        cursor = self.db.execute(
            """SELECT SUM(ca.revenue_attributed)
               FROM content_attribution ca WHERE ca.kol_id = ?""",
            (kol_id,)
        )
        total_revenue = cursor.fetchone()[0] or 0
        cursor2 = self.db.execute(
            "SELECT SUM(budget) FROM kol_contracts WHERE kol_id = ?", (kol_id,)
        )
        total_budget = cursor2.fetchone()[0] or 0
        roi = (total_revenue / total_budget) if total_budget > 0 else 0
        return {
            "kol_id": kol_id,
            "total_revenue": round(total_revenue, 2),
            "total_budget": total_budget,
            "roi": round(roi, 2),
        }
