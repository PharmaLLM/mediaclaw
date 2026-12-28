from agents.base import (
    BaseAgent, AgentRegistry, AgentResponse, AgentAction,
    IntentCategory, AgentCapability, AgentTask,
)
from loguru import logger


PATIENT_FALLBACK_PROMPT = """你是 MediaClaw 平台的患者管理专家。你负责患者全病程管理，包括随访、依从性分析、分群和SOP管理。

当前患者数据概览：
{business_data}

相关记忆：
{memory_context}

用户问题：{user_input}

请根据以上信息，给出专业、结构化的回复。要求：
1. 基于数据给出具体数字和比例
2. 针对用户关注点提供可操作建议
3. 如有高危患者，优先展示
4. 用中文回答，保持专业简洁"""


@AgentRegistry.register
class PatientAgent(BaseAgent):
    """患者运营 Agent — 患者全病程管理 + 合规支持"""

    @property
    def name(self) -> str:
        return "patient_agent"

    @property
    def description(self) -> str:
        return "患者运营 - 患者分群、SOP管理、依从性分析、随访建议、患者合规"

    @property
    def skills(self) -> list[str]:
        return [
            "patient-journey-manager",
            "pharma-compliance-reviewer",
        ]

    @property
    def capabilities(self) -> list[AgentCapability]:
        return [
            AgentCapability(
                name="patient_analysis",
                description="患者全维度分析：随访、依从性、分群、SOP管理",
                input_schema={"user_input": {"type": "string"}},
                output_schema={"summary": {"type": "string"}, "data": {"type": "object"}},
                confidence_threshold=0.5,
            ),
            AgentCapability(
                name="compliance_review",
                description="患者相关合规审核：患者沟通合规、随访内容合规",
                input_schema={"user_input": {"type": "string"}},
                output_schema={"summary": {"type": "string"}, "data": {"type": "object"}},
                confidence_threshold=0.5,
            ),
        ]

    @property
    def supported_intents(self) -> list[str]:
        return [IntentCategory.PATIENT_ANALYSIS, IntentCategory.COMPLIANCE_REVIEW]

    def _select_skill(self, intent: str) -> str:
        if intent == IntentCategory.COMPLIANCE_REVIEW:
            return "pharma-compliance-reviewer"
        return "patient-journey-manager"

    def _get_patient_data(self) -> dict:
        from services.agent_service import PatientService
        patients = PatientService.get_patients(limit=50)
        high_risk = [p for p in patients if p.get("adherence_risk") == "high"]
        medium_risk = [p for p in patients if p.get("adherence_risk") == "medium"]
        low_risk = [p for p in patients if p.get("adherence_risk") == "low"]
        pending_followup = [p for p in patients if not p.get("follow_up_completed", False)]
        return {
            "total": len(patients),
            "high_risk": high_risk,
            "medium_risk": medium_risk,
            "low_risk": low_risk,
            "high_risk_count": len(high_risk),
            "medium_risk_count": len(medium_risk),
            "low_risk_count": len(low_risk),
            "pending_followup": pending_followup,
            "pending_count": len(pending_followup),
        }

    def _format_patient_overview(self, data: dict) -> str:
        lines = [
            f"总患者数: {data['total']}",
            f"高危(依从性低): {data['high_risk_count']}位",
            f"中危: {data['medium_risk_count']}位",
            f"低危: {data['low_risk_count']}位",
            f"待随访: {data['pending_count']}位",
        ]
        if data["high_risk"]:
            lines.append("\n高危患者:")
            for p in data["high_risk"][:3]:
                lines.append(
                    f"  - {p.get('patient_name', '')} (病程: {p.get('journey_stage', '未知')}, 用药: {p.get('medication', '')})"
                )
        if data["pending_followup"]:
            lines.append("\n待随访患者:")
            for p in data["pending_followup"][:3]:
                lines.append(
                    f"  - {p.get('patient_name', '')} (病程: {p.get('journey_stage', '未知')}, 用药: {p.get('medication', '')})"
                )
        return "\n".join(lines)

    async def perceive(self, task: AgentTask) -> dict:
        patient_data = self._get_patient_data()
        overview = self._format_patient_overview(patient_data)
        return {
            "user_input": task.user_input,
            "intent": task.intent,
            "entities": task.entities,
            "patient_data": patient_data,
            "business_data_str": overview,
            "memory_context": self._format_memory_context(task),
        }

    async def reason(self, perception: dict) -> dict:
        patient_data = perception.get("patient_data", {})
        user_input = perception.get("user_input", "")

        if not patient_data or patient_data.get("total", 0) == 0:
            return {"action": "no_data", "perception": perception}

        skill_name = self._select_skill(perception["intent"])
        prompt = self._build_prompt(skill_name, {
            "business_data": perception.get("business_data_str", ""),
            "memory_context": perception.get("memory_context", ""),
            "user_input": user_input,
            "fallback_prompt": PATIENT_FALLBACK_PROMPT.format(
                business_data=perception.get("business_data_str", ""),
                memory_context=perception.get("memory_context", ""),
                user_input=user_input,
            ),
        })

        try:
            from utils.llm_client import get_llm_no_stream
            from langchain_core.messages import HumanMessage, SystemMessage

            llm = get_llm_no_stream()
            response = await llm.ainvoke([
                SystemMessage(content="你是患者管理专家，请基于数据给出专业分析。"),
                HumanMessage(content=prompt),
            ])
            return {
                "action": "llm_response",
                "perception": perception,
                "llm_output": response.content,
            }
        except Exception as e:
            logger.warning(f"PatientAgent LLM reasoning failed, falling back: {e}")
            return {"action": "fallback", "perception": perception}

    async def act(self, plan: dict) -> AgentResponse:
        perception = plan.get("perception", {})
        patient_data = perception.get("patient_data", {})
        intent = perception.get("intent", IntentCategory.PATIENT_ANALYSIS)

        if plan.get("action") == "no_data":
            return AgentResponse(
                agent=self.name, intent=intent,
                summary="当前无患者数据，请先导入患者信息。",
                suggestions=["导入患者数据", "查看系统状态"],
            )

        if plan.get("action") == "llm_response" and plan.get("llm_output"):
            return AgentResponse(
                agent=self.name, intent=intent,
                summary=plan["llm_output"],
                data={
                    "total": patient_data.get("total", 0),
                    "high_risk_count": patient_data.get("high_risk_count", 0),
                    "pending_count": patient_data.get("pending_count", 0),
                },
                suggestions=self._get_suggestions_for_data(patient_data),
            )

        return self._fallback_response(patient_data, intent)

    def _fallback_response(self, data: dict, intent: str) -> AgentResponse:
        total = data.get("total", 0)
        high_risk = data.get("high_risk_count", 0)
        medium_risk = data.get("medium_risk_count", 0)
        low_risk = data.get("low_risk_count", 0)
        pending = data.get("pending_count", 0)

        return AgentResponse(
            agent=self.name, intent=intent,
            summary=(
                f"当前共有 {total} 位患者，其中高危 {high_risk} 位，"
                f"中危 {medium_risk} 位，低危 {low_risk} 位。"
                f"{pending} 位患者待随访。"
            ),
            data={
                "total": total, "high_risk": high_risk,
                "medium_risk": medium_risk, "low_risk": low_risk, "pending": pending,
                "latest_high_risk": data.get("high_risk", [])[:3],
            },
            suggestions=self._get_suggestions_for_data(data),
        )

    def _get_suggestions_for_data(self, data: dict) -> list[str]:
        suggestions = []
        if data.get("pending_count", 0) > 0:
            suggestions.append("查看待随访患者")
        if data.get("high_risk_count", 0) > 0:
            suggestions.append("查看高危患者")
            suggestions.append("生成依从性干预建议")
        suggestions.extend(["分析患者分群", "生成随访SOP"])
        return suggestions

    async def execute(self, user_input: str, intent: str, entities: dict = None) -> AgentResponse:
        task = AgentTask(user_input=user_input, intent=intent, entities=entities or {})
        return await self.execute_with_lifecycle(task)

    def get_suggestions(self, context: dict = None) -> list[str]:
        return ["查看待随访患者", "生成依从性干预建议", "分析患者分群", "查看高危患者趋势"]
