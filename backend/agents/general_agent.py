from agents.base import (
    BaseAgent, AgentRegistry, AgentResponse, AgentAction,
    IntentCategory, AgentCapability, AgentTask,
)
from loguru import logger


@AgentRegistry.register
class GeneralAgent(BaseAgent):

    @property
    def name(self) -> str:
        return "general_agent"

    @property
    def description(self) -> str:
        return "通用AI助手 - 处理跨领域综合问题"

    @property
    def skills(self) -> list[str]:
        return []

    @property
    def capabilities(self) -> list[AgentCapability]:
        return [
            AgentCapability(
                name="general",
                description="通用AI助手：处理跨领域综合问题、Tool Calling、通用推理",
                input_schema={"user_input": {"type": "string"}},
                output_schema={
                    "summary": {"type": "string"},
                    "data": {"type": "object"},
                },
                confidence_threshold=0.5,
            ),
        ]

    @property
    def supported_intents(self) -> list[str]:
        return [IntentCategory.GENERAL]

    def _gather_context(self, user_input: str) -> str:
        context_parts = []
        try:
            from models.database import database
            conn = database._get_conn()
            cursor = conn.execute("SELECT COUNT(*) FROM content_campaigns WHERE status = 'active'")
            active = cursor.fetchone()[0]
            context_parts.append(f"活跃内容活动: {active} 个")
        except Exception:
            pass
        try:
            from models.database import database
            conn = database._get_conn()
            cursor = conn.execute("SELECT COUNT(*) FROM pharmacy_inventory WHERE quantity <= reorder_point")
            low_stock = cursor.fetchone()[0]
            if low_stock > 0:
                context_parts.append(f"低库存预警: {low_stock} 项")
        except Exception:
            pass
        return "\n".join(context_parts) if context_parts else "暂无额外上下文"

    async def perceive(self, task: AgentTask) -> dict:
        user_context = self._gather_context(task.user_input)
        memory_ctx = self._format_memory_context(task)
        return {
            "user_input": task.user_input,
            "intent": task.intent,
            "entities": task.entities,
            "user_context": user_context,
            "memory_context": memory_ctx,
        }

    async def reason(self, perception: dict) -> dict:
        user_input = perception.get("user_input", "")

        try:
            from utils.llm_client import get_llm_no_stream
            from langchain_core.messages import HumanMessage, SystemMessage

            llm = get_llm_no_stream()
            prompt = (
                "你是 MediaClaw 医药新媒体平台的通用 AI 助手。你的任务：\n"
                "1. 回答关于医药新媒体运营的问题\n"
                "2. 帮助内容创作、合规审核、患者管理等工作\n"
                "3. 提供数据分析和业务建议\n\n"
                f"用户上下文：\n{perception.get('user_context', '')}\n\n"
                f"相关记忆：\n{perception.get('memory_context', '')}\n\n"
                f"用户问题:\n<user_input>\n{user_input}\n</user_input>\n\n"
                "请用简洁的中文回复。如果不确定如何回答，可以建议用户使用具体的功能Agent。"
            )
            response = await llm.ainvoke([
                SystemMessage(content="你是 MediaClaw 医药新媒体平台的通用 AI 助手。"),
                HumanMessage(content=prompt),
            ])
            return {
                "action": "llm_response",
                "perception": perception,
                "llm_output": response.content,
            }
        except Exception as e:
            logger.warning(f"GeneralAgent LLM reasoning failed, falling back: {e}")
            return {
                "action": "fallback",
                "perception": perception,
            }

    async def act(self, plan: dict) -> AgentResponse:
        perception = plan.get("perception", {})
        intent = perception.get("intent", IntentCategory.GENERAL)

        if plan.get("action") == "llm_response" and plan.get("llm_output"):
            return AgentResponse(
                agent=self.name,
                intent=intent,
                summary=plan["llm_output"],
                data={},
                suggestions=[
                    "今天有什么需要我关注的？",
                    "帮我总结一下运营状况",
                    "有什么新功能可以使用？",
                ],
            )

        return self._fallback_response(intent)

    def _fallback_response(self, intent: str) -> AgentResponse:
        return AgentResponse(
            agent=self.name,
            intent=intent,
            summary="AI 服务暂不可用，请稍后重试。您也可以尝试使用具体的功能Agent，如患者管理、内容创作、合规审核等。",
            data={},
            suggestions=[
                "今天有什么需要我关注的？",
                "帮我总结一下运营状况",
                "有哪些Agent可以帮助我？",
            ],
        )

    async def execute(self, user_input: str, intent: str, entities: dict = None) -> AgentResponse:
        task = AgentTask(
            user_input=user_input,
            intent=intent,
            entities=entities or {},
        )
        return await self.execute_with_lifecycle(task)

    def get_suggestions(self, context: dict = None) -> list[str]:
        return [
            "今天有什么需要我关注的？",
            "帮我总结一下运营状况",
            "如何开始使用AI新媒体？",
            "有哪些Agent可以帮助我？",
        ]
