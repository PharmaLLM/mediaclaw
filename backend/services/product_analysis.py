from typing import Optional
from datetime import datetime
from loguru import logger
from models.database import DatabaseManager


class ProductAnalysisDB:

    def __init__(self):
        self._mgr = DatabaseManager()

    def _get_conn(self):
        return self._mgr._get_conn()

    def add_product(self, name: str, platform: str = "", price: float = 0, cost: float = 0, category: str = "") -> str:
        import uuid
        product_id = f"PRD-{uuid.uuid4().hex[:6].upper()}"
        profit_margin = ((price - cost) / price * 100) if price > 0 else 0
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO products (product_id, name, platform, price, cost, category, profit_margin) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (product_id, name, platform, price, cost, category, round(profit_margin, 2)),
        )
        conn.commit()
        return product_id

    def get_products(self, limit: int = 50) -> list[dict]:
        conn = self._get_conn()
        cursor = conn.execute("SELECT * FROM products ORDER BY created_at DESC LIMIT ?", (limit,))
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def get_all_products(self, limit: int = 500) -> list[dict]:
        return self.get_products(limit=limit)

    def add_trend(self, keyword: str, platform: str = "", search_volume: int = 0, trend_direction: str = ""):
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO trend_data (keyword, platform, search_volume, trend_direction) VALUES (?, ?, ?, ?)",
            (keyword, platform, search_volume, trend_direction),
        )
        conn.commit()

    def get_trends(self, platform: str = "", limit: int = 50) -> list[dict]:
        conn = self._get_conn()
        query = "SELECT * FROM trend_data WHERE 1=1"
        params = []
        if platform:
            query += " AND platform = ?"
            params.append(platform)
        query += " ORDER BY recorded_at DESC LIMIT ?"
        params.append(limit)
        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def calculate_profit(self, product_id: str, revenue: float, cost: float, platform_fee: float = 0, shipping_cost: float = 0) -> dict:
        net_profit = revenue - cost - platform_fee - shipping_cost
        profit_margin = (net_profit / revenue * 100) if revenue > 0 else 0
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO profit_calculations (product_id, revenue, cost, platform_fee, shipping_cost, net_profit, profit_margin) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (product_id, revenue, cost, platform_fee, shipping_cost, round(net_profit, 2), round(profit_margin, 2)),
        )
        conn.commit()
        return {
            "revenue": revenue,
            "cost": cost,
            "platform_fee": platform_fee,
            "shipping_cost": shipping_cost,
            "net_profit": round(net_profit, 2),
            "profit_margin": round(profit_margin, 2),
        }

    def get_stats(self) -> dict:
        from utils.cache import stats_cache
        cached = stats_cache.get("product_stats")
        if cached:
            return cached
        conn = self._get_conn()
        cursor = conn.execute("SELECT COUNT(*) FROM products")
        total_products = cursor.fetchone()[0]
        cursor = conn.execute("SELECT AVG(profit_margin) FROM products WHERE profit_margin > 0")
        avg_margin = cursor.fetchone()[0] or 0
        cursor = conn.execute("SELECT COUNT(*) FROM trend_data WHERE trend_direction = 'up'")
        trending_up = cursor.fetchone()[0]
        result = {
            "totalProducts": total_products,
            "avgProfitMargin": round(avg_margin, 1),
            "trendingKeywords": trending_up,
        }
        stats_cache.set("product_stats", result, ttl=30)
        return result


product_analysis_db = ProductAnalysisDB()
