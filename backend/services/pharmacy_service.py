from typing import Optional
from datetime import datetime
from loguru import logger
from models.database import database


class PharmacyDB:

    def __init__(self):
        logger.info("PharmacyDB initialized")

    def get_inventory(self) -> list[dict]:
        try:
            conn = database._get_conn()
            cursor = conn.execute("SELECT * FROM pharmacy_inventory ORDER BY quantity ASC")
            columns = [desc[0] for desc in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.warning(f"Failed to get inventory: {e}")
            return []

    def get_low_stock_alerts(self) -> list[dict]:
        try:
            conn = database._get_conn()
            cursor = conn.execute("SELECT * FROM pharmacy_inventory WHERE quantity <= reorder_point")
            columns = [desc[0] for desc in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.warning(f"Failed to get low stock alerts: {e}")
            return []


pharmacy_db = PharmacyDB()
