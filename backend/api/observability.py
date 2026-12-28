from fastapi import APIRouter, Query
from services.observability import trace_collector

router = APIRouter(prefix="/api/observability", tags=["observability"])


@router.get("/metrics")
async def get_metrics():
    return {"success": True, "data": trace_collector.get_metrics()}


@router.get("/traces")
async def get_traces(limit: int = Query(default=20, le=100)):
    return {"success": True, "data": trace_collector.get_recent_traces(limit)}


@router.get("/agents")
async def get_agent_stats():
    return {"success": True, "data": trace_collector.get_agent_stats()}