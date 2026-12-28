from fastapi import APIRouter
from api.decorators import handle_agent_errors, get_agents_by_keyword
from services.orchestrator import agent_router

router = APIRouter(tags=["doctor"])


@router.post("/api/doctor/chat")
@handle_agent_errors
async def doctor_chat(user_input: str):
    result = await agent_router.route(user_input)
    return result.model_dump()


@router.get("/api/doctor/agents")
async def get_doctor_agents():
    return {"agents": get_agents_by_keyword("doctor")}
