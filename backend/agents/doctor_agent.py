from agents.base import (
    BaseAgent, AgentRegistry, AgentResponse, AgentAction,
    IntentCategory, AgentCapability, AgentTask,
)
from loguru import logger


DOCTOR_FALLBACK_PROMPT = """你是 MediaClaw 平台的医生触达与学术推广专家。你负责医生画像分析、数字化拜访策略、学术内容推荐。

当前业务数据：
{business_data}

相关记忆：
{memory_context}

用户问题：{user_input}

请根据以上信息，给出专业、结构化的回复。要求：
1. 基于医生画像数据给出具体数字和分层
2. 针对拜访需求给出策略建议
3. 推荐适合的学术推广内容
4. 如涉及法规问题，请引用相关法规
5. 用中文回答，保持专业简洁"""


@AgentRegistry.register
class DoctorAgent(BaseAgent):
    """医生触达 Agent — 医生关系管理 + 知识库支持"""

    @property
    def name(self) -> str:
        return "doctor_agent"

    @property
    def description(self) -> str:
        return "医生触达与学术推广 - 医生画像、数字化拜访、学术内容推荐、法规知识库"

    @property
    def skills(self) -> list[str]:
        return [
            "doctor-outreach-planner",
            "pharma-knowledge-base",
        ]

    @property
    def capabilities(self) -> list[AgentCapability]:
        return [
            AgentCapability(
                name="doctor_outreach",
                description="医生触达与学术推广：医生画像、数字化拜访、学术内容推荐",
                input_schema={"user_input": {"type": "string"}},
                output_schema={"summary": {"type": "string"}, "data": {"type": "object"}},
                confidence_threshold=0.5,
            ),
        ]

    @property
    def supported_intents(self) -> list[str]:
        return [IntentCategory.DOCTOR_OUTREACH]

    def _get_doctor_data(self) -> dict:
        from models.database import database
        doctors = []
        visits = []
        try:
            conn = database._get_conn()
            cursor = conn.execute("SELECT * FROM doctor_profiles ORDER BY influence_score DESC LIMIT 20")
            columns = [desc[0] for desc in cursor.description]
            doctors = [dict(zip(columns, row)) for row in cursor.fetchall()]
            cursor = conn.execute("SELECT * FROM doctor_visits ORDER BY created_at DESC LIMIT 10")
            columns = [desc[0] for desc in cursor.description]
            visits = [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.warning(f"Failed to get doctor data: {e}")

        high_influence = sum(1 for d in doctors if (d.get("influence_score", 0) or 0) > 80)
        pending_visits = [v for v in visits if not v.get("result")]

        return {
            "doctors": doctors,
            "visits": visits,
            "doctor_count": len(doctors),
            "visit_count": len(visits),
            "high_influence_count": high_influence,
            "pending_visits": pending_visits,
            "pending_visit_count": len(pending_visits),
        }

    def _retrieve_knowledge(self, query: str) -> dict:
        """知识库检索（原 KnowledgeAgent 的 RAG 能力）"""
        knowledge_sources = ["药品管理法", "广告法", "医疗器械监督管理条例", "药品注册管理办法", "处方药与非处方药分类管理办法"]
        rag_results = []
        try:
            from models.database import vector_store
            results = vector_store.search(query, top_k=5)
            rag_results = results if results else []
        except Exception:
            pass

        return {
            "knowledge_sources": knowledge_sources,
            "rag_results": rag_results,
        }

    def _format_business_data(self, data: dict, knowledge_data: dict = None) -> str:
        lines = [
            f"管理医生档案数: {data.get('doctor_count', 0)}",
            f"高影响力医生: {data.get('high_influence_count', 0)} 位",
            f"拜访记录: {data.get('visit_count', 0)} 条",
            f"待完成拜访: {data.get('pending_visit_count', 0)} 条",
        ]
        doctors = data.get("doctors", [])
        if doctors:
            lines.append("高影响力医生:")
            for d in doctors[:3]:
                lines.append(
                    f"  - {d.get('doctor_name', '')} (影响力: {d.get('influence_score', 0)}, 科室: {d.get('department', '')})"
                )
        pending_visits = data.get("pending_visits", [])
        if pending_visits:
            lines.append(f"当前有 {len(pending_visits)} 条待完成拜访，建议优先完成。")
        high_inf = [d for d in doctors if (d.get("influence_score", 0) or 0) > 80]
        if high_inf:
            lines.append(f"建议对 {len(high_inf)} 位高影响力医生安排学术推广拜访。")

        if knowledge_data and knowledge_data.get("rag_results"):
            lines.append("\n知识库检索结果:")
            for r in knowledge_data["rag_results"][:3]:
                if isinstance(r, dict):
                    lines.append(f"  - {r.get('content', str(r))[:200]}")
                else:
                    lines.append(f"  - {str(r)[:200]}")

        return "\n".join(lines)

    async def perceive(self, task: AgentTask) -> dict:
        doctor_data = self._get_doctor_data()
        # 检测用户输入是否涉及法规/知识查询
        knowledge_keywords = ["法规", "法律", "规定", "管理法", "处方药", "广告法", "知识库"]
        knowledge_data = None
        if any(kw in task.user_input for kw in knowledge_keywords):
            knowledge_data = self._retrieve_knowledge(task.user_input)

        business_data_str = self._format_business_data(doctor_data, knowledge_data)

        return {
            "user_input": task.user_input,
            "intent": task.intent,
            "entities": task.entities,
            "doctor_data": doctor_data,
            "knowledge_data": knowledge_data,
            "business_data_str": business_data_str,
            "memory_context": self._format_memory_context(task),
        }

    async def reason(self, perception: dict) -> dict:
        doctor_data = perception.get("doctor_data", {})
        user_input = perception.get("user_input", "")

        if doctor_data.get("doctor_count", 0) == 0 and doctor_data.get("visit_count", 0) == 0:
            return {"action": "no_data", "perception": perception}

        # 根据是否涉及知识查询选择 Skill
        knowledge_data = perception.get("knowledge_data")
        skill_name = "pharma-knowledge-base" if knowledge_data else "doctor-outreach-planner"

        prompt = self._build_prompt(skill_name, {
            "business_data": perception.get("business_data_str", ""),
            "memory_context": perception.get("memory_context", ""),
            "user_input": user_input,
            "fallback_prompt": DOCTOR_FALLBACK_PROMPT.format(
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
                SystemMessage(content="你是医生触达与学术推广专家，请基于数据给出专业建议。"),
                HumanMessage(content=prompt),
            ])
            return {
                "action": "llm_response",
                "perception": perception,
                "llm_output": response.content,
            }
        except Exception as e:
            logger.warning(f"DoctorAgent LLM reasoning failed, falling back: {e}")
            return {"action": "fallback", "perception": perception}

    async def act(self, plan: dict) -> AgentResponse:
        perception = plan.get("perception", {})
        doctor_data = perception.get("doctor_data", {})
        intent = perception.get("intent", IntentCategory.DOCTOR_OUTREACH)
        doctors = doctor_data.get("doctors", [])

        if plan.get("action") == "no_data":
            return AgentResponse(
                agent=self.name, intent=intent,
                summary="当前无医生数据，请先导入医生档案。",
                suggestions=["导入医生数据", "查看系统状态"],
            )

        if plan.get("action") == "llm_response" and plan.get("llm_output"):
            actions = []
            if doctors:
                actions.append(AgentAction(
                    type="schedule_visit",
                    params={"doctor_id": doctors[0].get("doctor_id", "")},
                    description="安排新拜访",
                    requires_confirmation=True,
                ))
            data = {
                "doctor_count": doctor_data.get("doctor_count", 0),
                "visit_count": doctor_data.get("visit_count", 0),
                "high_influence_count": doctor_data.get("high_influence_count", 0),
            }
            knowledge_data = perception.get("knowledge_data")
            if knowledge_data:
                data["knowledge_sources"] = knowledge_data.get("knowledge_sources", [])
            return AgentResponse(
                agent=self.name, intent=intent,
                summary=plan["llm_output"],
                actions=actions, data=data,
                suggestions=["查看本周拜访计划", "分析目标医生兴趣变化", "推荐最新学术文献"],
            )

        return self._fallback_response(doctor_data, intent)

    def _fallback_response(self, data: dict, intent: str) -> AgentResponse:
        doctors = data.get("doctors", [])
        actions = []
        if doctors:
            actions.append(AgentAction(
                type="schedule_visit",
                params={"doctor_id": doctors[0].get("doctor_id", "")},
                description="安排新拜访",
                requires_confirmation=True,
            ))

        return AgentResponse(
            agent=self.name, intent=intent,
            summary=f"共管理 {data.get('doctor_count', 0)} 位医生档案，{data.get('visit_count', 0)} 条拜访记录。",
            actions=actions,
            data={"doctor_count": data.get("doctor_count", 0), "visit_count": data.get("visit_count", 0)},
            suggestions=["查看本周拜访计划", "分析目标医生兴趣变化", "推荐最新学术文献"],
        )

    async def execute(self, user_input: str, intent: str, entities: dict = None) -> AgentResponse:
        task = AgentTask(user_input=user_input, intent=intent, entities=entities or {})
        return await self.execute_with_lifecycle(task)

    def get_suggestions(self, context: dict = None) -> list[str]:
        return ["查看本周拜访计划", "分析目标医生兴趣变化", "推荐最新学术文献", "查询医药法规"]
