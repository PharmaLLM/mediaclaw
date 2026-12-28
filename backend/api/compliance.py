from fastapi import APIRouter
from pydantic import BaseModel
from agents.base import AgentRegistry
from services.orchestrator import agent_router
from services.guardrails import guardrails

router = APIRouter(tags=["compliance"])


class ComplianceCheckRequest(BaseModel):
    content: str
    content_type: str = "article"


@router.post("/api/compliance/check")
async def check_compliance(req: ComplianceCheckRequest):
    result = guardrails.check_content(req.content)
    return {
        "passed": result.passed,
        "reason": result.reason,
        "severity": result.severity,
        "violations": result.violations,
        "suggestions": result.suggestions,
    }


@router.post("/api/compliance/chat")
async def compliance_chat(user_input: str):
    result = await agent_router.route(user_input)
    return result.model_dump()


@router.get("/api/compliance/agents")
async def get_compliance_agents():
    agents = [
        {
            "name": a().name,
            "description": a().description,
            "intents": a().supported_intents,
        }
        for a in AgentRegistry.get_all()
        if "compliance" in a().name.lower() or "knowledge" in a().name.lower()
    ]
    return {"agents": agents}
