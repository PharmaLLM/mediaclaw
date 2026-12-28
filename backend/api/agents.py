from fastapi import APIRouter
from pydantic import BaseModel
from models.database import database
from agents.base import AgentRegistry
from services.orchestrator import _ensure_agents_registered, agent_router

router = APIRouter()


class ChatRequest(BaseModel):
    user_input: str


@router.post("/api/agents/chat")
async def chat(req: ChatRequest):
    _ensure_agents_registered()
    try:
        result = await agent_router.route(req.user_input)
        return result
    except Exception as e:
        return {
            "agent": "general",
            "intent": "general",
            "summary": f"抱歉，我现在无法处理你的请求: {str(e)}",
            "suggestions": ["请稍后重试", "换一个问法试试"],
        }


@router.get("/api/agents")
async def get_agents():
    _ensure_agents_registered()

    db_agents = {a.get("id", ""): a for a in database.get_agents()}

    registered_agents = []
    for agent_cls in AgentRegistry.get_all():
        agent = agent_cls()
        agent_id_map = {
            "content_agent": "content",
            "patient_agent": "patient",
            "operations_agent": "operations",
            "doctor_agent": "doctor",
            "general_agent": "general",
            "general": "general",
            "chat": "cs",
        }
        agent_id = agent_id_map.get(agent.name, agent.name)

        db_agent = db_agents.get(agent_id, {})
        registered_agents.append({
            "id": agent_id,
            "name": agent.name,
            "display_name": _get_display_name(agent.name),
            "description": agent.description,
            "supported_intents": agent.supported_intents,
            "skills": agent.skills if hasattr(agent, 'skills') else [],
            "enabled": bool(db_agent.get("enabled", True)),
            "status": db_agent.get("status", "running"),
        })

    return {"success": True, "data": registered_agents}


@router.get("/api/agents/list")
async def get_agents_list():
    return await get_agents()


def _get_display_name(agent_name: str) -> str:
    names = {
        "content_agent": "内容创作",
        "patient_agent": "患者运营",
        "operations_agent": "商业运营",
        "doctor_agent": "医生触达",
        "general_agent": "通用助手",
        "general": "通用助手",
    }
    return names.get(agent_name, agent_name)