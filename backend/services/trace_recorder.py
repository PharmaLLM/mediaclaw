from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import Optional
from loguru import logger


@dataclass
class TraceToolCall:
    tool_name: str
    args: dict
    result_preview: str
    latency_ms: float = 0


@dataclass
class TraceReasoningStep:
    step_id: str
    step_type: str
    description: str
    evidence: list[str]
    confidence: float
    output: dict


@dataclass
class AgentTraceRecord:
    trace_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    agent_name: str = ""
    task_input: str = ""
    intent: str = ""
    perceive_result: dict = field(default_factory=dict)
    reasoning_steps: list[dict] = field(default_factory=list)
    tool_calls: list[dict] = field(default_factory=list)
    act_result: dict = field(default_factory=dict)
    reflect_score: dict = field(default_factory=dict)
    total_latency_ms: int = 0
    total_tokens: int = 0
    status: str = "success"
    error_message: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


class TraceRecorder:
    def __init__(self, db_conn: Optional[sqlite3.Connection] = None):
        self._db = db_conn
        self._init_table()

    def _init_table(self):
        if not self._db:
            return
        self._db.execute("""
            CREATE TABLE IF NOT EXISTS agent_traces (
                trace_id TEXT PRIMARY KEY,
                agent_name TEXT NOT NULL,
                task_input TEXT,
                intent TEXT,
                perceive_result TEXT,
                reasoning_steps TEXT,
                tool_calls TEXT,
                act_result TEXT,
                reflect_score TEXT,
                total_latency_ms INTEGER DEFAULT 0,
                total_tokens INTEGER DEFAULT 0,
                status TEXT DEFAULT 'success',
                error_message TEXT DEFAULT '',
                created_at TEXT
            )
        """)
        self._db.commit()

    def record(self, trace: AgentTraceRecord):
        try:
            if self._db:
                self._db.execute(
                    """INSERT OR REPLACE INTO agent_traces
                       (trace_id, agent_name, task_input, intent, perceive_result,
                        reasoning_steps, tool_calls, act_result, reflect_score,
                        total_latency_ms, total_tokens, status, error_message, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        trace.trace_id,
                        trace.agent_name,
                        trace.task_input[:2000],
                        trace.intent,
                        json.dumps(trace.perceive_result, ensure_ascii=False, default=str),
                        json.dumps(trace.reasoning_steps, ensure_ascii=False, default=str),
                        json.dumps(trace.tool_calls, ensure_ascii=False, default=str),
                        json.dumps(trace.act_result, ensure_ascii=False, default=str),
                        json.dumps(trace.reflect_score, ensure_ascii=False, default=str),
                        trace.total_latency_ms,
                        trace.total_tokens,
                        trace.status,
                        trace.error_message,
                        trace.created_at,
                    ),
                )
                self._db.commit()
            logger.debug(f"[TraceRecorder] Recorded trace {trace.trace_id} for agent {trace.agent_name}")
        except Exception as e:
            logger.warning(f"[TraceRecorder] Failed to record trace: {e}")

    def get_trace(self, trace_id: str) -> Optional[AgentTraceRecord]:
        if not self._db:
            return None
        cursor = self._db.execute(
            "SELECT * FROM agent_traces WHERE trace_id = ?", (trace_id,)
        )
        row = cursor.fetchone()
        if not row:
            return None
        columns = [desc[0] for desc in cursor.description]
        data = dict(zip(columns, row))
        return AgentTraceRecord(
            trace_id=data["trace_id"],
            agent_name=data["agent_name"],
            task_input=data["task_input"] or "",
            intent=data["intent"] or "",
            perceive_result=json.loads(data.get("perceive_result") or "{}"),
            reasoning_steps=json.loads(data.get("reasoning_steps") or "[]"),
            tool_calls=json.loads(data.get("tool_calls") or "[]"),
            act_result=json.loads(data.get("act_result") or "{}"),
            reflect_score=json.loads(data.get("reflect_score") or "{}"),
            total_latency_ms=data.get("total_latency_ms", 0),
            total_tokens=data.get("total_tokens", 0),
            status=data.get("status", "success"),
            error_message=data.get("error_message", ""),
            created_at=data.get("created_at", ""),
        )

    def get_traces(self, agent_name: str = "", limit: int = 20) -> list[AgentTraceRecord]:
        if not self._db:
            return []
        if agent_name:
            cursor = self._db.execute(
                "SELECT * FROM agent_traces WHERE agent_name = ? ORDER BY created_at DESC LIMIT ?",
                (agent_name, limit),
            )
        else:
            cursor = self._db.execute(
                "SELECT * FROM agent_traces ORDER BY created_at DESC LIMIT ?",
                (limit,),
            )
        results = []
        for row in cursor.fetchall():
            columns = [desc[0] for desc in cursor.description]
            data = dict(zip(columns, row))
            results.append(AgentTraceRecord(
                trace_id=data["trace_id"],
                agent_name=data["agent_name"],
                task_input=data["task_input"] or "",
                intent=data["intent"] or "",
                perceive_result=json.loads(data.get("perceive_result") or "{}"),
                reasoning_steps=json.loads(data.get("reasoning_steps") or "[]"),
                tool_calls=json.loads(data.get("tool_calls") or "[]"),
                act_result=json.loads(data.get("act_result") or "{}"),
                reflect_score=json.loads(data.get("reflect_score") or "{}"),
                total_latency_ms=data.get("total_latency_ms", 0),
                total_tokens=data.get("total_tokens", 0),
                status=data.get("status", "success"),
                error_message=data.get("error_message", ""),
                created_at=data.get("created_at", ""),
            ))
        return results

    def get_stats(self) -> dict:
        if not self._db:
            return {}
        try:
            cursor = self._db.execute("""
                SELECT agent_name,
                       COUNT(*) as total_traces,
                       AVG(total_latency_ms) as avg_latency_ms,
                       SUM(CASE WHEN status = 'error' THEN 1 ELSE 0 END) as error_count,
                       AVG(total_tokens) as avg_tokens
                FROM agent_traces
                GROUP BY agent_name
            """)
            stats = {}
            for row in cursor.fetchall():
                stats[row[0]] = {
                    "total_traces": row[1],
                    "avg_latency_ms": round(row[2] or 0, 1),
                    "error_count": row[3],
                    "avg_tokens": round(row[4] or 0, 1),
                }
            return stats
        except Exception:
            return {}
