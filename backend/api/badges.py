from fastapi import APIRouter
from pydantic import BaseModel
from models.database import vector_store
from services.pharmacy_service import pharmacy_db
from loguru import logger

router = APIRouter(tags=["badges"])


class BadgeCounts(BaseModel):
    notifications: int
    pendingInteractions: int
    lowStock: int
    complianceFailed: int


@router.get("/api/badges/count", response_model=BadgeCounts)
async def get_badge_counts():
    try:
        interactions = vector_store.get_interactions(limit=100)
        pending = sum(1 for i in interactions if not i.get("replied"))
    except Exception as e:
        logger.warning(f"Failed to get interactions: {e}")
        pending = 0

    try:
        low_stock_items = pharmacy_db.get_low_stock_alerts()
        low_stock = len(low_stock_items)
    except Exception as e:
        logger.warning(f"Failed to get badge data: {e}")
        low_stock = 0

    return BadgeCounts(
        notifications=0,
        pendingInteractions=pending,
        lowStock=low_stock,
        complianceFailed=0,
    )
