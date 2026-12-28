from fastapi import APIRouter, Query
from services.orchestrator import agent_router, QUICK_WORKFLOWS
from services.workflow_engine import workflow_engine

router = APIRouter()


@router.get(
    "/api/workflows",
    tags=["workflows"],
    summary="获取快捷工作流列表",
    description="返回所有预定义的快捷工作流（一键广告优化、30秒差评回复、库存预警、竞品日报、智能内容生成）。",
)
async def get_workflows():
    return {"success": True, "data": [{"id": k, **v} for k, v in QUICK_WORKFLOWS.items()]}


@router.post(
    "/api/workflows/{workflow_id}/execute",
    tags=["workflows"],
    summary="执行快捷工作流",
    description="通过 UnifiedAgentRouter 执行指定的快捷工作流。例如 ad_optimize → 扫描低 ROAS 广告并生成优化建议。",
)
async def execute_workflow(workflow_id: str):
    if workflow_id not in QUICK_WORKFLOWS:
        return {"success": False, "error": f"工作流 {workflow_id} 不存在"}
    workflow = QUICK_WORKFLOWS[workflow_id]
    response = await agent_router.route(workflow["prompt"])
    return {"success": True, "data": response.model_dump()}


@router.get(
    "/api/workflows/definitions",
    tags=["workflows"],
    summary="获取工作流定义",
    description="返回所有声 明式工作流定义（差评处理工作流、广告优化周期、库存补货工作流）。",
)
async def get_workflow_definitions():
    return {"success": True, "data": workflow_engine.get_workflow_definitions()}


@router.get(
    "/api/workflows/executions",
    tags=["workflows"],
    summary="获取工作流执行历史",
    description="查询工作流的历史执行记录，按状态筛选。",
)
async def get_workflow_executions(
    status: str = Query(default=None, description="状态筛选: pending/running/completed/failed"),
):
    return {"success": True, "data": workflow_engine.get_executions(status)}


@router.post(
    "/api/workflows/automation/{workflow_id}/execute",
    tags=["workflows"],
    summary="执行自动化工作流",
    description="手动触发一个自动化工作流（差评处理、广告优化、库存补货）。使用 WorkflowEngine 执行声明式步骤。",
)
async def execute_automation_workflow(workflow_id: str):
    execution = await workflow_engine.execute_workflow(workflow_id, trigger="manual")
    return {"success": True, "data": execution.to_dict()}