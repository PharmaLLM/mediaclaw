import os
import json
import sqlite3
import struct
import threading
from datetime import datetime
from loguru import logger
from models.config import get_settings


settings = get_settings()

ALL_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS agents (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    enabled BOOLEAN DEFAULT FALSE,
    status TEXT DEFAULT 'stopped',
    config TEXT DEFAULT '{}',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS platforms (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    api_key TEXT,
    api_secret TEXT,
    connected BOOLEAN DEFAULT FALSE,
    config TEXT DEFAULT '{}',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS trigger_history (
    trigger_name TEXT PRIMARY KEY,
    last_triggered_at DATETIME NOT NULL,
    trigger_count INTEGER DEFAULT 1,
    last_data TEXT,
    is_active BOOLEAN DEFAULT FALSE,
    last_value INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS patient_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT UNIQUE NOT NULL,
    patient_name TEXT,
    patient_id TEXT,
    status TEXT DEFAULT 'active',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS patient_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    language TEXT DEFAULT 'zh',
    ai_suggested_reply TEXT,
    sent BOOLEAN DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS patient_tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id TEXT UNIQUE NOT NULL,
    session_id TEXT NOT NULL,
    subject TEXT,
    priority TEXT DEFAULT 'normal',
    status TEXT DEFAULT 'open',
    assigned_to TEXT DEFAULT 'ai',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    resolved_at DATETIME
);
CREATE TABLE IF NOT EXISTS content_campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    platform TEXT,
    budget REAL,
    status TEXT DEFAULT 'active',
    start_date TEXT,
    end_date TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS content_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id TEXT NOT NULL,
    date TEXT NOT NULL,
    impressions INTEGER DEFAULT 0,
    clicks INTEGER DEFAULT 0,
    spend REAL DEFAULT 0,
    conversions INTEGER DEFAULT 0,
    revenue REAL DEFAULT 0,
    engagement_rate REAL,
    ctr REAL,
    recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS pharmacy_inventory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT NOT NULL,
    product_name TEXT NOT NULL,
    quantity INTEGER DEFAULT 0,
    reorder_point INTEGER DEFAULT 10,
    pharmacy TEXT,
    last_restocked DATETIME,
    status TEXT DEFAULT 'ok',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS sales_forecast (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT NOT NULL,
    forecast_date TEXT NOT NULL,
    predicted_sales INTEGER,
    confidence REAL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS drug_products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    platform TEXT,
    price REAL,
    cost REAL,
    category TEXT,
    rating REAL,
    reviews_count INTEGER,
    sales_trend TEXT,
    profit_margin REAL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS competitor_analysis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT NOT NULL,
    competitor_name TEXT,
    competitor_price REAL,
    competitor_rating REAL,
    competitor_reviews INTEGER,
    analysis_date DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS competitor_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    competitor_name TEXT NOT NULL,
    metric_type TEXT NOT NULL,
    metric_value REAL,
    metric_note TEXT,
    record_date DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS compliance_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_code TEXT UNIQUE NOT NULL,
    rule_name TEXT NOT NULL,
    rule_type TEXT,
    category TEXT,
    pattern TEXT NOT NULL,
    action_level TEXT,
    description TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS compliance_reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content_id TEXT,
    review_stage TEXT DEFAULT 'ai_precheck',
    reviewer_id TEXT,
    review_result TEXT,
    review_note TEXT,
    violations TEXT,
    risk_level TEXT,
    compliance_score REAL,
    submitted_at DATETIME,
    completed_at DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS kol_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kol_id TEXT UNIQUE NOT NULL,
    username TEXT,
    level TEXT,
    platform TEXT,
    fans_count INTEGER,
    category TEXT,
    tags TEXT,
    cooperation_rate REAL,
    status TEXT DEFAULT 'active',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS kol_contracts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contract_id TEXT UNIQUE NOT NULL,
    kol_id TEXT NOT NULL,
    start_date TEXT,
    end_date TEXT,
    budget REAL,
    deliverables TEXT,
    status TEXT DEFAULT 'active',
    signed_by TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS doctor_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    hospital TEXT,
    department TEXT,
    title TEXT,
    specialty TEXT,
    region TEXT,
    city TEXT,
    tags TEXT,
    influence_score REAL,
    engagement_score REAL,
    compliance_score REAL,
    status INTEGER DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS doctor_visits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id TEXT NOT NULL,
    visit_type TEXT,
    content TEXT,
    follow_up_date DATETIME,
    conducted_by TEXT,
    result TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS content_topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT NOT NULL,
    platform TEXT,
    status TEXT DEFAULT 'pending',
    priority TEXT DEFAULT 'normal',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS content_scripts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    platform TEXT,
    format TEXT DEFAULT 'video',
    status TEXT DEFAULT 'draft',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS content_materials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    script_id INTEGER,
    material_type TEXT,
    url TEXT,
    description TEXT,
    status TEXT DEFAULT 'pending',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS content_calendar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    script_id INTEGER,
    platform TEXT,
    scheduled_at DATETIME,
    status TEXT DEFAULT 'scheduled',
    published_at DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS workflow_executions (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    trigger TEXT,
    status TEXT DEFAULT 'pending',
    steps_json TEXT DEFAULT '[]',
    context_json TEXT DEFAULT '{}',
    error TEXT DEFAULT '',
    created_at REAL,
    started_at REAL DEFAULT 0,
    completed_at REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS event_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    source TEXT,
    data_json TEXT DEFAULT '{}',
    event_id TEXT,
    created_at REAL
);
CREATE TABLE IF NOT EXISTS content_attribution (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content_id TEXT NOT NULL,
    campaign_id TEXT,
    kol_id TEXT,
    attribution_model TEXT NOT NULL DEFAULT 'last_touch',
    touchpoint_order INTEGER DEFAULT 0,
    attribution_weight REAL DEFAULT 1.0,
    conversions_attributed INTEGER DEFAULT 0,
    revenue_attributed REAL DEFAULT 0,
    patient_id TEXT,
    channel TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS patient_touchpoints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id TEXT NOT NULL,
    content_id TEXT,
    kol_id TEXT,
    channel TEXT,
    platform TEXT,
    touchpoint_type TEXT NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    session_id TEXT,
    metadata TEXT DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS conversion_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id TEXT NOT NULL,
    conversion_type TEXT NOT NULL,
    value REAL DEFAULT 0,
    product_id TEXT,
    pharmacy_id TEXT,
    attributed_content_ids TEXT DEFAULT '[]',
    attributed_channel TEXT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS attribution_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    snapshot_date DATE NOT NULL,
    model_type TEXT NOT NULL,
    channel TEXT,
    content_id TEXT,
    total_conversions INTEGER DEFAULT 0,
    total_revenue REAL DEFAULT 0,
    attribution_share REAL DEFAULT 0,
    metadata TEXT DEFAULT '{}',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_patient_messages_session ON patient_messages(session_id);
CREATE INDEX IF NOT EXISTS idx_content_metrics_campaign ON content_metrics(campaign_id);
CREATE INDEX IF NOT EXISTS idx_pharmacy_inventory_status ON pharmacy_inventory(status);
CREATE INDEX IF NOT EXISTS idx_compliance_reviews_content ON compliance_reviews(content_id);
CREATE INDEX IF NOT EXISTS idx_event_history_type ON event_history(event_type);
CREATE INDEX IF NOT EXISTS idx_doctor_profiles_department ON doctor_profiles(department);
CREATE INDEX IF NOT EXISTS idx_doctor_visits_doctor ON doctor_visits(doctor_id);
CREATE INDEX IF NOT EXISTS idx_content_scripts_topic ON content_scripts(topic_id);
CREATE INDEX IF NOT EXISTS idx_kol_profiles_status ON kol_profiles(status);

CREATE TABLE IF NOT EXISTS approval_requests (
    id TEXT PRIMARY KEY,
    agent TEXT NOT NULL,
    action_type TEXT NOT NULL,
    description TEXT NOT NULL,
    params TEXT DEFAULT '{}',
    risk_level TEXT NOT NULL DEFAULT 'low',
    status TEXT NOT NULL DEFAULT 'pending',
    created_at REAL NOT NULL,
    resolved_at REAL DEFAULT 0,
    resolved_by TEXT DEFAULT '',
    resolution_note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS agent_traces (
    trace_id TEXT PRIMARY KEY,
    agent_name TEXT NOT NULL,
    intent TEXT,
    user_input_preview TEXT,
    start_time REAL NOT NULL,
    end_time REAL DEFAULT 0,
    llm_calls_json TEXT DEFAULT '[]',
    tool_calls_json TEXT DEFAULT '[]',
    response_preview TEXT DEFAULT '',
    error TEXT DEFAULT '',
    created_at REAL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_traces_agent ON agent_traces(agent_name);
CREATE INDEX IF NOT EXISTS idx_traces_created ON agent_traces(created_at DESC);

CREATE TABLE IF NOT EXISTS price_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id TEXT NOT NULL,
    platform TEXT,
    price REAL,
    competitor_price REAL,
    source TEXT DEFAULT 'scraper',
    recorded_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS scrape_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source TEXT NOT NULL,
    data_type TEXT NOT NULL,
    record_count INTEGER DEFAULT 0,
    status TEXT DEFAULT 'success',
    details TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS scraper_tasks (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    urls TEXT NOT NULL,
    data_type TEXT DEFAULT 'products',
    interval_seconds INTEGER DEFAULT 3600,
    platform TEXT DEFAULT '',
    active INTEGER DEFAULT 1,
    last_run DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS brain_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    module TEXT NOT NULL,
    action TEXT NOT NULL,
    input_summary TEXT,
    result_json TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS system_flags (
    key TEXT PRIMARY KEY,
    value TEXT,
    updated_at TIMESTAMP
);
"""


class DatabaseManager:
    """统一数据库管理器（单例 + 线程安全 + WAL模式）"""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls, db_path: str = None):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance

    def __init__(self, db_path: str = None):
        if self._initialized:
            return
        self.db_path = db_path or settings.DB_PATH
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._local = threading.local()
        self._init_db()
        self._initialized = True

    def _get_conn(self) -> sqlite3.Connection:
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._local.conn = sqlite3.connect(self.db_path)
            self._local.conn.execute("PRAGMA journal_mode=WAL")
            self._local.conn.execute("PRAGMA busy_timeout=5000")
            self._local.conn.execute("PRAGMA foreign_keys=ON")
        return self._local.conn

    def _init_db(self):
        conn = self._get_conn()
        conn.executescript(ALL_TABLES_SQL)
        conn.commit()
        logger.info("DatabaseManager initialized with all tables (WAL mode)")

    def close(self):
        if hasattr(self._local, 'conn') and self._local.conn:
            self._local.conn.close()
            self._local.conn = None

    @classmethod
    def reset(cls):
        if cls._instance is not None:
            try:
                cls._instance.close()
            except Exception:
                pass
            cls._instance = None


class VectorStore:
    """SQLite + sqlite-vec vector storage for patient interaction embeddings (thread-safe)"""

    def __init__(self, db_path: str = None):
        db_path = db_path or settings.VEC_DB_PATH
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        self.db_path = db_path
        self._local = threading.local()
        self._init_db()

    def _get_conn(self):
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._local.conn = sqlite3.connect(self.db_path)
            self._local.conn.execute("PRAGMA journal_mode=WAL")
            self._local.conn.execute("PRAGMA busy_timeout=5000")
            self._local.conn.enable_load_extension(True)
            try:
                import sqlite_vec
                sqlite_vec.load(self._local.conn)
            except ImportError:
                pass
        return self._local.conn

    def _init_db(self):
        conn = self._get_conn()
        try:
            import sqlite_vec
            sqlite_vec.load(conn)
            logger.info("sqlite-vec extension loaded successfully")
        except ImportError:
            logger.warning("sqlite-vec not installed, using fallback FTS search")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS patient_interactions (
                id TEXT PRIMARY KEY,
                platform TEXT NOT NULL,
                author TEXT NOT NULL,
                content TEXT NOT NULL,
                language TEXT DEFAULT 'zh',
                sentiment TEXT DEFAULT 'neutral',
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                replied BOOLEAN DEFAULT FALSE,
                reply_draft TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS embeddings (
                id TEXT PRIMARY KEY,
                comment_id TEXT NOT NULL,
                embedding BLOB NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (comment_id) REFERENCES patient_interactions(id)
            )
        """)

        conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS vec_comments
            USING vec0(
                embedding float[768]
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS agent_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                agent_id TEXT NOT NULL,
                action TEXT NOT NULL,
                status TEXT NOT NULL,
                detail TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS chat_memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()
        logger.info("VectorStore initialized (WAL mode)")

    def insert_patient_interaction(self, data: dict) -> str:
        conn = self._get_conn()
        item_id = data.get("id", f"int_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}")
        conn.execute(
            """INSERT OR REPLACE INTO patient_interactions
               (id, platform, author, content, language, sentiment, timestamp, replied, reply_draft)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                item_id,
                data.get("platform", "douyin"),
                data.get("author", ""),
                data.get("content", ""),
                data.get("language", "zh"),
                data.get("sentiment", "neutral"),
                data.get("timestamp", datetime.utcnow().isoformat()),
                data.get("replied", False),
                data.get("reply_draft"),
            )
        )
        conn.commit()
        return item_id

    def store_embedding(self, comment_id: str, embedding: list[float]):
        conn = self._get_conn()
        vec_bytes = struct.pack(f"{len(embedding)}f", *embedding)
        conn.execute(
            "INSERT OR REPLACE INTO embeddings (id, comment_id, embedding) VALUES (?, ?, ?)",
            (f"emb_{comment_id}", comment_id, vec_bytes)
        )
        conn.commit()

    def search_similar(self, embedding: list[float], top_k: int = 5) -> list[dict]:
        conn = self._get_conn()
        vec_bytes = struct.pack(f"{len(embedding)}f", *embedding)
        cursor = conn.execute(
            """SELECT c.id, c.content, c.sentiment, c.platform, c.language
               FROM patient_interactions c
               JOIN embeddings e ON c.id = e.comment_id
               ORDER BY vec_distance_cosine(e.embedding, ?) ASC
               LIMIT ?""",
            (vec_bytes, top_k)
        )
        rows = cursor.fetchall()
        return [
            {"id": row[0], "content": row[1], "sentiment": row[2], "platform": row[3], "language": row[4]}
            for row in rows
        ]

    def get_interactions(self, platform: str = "all", sentiment: str = "all", limit: int = 50) -> list[dict]:
        conn = self._get_conn()
        query = "SELECT * FROM patient_interactions WHERE 1=1"
        params = []

        if platform != "all":
            query += " AND platform = ?"
            params.append(platform)
        if sentiment != "all":
            query += " AND sentiment = ?"
            params.append(sentiment)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def update_patient_interaction_reply(self, item_id: str, reply_draft: str) -> bool:
        conn = self._get_conn()
        cursor = conn.execute(
            "UPDATE patient_interactions SET reply_draft = ? WHERE id = ?",
            (reply_draft, item_id)
        )
        conn.commit()
        return cursor.rowcount > 0

    def mark_interaction_replied(self, item_id: str) -> bool:
        conn = self._get_conn()
        cursor = conn.execute(
            "UPDATE patient_interactions SET replied = 1 WHERE id = ?",
            (item_id,)
        )
        conn.commit()
        return cursor.rowcount > 0

    def log_agent_action(self, agent_id: str, action: str, status: str, detail: str = None):
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO agent_logs (agent_id, action, status, detail) VALUES (?, ?, ?, ?)",
            (agent_id, action, status, detail)
        )
        conn.commit()

    def get_agent_logs(self, agent: str = "all", limit: int = 50) -> list[dict]:
        conn = self._get_conn()
        query = "SELECT * FROM agent_logs WHERE 1=1"
        params = []
        if agent != "all":
            query += " AND agent_id = ?"
            params.append(agent)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def save_chat_message(self, session_id: str, role: str, content: str):
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO chat_memory (session_id, role, content) VALUES (?, ?, ?)",
            (session_id, role, content)
        )
        conn.commit()

    def get_chat_history(self, session_id: str, limit: int = 20) -> list[dict]:
        conn = self._get_conn()
        cursor = conn.execute(
            "SELECT * FROM chat_memory WHERE session_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (session_id, limit)
        )
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        rows.reverse()
        return rows

    def close(self):
        if hasattr(self._local, 'conn') and self._local.conn:
            self._local.conn.close()
            self._local.conn = None
        logger.info("VectorStore connection closed")


class Database:
    """SQLite relational database for structured data (thread-safe, WAL mode)"""

    def __init__(self, db_path: str = None):
        self._mgr = DatabaseManager(db_path)

    def _get_conn(self) -> sqlite3.Connection:
        return self._mgr._get_conn()

    def query_as_dicts(self, sql: str, params: tuple = ()) -> list[dict]:
        conn = self._get_conn()
        cursor = conn.execute(sql, params)
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def query_one_dict(self, sql: str, params: tuple = ()) -> dict | None:
        conn = self._get_conn()
        cursor = conn.execute(sql, params)
        row = cursor.fetchone()
        if not row:
            return None
        columns = [desc[0] for desc in cursor.description]
        return dict(zip(columns, row))

    def save_brain_history(self, module: str, action: str, input_summary: str = "", result_json: str = ""):
        """持久化 Brain 模块历史记录"""
        conn = self._get_conn()
        conn.execute(
            "INSERT INTO brain_history (module, action, input_summary, result_json) VALUES (?, ?, ?, ?)",
            (module, action, input_summary[:500] if input_summary else "", result_json[:10000] if result_json else ""),
        )
        conn.commit()

    def get_brain_history(self, module: str = "", limit: int = 20) -> list[dict]:
        """查询 Brain 模块历史记录"""
        conn = self._get_conn()
        if module:
            cursor = conn.execute(
                "SELECT * FROM brain_history WHERE module = ? ORDER BY created_at DESC LIMIT ?",
                (module, limit),
            )
        else:
            cursor = conn.execute(
                "SELECT * FROM brain_history ORDER BY created_at DESC LIMIT ?",
                (limit,),
            )
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def get_agents(self) -> list[dict]:
        conn = self._get_conn()
        cursor = conn.execute("SELECT * FROM agents")
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        for row in rows:
            row["config"] = json.loads(row.get("config", "{}"))
        return rows

    def upsert_agent(self, agent: dict):
        conn = self._get_conn()
        conn.execute(
            """INSERT OR REPLACE INTO agents (id, name, description, enabled, status, config)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                agent["id"],
                agent["name"],
                agent.get("description", ""),
                agent.get("enabled", False),
                agent.get("status", "stopped"),
                json.dumps(agent.get("config", {})),
            )
        )
        conn.commit()

    def get_trigger_last_triggered(self, trigger_name: str) -> float | None:
        conn = self._get_conn()
        cursor = conn.execute(
            "SELECT last_triggered_at FROM trigger_history WHERE trigger_name = ?",
            (trigger_name,)
        )
        row = cursor.fetchone()
        if row:
            dt = datetime.fromisoformat(row[0])
            return dt.timestamp()
        return None

    def record_trigger(self, trigger_name: str, data: dict = None, last_value: int = 0):
        conn = self._get_conn()
        now = datetime.utcnow().isoformat()
        data_json = json.dumps(data) if data else None
        conn.execute(
            """INSERT INTO trigger_history (trigger_name, last_triggered_at, trigger_count, last_data, is_active, last_value)
               VALUES (?, ?, 1, ?, TRUE, ?)
               ON CONFLICT(trigger_name) DO UPDATE SET
                   last_triggered_at = excluded.last_triggered_at,
                   trigger_count = trigger_count + 1,
                   last_data = excluded.last_data,
                   is_active = TRUE,
                   last_value = excluded.last_value""",
            (trigger_name, now, data_json, last_value)
        )
        conn.commit()

    def get_trigger_last_value(self, trigger_name: str) -> int:
        conn = self._get_conn()
        cursor = conn.execute(
            "SELECT last_value FROM trigger_history WHERE trigger_name = ?",
            (trigger_name,)
        )
        row = cursor.fetchone()
        if row:
            return row[0]
        return 0

    def is_trigger_active(self, trigger_name: str) -> bool:
        conn = self._get_conn()
        cursor = conn.execute(
            "SELECT is_active FROM trigger_history WHERE trigger_name = ?",
            (trigger_name,)
        )
        row = cursor.fetchone()
        if row:
            return bool(row[0])
        return False

    def reset_trigger_active(self, trigger_name: str):
        conn = self._get_conn()
        conn.execute(
            "UPDATE trigger_history SET is_active = FALSE WHERE trigger_name = ?",
            (trigger_name,)
        )
        conn.commit()

    def close(self):
        self._mgr.close()


vector_store = VectorStore()
database = Database()
