from fastapi import APIRouter
from models.config import get_settings

router = APIRouter()

@router.get("/api/health")
async def health_check():
    settings = get_settings()
    return {"status": "ok", "service": "MediaClaw 医药新媒体平台", "version": "0.2.0"}
