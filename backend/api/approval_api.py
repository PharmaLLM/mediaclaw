from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from models.database import database
from services.approval import approval_engine, RiskLevel
from services.editorial_identity import CurrentMember

router = APIRouter(prefix="/api/approval", tags=["approval"])


class ApprovalActionRequest(BaseModel):
    request_id: str
    note: str = ""


class SubmitApprovalRequest(BaseModel):
    agent: str = "general"
    action_type: str = "action"
    description: str
    params: dict = Field(default_factory=dict)
    risk_level: RiskLevel = RiskLevel.LOW


@router.get("/pending")
async def get_pending():
    return {"success": True, "data": approval_engine.get_pending()}


@router.get("/history")
def get_history(limit: int = Query(default=50, ge=1, le=100)):
    return {"success": True, "data": database.query_as_dicts(
        """SELECT id, agent, action_type, description, risk_level, created_at, status, resolved_by,
                  resolved_at, resolution_note FROM approval_requests WHERE status <> 'pending'
           ORDER BY resolved_at DESC LIMIT ?""", (limit,),
    )}


@router.post("/submit")
async def submit_approval(req: SubmitApprovalRequest):
    result = await approval_engine.request_approval(
        agent=req.agent, action_type=req.action_type, description=req.description,
        params=req.params, risk_level=req.risk_level,
    )
    return {"success": True, "data": {"id": result.id, "status": result.status.value}}


@router.post("/approve")
async def approve_request(req: ApprovalActionRequest, member: CurrentMember):
    try:
        result = await approval_engine.approve(req.request_id, member.username, req.note)
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    return {"success": True, "data": {"id": result.id, "status": result.status.value}}


@router.post("/reject")
async def reject_request(req: ApprovalActionRequest, member: CurrentMember):
    try:
        result = await approval_engine.reject(req.request_id, member.username, req.note)
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    return {"success": True, "data": {"id": result.id, "status": result.status.value}}
