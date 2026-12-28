from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from loguru import logger


@dataclass
class CapabilityDeclaration:
    domain: str = ""
    supported_tasks: list[str] = field(default_factory=list)
    input_constraints: dict = field(default_factory=dict)
    output_guarantees: dict = field(default_factory=dict)
    known_limitations: list[str] = field(default_factory=list)
    handoff_targets: dict[str, str] = field(default_factory=dict)


CAPABILITY_REGISTRY: dict[str, CapabilityDeclaration] = {
    "content_agent": CapabilityDeclaration(
        domain="content",
        supported_tasks=["content_creation", "hook_generation", "content_optimization", "compliance_review", "topic_recommendation", "multi_platform_generation", "title_optimization", "ad_performance", "risk_detection", "semantic_check"],
        input_constraints={"max_length": 5000},
        output_guarantees={"must_include_fields": ["summary"]},
        known_limitations=["生成内容需合规审核后才可发布"],
        handoff_targets={
            "patient_analysis": "patient_agent",
            "competitor_analysis": "operations_agent",
            "doctor_outreach": "doctor_agent",
        },
    ),
    "patient_agent": CapabilityDeclaration(
        domain="patient",
        supported_tasks=["patient_analysis", "patient_segmentation", "follow_up", "adherence_tracking", "compliance_review"],
        input_constraints={"max_length": 2000},
        output_guarantees={"must_include_fields": ["summary"]},
        known_limitations=["无法直接开具处方", "不提供医疗诊断"],
        handoff_targets={
            "content_creation": "content_agent",
            "pharmacy_operation": "operations_agent",
        },
    ),
    "operations_agent": CapabilityDeclaration(
        domain="operations",
        supported_tasks=["pharmacy_operation", "competitor_analysis", "dashboard", "inventory_check", "reorder", "demand_forecast", "market_monitoring"],
        input_constraints={"max_length": 3000},
        output_guarantees={"must_include_fields": ["summary"]},
        known_limitations=["竞品数据依赖公开信息，可能存在延迟"],
        handoff_targets={
            "content_creation": "content_agent",
            "patient_analysis": "patient_agent",
        },
    ),
    "doctor_agent": CapabilityDeclaration(
        domain="doctor_outreach",
        supported_tasks=["doctor_outreach", "profile_management", "campaign_management", "knowledge_query"],
        input_constraints={"max_length": 3000},
        output_guarantees={"must_include_fields": ["summary"]},
        known_limitations=["不直接发送消息给医生，需人工确认"],
        handoff_targets={
            "content_creation": "content_agent",
            "compliance_review": "content_agent",
        },
    ),
    "general_agent": CapabilityDeclaration(
        domain="general",
        supported_tasks=["general", "greeting", "faq"],
        input_constraints={"max_length": 2000},
        output_guarantees={"must_include_fields": ["summary"]},
        known_limitations=["通用能力，专业问题建议转交专业 Agent"],
        handoff_targets={
            "content_creation": "content_agent",
            "patient_analysis": "patient_agent",
            "pharmacy_operation": "operations_agent",
            "doctor_outreach": "doctor_agent",
        },
    ),
}


def get_capability(agent_name: str) -> Optional[CapabilityDeclaration]:
    return CAPABILITY_REGISTRY.get(agent_name)


def check_capability_boundary(agent_name: str, task_type: str, user_input: str) -> dict:
    cap = get_capability(agent_name)
    if not cap:
        return {"within_boundary": True, "handoff_target": None, "reason": ""}

    if task_type not in cap.supported_tasks and cap.supported_tasks:
        handoff_target = cap.handoff_targets.get(task_type)
        if handoff_target:
            return {
                "within_boundary": False,
                "handoff_target": handoff_target,
                "reason": f"Agent '{agent_name}' does not support task '{task_type}', handoff to '{handoff_target}'",
            }
        return {
            "within_boundary": False,
            "handoff_target": None,
            "reason": f"Agent '{agent_name}' does not support task '{task_type}' and no handoff target defined",
        }

    max_length = cap.input_constraints.get("max_length", float("inf"))
    if len(user_input) > max_length:
        return {
            "within_boundary": False,
            "handoff_target": None,
            "reason": f"Input length {len(user_input)} exceeds max {max_length} for agent '{agent_name}'",
        }

    return {"within_boundary": True, "handoff_target": None, "reason": ""}
