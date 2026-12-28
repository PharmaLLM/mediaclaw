import time
import json
import functools
from dataclasses import dataclass, field
from typing import Callable
from loguru import logger


@dataclass
class AgentTrace:
    trace_id: str
    agent_name: str
    intent: str
    user_input_preview: str
    start_time: float
    end_time: float = 0
    llm_calls: list[dict] = field(default_factory=list)
    tool_calls: list[dict] = field(default_factory=list)
    response_preview: str = ""
    error: str = ""


MODEL_PRICING = {
    "gpt-4o": {"prompt": 0.0025, "completion": 0.01},
    "gpt-4o-mini": {"prompt": 0.00015, "completion": 0.0006},
    "gpt-4-turbo": {"prompt": 0.01, "completion": 0.03},
    "gpt-3.5-turbo": {"prompt": 0.0005, "completion": 0.0015},
    "deepseek-chat": {"prompt": 0.00014, "completion": 0.00028},
    "deepseek-reasoner": {"prompt": 0.00055, "completion": 0.00219},
}


class TraceCollector:

    def __init__(self, max_traces=1000):
        self._traces: list[AgentTrace] = []
        self._max_traces = max_traces
        self._metrics = {
            "total_requests": 0,
            "total_llm_tokens": 0,
            "total_errors": 0,
            "total_tool_calls": 0,
            "started_at": time.time(),
        }
        self._db = None
        self._init_db()
        self._load_historical_metrics()

    def _get_db(self):
        if self._db is None:
            from models.database import DatabaseManager
            self._db = DatabaseManager()
        return self._db

    def _init_db(self):
        conn = self._get_db()._get_conn()
        conn.execute("""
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
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_traces_agent ON agent_traces(agent_name)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_traces_created ON agent_traces(created_at DESC)")
        conn.commit()

    def _persist_trace(self, trace: AgentTrace):
        try:
            conn = self._get_db()._get_conn()
            conn.execute(
                """INSERT OR REPLACE INTO agent_traces
                   (trace_id, agent_name, intent, user_input_preview, start_time, end_time,
                    llm_calls_json, tool_calls_json, response_preview, error, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    trace.trace_id,
                    trace.agent_name,
                    trace.intent,
                    trace.user_input_preview,
                    trace.start_time,
                    trace.end_time,
                    json.dumps(trace.llm_calls),
                    json.dumps(trace.tool_calls),
                    trace.response_preview,
                    trace.error,
                    trace.start_time,
                ),
            )
            conn.commit()
        except Exception as e:
            logger.warning(f"Failed to persist trace {trace.trace_id}: {e}")

    def _load_historical_metrics(self):
        try:
            conn = self._get_db()._get_conn()
            row = conn.execute("SELECT COUNT(*) FROM agent_traces").fetchone()
            self._metrics["total_requests"] = row[0]
            row = conn.execute("SELECT COUNT(*) FROM agent_traces WHERE error != ''").fetchone()
            self._metrics["total_errors"] = row[0]
        except Exception:
            pass

    def start_trace(self, agent_name: str, intent: str, user_input: str) -> AgentTrace:
        trace = AgentTrace(
            trace_id=f"trace_{int(time.time() * 1000)}",
            agent_name=agent_name,
            intent=str(intent),
            user_input_preview=user_input[:200],
            start_time=time.time(),
        )
        return trace

    def end_trace(self, trace: AgentTrace, response: str = "", error: str = ""):
        trace.end_time = time.time()
        trace.response_preview = response[:200] if response else ""
        trace.error = error
        self._metrics["total_requests"] += 1
        if error:
            self._metrics["total_errors"] += 1
        self._traces.append(trace)
        if len(self._traces) > self._max_traces:
            self._traces = self._traces[-self._max_traces:]
        self._persist_trace(trace)

    def record_tool_call(self, trace: AgentTrace, tool_name: str, latency_s: float):
        trace.tool_calls.append({
            "tool": tool_name,
            "latency_ms": round(latency_s * 1000),
        })
        self._metrics["total_tool_calls"] += 1

    def record_llm_call(self, trace: AgentTrace, tokens: int = 0, model: str = "", prompt_tokens: int = 0, completion_tokens: int = 0):
        trace.llm_calls.append({
            "tokens": tokens,
            "model": model,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
        })
        self._metrics["total_llm_tokens"] += tokens
        if model:
            if model not in self._metrics or not isinstance(self._metrics[model], dict):
                self._metrics[model] = {"prompt_tokens": 0, "completion_tokens": 0}
            self._metrics[model]["prompt_tokens"] += prompt_tokens
            self._metrics[model]["completion_tokens"] += completion_tokens

    def get_token_stats(self) -> dict:
        result = {}
        for key, value in self._metrics.items():
            if isinstance(value, dict) and "prompt_tokens" in value:
                result[key] = value
        return result

    def estimate_cost(self) -> dict:
        token_stats = self.get_token_stats()
        total_cost = 0.0
        by_model = {}
        for model, stats in token_stats.items():
            pricing = MODEL_PRICING.get(model, {"prompt": 0.001, "completion": 0.003})
            cost = stats["prompt_tokens"] * pricing["prompt"] / 1000 + stats["completion_tokens"] * pricing["completion"] / 1000
            by_model[model] = round(cost, 4)
            total_cost += cost
        return {"total_cost_usd": round(total_cost, 4), "by_model": by_model}

    def get_latency_p95(self) -> float:
        if not self._traces:
            return 0
        completed = [t for t in self._traces if t.end_time > 0]
        if not completed:
            return 0
        recent = completed[-100:]
        latencies = sorted([t.end_time - t.start_time for t in recent])
        idx = int(len(latencies) * 0.95)
        return latencies[min(idx, len(latencies) - 1)] * 1000

    def get_avg_latency(self) -> float:
        completed = [t for t in self._traces if t.end_time > 0]
        if not completed:
            return 0
        recent = completed[-100:]
        return sum(t.end_time - t.start_time for t in recent) / len(recent) * 1000

    def get_metrics(self) -> dict:
        return {
            "total_requests": self._metrics["total_requests"],
            "total_errors": self._metrics["total_errors"],
            "total_tool_calls": self._metrics["total_tool_calls"],
            "total_llm_tokens": self._metrics["total_llm_tokens"],
            "avg_latency_ms": round(self.get_avg_latency(), 1),
            "p95_latency_ms": round(self.get_latency_p95(), 1),
            "error_rate": round(
                self._metrics["total_errors"] / max(self._metrics["total_requests"], 1), 3
            ),
            "uptime_seconds": round(time.time() - self._metrics["started_at"]),
            "cost": self.estimate_cost(),
        }

    def get_recent_traces(self, limit: int = 20) -> list[dict]:
        traces = [t for t in self._traces if t.end_time > 0]
        traces = traces[-limit:]
        return [
            {
                "trace_id": t.trace_id,
                "agent_name": t.agent_name,
                "intent": t.intent,
                "user_input": t.user_input_preview,
                "response": t.response_preview,
                "latency_ms": round((t.end_time - t.start_time) * 1000, 1),
                "tool_calls": t.tool_calls,
                "error": t.error,
            }
            for t in reversed(traces)
        ]

    def get_agent_stats(self) -> list[dict]:
        agent_counts: dict[str, dict] = {}
        for t in self._traces:
            if t.end_time <= 0:
                continue
            if t.agent_name not in agent_counts:
                agent_counts[t.agent_name] = {"name": t.agent_name, "count": 0, "errors": 0, "total_latency_ms": 0}
            stats = agent_counts[t.agent_name]
            stats["count"] += 1
            if t.error:
                stats["errors"] += 1
            stats["total_latency_ms"] += (t.end_time - t.start_time) * 1000

        result = []
        for name, s in agent_counts.items():
            result.append({
                "name": name,
                "count": s["count"],
                "errors": s["errors"],
                "avg_latency_ms": round(s["total_latency_ms"] / s["count"], 1),
            })
        result.sort(key=lambda x: x["count"], reverse=True)
        return result


trace_collector = TraceCollector()


def trace_agent(func: Callable):
    @functools.wraps(func)
    async def wrapper(self, user_input: str, intent: str, entities: dict = None):
        trace = trace_collector.start_trace(
            agent_name=self.name if hasattr(self, "name") else "unknown",
            intent=str(intent),
            user_input=user_input,
        )
        try:
            result = await func(self, user_input, intent, entities)
            summary = result.summary if hasattr(result, "summary") else str(result)
            trace_collector.end_trace(trace, response=summary)
            return result
        except Exception as e:
            trace_collector.end_trace(trace, error=str(e))
            raise

    return wrapper
