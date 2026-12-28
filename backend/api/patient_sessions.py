from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from models.database import vector_store

router = APIRouter()


class PatientSession(BaseModel):
    id: str
    user_id: str
    status: str
    last_message: str
    created_at: str
    updated_at: str


@router.get("/api/patient/sessions")
async def get_patient_sessions(
    status: str = Query(default="all"),
    limit: int = Query(default=50),
):
    return {"success": True, "data": []}


@router.get("/api/patient/sessions/{session_id}/messages")
async def get_session_messages(session_id: str):
    return {"success": True, "data": []}


@router.get("/api/patient/stats")
async def get_patient_stats():
    return {
        "success": True,
        "data": {
            "total_sessions": 0,
            "active_sessions": 0,
            "resolved_sessions": 0,
            "avg_response_time": "0s",
        },
    }
