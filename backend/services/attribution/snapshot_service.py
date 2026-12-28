from __future__ import annotations
import sqlite3
import json
from datetime import datetime, timedelta
from typing import Optional
from loguru import logger


class AttributionSnapshotService:
    def __init__(self, db_conn: sqlite3.Connection):
        self.db = db_conn

    def create_snapshot(self, snapshot_date: Optional[str] = None, model_type: str = "last_touch"):
        if snapshot_date is None:
            snapshot_date = datetime.now().strftime("%Y-%m-%d")
        existing = self.db.execute(
            "SELECT COUNT(*) FROM attribution_snapshots WHERE snapshot_date = ? AND model_type = ?",
            (snapshot_date, model_type)
        ).fetchone()[0]
        if existing > 0:
            self.db.execute(
                "DELETE FROM attribution_snapshots WHERE snapshot_date = ? AND model_type = ?",
                (snapshot_date, model_type)
            )
        cursor = self.db.execute(
            """SELECT ca.channel, ca.content_id,
                      SUM(ca.conversions_attributed) as total_conversions,
                      SUM(ca.revenue_attributed) as total_revenue,
                      COUNT(*) as touchpoint_count
               FROM content_attribution ca WHERE ca.attribution_model = ?
               GROUP BY ca.channel, ca.content_id""",
            (model_type,)
        )
        rows = cursor.fetchall()
        total_revenue = sum(r[3] for r in rows) if rows else 0
        for row in rows:
            channel, content_id, conversions, revenue, tp_count = row
            share = revenue / total_revenue if total_revenue > 0 else 0
            self.db.execute(
                """INSERT INTO attribution_snapshots
                   (snapshot_date, model_type, channel, content_id, total_conversions, total_revenue, attribution_share)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (snapshot_date, model_type, channel, content_id, conversions, revenue, round(share, 4))
            )
        self.db.commit()
        logger.info(f"Attribution snapshot created: date={snapshot_date}, model={model_type}, entries={len(rows)}")
        return len(rows)

    def get_historical_attribution(
        self,
        start_date: str,
        end_date: str,
        metric: str = "total_revenue",
        model_type: Optional[str] = None,
        channel: Optional[str] = None,
    ) -> list[dict]:
        query = """SELECT snapshot_date, model_type, channel, total_conversions, total_revenue, attribution_share
                   FROM attribution_snapshots
                   WHERE snapshot_date >= ? AND snapshot_date <= ?"""
        params: list = [start_date, end_date]
        if model_type:
            query += " AND model_type = ?"
            params.append(model_type)
        if channel:
            query += " AND channel = ?"
            params.append(channel)
        query += " ORDER BY snapshot_date ASC"
        cursor = self.db.execute(query, params)
        columns = ["snapshot_date", "model_type", "channel", "total_conversions", "total_revenue", "attribution_share"]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def get_trend_data(
        self,
        start_date: str,
        end_date: str,
        model_type: Optional[str] = None,
        channel: Optional[str] = None,
    ) -> dict[str, list[dict]]:
        snapshots = self.get_historical_attribution(start_date, end_date, model_type=model_type, channel=channel)
        trend_by_channel: dict[str, list[dict]] = {}
        for s in snapshots:
            ch = s["channel"] or "unknown"
            if ch not in trend_by_channel:
                trend_by_channel[ch] = []
            trend_by_channel[ch].append({
                "date": s["snapshot_date"],
                "total_conversions": s["total_conversions"],
                "total_revenue": s["total_revenue"],
                "attribution_share": s["attribution_share"],
            })
        return trend_by_channel
