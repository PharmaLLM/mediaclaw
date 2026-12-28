from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from services.scheduler import scheduler

router = APIRouter()

class SchedulerStartInput(BaseModel):
    platform: str
    product_urls: list[str]
    interval_minutes: int = Field(default=60, ge=1)
    max_reviews_per_run: int = Field(default=20, ge=1, le=100)

@router.post("/api/scheduler/start")
async def start_scheduler(input: SchedulerStartInput):
    task = scheduler.scraper_scheduler.create_task(
        platform=input.platform,
        urls=input.product_urls,
        data_type="reviews",
        interval_minutes=input.interval_minutes,
        max_items=input.max_reviews_per_run,
    )
    return task.to_dict()

@router.post("/api/scheduler/stop/{task_id}")
async def stop_scheduler(task_id: str):
    if not scheduler.scraper_scheduler.delete_task(task_id):
        raise HTTPException(404, "找不到调度任务")
    return {"task_id": task_id, "stopped": True}

@router.get("/api/scheduler/status")
async def get_scheduler_status():
    tasks = scheduler.get_task_status()
    return {"total": len(tasks), "tasks": tasks}
