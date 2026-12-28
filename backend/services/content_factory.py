from typing import Optional
from datetime import datetime
from loguru import logger
from models.database import DatabaseManager


class ContentFactoryDB:

    def __init__(self):
        self._mgr = DatabaseManager()

    def _get_conn(self):
        return self._mgr._get_conn()

    def add_topic(self, topic: str, platform: str = "", priority: str = "normal") -> int:
        conn = self._get_conn()
        cursor = conn.execute(
            "INSERT INTO content_topics (topic, platform, priority) VALUES (?, ?, ?)",
            (topic, platform, priority),
        )
        conn.commit()
        return cursor.lastrowid

    def add_script(self, topic_id: int, title: str, content: str, platform: str = "", format: str = "video") -> int:
        conn = self._get_conn()
        cursor = conn.execute(
            "INSERT INTO content_scripts (topic_id, title, content, platform, format) VALUES (?, ?, ?, ?, ?)",
            (topic_id, title, content, platform, format),
        )
        conn.commit()
        return cursor.lastrowid

    def get_topics(self, status: str = "all", limit: int = 50) -> list[dict]:
        conn = self._get_conn()
        query = "SELECT * FROM content_topics WHERE 1=1"
        params = []
        if status != "all":
            query += " AND status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def get_scripts(self, status: str = "all", limit: int = 50) -> list[dict]:
        conn = self._get_conn()
        query = "SELECT * FROM content_scripts WHERE 1=1"
        params = []
        if status != "all":
            query += " AND status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def add_calendar_event(self, script_id: int, platform: str, scheduled_at: str) -> int:
        conn = self._get_conn()
        cursor = conn.execute(
            "INSERT INTO content_calendar (script_id, platform, scheduled_at) VALUES (?, ?, ?)",
            (script_id, platform, scheduled_at),
        )
        conn.commit()
        return cursor.lastrowid

    def get_calendar(self, limit: int = 30) -> list[dict]:
        conn = self._get_conn()
        cursor = conn.execute(
            "SELECT * FROM content_calendar ORDER BY scheduled_at ASC LIMIT ?",
            (limit,),
        )
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def get_stats(self) -> dict:
        from utils.cache import stats_cache
        cached = stats_cache.get("content_stats")
        if cached:
            return cached
        conn = self._get_conn()
        cursor = conn.execute("SELECT COUNT(*) FROM content_topics WHERE status = 'pending'")
        pending_topics = cursor.fetchone()[0]
        cursor = conn.execute("SELECT COUNT(*) FROM content_scripts WHERE status = 'draft'")
        drafts = cursor.fetchone()[0]
        cursor = conn.execute("SELECT COUNT(*) FROM content_scripts WHERE status = 'published'")
        published = cursor.fetchone()[0]
        cursor = conn.execute("SELECT COUNT(*) FROM content_calendar WHERE status = 'scheduled'")
        scheduled = cursor.fetchone()[0]
        result = {
            "pendingTopics": pending_topics,
            "draftScripts": drafts,
            "publishedContent": published,
            "scheduledPosts": scheduled,
        }
        stats_cache.set("content_stats", result, ttl=30)
        return result


content_factory_db = ContentFactoryDB()
