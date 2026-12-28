import uuid
import time
import json
import asyncio
import os
from typing import Callable, Any
from collections import defaultdict
from dataclasses import dataclass, field
from loguru import logger
from models.database import database


class MessagePriority:
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


class MessageType:
    TASK_ASSIGN = "task_assign"
    TASK_COMPLETE = "task_complete"
    TASK_FAILED = "task_failed"
    STATUS_UPDATE = "status_update"
    DATA_SHARED = "data_shared"
    FEEDBACK = "feedback"
    ALERT = "alert"
    REQUEST = "request"
    RESPONSE = "response"
    EVENT = "event"


@dataclass
class Message:
    sender: str
    receiver: str = ""
    msg_type: str = MessageType.EVENT
    content: str = ""
    metadata: dict = field(default_factory=dict)
    priority: int = MessagePriority.NORMAL
    task_id: str = ""
    requires_response: bool = False
    correlation_id: str = ""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: float = field(default_factory=time.time)
    delivered_at: float = 0
    read_at: float = 0

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "sender": self.sender,
            "receiver": self.receiver,
            "msg_type": self.msg_type,
            "content": self.content,
            "metadata": self.metadata,
            "priority": self.priority,
            "task_id": self.task_id,
            "requires_response": self.requires_response,
            "correlation_id": self.correlation_id,
            "created_at": self.created_at,
            "delivered_at": self.delivered_at,
            "read_at": self.read_at,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Message":
        return cls(
            sender=data.get("sender", ""),
            receiver=data.get("receiver", ""),
            msg_type=data.get("msg_type", MessageType.EVENT),
            content=data.get("content", ""),
            metadata=data.get("metadata", {}),
            priority=data.get("priority", MessagePriority.NORMAL),
            task_id=data.get("task_id", ""),
            requires_response=data.get("requires_response", False),
            correlation_id=data.get("correlation_id", ""),
            id=data.get("id", str(uuid.uuid4())),
            created_at=data.get("created_at", time.time()),
            delivered_at=data.get("delivered_at", 0),
            read_at=data.get("read_at", 0),
        )


class Events:
    PATIENT_NEGATIVE = "patient_negative"
    PATIENT_SPIKE = "patient_spike"
    PATIENT_SENTIMENT_CHANGE = "patient_sentiment_change"
    CONTENT_PERFORMANCE_DROP = "content_performance_drop"
    CONTENT_CAMPAIGN_PAUSED = "content_campaign_paused"
    STOCK_LOW = "stock_low"
    STOCK_OUT = "stock_out"
    ORDER_DELAYED = "order_delayed"
    COMPETITOR_TRENDING = "competitor_trending"
    COMPETITOR_DECLINING = "competitor_declining"
    COMPETITOR_PRICE_CHANGE = "competitor_price_change"
    COMPLIANCE_VIOLATION = "compliance_violation"
    PATIENT_JOURNEY_STALL = "patient_journey_stall"
    CONTENT_PUBLISHED = "content_published"
    CONTENT_PERFORMANCE = "content_performance"
    WORKFLOW_STARTED = "workflow_started"
    WORKFLOW_COMPLETED = "workflow_completed"
    WORKFLOW_FAILED = "workflow_failed"
    WORKFLOW_ACTION_PENDING = "workflow_action_pending"
    AGENT_TOOL_CALL = "agent.tool_call"
    KOL_RISK_ALERT = "kol_risk_alert"
    AGENT_ACTION_LOGGED = "agent_action_logged"


class CollaborationRuleEngine:
    def __init__(self):
        self._rules: list[dict] = []
        self._registered: bool = False
        self._config_path = os.path.join(os.path.dirname(__file__), "..", "config", "collaboration_rules.yaml")

    def load_rules(self, config_path: str = None) -> int:
        import yaml
        path = config_path or self._config_path
        if not os.path.exists(path):
            logger.warning(f"Collaboration rules config not found: {path}, using defaults")
            self._rules = self._default_rules()
        else:
            with open(path, "r", encoding="utf-8") as f:
                config = yaml.safe_load(f)
            self._rules = config.get("rules", [])
        logger.info(f"Loaded {len(self._rules)} collaboration rules")
        return len(self._rules)

    def get_rules(self) -> list[dict]:
        if not self._rules:
            self.load_rules()
        return [r for r in self._rules if r.get("enabled", True)]

    def add_rule(self, rule: dict):
        self._rules.append(rule)
        logger.info(f"Added collaboration rule: {rule.get('name', 'unnamed')}")

    def remove_rule(self, name: str) -> bool:
        before = len(self._rules)
        self._rules = [r for r in self._rules if r.get("name") != name]
        removed = len(self._rules) < before
        if removed:
            logger.info(f"Removed collaboration rule: {name}")
        return removed

    def toggle_rule(self, name: str, enabled: bool) -> bool:
        for r in self._rules:
            if r.get("name") == name:
                r["enabled"] = enabled
                logger.info(f"Toggled collaboration rule '{name}': enabled={enabled}")
                return True
        return False

    def save_rules(self, config_path: str = None):
        import yaml
        path = config_path or self._config_path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            yaml.dump({"rules": self._rules}, f, allow_unicode=True, default_flow_style=False)
        logger.info(f"Saved {len(self._rules)} collaboration rules to {path}")

    def _default_rules(self) -> list[dict]:
        return [
            {"name": "负面反馈联动分析", "trigger": Events.PATIENT_NEGATIVE, "condition": "data.get('severity') in ['high', 'urgent']", "action": "competitor.analyze_trend", "description": "高严重度负面反馈触发竞品趋势分析", "enabled": True},
            {"name": "合规违规联动检查", "trigger": Events.COMPLIANCE_VIOLATION, "condition": "data.get('risk_level') in ['high', 'critical']", "action": "compliance.deep_review", "description": "高风险合规违规触发深度审核", "enabled": True},
            {"name": "内容下降通知", "trigger": Events.CONTENT_PERFORMANCE_DROP, "condition": "data.get('engagement_rate', 0) < 0.01", "action": "dashboard.alert", "description": "互动率低于1%触发Dashboard告警", "enabled": True},
            {"name": "低库存预警", "trigger": Events.STOCK_LOW, "condition": "data.get('days_remaining', 999) < 7", "action": "pharmacy.create_reorder", "description": "库存不足7天自动创建补货单", "enabled": True},
        ]


COLLABORATION_RULES = CollaborationRuleEngine()._default_rules()


class EventBus:
    def __init__(self, max_queue_size: int = 1000, persistence_enabled: bool = True):
        self._queues: dict[str, asyncio.Queue] = defaultdict(lambda: asyncio.Queue(maxsize=max_queue_size))
        self._subscribers: dict[str, list[tuple[Callable, Callable | None]]] = defaultdict(list)
        self._response_futures: dict[str, asyncio.Future] = {}
        self._lock = asyncio.Lock()
        self._persistence_enabled = persistence_enabled
        self._message_counter = 0
        self._event_history: list[dict] = []
        self._max_history = 1000
        self._db = None

        if self._persistence_enabled:
            self._init_db()

        logger.info(f"[EventBus] Initialized (persistence={'enabled' if persistence_enabled else 'disabled'})")

    def _get_db(self):
        if self._db is None:
            from models.database import DatabaseManager
            self._db = DatabaseManager()
        return self._db

    def _init_db(self):
        conn = database._get_conn()
        conn.execute("""
            CREATE TABLE IF NOT EXISTS agent_messages (
                id TEXT PRIMARY KEY,
                sender TEXT NOT NULL,
                receiver TEXT NOT NULL,
                msg_type TEXT NOT NULL,
                content TEXT,
                metadata TEXT DEFAULT '{}',
                priority INTEGER DEFAULT 1,
                task_id TEXT,
                requires_response BOOLEAN DEFAULT 0,
                correlation_id TEXT DEFAULT '',
                created_at REAL NOT NULL,
                delivered_at REAL DEFAULT 0,
                read_at REAL DEFAULT 0,
                status TEXT DEFAULT 'pending'
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_msg_receiver_status
            ON agent_messages(receiver, status)
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_msg_priority
            ON agent_messages(priority DESC)
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS event_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT NOT NULL,
                source TEXT,
                data_json TEXT DEFAULT '{}',
                event_id TEXT,
                created_at REAL
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_event_history_type
            ON event_history(event_type)
        """)
        conn.commit()
        logger.info("[EventBus] Database initialized")

    async def send(self, target: str, message: Message) -> str:
        message.receiver = target
        message.delivered_at = time.time()

        if self._persistence_enabled:
            self._persist_message(message)

        try:
            await self._queues[target].put(message)
            logger.debug(f"[EventBus] Sent message to {target}: {message.msg_type}")
        except asyncio.QueueFull:
            logger.warning(f"[EventBus] Queue full for {target}")

        await self._notify_direct_subscribers(message)

        return message.id

    async def request(self, target: str, message: Message, timeout: float = 30) -> Message:
        correlation_id = str(uuid.uuid4())
        message.correlation_id = correlation_id
        message.requires_response = True

        future: asyncio.Future = asyncio.get_event_loop().create_future()
        self._response_futures[correlation_id] = future

        await self.send(target, message)

        try:
            return await asyncio.wait_for(future, timeout=timeout)
        except asyncio.TimeoutError:
            self._response_futures.pop(correlation_id, None)
            raise TimeoutError(f"Request to {target} timed out after {timeout}s")

    async def respond(self, original_id: str, response: Message):
        original = self._find_message_by_id(original_id)
        if original and original.correlation_id:
            future = self._response_futures.pop(original.correlation_id, None)
            if future and not future.done():
                future.set_result(response)

        await self.send(original.sender if original else "", response)

    async def publish(self, event_type: str, source: str, data: dict):
        self._message_counter += 1
        event_id = f"evt_{self._message_counter}_{event_type}_{int(time.time())}"

        event_dict = {
            "event_type": event_type,
            "source": source,
            "data": data,
            "event_id": event_id,
            "timestamp": time.time(),
        }

        self._event_history.append(event_dict)
        if len(self._event_history) > self._max_history:
            self._event_history = self._event_history[-self._max_history:]

        self._persist_event(event_dict)

        logger.info(f"[EventBus] Published: {event_type} from {source} (id={event_id})")

        handlers = self._subscribers.get(event_type, [])
        tasks = []
        for handler, filter_fn in handlers:
            if filter_fn and not filter_fn(event_dict):
                continue
            try:
                if asyncio.iscoroutinefunction(handler):
                    tasks.append(self._run_handler_with_timeout(handler, event_dict))
                else:
                    tasks.append(self._run_sync_handler(handler, event_dict))
            except Exception as e:
                logger.error(f"[EventBus] Handler error for {event_type}: {e}")

        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def subscribe(self, event_type: str, handler: Callable, filter_fn: Callable | None = None):
        async with self._lock:
            self._subscribers[event_type].append((handler, filter_fn))
        logger.debug(f"[EventBus] Subscribed handler for event: {event_type}")

    async def unsubscribe(self, event_type: str, handler: Callable):
        async with self._lock:
            if event_type in self._subscribers:
                self._subscribers[event_type] = [
                    (h, f) for h, f in self._subscribers[event_type] if h != handler
                ]

    async def subscribe_direct(self, agent_id: str, callback: Callable):
        async with self._lock:
            if agent_id not in self._subscribers:
                self._subscribers[agent_id] = []
            self._subscribers[agent_id].append((callback, None))
        logger.info(f"[EventBus] {agent_id} subscribed for direct messages")

    async def unsubscribe_direct(self, agent_id: str, callback: Callable = None):
        async with self._lock:
            if callback:
                if agent_id in self._subscribers:
                    self._subscribers[agent_id] = [
                        (h, f) for h, f in self._subscribers[agent_id] if h != callback
                    ]
            else:
                self._subscribers.pop(agent_id, None)

    async def consume(self, agent_id: str, timeout: float = 5.0) -> Message | None:
        try:
            message = await asyncio.wait_for(
                self._queues[agent_id].get(),
                timeout=timeout,
            )
            message.read_at = time.time()

            if self._persistence_enabled:
                conn = database._get_conn()
                conn.execute(
                    "UPDATE agent_messages SET status = 'read', read_at = ? WHERE id = ?",
                    (message.read_at, message.id),
                )
                conn.commit()

            return message
        except asyncio.TimeoutError:
            return None

    async def consume_all(self, agent_id: str, max_messages: int = 10, timeout: float = 1.0) -> list[Message]:
        messages = []
        for _ in range(max_messages):
            msg = await self.consume(agent_id, timeout=timeout if not messages else 0.1)
            if msg:
                messages.append(msg)
            else:
                break
        return messages

    def get_pending_messages(self, agent_id: str, limit: int = 50) -> list[Message]:
        conn = database._get_conn()
        cursor = conn.execute(
            """SELECT * FROM agent_messages
               WHERE receiver = ? AND status = 'pending'
               ORDER BY priority DESC, created_at ASC LIMIT ?""",
            (agent_id, limit),
        )
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        messages = []
        for row in rows:
            row["metadata"] = json.loads(row.get("metadata", "{}"))
            messages.append(Message.from_dict(row))

        return messages

    def get_message_history(
        self,
        agent_id: str = "",
        msg_type: str = "",
        task_id: str = "",
        limit: int = 50,
    ) -> list[dict]:
        conn = database._get_conn()
        query = "SELECT * FROM agent_messages WHERE 1=1"
        params = []

        if agent_id:
            query += " AND (sender = ? OR receiver = ?)"
            params.extend([agent_id, agent_id])
        if msg_type:
            query += " AND msg_type = ?"
            params.append(msg_type)
        if task_id:
            query += " AND task_id = ?"
            params.append(task_id)

        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)

        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        for row in rows:
            row["metadata"] = json.loads(row.get("metadata", "{}"))

        return rows

    def get_history(self, event_type: str | None = None, limit: int = 50) -> list[dict]:
        history = self._event_history
        if event_type:
            history = [e for e in history if e["event_type"] == event_type]
        if len(history) < limit:
            try:
                conn = self._get_db()._get_conn()
                query = "SELECT event_type, source, data_json, event_id, created_at FROM event_history WHERE 1=1"
                params = []
                if event_type:
                    query += " AND event_type = ?"
                    params.append(event_type)
                query += " ORDER BY created_at DESC LIMIT ?"
                params.append(limit - len(history))
                cursor = conn.execute(query, params)
                db_events = [
                    {"event_type": row[0], "source": row[1], "data": json.loads(row[2]), "event_id": row[3], "timestamp": row[4]}
                    for row in cursor.fetchall()
                ]
                db_events.reverse()
                seen_ids = {e.get("event_id") for e in history}
                for de in db_events:
                    if de.get("event_id") not in seen_ids:
                        history.append(de)
            except Exception as e:
                logger.warning(f"Failed to load event history from database: {e}")
        return history[-limit:]

    def get_stats(self) -> dict:
        conn = database._get_conn()
        total = conn.execute("SELECT COUNT(*) FROM agent_messages").fetchone()[0]
        pending = conn.execute("SELECT COUNT(*) FROM agent_messages WHERE status = 'pending'").fetchone()[0]
        read = conn.execute("SELECT COUNT(*) FROM agent_messages WHERE status = 'read'").fetchone()[0]

        by_type = {}
        for row in conn.execute("SELECT msg_type, COUNT(*) FROM agent_messages GROUP BY msg_type"):
            by_type[row[0]] = row[1]

        active_queues = sum(1 for q in self._queues.values() if not q.empty())

        return {
            "total_messages": total,
            "pending": pending,
            "read": read,
            "by_type": by_type,
            "active_queues": active_queues,
            "total_events": len(self._event_history),
        }

    def cleanup(self, older_than_seconds: float = 86400 * 7):
        conn = database._get_conn()
        cutoff = time.time() - older_than_seconds
        cursor = conn.execute(
            "DELETE FROM agent_messages WHERE created_at < ?",
            (cutoff,),
        )
        conn.commit()
        deleted = cursor.rowcount
        if deleted > 0:
            logger.info(f"[EventBus] Cleaned up {deleted} old messages")
        return deleted

    def clear_history(self):
        self._event_history.clear()
        self._message_counter = 0

    async def _notify_direct_subscribers(self, message: Message):
        if message.receiver in self._subscribers:
            for callback, _ in self._subscribers[message.receiver]:
                try:
                    if asyncio.iscoroutinefunction(callback):
                        await callback(message)
                    else:
                        callback(message)
                except Exception as e:
                    logger.error(f"[EventBus] Direct subscriber callback error: {e}")

    async def _run_handler_with_timeout(self, handler, event_dict, timeout=30):
        try:
            return await asyncio.wait_for(handler(event_dict), timeout=timeout)
        except asyncio.TimeoutError:
            logger.error(f"[EventBus] Handler timed out after {timeout}s")
        except Exception as e:
            logger.error(f"[EventBus] Handler error: {e}")

    def _run_sync_handler(self, handler, event_dict):
        def wrapper():
            try:
                return handler(event_dict)
            except Exception as e:
                logger.error(f"[EventBus] Sync handler error: {e}")
        loop = asyncio.get_event_loop()
        return loop.run_in_executor(None, wrapper)

    def _persist_message(self, message: Message):
        try:
            conn = database._get_conn()
            conn.execute(
                """INSERT INTO agent_messages
                   (id, sender, receiver, msg_type, content, metadata, priority, task_id, requires_response, correlation_id, created_at, delivered_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    message.id,
                    message.sender,
                    message.receiver,
                    message.msg_type,
                    message.content,
                    json.dumps(message.metadata, ensure_ascii=False),
                    message.priority,
                    message.task_id,
                    message.requires_response,
                    message.correlation_id,
                    message.created_at,
                    message.delivered_at,
                ),
            )
            conn.commit()
        except Exception as e:
            logger.error(f"[EventBus] Failed to persist message: {e}")

    def _persist_event(self, event_dict: dict):
        try:
            conn = self._get_db()._get_conn()
            conn.execute(
                "INSERT INTO event_history (event_type, source, data_json, event_id, created_at) VALUES (?, ?, ?, ?, ?)",
                (
                    event_dict.get("event_type", ""),
                    event_dict.get("source", ""),
                    json.dumps(event_dict.get("data", {})),
                    event_dict.get("event_id", ""),
                    event_dict.get("timestamp", time.time()),
                )
            )
            conn.commit()
        except Exception as e:
            logger.warning(f"Failed to persist event: {e}")

    def _find_message_by_id(self, message_id: str) -> Message | None:
        for queue in self._queues.values():
            for msg in queue._queue:
                if msg.id == message_id:
                    return msg
        return None


collaboration_engine = CollaborationRuleEngine()

event_bus = EventBus()
