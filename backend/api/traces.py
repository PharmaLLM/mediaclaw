from fastapi import APIRouter, Query
from typing import Optional

router = APIRouter(prefix="/api/observability", tags=["observability"])


@router.get("/agent-traces")
async def list_traces(
    agent_name: str = Query("", description="Filter by agent name"),
    limit: int = Query(20, ge=1, le=100, description="Max traces to return"),
):
    from agents.base import get_trace_recorder
    recorder = get_trace_recorder()
    traces = recorder.get_traces(agent_name=agent_name, limit=limit)
    return {
        "success": True,
        "data": [
            {
                "trace_id": t.trace_id,
                "agent_name": t.agent_name,
                "task_input": t.task_input[:100],
                "intent": t.intent,
                "reasoning_steps_count": len(t.reasoning_steps),
                "tool_calls_count": len(t.tool_calls),
                "total_latency_ms": t.total_latency_ms,
                "total_tokens": t.total_tokens,
                "status": t.status,
                "created_at": t.created_at,
            }
            for t in traces
        ],
    }


@router.get("/traces/{trace_id}")
async def get_trace_detail(trace_id: str):
    from agents.base import get_trace_recorder
    recorder = get_trace_recorder()
    trace = recorder.get_trace(trace_id)
    if not trace:
        return {"success": False, "error": "Trace not found"}
    return {
        "success": True,
        "data": {
            "trace_id": trace.trace_id,
            "agent_name": trace.agent_name,
            "task_input": trace.task_input,
            "intent": trace.intent,
            "perceive_result": trace.perceive_result,
            "reasoning_steps": trace.reasoning_steps,
            "tool_calls": trace.tool_calls,
            "act_result": trace.act_result,
            "reflect_score": trace.reflect_score,
            "total_latency_ms": trace.total_latency_ms,
            "total_tokens": trace.total_tokens,
            "status": trace.status,
            "error_message": trace.error_message,
            "created_at": trace.created_at,
        },
    }


@router.get("/traces-stats/summary")
async def get_traces_stats():
    from agents.base import get_trace_recorder
    recorder = get_trace_recorder()
    return {"success": True, "data": recorder.get_stats()}
