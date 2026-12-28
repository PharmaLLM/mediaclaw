from __future__ import annotations
import json
import sqlite3
from typing import Optional
from loguru import logger


class TouchpointTracker:
    def __init__(self, db_conn: sqlite3.Connection):
        self.db = db_conn

    def record_touchpoint(
        self,
        patient_id: str,
        touchpoint_type: str,
        content_id: Optional[str] = None,
        kol_id: Optional[str] = None,
        channel: Optional[str] = None,
        platform: Optional[str] = None,
        session_id: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> int:
        metadata_json = json.dumps(metadata or {})
        cursor = self.db.execute(
            """INSERT INTO patient_touchpoints
               (patient_id, content_id, kol_id, channel, platform, touchpoint_type, session_id, metadata)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (patient_id, content_id, kol_id, channel, platform, touchpoint_type, session_id, metadata_json)
        )
        self.db.commit()
        logger.info(
            f"Touchpoint recorded: patient={patient_id}, type={touchpoint_type}, "
            f"content={content_id}, channel={channel}"
        )
        return cursor.lastrowid

    def get_patient_journey(
        self,
        patient_id: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[dict]:
        query = """SELECT id, patient_id, content_id, kol_id, channel, platform,
                          touchpoint_type, timestamp, session_id, metadata
                   FROM patient_touchpoints
                   WHERE patient_id = ?"""
        params: list = [patient_id]
        if start_date:
            query += " AND timestamp >= ?"
            params.append(start_date)
        if end_date:
            query += " AND timestamp <= ?"
            params.append(end_date)
        query += " ORDER BY timestamp ASC"
        cursor = self.db.execute(query, params)
        columns = ["id", "patient_id", "content_id", "kol_id", "channel", "platform",
                    "touchpoint_type", "timestamp", "session_id", "metadata"]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        for row in rows:
            try:
                row["metadata"] = json.loads(row.get("metadata", "{}"))
            except Exception:
                row["metadata"] = {}
        return rows

    def get_journey_by_session(self, session_id: str) -> list[dict]:
        cursor = self.db.execute(
            """SELECT id, patient_id, content_id, kol_id, channel, platform,
                      touchpoint_type, timestamp, session_id, metadata
               FROM patient_touchpoints
               WHERE session_id = ?
               ORDER BY timestamp ASC""",
            (session_id,)
        )
        columns = ["id", "patient_id", "content_id", "kol_id", "channel", "platform",
                    "touchpoint_type", "timestamp", "session_id", "metadata"]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        for row in rows:
            try:
                row["metadata"] = json.loads(row.get("metadata", "{}"))
            except Exception:
                row["metadata"] = {}
        return rows

    def get_patient_sessions(self, patient_id: str) -> list[str]:
        cursor = self.db.execute(
            "SELECT DISTINCT session_id FROM patient_touchpoints WHERE patient_id = ? AND session_id IS NOT NULL",
            (patient_id,)
        )
        return [row[0] for row in cursor.fetchall()]

    def get_touchpoint_stats(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict:
        query = """SELECT touchpoint_type, COUNT(*) as count, COUNT(DISTINCT patient_id) as unique_patients
                   FROM patient_touchpoints
                   WHERE 1=1"""
        params: list = []
        if start_date:
            query += " AND timestamp >= ?"
            params.append(start_date)
        if end_date:
            query += " AND timestamp <= ?"
            params.append(end_date)
        query += " GROUP BY touchpoint_type"
        cursor = self.db.execute(query, params)
        stats = {"by_type": {}, "total_touchpoints": 0, "total_unique_patients": 0}
        for row in cursor.fetchall():
            stats["by_type"][row[0]] = {"count": row[1], "unique_patients": row[2]}
            stats["total_touchpoints"] += row[1]
            stats["total_unique_patients"] = max(stats["total_unique_patients"], row[2])
        return stats
