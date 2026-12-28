"""
AI-Native 模块 API 路由
- Agent 记忆管理
- 消息总线
- Task Planner
- 自我修正
"""

from typing import Optional
from fastapi import APIRouter, Query
from loguru import logger
from agents.memory_manager import memory_manager, MemoryType
from services.event_bus import event_bus
from agents.task_planner import task_planner
from agents.self_correction import self_correction_engine


router = APIRouter(prefix="/api/ai-native", tags=["AI-Native 核心模块"])


# ========== Agent 记忆管理 ==========

@router.get("/memory/stats")
async def get_memory_stats():
    """获取记忆统计"""
    return memory_manager.get_stats()


@router.get("/memory/retrieve")
async def retrieve_memories(
    agent_id: str = Query(default=""),
    memory_type: str = Query(default=""),
    session_id: str = Query(default=""),
    tags: str = Query(default=""),
    limit: int = Query(default=20, le=100),
):
    """检索记忆"""
    tag_list = [t.strip() for t in tags.split(",") if t.strip()] if tags else None
    
    memories = memory_manager.retrieve_memories(
        agent_id=agent_id,
        session_id=session_id,
        memory_type=memory_type,
        tags=tag_list,
        limit=limit,
    )
    
    return {"success": True, "data": memories, "count": len(memories)}


@router.post("/memory/add")
async def add_memory(
    content: str,
    agent_id: str = "",
    session_id: str = "",
    memory_type: str = "long_term",
    metadata: dict = None,
    tags: list[str] = None,
    importance: float = 0.5,
):
    """添加记忆"""
    memory_id = memory_manager.add_memory(
        content=content,
        agent_id=agent_id,
        session_id=session_id,
        memory_type=memory_type,
        metadata=metadata,
        tags=tags,
        importance=importance,
    )
    
    return {"success": True, "data": {"memory_id": memory_id}}


@router.get("/memory/search")
async def search_memories(
    keyword: str = Query(...),
    agent_id: str = Query(default=""),
    limit: int = Query(default=10, le=50),
):
    """搜索记忆"""
    memories = memory_manager.search_memories(keyword, agent_id, limit)
    return {"success": True, "data": memories, "count": len(memories)}


@router.get("/memory/context")
async def get_working_context(
    agent_id: str = Query(default=""),
    session_id: str = Query(default=""),
):
    """获取工作上下文"""
    context = memory_manager.get_working_context(agent_id, session_id)
    return {"success": True, "data": context}


@router.post("/memory/cleanup")
async def cleanup_memory(
    older_than_days: int = Query(default=30),
):
    """清理过期记忆"""
    result = memory_manager.cleanup(older_than_days)
    return {"success": True, "data": result}


# ========== 消息总线 ==========

@router.get("/messages/stats")
async def get_message_stats():
    """获取消息统计"""
    return event_bus.get_stats()


@router.get("/messages/pending")
async def get_pending_messages(
    agent_id: str = Query(default=""),
    limit: int = Query(default=50, le=200),
):
    """获取待处理消息"""
    messages = event_bus.get_pending_messages(agent_id, limit)
    return {
        "success": True,
        "data": [m.to_dict() for m in messages],
        "count": len(messages),
    }


@router.get("/messages/history")
async def get_message_history(
    agent_id: str = Query(default=""),
    msg_type: str = Query(default=""),
    task_id: str = Query(default=""),
    limit: int = Query(default=50, le=200),
):
    """获取消息历史"""
    messages = event_bus.get_message_history(agent_id, msg_type, task_id, limit)
    return {"success": True, "data": messages, "count": len(messages)}


@router.post("/messages/publish")
async def publish_message(
    sender: str,
    receiver: str = "",
    msg_type: str = "event",
    content: str = "",
    priority: int = 1,
    task_id: str = "",
    metadata: dict = None,
):
    """发布消息"""
    from services.event_bus import Message
    
    message = Message(
        sender=sender,
        receiver=receiver,
        msg_type=msg_type,
        content=content,
        metadata=metadata,
        priority=priority,
        task_id=task_id,
    )
    
    msg_id = await event_bus.send(message.receiver, message)
    
    return {"success": True, "data": {"message_id": msg_id}}


# ========== Task Planner ==========

@router.post("/tasks/plan")
async def plan_task(
    user_input: str,
    context: dict = None,
):
    """规划任务"""
    import asyncio
    
    plan = await task_planner.plan_task(user_input, context)
    
    if not plan:
        return {"success": False, "message": "任务规划失败"}
    
    return {"success": True, "data": plan.to_dict()}


@router.post("/tasks/execute")
async def execute_task(plan_id: str):
    """执行任务计划"""
    plan = task_planner.get_plan(plan_id)
    if not plan:
        return {"success": False, "message": f"任务计划不存在: {plan_id}"}
    
    plan = await task_planner.execute_plan(plan)
    
    return {"success": True, "data": plan.to_dict()}


@router.get("/tasks/{plan_id}")
async def get_task_plan(plan_id: str):
    """获取任务计划详情"""
    plan = task_planner.get_plan(plan_id)
    if not plan:
        return {"success": False, "message": f"任务计划不存在: {plan_id}"}
    
    return {"success": True, "data": plan.to_dict()}


@router.get("/tasks")
async def list_tasks(
    limit: int = Query(default=20, le=100),
):
    """获取任务计划列表"""
    plans = task_planner.get_all_plans(limit)
    return {"success": True, "data": plans, "count": len(plans)}


@router.get("/tasks/stats")
async def get_task_stats():
    """获取任务统计"""
    return task_planner.get_stats()


# ========== 自我修正 ==========

@router.get("/correction/history")
async def get_correction_history(
    agent_name: str = Query(default=""),
    limit: int = Query(default=20, le=100),
):
    """获取修正历史"""
    records = self_correction_engine.get_correction_history(agent_name, limit)
    return {"success": True, "data": records, "count": len(records)}


@router.get("/correction/stats")
async def get_correction_stats():
    """获取修正统计"""
    return self_correction_engine.get_stats()


# ========== 全局状态 ==========

@router.get("/status")
async def get_ai_native_status():
    """获取 AI-Native 模块全局状态"""
    from services.multi_agent import get_system_status
    
    return {
        "success": True,
        "data": get_system_status(),
    }
