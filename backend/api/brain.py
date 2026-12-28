"""
全局智能中枢 Brain API 路由
"""

from fastapi import APIRouter, Query
from loguru import logger
from services.brain.global_strategy import global_strategy
from services.brain.budget_allocator import budget_allocator
from services.brain.auto_decision import auto_decision
from services.brain.roi_optimizer import roi_optimizer


router = APIRouter(prefix="/api/brain", tags=["全局智能中枢 Brain"])


# ========== 全局策略 ==========

@router.post("/strategy/generate")
async def generate_strategy(context: str = Query(default="")):
    """生成本周策略"""
    strategy = await global_strategy.generate_strategy(context)
    return {"success": True, "data": strategy}


@router.get("/strategy/current")
async def get_current_strategy():
    """获取当前策略"""
    strategy = global_strategy.get_current_strategy()
    return {"success": True, "data": strategy}


@router.get("/strategy/history")
async def get_strategy_history(limit: int = Query(default=5, le=20)):
    """获取策略历史"""
    history = global_strategy.get_strategy_history(limit)
    return {"success": True, "data": history, "count": len(history)}


# ========== 预算分配 ==========

@router.post("/budget/allocate")
async def allocate_budget(
    total_budget: float = Query(default=100000),
    min_compliance_pct: float = Query(default=5.0),
):
    """生成预算分配方案"""
    allocation = await budget_allocator.allocate_budget(total_budget, min_compliance_pct)
    return {"success": True, "data": allocation}


@router.get("/budget/history")
async def get_budget_history(limit: int = Query(default=10, le=50)):
    """获取分配历史"""
    history = budget_allocator.get_allocation_history(limit)
    return {"success": True, "data": history, "count": len(history)}


# ========== 自动决策 ==========

@router.post("/decision/evaluate")
async def evaluate_and_act(
    event_type: str,
    current_value: float,
    context: str = Query(default=""),
):
    """评估事件并自动决策"""
    import json
    ctx = {}
    try:
        ctx = json.loads(context) if context else {}
    except:
        pass
    result = await auto_decision.evaluate_and_act(event_type, current_value, ctx)
    return {"success": True, "data": result}


@router.get("/decision/history")
async def get_decision_history(limit: int = Query(default=20, le=100)):
    """获取决策历史"""
    history = auto_decision.get_decision_history(limit)
    return {"success": True, "data": history, "count": len(history)}


@router.get("/decision/stats")
async def get_decision_stats():
    """获取决策统计"""
    return {"success": True, "data": auto_decision.get_stats()}


# ========== ROI 优化 ==========

@router.post("/roi/optimize")
async def optimize_roi(roi_data: dict = None):
    """生成 ROI 优化建议"""
    result = await roi_optimizer.generate_roi_recommendations(roi_data)
    return {"success": True, "data": result}


@router.get("/roi/history")
async def get_roi_history(limit: int = Query(default=10, le=50)):
    """获取优化历史"""
    history = roi_optimizer.get_optimization_history(limit)
    return {"success": True, "data": history, "count": len(history)}


# ========== 全局状态 ==========

@router.get("/status")
async def get_brain_status():
    """获取 Brain 全局状态"""
    return {
        "success": True,
        "data": {
            "strategy_count": len(global_strategy._strategy_cache),
            "budget_allocation_count": len(budget_allocator._allocation_history),
            "auto_decision_count": len(auto_decision._decision_history),
            "roi_optimization_count": len(roi_optimizer._optimization_history),
        },
    }
