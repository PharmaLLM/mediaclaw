from fastapi import APIRouter
from api.decorators import handle_agent_errors, get_agents_by_keyword
from services.orchestrator import agent_router

router = APIRouter(tags=["content_optimizer"])


@router.post("/api/content_optimizer/analyze")
@handle_agent_errors
async def analyze_content_performance(user_input: str = "分析内容活动表现"):
    result = await agent_router.route(user_input)
    return result.model_dump()


@router.post("/api/content_optimizer/chat")
@handle_agent_errors
async def content_optimizer_chat(user_input: str):
    result = await agent_router.route(user_input)
    return result.model_dump()


@router.get("/api/content_optimizer/agents")
async def get_content_optimizer_agents():
    agents = get_agents_by_keyword("optimizer")
    agents.extend(get_agents_by_keyword("hook"))
    seen = set()
    unique = []
    for a in agents:
        if a["name"] not in seen:
            seen.add(a["name"])
            unique.append(a)
    return {"agents": unique}
