from fastapi import APIRouter, Query
from models.database import vector_store
from utils.llm_client import get_llm_no_stream
from loguru import logger
import sqlite3

router = APIRouter()


@router.post(
    "/api/comments/{comment_id}/ai-reply",
    tags=["comments", "ai-generate"],
    summary="AI 生成评论回复",
    description="根据评论内容和情感分析结果，使用 LLM 生成专业的回复草稿。自动保存到数据库。",
)
async def generate_comment_reply(comment_id: str):
    conn = sqlite3.connect(vector_store.db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.execute("SELECT * FROM comments WHERE id = ?", (comment_id,))
    comment = cursor.fetchone()
    conn.close()
    if not comment:
        return {"success": False, "error": "Comment not found"}

    sentiment = dict(comment).get("sentiment", "neutral")
    content = dict(comment).get("content", "")
    language = dict(comment).get("language", "en")

    prompt = (
        f"Generate a professional, friendly reply to this product comment:\n"
        f"Comment: \"{content}\"\n"
        f"Sentiment: {sentiment}\n"
        f"Language: {language}\n"
        f"Keep it concise (max 150 words). Be helpful and professional."
    )
    try:
        llm = get_llm_no_stream()
        response = await llm.ainvoke(prompt)
        reply = response.content if hasattr(response, 'content') else str(response)
        conn = sqlite3.connect(vector_store.db_path)
        conn.execute("UPDATE comments SET reply_draft = ?, replied = 1 WHERE id = ?", (reply, comment_id))
        conn.commit()
        conn.close()
        return {"success": True, "data": {"comment_id": comment_id, "reply": reply}}
    except Exception as e:
        logger.error(f"AI reply generation failed: {e}")
        return {"success": False, "error": str(e)}


@router.post(
    "/api/customer-service/sessions/{session_id}/ai-reply",
    tags=["customer-service", "ai-generate"],
    summary="AI 生成客服回复",
    description="根据客户消息内容，使用 LLM 生成富有同理心的专业客服回复。",
)
async def generate_cs_reply(
    session_id: str,
    message: str = Query(..., description="客户消息内容"),
):
    prompt = (
        f"As a professional customer service agent, reply to this customer message:\n"
        f"Customer: \"{message}\"\n"
        f"Be empathetic, helpful, and professional. Keep it concise (max 100 words)."
    )
    try:
        llm = get_llm_no_stream()
        response = await llm.ainvoke(prompt)
        reply = response.content if hasattr(response, 'content') else str(response)
        return {"success": True, "data": {"session_id": session_id, "reply": reply}}
    except Exception as e:
        logger.error(f"CS AI reply generation failed: {e}")
        return {"success": False, "error": str(e)}