import json
import time
from typing import Optional
from loguru import logger

from models.database import vector_store, database


MAX_CONTEXT_MESSAGES = 20
SUMMARY_TRIGGER_COUNT = 30

EPISODIC_MEMORY_DDL = """CREATE TABLE IF NOT EXISTS episodic_memory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    query TEXT,
    response_summary TEXT,
    intent TEXT,
    created_at REAL NOT NULL
)"""


class WorkingMemory:

    @staticmethod
    async def get_context_messages(session_id: str, max_messages: int = MAX_CONTEXT_MESSAGES) -> list[dict]:
        history = vector_store.get_chat_history(session_id, limit=SUMMARY_TRIGGER_COUNT)

        if len(history) <= max_messages:
            return [{"role": h["role"], "content": h["content"]} for h in history]

        older = history[:-max_messages]
        recent = history[-max_messages:]

        summary = await WorkingMemory._summarize_older(older, session_id)

        context = []
        if summary:
            context.append({"role": "system", "content": f"[对话摘要] {summary}"})
        context.extend([{"role": h["role"], "content": h["content"]} for h in recent])
        return context

    @staticmethod
    async def _summarize_older(older_messages: list[dict], session_id: str) -> str:
        if not older_messages:
            return ""

        text_parts = [f"{m['role']}: {m['content'][:200]}" for m in older_messages]
        full_text = "\n".join(text_parts)

        if len(full_text) < 100:
            return ""

        try:
            from utils.llm_client import get_llm_no_stream
            from langchain_core.messages import HumanMessage, SystemMessage
            llm = get_llm_no_stream()
            response = await llm.ainvoke([
                SystemMessage(content="请将以下对话历史压缩为2-3句话的摘要，保留关键信息和决策要点。"),
                HumanMessage(content=full_text),
            ])
            return response.content
        except Exception as e:
            logger.warning(f"Failed to summarize conversation: {e}")
            topics = set()
            for m in older_messages:
                words = m["content"].split()[:5]
                if words:
                    topics.add(" ".join(words))
            return f"之前讨论了: {', '.join(list(topics)[:3])}"


class EpisodicMemory:

    @staticmethod
    def store_episode(user_id: str, session_id: str, query: str, response_summary: str, intent: str):
        try:
            conn = database._get_conn()
            conn.execute(EPISODIC_MEMORY_DDL)
            conn.execute(
                "INSERT INTO episodic_memory (user_id, session_id, query, response_summary, intent, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, session_id, query[:500], response_summary[:500], intent, time.time()),
            )
            conn.commit()
        except Exception as e:
            logger.warning(f"Failed to store episode: {e}")

    @staticmethod
    def get_similar_episodes(user_id: str, query: str, top_k: int = 3) -> list[dict]:
        try:
            conn = database._get_conn()
            conn.execute(EPISODIC_MEMORY_DDL)
            cursor = conn.execute(
                "SELECT query, response_summary, intent, created_at FROM episodic_memory WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
                (user_id, top_k),
            )
            rows = cursor.fetchall()
            return [
                {"query": r[0], "response_summary": r[1], "intent": r[2], "created_at": r[3]}
                for r in rows
            ]
        except Exception as e:
            logger.warning(f"Failed to get episodes: {e}")
            return []


class SemanticMemory:

    PROFILE_TABLE_SQL = """CREATE TABLE IF NOT EXISTS user_profiles (
        user_id TEXT PRIMARY KEY,
        preferred_platforms TEXT DEFAULT '[]',
        categories TEXT DEFAULT '[]',
        budget_range TEXT DEFAULT '',
        language TEXT DEFAULT 'zh',
        interaction_count INTEGER DEFAULT 0,
        last_interaction_at REAL DEFAULT 0,
        profile_json TEXT DEFAULT '{}',
        created_at REAL NOT NULL
    )"""

    ENTITY_TABLE_SQL = """CREATE TABLE IF NOT EXISTS entity_memory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT NOT NULL,
        entity_type TEXT NOT NULL,
        entity_id TEXT NOT NULL,
        entity_name TEXT,
        summary TEXT,
        tags TEXT DEFAULT '[]',
        last_referenced_at REAL NOT NULL,
        reference_count INTEGER DEFAULT 1
    )"""

    @staticmethod
    def ensure_tables():
        try:
            conn = database._get_conn()
            conn.execute(SemanticMemory.PROFILE_TABLE_SQL)
            conn.execute(SemanticMemory.ENTITY_TABLE_SQL)
            conn.commit()
        except Exception as e:
            logger.warning(f"Failed to ensure memory tables: {e}")

    @staticmethod
    def get_user_profile(user_id: str) -> dict:
        SemanticMemory.ensure_tables()
        try:
            conn = database._get_conn()
            cursor = conn.execute(
                "SELECT preferred_platforms, categories, budget_range, language, interaction_count, profile_json FROM user_profiles WHERE user_id = ?",
                (user_id,),
            )
            row = cursor.fetchone()
            if row:
                profile = json.loads(row[5] or "{}")
                profile.update({
                    "preferred_platforms": json.loads(row[0] or "[]"),
                    "categories": json.loads(row[1] or "[]"),
                    "budget_range": row[2] or "",
                    "language": row[3] or "zh",
                    "interaction_count": row[4] or 0,
                })
                return profile
            return {"language": "zh", "interaction_count": 0}
        except Exception as e:
            logger.warning(f"Failed to get user profile: {e}")
            return {"language": "zh", "interaction_count": 0}

    @staticmethod
    def update_from_interaction(user_id: str, user_message: str, intent: str):
        SemanticMemory.ensure_tables()
        try:
            conn = database._get_conn()
            existing = conn.execute(
                "SELECT interaction_count, profile_json FROM user_profiles WHERE user_id = ?",
                (user_id,),
            ).fetchone()

            count = (existing[0] + 1) if existing else 1
            profile = json.loads(existing[1] or "{}") if existing else {}

            profile["last_intent"] = intent
            profile["last_interaction_preview"] = user_message[:100]

            conn.execute(
                """INSERT OR REPLACE INTO user_profiles 
                   (user_id, interaction_count, last_interaction_at, profile_json, created_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (user_id, count, time.time(), json.dumps(profile, ensure_ascii=False), time.time()),
            )
            conn.commit()
        except Exception as e:
            logger.warning(f"Failed to update user profile: {e}")

    @staticmethod
    def remember_entity(user_id: str, entity_type: str, entity_id: str,
                        entity_name: str, summary: str = "", tags: list[str] = None):
        SemanticMemory.ensure_tables()
        try:
            conn = database._get_conn()
            existing = conn.execute(
                "SELECT id, reference_count FROM entity_memory WHERE user_id = ? AND entity_type = ? AND entity_id = ?",
                (user_id, entity_type, entity_id),
            ).fetchone()

            if existing:
                conn.execute(
                    "UPDATE entity_memory SET summary = ?, last_referenced_at = ?, reference_count = ? WHERE id = ?",
                    (summary[:500], time.time(), existing[1] + 1, existing[0]),
                )
            else:
                conn.execute(
                    "INSERT INTO entity_memory (user_id, entity_type, entity_id, entity_name, summary, tags, last_referenced_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (user_id, entity_type, entity_id, entity_name, summary[:500], json.dumps(tags or []), time.time()),
                )
            conn.commit()
        except Exception as e:
            logger.warning(f"Failed to remember entity: {e}")

    @staticmethod
    def get_relevant_entities(user_id: str, entity_type: str = None, top_k: int = 5) -> list[dict]:
        SemanticMemory.ensure_tables()
        try:
            conn = database._get_conn()
            if entity_type:
                cursor = conn.execute(
                    "SELECT entity_type, entity_id, entity_name, summary, reference_count FROM entity_memory WHERE user_id = ? AND entity_type = ? ORDER BY last_referenced_at DESC LIMIT ?",
                    (user_id, entity_type, top_k),
                )
            else:
                cursor = conn.execute(
                    "SELECT entity_type, entity_id, entity_name, summary, reference_count FROM entity_memory WHERE user_id = ? ORDER BY last_referenced_at DESC LIMIT ?",
                    (user_id, top_k),
                )
            return [
                {"entity_type": r[0], "entity_id": r[1], "entity_name": r[2],
                 "summary": r[3], "reference_count": r[4]}
                for r in cursor.fetchall()
            ]
        except Exception as e:
            logger.warning(f"Failed to get entities: {e}")
            return []


class ProceduralMemory:

    TABLE_SQL = """CREATE TABLE IF NOT EXISTS procedural_memory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        agent_name TEXT NOT NULL,
        task_type TEXT NOT NULL,
        approach TEXT,
        success INTEGER DEFAULT 1,
        result_summary TEXT,
        created_at REAL NOT NULL
    )"""

    @staticmethod
    def ensure_table():
        try:
            conn = database._get_conn()
            conn.execute(ProceduralMemory.TABLE_SQL)
            conn.commit()
        except Exception as e:
            logger.warning(f"Failed to ensure procedural memory table: {e}")

    @staticmethod
    def record_approach(agent_name: str, task_type: str, approach: str,
                        success: bool = True, result_summary: str = ""):
        ProceduralMemory.ensure_table()
        try:
            conn = database._get_conn()
            conn.execute(
                "INSERT INTO procedural_memory (agent_name, task_type, approach, success, result_summary, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (agent_name, task_type, approach[:500], 1 if success else 0, result_summary[:500], time.time()),
            )
            conn.commit()
        except Exception as e:
            logger.warning(f"Failed to record approach: {e}")

    @staticmethod
    def get_best_approaches(agent_name: str, task_type: str = None, top_k: int = 3) -> list[dict]:
        ProceduralMemory.ensure_table()
        try:
            conn = database._get_conn()
            if task_type:
                cursor = conn.execute(
                    "SELECT approach, result_summary, success FROM procedural_memory WHERE agent_name = ? AND task_type = ? AND success = 1 ORDER BY created_at DESC LIMIT ?",
                    (agent_name, task_type, top_k),
                )
            else:
                cursor = conn.execute(
                    "SELECT approach, result_summary, success, task_type FROM procedural_memory WHERE agent_name = ? AND success = 1 ORDER BY created_at DESC LIMIT ?",
                    (agent_name, top_k),
                )
            return [
                {"approach": r[0], "result_summary": r[1], "success": bool(r[2])}
                for r in cursor.fetchall()
            ]
        except Exception as e:
            logger.warning(f"Failed to get best approaches: {e}")
            return []


class MemoryManager:

    def __init__(self):
        SemanticMemory.ensure_tables()
        ProceduralMemory.ensure_table()

    async def get_full_context(
        self, session_id: str, user_id: str, user_message: str,
        intent: str = "", agent_name: str = ""
    ) -> dict:
        working = await WorkingMemory.get_context_messages(session_id)
        episodic = EpisodicMemory.get_similar_episodes(user_id, user_message, top_k=3)
        profile = SemanticMemory.get_user_profile(user_id)
        entities = SemanticMemory.get_relevant_entities(user_id, top_k=5)
        approaches = ProceduralMemory.get_best_approaches(agent_name) if agent_name else []

        SemanticMemory.update_from_interaction(user_id, user_message, intent)

        return {
            "working_memory": working,
            "episodic_memory": episodic,
            "user_profile": profile,
            "entities": entities,
            "best_approaches": approaches,
        }

    @staticmethod
    def record_session_episode(user_id: str, session_id: str, query: str,
                                response: str, intent: str):
        EpisodicMemory.store_episode(user_id, session_id, query, response, intent)

    @staticmethod
    def remember_product(user_id: str, product_id: str, product_name: str, summary: str = ""):
        SemanticMemory.remember_entity(user_id, "product", product_id, product_name, summary)

    @staticmethod
    def remember_campaign(user_id: str, campaign_id: str, campaign_name: str, summary: str = ""):
        SemanticMemory.remember_entity(user_id, "campaign", campaign_id, campaign_name, summary)

    @staticmethod
    def record_approach(agent_name: str, task_type: str, approach: str, success: bool = True, result: str = ""):
        ProceduralMemory.record_approach(agent_name, task_type, approach, success, result)


memory_manager = MemoryManager()