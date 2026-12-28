from fastapi import APIRouter
from api.decorators import handle_agent_errors, get_agents_by_keyword
from services.orchestrator import agent_router

router = APIRouter(tags=["hook_generator"])


@router.post("/api/hook/generate")
@handle_agent_errors
async def generate_hook(user_input: str = "生成内容钩子"):
    result = await agent_router.route(user_input)
    return result.model_dump()


@router.post("/api/hook/chat")
@handle_agent_errors
async def hook_chat(user_input: str):
    result = await agent_router.route(user_input)
    return result.model_dump()


@router.get("/api/hook/agents")
async def get_hook_agents():
    return {"agents": get_agents_by_keyword("hook")}
