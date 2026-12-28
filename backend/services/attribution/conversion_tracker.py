from __future__ import annotations
import json
import sqlite3
from typing import Optional
from loguru import logger


class ConversionTracker:
    def __init__(self, db_conn: sqlite3.Connection):
        self.db = db_conn

    def record_conversion(
        self,
        patient_id: str,
        conversion_type: str,
        value: float = 0.0,
        product_id: Optional[str] = None,
        pharmacy_id: Optional[str] = None,
        attributed_content_ids: Optional[list[str]] = None,
        attributed_channel: Optional[str] = None,
    ) -> int:
        content_ids_json = json.dumps(attributed_content_ids or [])
        cursor = self.db.execute(
            """INSERT INTO conversion_events
               (patient_id, conversion_type, value, product_id, pharmacy_id, attributed_content_ids, attributed_channel)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (patient_id, conversion_type, value, product_id, pharmacy_id, content_ids_json, attributed_channel)
        )
        self.db.commit()
        logger.info(
            f"Conversion recorded: patient={patient_id}, type={conversion_type}, "
            f"value={value}, channel={attributed_channel}"
        )
        return cursor.lastrowid

    def get_conversions(
        self,
        patient_id: Optional[str] = None,
        conversion_type: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[dict]:
        query = """SELECT id, patient_id, conversion_type, value, product_id, pharmacy_id,
                          attributed_content_ids, attributed_channel, timestamp
                   FROM conversion_events WHERE 1=1"""
        params: list = []
        if patient_id:
            query += " AND patient_id = ?"
            params.append(patient_id)
        if conversion_type:
            query += " AND conversion_type = ?"
            params.append(conversion_type)
        if start_date:
            query += " AND timestamp >= ?"
            params.append(start_date)
        if end_date:
            query += " AND timestamp <= ?"
            params.append(end_date)
        query += " ORDER BY timestamp DESC"
        cursor = self.db.execute(query, params)
        columns = ["id", "patient_id", "conversion_type", "value", "product_id", "pharmacy_id",
                    "attributed_content_ids", "attributed_channel", "timestamp"]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        for row in rows:
            try:
                row["attributed_content_ids"] = json.loads(row.get("attributed_content_ids", "[]"))
            except Exception:
                row["attributed_content_ids"] = []
        return rows

    def get_conversion_summary(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        channel: Optional[str] = None,
    ) -> dict:
        query = """SELECT conversion_type, COUNT(*) as count, SUM(value) as total_value, COUNT(DISTINCT patient_id) as unique_patients
                   FROM conversion_events WHERE 1=1"""
        params: list = []
        if start_date:
            query += " AND timestamp >= ?"
            params.append(start_date)
        if end_date:
            query += " AND timestamp <= ?"
            params.append(end_date)
        if channel:
            query += " AND attributed_channel = ?"
            params.append(channel)
        query += " GROUP BY conversion_type"
        cursor = self.db.execute(query, params)
        summary = {"by_type": {}, "total_conversions": 0, "total_value": 0.0, "total_unique_patients": 0}
        for row in cursor.fetchall():
            summary["by_type"][row[0]] = {"count": row[1], "total_value": row[2], "unique_patients": row[3]}
            summary["total_conversions"] += row[1]
            summary["total_value"] += row[2]
            summary["total_unique_patients"] = max(summary["total_unique_patients"], row[3])
        return summary

    def get_conversions_by_content(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[dict]:
        query = """SELECT attributed_content_ids, COUNT(*) as conversion_count, SUM(value) as total_value
                   FROM conversion_events WHERE attributed_content_ids != '[]' AND attributed_content_ids != 'null'"""
        params: list = []
        if start_date:
            query += " AND timestamp >= ?"
            params.append(start_date)
        if end_date:
            query += " AND timestamp <= ?"
            params.append(end_date)
        query += " GROUP BY attributed_content_ids"
        cursor = self.db.execute(query, params)
        content_conversions = {}
        for row in cursor.fetchall():
            try:
                content_ids = json.loads(row[0])
                for cid in content_ids:
                    if cid not in content_conversions:
                        content_conversions[cid] = {"content_id": cid, "conversion_count": 0, "total_value": 0.0}
                    content_conversions[cid]["conversion_count"] += row[1]
                    content_conversions[cid]["total_value"] += row[2]
            except Exception:
                continue
        return sorted(content_conversions.values(), key=lambda x: x["total_value"], reverse=True)
