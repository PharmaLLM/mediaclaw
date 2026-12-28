from typing import Optional
from datetime import datetime
from loguru import logger
from models.database import DatabaseManager


HOOK_GENERATE_SQL = """
CREATE TABLE IF NOT EXISTS hook_variants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT NOT NULL,
    hook_text TEXT NOT NULL,
    platform TEXT,
    tone TEXT DEFAULT 'professional',
    variant_index INTEGER DEFAULT 0,
    script_starter TEXT,
    status TEXT DEFAULT 'draft',
    trend_context TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
"""


class HookGeneratorDB:

    def __init__(self):
        self._mgr = DatabaseManager()
        self._init_hook_table()

    def _get_conn(self):
        return self._mgr._get_conn()

    def _init_hook_table(self):
        conn = self._get_conn()
        conn.executescript(HOOK_GENERATE_SQL)
        conn.commit()

    def add_hook_variant(self, topic: str, hook_text: str, platform: str,
                         tone: str, variant_index: int,
                         script_starter: str = "", trend_context: str = "") -> int:
        conn = self._get_conn()
        cursor = conn.execute(
            "INSERT INTO hook_variants (topic, hook_text, platform, tone, variant_index, script_starter, trend_context) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (topic, hook_text, platform, tone, variant_index, script_starter, trend_context),
        )
        conn.commit()
        return cursor.lastrowid

    def get_hooks(self, topic: str = "", platform: str = "",
                  tone: str = "", limit: int = 50) -> list[dict]:
        conn = self._get_conn()
        query = "SELECT * FROM hook_variants WHERE 1=1"
        params = []
        if topic:
            query += " AND topic LIKE ?"
            params.append(f"%{topic}%")
        if platform:
            query += " AND platform = ?"
            params.append(platform)
        if tone:
            query += " AND tone = ?"
            params.append(tone)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def update_hook_status(self, hook_id: int, status: str) -> bool:
        conn = self._get_conn()
        cursor = conn.execute(
            "UPDATE hook_variants SET status = ? WHERE id = ?",
            (status, hook_id),
        )
        conn.commit()
        return cursor.rowcount > 0

    def delete_hook(self, hook_id: int) -> bool:
        conn = self._get_conn()
        cursor = conn.execute("DELETE FROM hook_variants WHERE id = ?", (hook_id,))
        conn.commit()
        return cursor.rowcount > 0

    def get_stats(self) -> dict:
        conn = self._get_conn()
        cursor = conn.execute("SELECT COUNT(*) FROM hook_variants")
        total = cursor.fetchone()[0]
        cursor = conn.execute("SELECT COUNT(*) FROM hook_variants WHERE status = 'draft'")
        drafts = cursor.fetchone()[0]
        cursor = conn.execute("SELECT COUNT(*) FROM hook_variants WHERE status = 'selected'")
        selected = cursor.fetchone()[0]
        return {"total_hooks": total, "draft_hooks": drafts, "selected_hooks": selected}


hook_generator_db = HookGeneratorDB()
