from fastapi import APIRouter
from api.decorators import handle_agent_errors, get_agents_by_keyword
from services.orchestrator import agent_router

router = APIRouter(tags=["content"])


@router.post("/api/content/generate")
@handle_agent_errors
async def generate_content(user_input: str = "生成医药科普内容"):
    result = await agent_router.route(user_input)
    return result.model_dump()


@router.post("/api/content/chat")
@handle_agent_errors
async def content_chat(user_input: str):
    result = await agent_router.route(user_input)
    return result.model_dump()


@router.get("/api/content/agents")
async def get_content_agents():
    all_agents = get_agents_by_keyword("content")
    return {"agents": [a for a in all_agents if "optimizer" not in a["name"]]}
