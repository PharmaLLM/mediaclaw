import asyncio
import time
from typing import Any
from loguru import logger

from agents.memory_manager import memory_manager
from services.event_bus import event_bus
from agents.task_planner import task_planner
from agents.self_correction import self_correction_engine


class SharedBlackboard:
    """共享黑板：Agent 之间共享状态和数据"""

    def __init__(self):
        self._facts: dict[str, Any] = {}
        self._artifacts: dict[str, Any] = {}
        self._decision_log: list[dict] = []
        self._context: dict[str, Any] = {}
        self._lock = asyncio.Lock()

    async def write_fact(self, key: str, value: Any, source: str):
        async with self._lock:
            self._facts[key] = value
            self._decision_log.append({
                "action": "write_fact",
                "key": key,
                "source": source,
                "timestamp": time.time(),
            })
            logger.debug(f"[Blackboard] {source} wrote fact: {key}")

    async def write_artifact(self, key: str, value: Any, source: str):
        async with self._lock:
            self._artifacts[key] = value
            logger.debug(f"[Blackboard] {source} wrote artifact: {key}")

    async def write_context(self, key: str, value: Any):
        async with self._lock:
            self._context[key] = value

    def read_fact(self, key: str) -> Any:
        return self._facts.get(key)

    def get_all_facts(self) -> dict:
        return dict(self._facts)

    def get_context_snapshot(self) -> dict:
        return {
            "facts": dict(self._facts),
            "artifacts": dict(self._artifacts),
            "context": dict(self._context),
        }

    def get_decision_log(self, limit: int = 20) -> list[dict]:
        return self._decision_log[-limit:]


def get_system_status() -> dict:
    return {
        "memory_stats": memory_manager.get_stats(),
        "message_stats": event_bus.get_stats(),
        "task_planner_stats": task_planner.get_stats(),
        "self_correction_stats": self_correction_engine.get_stats(),
    }


blackboard = SharedBlackboard()
