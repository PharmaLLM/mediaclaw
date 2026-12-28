from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from models.database import vector_store
from services.agent_service import PatientService, ChatService

router = APIRouter()


class InteractionInput(BaseModel):
    id: str = Field(default="", description="互动 ID")
    content: str = Field(description="互动内容")
    platform: str = Field(default="douyin", description="平台")


class ReplyInput(BaseModel):
    reply: str | None = Field(default=None, description="回复内容，None 表示使用 AI 生成的草稿")


@router.get(
    "/api/interactions",
    tags=["patient"],
    summary="获取患者互动列表",
    description="按平台和情感筛选患者互动。支持抖音、小红书、微信等平台数据。",
)
async def get_interactions(
    platform: str = Query(default="all", description="平台筛选: all/douyin/xiaohongshu/wechat"),
    sentiment: str = Query(default="all", description="情感筛选: all/positive/neutral/negative"),
):
    interactions = PatientService.get_patients(platform=platform, risk_level=sentiment)
    return {"success": True, "data": interactions}


@router.post(
    "/api/interactions/analyze",
    tags=["patient"],
    summary="AI 分析单条互动",
    description="对患者互动进行情感分析、意图识别并生成 AI 回复草稿。通过安全护栏检测。",
)
async def analyze_interaction(interaction: InteractionInput):
    result = await PatientService.analyze_interaction(
        interaction_id=interaction.id,
        content=interaction.content,
        platform=interaction.platform,
        language="zh",
    )
    return {"success": True, "data": result}


@router.post(
    "/api/interactions/{interaction_id}/reply",
    tags=["patient"],
    summary="回复患者互动",
    description="对指定患者互动执行回复操作。可使用 AI 生成的草稿或自定义回复内容。",
)
async def reply_interaction(interaction_id: str, reply_input: ReplyInput):
    if reply_input.reply:
        vector_store.update_patient_interaction_reply(interaction_id, reply_input.reply)
    vector_store.mark_interaction_replied(interaction_id)
    vector_store.log_agent_action("patient", "reply", "success", f"Replied to interaction {interaction_id}")
    return {"success": True, "interaction_id": interaction_id}


@router.post(
    "/api/chat",
    tags=["chat"],
    summary="AI 对话（统一路由）",
    description="通过 UnifiedAgentRouter 处理用户消息，自动进行意图分类、Agent 调度和 LLM 增强。",
)
async def chat(chat_input: dict):
    from services.orchestrator import agent_router
    content = chat_input.get("content", "")
    session_id = chat_input.get("session_id", "default")
    result = await ChatService.chat(content, session_id=session_id)
    return result


@router.get(
    "/api/chat/history",
    tags=["chat"],
    summary="获取对话历史",
    description="按会话 ID 获取最近的对话历史记录。",
)
async def get_chat_history(
    session_id: str = Query(default="default", description="会话 ID"),
    limit: int = Query(default=20, description="返回条数上限"),
):
    history = ChatService.get_history(session_id, limit=limit)
    return {"success": True, "data": history}


@router.get(
    "/api/audit-logs",
    tags=["events"],
    summary="审计日志",
    description="获取 Agent 操作审计日志，按 Agent 筛选。记录所有 AI 驱动的操作便于审计追溯。",
)
async def get_audit_logs(
    agent: str = Query(default="all", description="Agent 名称筛选: all/patient/content/compliance/..."),
    limit: int = Query(default=50, description="返回条数上限"),
):
    logs = vector_store.get_agent_logs(agent=agent, limit=limit)
    return {"success": True, "total": len(logs), "logs": logs}
