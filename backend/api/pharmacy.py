from fastapi import APIRouter
from api.decorators import handle_agent_errors, get_agents_by_keyword
from services.orchestrator import agent_router

router = APIRouter(tags=["pharmacy"])


@router.post("/api/pharmacy/check")
@handle_agent_errors
async def check_inventory(user_input: str = "检查药房库存"):
    result = await agent_router.route(user_input)
    return result.model_dump()


@router.post("/api/pharmacy/chat")
@handle_agent_errors
async def pharmacy_chat(user_input: str):
    result = await agent_router.route(user_input)
    return result.model_dump()


@router.get("/api/pharmacy/agents")
async def get_pharmacy_agents():
    return {"agents": get_agents_by_keyword("pharmacy")}
