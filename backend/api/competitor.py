from fastapi import APIRouter
from api.decorators import handle_agent_errors, get_agents_by_keyword
from services.orchestrator import agent_router

router = APIRouter(tags=["competitor"])


@router.post("/api/competitor/analyze")
@handle_agent_errors
async def analyze_competitors(user_input: str = "分析竞品动态"):
    result = await agent_router.route(user_input)
    return result.model_dump()


@router.post("/api/competitor/chat")
@handle_agent_errors
async def competitor_chat(user_input: str):
    result = await agent_router.route(user_input)
    return result.model_dump()


@router.get("/api/competitor/agents")
async def get_competitor_agents():
    return {"agents": get_agents_by_keyword("competitor")}
