import json
import time
from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from loguru import logger

from services.orchestrator import agent_router
from utils.llm_client import get_llm

router = APIRouter(prefix="/api/stream", tags=["streaming"])


class StreamChatRequest(BaseModel):
    content: str
    session_id: str = "default"


async def _generate_sse_events(user_input: str):
    yield f"data: {json.dumps({'type': 'thinking', 'content': '正在分析您的问题...'})}\n\n"

    intent_result = agent_router._classifier.classify(user_input)
    intent = intent_result.get("intent", "general")
    confidence = intent_result.get("confidence", 0.5)

    yield f"data: {json.dumps({'type': 'intent', 'intent': intent, 'confidence': confidence})}\n\n"

    try:
        llm = get_llm()

        from langchain_core.messages import HumanMessage, SystemMessage
        from services.tools import AVAILABLE_TOOLS, TOOL_FUNCTIONS

        SYSTEM_PROMPT = """你是 MediaClaw 医药新媒体平台 AI 助手，专注医药领域（内容创作、合规审核、患者管理、竞品监控、药房运营、医生触达）。
请用简洁专业的中文回复。如果用户问题需要数据，先调用工具获取数据。"""

        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=user_input),
        ]

        llm_with_tools = llm.bind_tools(AVAILABLE_TOOLS)

        try:
            response = await llm_with_tools.ainvoke(messages)
            if response.tool_calls:
                from langchain_core.messages import ToolMessage

                tool_results = []
                for tc in response.tool_calls:
                    tool_func = TOOL_FUNCTIONS.get(tc["name"])
                    if tool_func:
                        try:
                            result = tool_func(**tc["args"])
                            parsed = json.loads(result) if isinstance(result, str) else result
                            tool_results.append({
                                "tool": tc["name"],
                                "result": parsed,
                            })
                            tool_result = result if isinstance(result, str) else json.dumps(result, ensure_ascii=False)
                        except Exception:
                            tool_results.append({"tool": tc["name"], "error": "tool execution failed"})
                            tool_result = json.dumps({"error": "tool execution failed"})
                    else:
                        tool_result = json.dumps({"error": "unknown tool"})
                    messages.append(ToolMessage(content=tool_result, tool_call_id=tc["id"]))
                yield f"data: {json.dumps({'type': 'tools_used', 'tools': tool_results})}\n\n"
                messages.append(HumanMessage(content="请基于以上工具返回的数据，用自然语言总结给用户。"))

        except Exception as e:
            logger.warning(f"Tool calling failed in stream mode: {e}")

        llm_stream = get_llm()
        accumulated = ""
        async for chunk in llm_stream.astream(messages):
            if hasattr(chunk, "content") and chunk.content:
                accumulated += chunk.content
                yield f"data: {json.dumps({'type': 'content', 'content': chunk.content})}\n\n"

        yield f"data: {json.dumps({'type': 'suggestions', 'content': ['分析最新评论', '优化广告表现', '检查库存状态']})}\n\n"
        yield f"data: {json.dumps({'type': 'done', 'full_text': accumulated})}\n\n"

    except Exception as e:
        logger.error(f"Stream generation failed: {e}")
        yield f"data: {json.dumps({'type': 'error', 'content': str(e)})}\n\n"


@router.post("/chat")
async def stream_chat_endpoint(req: StreamChatRequest):
    return StreamingResponse(
        _generate_sse_events(req.content),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
