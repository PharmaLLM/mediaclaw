from typing import Optional
from models.database import vector_store, database
from services.guardrails import guardrails
from services.memory import memory_manager, WorkingMemory
from loguru import logger

ConversationMemory = WorkingMemory

MAX_CONTEXT_MESSAGES = 20
SUMMARY_TRIGGER_COUNT = 30


class PatientService:

    @staticmethod
    def get_patients(platform: str = "all", risk_level: str = "all", limit: int = 50) -> list[dict]:
        interactions = vector_store.get_interactions(platform=platform, sentiment="all", limit=limit)
        return interactions

    @staticmethod
    async def analyze_interaction(interaction_id: str, content: str, platform: str = "douyin", language: str = "zh") -> dict:
        from utils.llm_client import get_llm_no_stream
        from langchain_core.messages import HumanMessage, SystemMessage

        llm = get_llm_no_stream(temperature=0)
        prompt = f"""请分析以下患者互动内容，判断情感倾向和意图。
内容: {content}
平台: {platform}

请返回JSON格式: {{"sentiment": "positive/neutral/negative", "intent": "consultation/complaint/follow_up/general", "requires_human": true/false, "summary": "简要总结"}}"""

        try:
            response = await llm.ainvoke(prompt)
            import json
            reply_content = response.content.strip()
            start = reply_content.find('{')
            end = reply_content.rfind('}') + 1
            result = json.loads(reply_content[start:end]) if start != -1 else {"sentiment": "neutral", "intent": "general", "requires_human": False}
        except Exception:
            result = {"sentiment": "neutral", "intent": "general", "requires_human": False}

        gr_result = guardrails.check_content(content)
        if not gr_result.passed:
            result["requires_human"] = True

        return {
            "sentiment": result.get("sentiment", "neutral"),
            "intent": result.get("intent", ""),
            "requires_human": result.get("requires_human", False),
            "guardrails_passed": gr_result.passed,
        }


class ChatService:

    @staticmethod
    async def chat(user_message: str, agent_context: str = "", session_id: str = "default") -> dict:
        gr_result = guardrails.check_content(user_message)
        if not gr_result.passed:
            logger.warning(f"Guardrails blocked user message: {gr_result.reason}")
            return {"role": "assistant", "content": f"您的消息被拦截: {gr_result.reason}"}

        vector_store.save_chat_message(session_id, "user", user_message)

        messages = await ConversationMemory.get_context_messages(session_id)

        from utils.llm_client import get_llm_no_stream
        from langchain_core.messages import HumanMessage, SystemMessage

        llm = get_llm_no_stream()
        system_msg = """你是 MediaClaw 医药新媒体平台的 AI 助手。帮助医药企业进行内容创作、合规审核、患者管理、竞品监控等工作。请用简洁专业的中文回复。"""

        try:
            response = await llm.ainvoke([
                SystemMessage(content=system_msg),
                *messages,
                HumanMessage(content=user_message),
            ])
            response_text = response.content
        except Exception as e:
            logger.error(f"Chat failed: {e}")
            response_text = "AI 服务暂不可用，请稍后重试"

        vector_store.save_chat_message(session_id, "assistant", response_text)

        memory_manager.record_session_episode(
            user_id=session_id,
            session_id=session_id,
            query=user_message,
            response=response_text[:200],
            intent="chat",
        )

        return {"role": "assistant", "content": response_text}

    @staticmethod
    def get_history(session_id: str, limit: int = 20) -> list[dict]:
        return vector_store.get_chat_history(session_id, limit=limit)
