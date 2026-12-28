from fastapi import APIRouter
from services.event_bus import event_bus
from services.triggers import trigger_scheduler

router = APIRouter()

@router.get("/api/events/history")
async def get_event_history(event_type: str | None = None, limit: int = 50):
    return event_bus.get_history(event_type, limit)

@router.get("/api/triggers/status")
async def get_trigger_status():
    return trigger_scheduler.get_status()
