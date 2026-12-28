from fastapi import APIRouter
from services.guardrails import GuardrailsConfigManager
from pydantic import BaseModel

router = APIRouter()

class GuardrailsConfigUpdate(BaseModel):
    max_reply_length: int | None = None
    max_message_length: int | None = None
    forbidden_keywords: list[str] | None = None
    sensitive_patterns: list[str] | None = None
    require_human_sentiments: list[str] | None = None
    privacy_mode: bool | None = None
    log_all_requests: bool | None = None
    data_retention_days: int | None = None

@router.get("/api/guardrails/config")
async def get_guardrails_config():
    return GuardrailsConfigManager.get_config()

@router.put("/api/guardrails/config")
async def update_guardrails_config(updates: GuardrailsConfigUpdate):
    filtered = {k: v for k, v in updates.model_dump().items() if v is not None}
    new_config = GuardrailsConfigManager.update_config(filtered)
    return {"status": "ok", "config": new_config}

@router.post("/api/guardrails/forbidden-keywords")
async def add_forbidden_keyword(keyword: str):
    GuardrailsConfigManager.add_forbidden_keyword(keyword)
    return {"status": "ok", "keyword": keyword}

@router.delete("/api/guardrails/forbidden-keywords/{keyword}")
async def remove_forbidden_keyword(keyword: str):
    GuardrailsConfigManager.remove_forbidden_keyword(keyword)
    return {"status": "ok", "keyword": keyword}

@router.post("/api/guardrails/sensitive-patterns")
async def add_sensitive_pattern(pattern: str):
    GuardrailsConfigManager.add_sensitive_pattern(pattern)
    return {"status": "ok", "pattern": pattern}

@router.delete("/api/guardrails/sensitive-patterns/{pattern}")
async def remove_sensitive_pattern(pattern: str):
    GuardrailsConfigManager.remove_sensitive_pattern(pattern)
    return {"status": "ok", "pattern": pattern}


@router.get("/api/guardrails/stats")
async def get_guardrails_stats():
    return {
        "total_checks": 0,
        "blocks": 0,
        "pass_rate": 1.0,
    }
