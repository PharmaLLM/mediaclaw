import uuid
import time
import json
import struct
import threading
from datetime import datetime, timedelta
from typing import Optional
from loguru import logger
from models.database import database, VectorStore
from utils.cache import TTLCache


class MemoryType:
    SHORT_TERM = "short_term"
    LONG_TERM = "long_term"
    WORKING = "working"
    SEMANTIC = "semantic"
    EPISODIC = "episodic"
    PROCEDURAL = "procedural"


class MemoryEntry:

    def __init__(
        self,
        content: str,
        memory_type: str = MemoryType.LONG_TERM,
        metadata: dict = None,
        ttl: int = 0,
        tags: list[str] = None,
    ):
        self.id = str(uuid.uuid4())
        self.content = content
        self.memory_type = memory_type
        self.metadata = metadata or {}
        self.tags = tags or []
        self.created_at = time.time()
        self.updated_at = self.created_at
        self.access_count = 0
        self.importance_score = 0.5
        self.ttl = ttl

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "content": self.content,
            "memory_type": self.memory_type,
            "metadata": self.metadata,
            "tags": self.tags,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "access_count": self.access_count,
            "importance_score": self.importance_score,
        }

    def touch(self):
        self.access_count += 1
        self.updated_at = time.time()


class ShortTermMemory:

    def __init__(self, max_entries: int = 500, default_ttl: int = 3600):
        self._cache = TTLCache(default_ttl=default_ttl, max_size=max_entries)
        self._sessions: dict[str, list[dict]] = {}
        self._lock = threading.Lock()
        self._max_sessions = 50
        self._max_messages_per_session = 100

    def add_to_session(self, session_id: str, role: str, content: str, metadata: dict = None):
        with self._lock:
            if session_id not in self._sessions:
                self._sessions[session_id] = []

            entry = {
                "role": role,
                "content": content,
                "metadata": metadata or {},
                "timestamp": time.time(),
            }
            self._sessions[session_id].append(entry)

            if len(self._sessions[session_id]) > self._max_messages_per_session:
                self._sessions[session_id] = self._sessions[session_id][-self._max_messages_per_session:]

            self._cache.set(f"session:{session_id}:last", entry)
            logger.debug(f"[ShortTermMemory] Added message to session {session_id}")

    def get_session_history(self, session_id: str, limit: int = 20) -> list[dict]:
        with self._lock:
            messages = self._sessions.get(session_id, [])
            return messages[-limit:]

    def clear_session(self, session_id: str):
        with self._lock:
            self._sessions.pop(session_id, None)
            self._cache.delete(f"session:{session_id}:last")

    def get_last_message(self, session_id: str) -> Optional[dict]:
        return self._cache.get(f"session:{session_id}:last")

    def cleanup_old_sessions(self, max_age_seconds: int = 86400):
        now = time.time()
        to_remove = []
        for sid, messages in self._sessions.items():
            if messages and (now - messages[-1].get("timestamp", 0)) > max_age_seconds:
                to_remove.append(sid)
        for sid in to_remove:
            del self._sessions[sid]
            self._cache.delete(f"session:{sid}:last")
        if len(self._sessions) > self._max_sessions:
            sorted_sessions = sorted(
                self._sessions.items(),
                key=lambda x: x[1][-1].get("timestamp", 0) if x[1] else 0,
            )
            for sid, _ in sorted_sessions[:len(self._sessions) - self._max_sessions]:
                del self._sessions[sid]
                self._cache.delete(f"session:{sid}:last")


class LongTermMemory:

    def __init__(self):
        self._init_db()

    def _init_db(self):
        conn = database._get_conn()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS agent_memories (
                id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                memory_type TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata TEXT DEFAULT '{}',
                tags TEXT DEFAULT '[]',
                importance REAL DEFAULT 0.5,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL,
                access_count INTEGER DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_memory_agent_type
            ON agent_memories(agent_id, memory_type)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_memory_importance
            ON agent_memories(importance DESC)
        """)
        conn.commit()
        logger.info("[LongTermMemory] Database initialized")

    def store(self, entry: MemoryEntry, agent_id: str = "") -> str:
        conn = database._get_conn()
        conn.execute(
            """INSERT INTO agent_memories
               (id, agent_id, memory_type, content, metadata, tags, importance, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                entry.id,
                agent_id,
                entry.memory_type,
                entry.content,
                json.dumps(entry.metadata, ensure_ascii=False),
                json.dumps(entry.tags, ensure_ascii=False),
                entry.importance_score,
                entry.created_at,
                entry.updated_at,
            ),
        )
        conn.commit()
        logger.info(f"[LongTermMemory] Stored memory {entry.id} for agent {agent_id}")
        return entry.id

    def retrieve(
        self,
        agent_id: str = "",
        memory_type: str = "",
        tags: list[str] = None,
        limit: int = 20,
        min_importance: float = 0.0,
    ) -> list[dict]:
        conn = database._get_conn()
        query = "SELECT * FROM agent_memories WHERE 1=1"
        params = []

        if agent_id:
            query += " AND agent_id = ?"
            params.append(agent_id)
        if memory_type:
            query += " AND memory_type = ?"
            params.append(memory_type)
        if min_importance > 0:
            query += " AND importance >= ?"
            params.append(min_importance)

        query += " ORDER BY importance DESC, updated_at DESC LIMIT ?"
        params.append(limit)

        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        for row in rows:
            row["metadata"] = json.loads(row.get("metadata", "{}"))
            row["tags"] = json.loads(row.get("tags", "[]"))

        return rows

    def touch(self, memory_id: str):
        conn = database._get_conn()
        conn.execute(
            "UPDATE agent_memories SET access_count = access_count + 1 WHERE id = ?",
            (memory_id,),
        )
        conn.commit()

    def search_by_content(self, keyword: str, agent_id: str = "", limit: int = 10) -> list[dict]:
        conn = database._get_conn()
        query = """
            SELECT * FROM agent_memories
            WHERE content LIKE ? OR metadata LIKE ?
        """
        params = [f"%{keyword}%", f"%{keyword}%"]

        if agent_id:
            query += " AND agent_id = ?"
            params.append(agent_id)

        query += " ORDER BY importance DESC, access_count DESC LIMIT ?"
        params.append(limit)

        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        for row in rows:
            row["metadata"] = json.loads(row.get("metadata", "{}"))
            row["tags"] = json.loads(row.get("tags", "[]"))

        return rows

    def update_importance(self, memory_id: str, score: float):
        conn = database._get_conn()
        conn.execute(
            "UPDATE agent_memories SET importance = ?, updated_at = ? WHERE id = ?",
            (score, time.time(), memory_id),
        )
        conn.commit()

    def delete_old_memories(self, older_than_days: int = 30, min_importance: float = 0.3):
        conn = database._get_conn()
        cutoff = time.time() - (older_than_days * 86400)
        cursor = conn.execute(
            "DELETE FROM agent_memories WHERE updated_at < ? AND importance < ?",
            (cutoff, min_importance),
        )
        conn.commit()
        deleted = cursor.rowcount
        if deleted > 0:
            logger.info(f"[LongTermMemory] Cleaned up {deleted} old memories")
        return deleted

    def get_stats(self) -> dict:
        conn = database._get_conn()
        total = conn.execute("SELECT COUNT(*) FROM agent_memories").fetchone()[0]
        by_type = {}
        for row in conn.execute("SELECT memory_type, COUNT(*) FROM agent_memories GROUP BY memory_type"):
            by_type[row[0]] = row[1]
        avg_importance = conn.execute("SELECT AVG(importance) FROM agent_memories").fetchone()[0] or 0

        return {
            "total_memories": total,
            "by_type": by_type,
            "avg_importance": round(avg_importance, 3),
        }


class SemanticMemory:

    def __init__(self):
        self._vector_store = VectorStore()

    def store_embedding(self, memory_id: str, content: str, embedding: list[float]):
        try:
            conn = self._vector_store._get_conn()
            embedding_blob = struct.pack(f'{len(embedding)}f', *embedding)

            conn.execute(
                "INSERT OR REPLACE INTO embeddings (id, comment_id, embedding) VALUES (?, ?, ?)",
                (f"mem:{memory_id}", memory_id, embedding_blob),
            )

            try:
                conn.execute(
                    "INSERT INTO vec_comments(rowid, embedding) VALUES (?, ?)",
                    (hash(memory_id) % (2**31), embedding_blob),
                )
            except Exception:
                pass

            conn.commit()
            logger.debug(f"[SemanticMemory] Stored embedding for {memory_id}")
        except Exception as e:
            logger.warning(f"[SemanticMemory] Failed to store embedding: {e}")

    def search_similar(self, query_embedding: list[float], limit: int = 10) -> list[dict]:
        try:
            conn = self._vector_store._get_conn()
            embedding_blob = struct.pack(f'{len(query_embedding)}f', *query_embedding)

            try:
                cursor = conn.execute(
                    """SELECT rowid, distance FROM vec_comments
                       WHERE embedding MATCH ? ORDER BY distance LIMIT ?""",
                    (embedding_blob, limit),
                )
                results = []
                for rowid, distance in cursor.fetchall():
                    mem = conn.execute(
                        "SELECT id, content, metadata FROM agent_memories WHERE id = ?",
                        (str(rowid),),
                    ).fetchone()
                    if mem:
                        results.append({
                            "id": mem[0],
                            "content": mem[1],
                            "metadata": json.loads(mem[2]) if mem[2] else {},
                            "distance": round(distance, 4),
                        })
                if results:
                    return results
            except Exception:
                pass

            return self._fallback_fts_search(query_embedding, limit)
        except Exception as e:
            logger.warning(f"[SemanticMemory] Failed to search: {e}")
            return []

    def _fallback_fts_search(self, query_embedding: list[float], limit: int) -> list[dict]:
        return []


class ProceduralMemory:

    def __init__(self):
        self._init_db()

    def _init_db(self):
        conn = database._get_conn()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS procedural_memories (
                id TEXT PRIMARY KEY,
                agent_name TEXT NOT NULL,
                situation TEXT NOT NULL,
                strategy TEXT NOT NULL,
                tools_used TEXT DEFAULT '[]',
                effectiveness_score REAL DEFAULT 0.5,
                usage_count INTEGER DEFAULT 0,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_procedural_agent_situation
            ON procedural_memories(agent_name, situation)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_procedural_effectiveness
            ON procedural_memories(effectiveness_score DESC)
        """)
        conn.commit()
        logger.info("[ProceduralMemory] Database initialized")

    def store_pattern(self, agent_name: str, pattern: dict) -> str:
        pattern_id = str(uuid.uuid4())
        conn = database._get_conn()
        conn.execute(
            """INSERT INTO procedural_memories
               (id, agent_name, situation, strategy, tools_used, effectiveness_score, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                pattern_id,
                agent_name,
                pattern.get("situation", ""),
                pattern.get("strategy", ""),
                json.dumps(pattern.get("tools_used", []), ensure_ascii=False),
                pattern.get("effectiveness_score", 0.5),
                time.time(),
                time.time(),
            ),
        )
        conn.commit()
        logger.info(f"[ProceduralMemory] Stored pattern for {agent_name}: {pattern.get('situation', '')}")
        return pattern_id

    def retrieve_patterns(self, agent_name: str, situation: str, limit: int = 3) -> list[dict]:
        conn = database._get_conn()
        cursor = conn.execute(
            """SELECT * FROM procedural_memories
               WHERE agent_name = ? AND situation LIKE ?
               ORDER BY effectiveness_score DESC, usage_count DESC LIMIT ?""",
            (agent_name, f"%{situation}%", limit),
        )
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        for row in rows:
            row["tools_used"] = json.loads(row.get("tools_used", "[]"))

        return rows

    def update_effectiveness(self, pattern_id: str, score: float):
        conn = database._get_conn()
        conn.execute(
            """UPDATE procedural_memories
               SET effectiveness_score = ?, usage_count = usage_count + 1, updated_at = ?
               WHERE id = ?""",
            (score, time.time(), pattern_id),
        )
        conn.commit()

    def get_stats(self) -> dict:
        conn = database._get_conn()
        try:
            total = conn.execute("SELECT COUNT(*) FROM procedural_memories").fetchone()[0]
            by_agent = {}
            for row in conn.execute("SELECT agent_name, COUNT(*) FROM procedural_memories GROUP BY agent_name"):
                by_agent[row[0]] = row[1]
            return {"total_patterns": total, "by_agent": by_agent}
        except Exception:
            return {"total_patterns": 0, "by_agent": {}}


class MemoryInjector:

    async def inject(self, agent_name: str, task) -> dict:
        from agents.base import AgentContext
        context = AgentContext()

        try:
            context.working = memory_manager.long_term.retrieve(
                agent_id=agent_name, memory_type=MemoryType.WORKING, limit=10,
            )
        except Exception:
            pass

        try:
            if task.user_input:
                context.episodes = memory_manager.search_memories(
                    keyword=task.user_input[:50], agent_id=agent_name, limit=5,
                )
        except Exception:
            pass

        try:
            if task.user_input and hasattr(memory_manager, 'search_similar'):
                context.knowledge = memory_manager.search_similar(
                    query=task.user_input, limit=3,
                )
        except Exception:
            pass

        try:
            context.procedures = memory_manager.procedural.retrieve_patterns(
                agent_name=agent_name, situation=task.intent, limit=3,
            )
        except Exception:
            pass

        return context


class MemoryManager:

    def __init__(self):
        self.short_term = ShortTermMemory()
        self.long_term = LongTermMemory()
        self.semantic = SemanticMemory()
        self.procedural = ProceduralMemory()
        self.injector = MemoryInjector()

    def _generate_embedding(self, text: str) -> list[float] | None:
        try:
            from utils.embedding import get_embeddings
            return get_embeddings(text)
        except Exception as e:
            logger.warning(f"[MemoryManager] Embedding generation failed: {e}")
            return None

    def add_memory(
        self,
        content: str,
        agent_id: str = "",
        session_id: str = "",
        memory_type: str = MemoryType.LONG_TERM,
        metadata: dict = None,
        tags: list[str] = None,
        ttl: int = 0,
        importance: float = 0.5,
    ) -> str:
        entry = MemoryEntry(
            content=content,
            memory_type=memory_type,
            metadata=metadata,
            ttl=ttl,
            tags=tags,
        )
        entry.importance_score = importance

        if memory_type == MemoryType.SHORT_TERM and session_id:
            role = metadata.get("role", "assistant") if metadata else "assistant"
            self.short_term.add_to_session(session_id, role, content, metadata)

        self.long_term.store(entry, agent_id)

        if memory_type == MemoryType.SEMANTIC:
            embedding = self._generate_embedding(content)
            if embedding:
                self.semantic.store_embedding(entry.id, content, embedding)

        if memory_type == MemoryType.PROCEDURAL:
            self.procedural.store_pattern(agent_id, {
                "situation": metadata.get("situation", "") if metadata else "",
                "strategy": content,
                "tools_used": metadata.get("tools_used", []) if metadata else [],
                "effectiveness_score": importance,
            })

        logger.debug(f"[MemoryManager] Added {memory_type} memory for agent {agent_id}")
        return entry.id

    def retrieve_memories(
        self,
        agent_id: str = "",
        session_id: str = "",
        memory_type: str = "",
        tags: list[str] = None,
        limit: int = 20,
        min_importance: float = 0.0,
    ) -> list[dict]:
        results = []

        if session_id and (not memory_type or memory_type == MemoryType.SHORT_TERM):
            session_history = self.short_term.get_session_history(session_id, limit)
            results.extend(session_history)

        if not memory_type or memory_type != MemoryType.SHORT_TERM:
            long_term = self.long_term.retrieve(
                agent_id=agent_id,
                memory_type=memory_type,
                tags=tags,
                limit=limit,
                min_importance=min_importance,
            )
            results.extend(long_term)

        return results[:limit]

    def search_memories(self, keyword: str, agent_id: str = "", limit: int = 10) -> list[dict]:
        return self.long_term.search_by_content(keyword, agent_id, limit)

    def search_similar(self, query: str, limit: int = 5) -> list[dict]:
        embedding = self._generate_embedding(query)
        if embedding:
            vector_results = self.semantic.search_similar(embedding, limit)
            if vector_results:
                return vector_results

        return self.long_term.search_by_content(query, limit=limit)

    def get_working_context(self, agent_id: str = "", session_id: str = "") -> dict:
        context = {
            "short_term": [],
            "long_term": [],
            "working": [],
        }

        if session_id:
            context["short_term"] = self.short_term.get_session_history(session_id, limit=10)

        context["long_term"] = self.long_term.retrieve(
            agent_id=agent_id,
            memory_type=MemoryType.LONG_TERM,
            limit=10,
            min_importance=0.6,
        )

        context["working"] = self.long_term.retrieve(
            agent_id=agent_id,
            memory_type=MemoryType.WORKING,
            limit=5,
        )

        return context

    def cleanup(self, older_than_days=30):
        deleted = self.long_term.delete_old_memories(older_than_days)
        self.short_term.cleanup_old_sessions(max_age_seconds=older_than_days * 86400)
        return {"deleted": deleted}

    def get_stats(self) -> dict:
        stats = self.long_term.get_stats()
        try:
            procedural_stats = self.procedural.get_stats()
            stats["procedural"] = procedural_stats
        except Exception:
            pass
        return stats


memory_manager = MemoryManager()
