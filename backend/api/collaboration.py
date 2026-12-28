from fastapi import APIRouter
from pydantic import BaseModel
from loguru import logger

from services.multi_agent import SharedBlackboard
from services.orchestrator import agent_router
from agents.task_planner import task_planner

router = APIRouter(prefix="/api/collaboration", tags=["collaboration"])


class CollaborationRequest(BaseModel):
    user_input: str
    session_id: str = ""


@router.post("/execute")
async def execute_collaboration(req: CollaborationRequest):
    """多 Agent 协作执行 — 直接使用 TaskPlanner（SupervisorAgent 已移除）"""
    blackboard = SharedBlackboard()
    await blackboard.write_context("original_query", req.user_input)

    try:
        plan = await task_planner.plan_task(req.user_input)
        if not plan:
            return {
                "success": False,
                "error": "Task planning failed",
                "summary": "任务规划失败，请稍后重试。",
            }

        executed_plan = await task_planner.execute_plan(plan)

        conflicts = await task_planner.detect_conflicts(executed_plan)
        if conflicts:
            await task_planner.resolve_conflicts(executed_plan, conflicts)

        summary = await task_planner.aggregate(executed_plan, req.user_input)

        subtask_results = []
        for t in executed_plan.subtasks:
            subtask_results.append({
                "id": t.id,
                "agent": t.assigned_agent,
                "description": t.description,
                "status": t.status.value,
                "result": t.output_data,
                "error": t.error_message,
            })

        return {
            "success": True,
            "data": {
                "session_id": executed_plan.id,
                "summary": summary,
                "subtask_results": subtask_results,
                "duration_ms": 0,
            },
        }
    except Exception as e:
        logger.error(f"Collaboration execution failed: {e}")
        return {
            "success": False,
            "error": str(e),
            "summary": "协作执行失败，请稍后重试。",
        }


@router.get("/blackboards")
async def list_blackboards():
    return {"success": True, "data": [], "message": "Blackboards are ephemeral per-request"}
