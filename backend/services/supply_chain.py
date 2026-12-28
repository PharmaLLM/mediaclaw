from typing import Optional
from datetime import datetime
from loguru import logger
from models.database import DatabaseManager


class SupplyChainDB:

    def __init__(self):
        self._mgr = DatabaseManager()

    def _get_conn(self):
        return self._mgr._get_conn()

    def add_inventory(self, product_id: str, product_name: str, quantity: int, warehouse: str = "", reorder_point: int = 10):
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO inventory (product_id, product_name, quantity, warehouse, reorder_point) VALUES (?, ?, ?, ?, ?)",
            (product_id, product_name, quantity, warehouse, reorder_point),
        )
        conn.commit()

    def update_inventory(self, product_id: str, quantity: int):
        status = "ok" if quantity > 0 else "out_of_stock"
        conn = self._get_conn()
        conn.execute(
            "UPDATE inventory SET quantity = ?, status = ?, updated_at = CURRENT_TIMESTAMP WHERE product_id = ?",
            (quantity, status, product_id),
        )
        conn.commit()

    def get_low_stock_alerts(self) -> list[dict]:
        conn = self._get_conn()
        cursor = conn.execute(
            "SELECT * FROM inventory WHERE quantity <= reorder_point ORDER BY quantity ASC"
        )
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def get_inventory(self, limit: int = 50) -> list[dict]:
        conn = self._get_conn()
        cursor = conn.execute("SELECT * FROM inventory ORDER BY updated_at DESC LIMIT ?", (limit,))
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def add_forecast(self, product_id: str, forecast_date: str, predicted_sales: int, confidence: float = 0.8):
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO sales_forecast (product_id, forecast_date, predicted_sales, confidence) VALUES (?, ?, ?, ?)",
            (product_id, forecast_date, predicted_sales, confidence),
        )
        conn.commit()

    def get_forecasts(self, product_id: str = "", limit: int = 30) -> list[dict]:
        conn = self._get_conn()
        query = "SELECT * FROM sales_forecast WHERE 1=1"
        params = []
        if product_id:
            query += " AND product_id = ?"
            params.append(product_id)
        query += " ORDER BY forecast_date ASC LIMIT ?"
        params.append(limit)
        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def create_purchase_order(self, product_id: str, product_name: str, quantity: int, supplier: str = "", unit_cost: float = 0) -> str:
        import uuid
        order_id = f"PO-{uuid.uuid4().hex[:6].upper()}"
        total_cost = quantity * unit_cost
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO purchase_orders (order_id, product_id, product_name, quantity, supplier, unit_cost, total_cost) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (order_id, product_id, product_name, quantity, supplier, unit_cost, total_cost),
        )
        conn.commit()
        return order_id

    def get_purchase_orders(self, status: str = "all", limit: int = 50) -> list[dict]:
        conn = self._get_conn()
        query = "SELECT * FROM purchase_orders WHERE 1=1"
        params = []
        if status != "all":
            query += " AND status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def get_stats(self) -> dict:
        from utils.cache import stats_cache
        cached = stats_cache.get("supply_stats")
        if cached:
            return cached
        conn = self._get_conn()
        cursor = conn.execute("SELECT COUNT(*) FROM inventory WHERE quantity <= reorder_point")
        low_stock = cursor.fetchone()[0]
        cursor = conn.execute("SELECT COUNT(*) FROM inventory")
        total_items = cursor.fetchone()[0]
        cursor = conn.execute("SELECT COUNT(*) FROM purchase_orders WHERE status = 'pending'")
        pending_orders = cursor.fetchone()[0]
        cursor = conn.execute("SELECT COUNT(*) FROM suppliers")
        total_suppliers = cursor.fetchone()[0]
        result = {
            "lowStockItems": low_stock,
            "totalInventoryItems": total_items,
            "pendingOrders": pending_orders,
            "totalSuppliers": total_suppliers,
        }
        stats_cache.set("supply_stats", result, ttl=30)
        return result


supply_chain_db = SupplyChainDB()
