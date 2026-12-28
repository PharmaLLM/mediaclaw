from fastapi import APIRouter
from api.agents import router as agents_router
from api.stream import router as stream_router
from api.workflows import router as workflows_router
from api.patient import router as patient_router
from api.patient_sessions import router as patient_sessions_router
from api.content import router as content_router
from api.content_factory import router as content_factory_router
from api.compliance import router as compliance_router
from api.competitor import router as competitor_router
from api.competitor_new import router as competitor_new_router
from api.pharmacy import router as pharmacy_router
from api.pharmacy_new import router as pharmacy_new_router
from api.content_optimizer import router as content_optimizer_router
from api.content_optimizer_new import router as content_optimizer_new_router
from api.hook_generator import router as hook_generator_router
from api.hook_generator_new import router as hook_generator_new_router
from api.knowledge_base import router as knowledge_base_router
from api.guardrails import router as guardrails_router
from api.events import router as events_router
from api.observability import router as observability_router
from api.collaboration import router as collaboration_router
from api.approval_api import router as approval_router
from api.charts import router as charts_router
from api.doctor import router as doctor_router
from api.doctor_new import router as doctor_new_router
from api.scheduler import router as scheduler_router
from api.badges import router as badges_router
from api.ai_native import router as ai_native_router
from api.content_intelligence import router as content_intelligence_router
from api.brain import router as brain_router
from api.smart_analytics import router as smart_analytics_router
from api.attribution import router as attribution_router
from api.skills import router as skills_router
from api.traces import router as traces_router
from api.evaluation import router as evaluation_router
from api.scraper import router as scraper_router
from api.price_monitor import router as price_monitor_router


def get_all_routers() -> list[tuple[APIRouter, list[str]]]:
    return [
        (agents_router, []),
        (stream_router, []),
        (workflows_router, []),
        (patient_router, []),
        (patient_sessions_router, []),
        (content_router, []),
        (content_factory_router, []),
        (content_intelligence_router, []),
        (smart_analytics_router, []),
        (compliance_router, []),
        # V1: Agent 交互模式 (chat/agents/analyze) | V2: RESTful CRUD 模式 — 路径不重叠，互补共存
        (competitor_router, []),
        (competitor_new_router, []),
        (pharmacy_router, []),
        (pharmacy_new_router, []),
        (content_optimizer_router, []),
        (content_optimizer_new_router, []),
        (hook_generator_router, []),
        (hook_generator_new_router, []),
        (doctor_router, []),
        (doctor_new_router, []),
        (knowledge_base_router, []),
        (guardrails_router, []),
        (events_router, []),
        (observability_router, []),
        (collaboration_router, []),
        (approval_router, []),
        (charts_router, []),
        (scheduler_router, []),
        (badges_router, []),
        (ai_native_router, []),
        (brain_router, []),
        (attribution_router, []),
        (skills_router, []),
        (traces_router, []),
        (evaluation_router, []),
        (scraper_router, []),
        (price_monitor_router, []),
    ]
