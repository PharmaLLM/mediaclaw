from typing import Optional
from datetime import datetime
from loguru import logger
from models.database import DatabaseManager


class AdOptimizationDB:

    def __init__(self):
        self._mgr = DatabaseManager()

    def _get_conn(self):
        return self._mgr._get_conn()

    def add_campaign(self, name: str, platform: str = "", budget: float = 0, start_date: str = "") -> str:
        import uuid
        campaign_id = f"CAM-{uuid.uuid4().hex[:6].upper()}"
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO ad_campaigns (campaign_id, name, platform, budget, start_date) VALUES (?, ?, ?, ?, ?)",
            (campaign_id, name, platform, budget, start_date),
        )
        conn.commit()
        return campaign_id

    def record_metrics(self, campaign_id: str, date: str, impressions: int, clicks: int, spend: float, conversions: int, revenue: float):
        ctr = (clicks / impressions * 100) if impressions > 0 else 0
        acos = (spend / revenue * 100) if revenue > 0 else 0
        roas = (revenue / spend) if spend > 0 else 0
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO ad_metrics (campaign_id, date, impressions, clicks, spend, conversions, revenue, acos, roas, ctr) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (campaign_id, date, impressions, clicks, round(spend, 2), conversions, round(revenue, 2), round(acos, 2), round(roas, 2), round(ctr, 2)),
        )
        conn.commit()

    def get_campaigns(self, status: str = "all", limit: int = 50) -> list[dict]:
        conn = self._get_conn()
        query = "SELECT * FROM ad_campaigns WHERE 1=1"
        params = []
        if status != "all":
            query += " AND status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def get_metrics(self, campaign_id: str, limit: int = 30) -> list[dict]:
        conn = self._get_conn()
        cursor = conn.execute(
            "SELECT * FROM ad_metrics WHERE campaign_id = ? ORDER BY date DESC LIMIT ?",
            (campaign_id, limit),
        )
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def add_negative_keyword(self, campaign_id: str, keyword: str):
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO negative_keywords (campaign_id, keyword) VALUES (?, ?)",
            (campaign_id, keyword),
        )
        conn.commit()

    def log_optimization(self, campaign_id: str, action: str, old_value: str = "", new_value: str = "", reason: str = ""):
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO optimization_logs (campaign_id, action, old_value, new_value, reason) VALUES (?, ?, ?, ?, ?)",
            (campaign_id, action, old_value, new_value, reason),
        )
        conn.commit()

    def get_stats(self) -> dict:
        from utils.cache import stats_cache
        cached = stats_cache.get("ad_stats")
        if cached:
            return cached
        conn = self._get_conn()
        cursor = conn.execute("SELECT COUNT(*) FROM ad_campaigns WHERE status = 'active'")
        active_campaigns = cursor.fetchone()[0]
        cursor = conn.execute("SELECT AVG(acos) FROM ad_metrics WHERE acos > 0")
        avg_acos = cursor.fetchone()[0] or 0
        cursor = conn.execute("SELECT AVG(roas) FROM ad_metrics WHERE roas > 0")
        avg_roas = cursor.fetchone()[0] or 0
        cursor = conn.execute("SELECT COUNT(*) FROM optimization_logs")
        optimizations = cursor.fetchone()[0]
        result = {
            "activeCampaigns": active_campaigns,
            "avgACOS": round(avg_acos, 1),
            "avgROAS": round(avg_roas, 2),
            "totalOptimizations": optimizations,
        }
        stats_cache.set("ad_stats", result, ttl=30)
        return result


ad_optimization_db = AdOptimizationDB()
