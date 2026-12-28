import asyncio
import json
import time
import uuid
from enum import Enum
from dataclasses import dataclass, field
from typing import Callable
from loguru import logger
from models.database import database


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    TIMEOUT = "timeout"
    AUTO_APPROVED = "auto_approved"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class ApprovalRequest:
    id: str
    agent: str
    action_type: str
    description: str
    params: dict = field(default_factory=dict)
    risk_level: RiskLevel = RiskLevel.LOW
    status: ApprovalStatus = ApprovalStatus.PENDING
    created_at: float = field(default_factory=time.time)
    resolved_at: float = 0
    resolved_by: str = ""
    resolution_note: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "agent": self.agent,
            "action_type": self.action_type,
            "description": self.description,
            "params": self.params,
            "risk_level": self.risk_level.value,
            "status": self.status.value,
            "created_at": self.created_at,
            "resolved_at": self.resolved_at,
            "resolved_by": self.resolved_by,
            "resolution_note": self.resolution_note,
        }


class ApprovalEngine:

    def __init__(self):
        self._callbacks: dict[str, list[Callable]] = {}
        self._auto_approval_rules = {
            "max_budget_change_pct": 10,
            "max_auto_amount": 50.0,
            "auto_approve_risk": {RiskLevel.LOW},
        }

    def _save_request_to_db(self, request: ApprovalRequest):
        conn = database._get_conn()
        with conn:
            conn.execute(
                """INSERT INTO approval_requests
                   (id, agent, action_type, description, params, risk_level, status, created_at, resolved_at, resolved_by, resolution_note)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    request.id,
                    request.agent,
                    request.action_type,
                    request.description,
                    json.dumps(request.params, ensure_ascii=False),
                    request.risk_level.value,
                    request.status.value,
                    request.created_at,
                    request.resolved_at,
                    request.resolved_by,
                    request.resolution_note,
                ),
            )

    async def request_approval(
        self,
        agent: str,
        action_type: str,
        description: str,
        params: dict = None,
        risk_level: RiskLevel = RiskLevel.LOW,
    ) -> ApprovalRequest:
        request = ApprovalRequest(
            id=f"apr_{uuid.uuid4().hex[:8]}",
            agent=agent,
            action_type=action_type,
            description=description,
            params=params or {},
            risk_level=risk_level,
        )

        if risk_level in self._auto_approval_rules.get("auto_approve_risk", set()):
            request.status = ApprovalStatus.AUTO_APPROVED
            request.resolved_at = time.time()
            request.resolved_by = "auto"
            self._save_request_to_db(request)
            logger.info(f"[Approval] Auto-approved: {request.id} ({description})")
            await self._trigger_callbacks(request.id, "approved")
            return request

        self._save_request_to_db(request)

        logger.info(f"[Approval] Pending: {request.id} ({description}) risk={risk_level.value}")

        try:
            from services.event_bus import event_bus, Events
            await event_bus.publish(
                Events.AGENT_ACTION_LOGGED,
                source="approval_engine",
                data={
                    "type": "approval_needed",
                    "request_id": request.id,
                    "description": description,
                    "risk_level": risk_level.value,
                },
            )
        except Exception as e:
            logger.warning(f"Failed to publish approval event: {e}")

        from services.notify import telegram_notifier
        if risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
            try:
                await telegram_notifier.send_message(
                    f"🚨 <b>需要审批</b>\n\n"
                    f"Agent: {agent}\n操作: {description}\n风险: {risk_level.value}\n\n"
                    f"审批ID: {request.id}"
                )
            except Exception as e:
                logger.warning(f"Failed to send Telegram approval alert: {e}")

        return request

    async def approve(self, request_id: str, reviewer: str = "admin",
                       note: str = "") -> ApprovalRequest:
        return await self._resolve(request_id, reviewer, note, ApprovalStatus.APPROVED)

    async def reject(self, request_id: str, reviewer: str = "admin",
                      note: str = "") -> ApprovalRequest:
        return await self._resolve(request_id, reviewer, note, ApprovalStatus.REJECTED)

    async def _resolve(self, request_id: str, reviewer: str, note: str, status: ApprovalStatus) -> ApprovalRequest:
        conn = database._get_conn()
        with conn:
            changed = conn.execute(
                """UPDATE approval_requests SET status=?, resolved_at=?, resolved_by=?, resolution_note=?
                   WHERE id=? AND status='pending'""", (status.value, time.time(), reviewer, note, request_id),
            ).rowcount
            if not changed:
                raise ValueError("审批已处理或不存在")
            row = database.query_one_dict("SELECT * FROM approval_requests WHERE id = ?", (request_id,))
            request = ApprovalRequest(**{
                **row, "params": json.loads(row["params"] or "{}"), "risk_level": RiskLevel(row["risk_level"]), "status": status,
            })
        await self._trigger_callbacks(request_id, status.value)
        return request

    def get_pending(self) -> list[dict]:
        return database.query_as_dicts(
            """SELECT id, agent, action_type, description, risk_level, created_at, status
               FROM approval_requests WHERE status = 'pending' ORDER BY created_at DESC"""
        )

    def on_resolved(self, request_id: str, callback: Callable):
        if request_id not in self._callbacks:
            self._callbacks[request_id] = []
        self._callbacks[request_id].append(callback)

    async def _trigger_callbacks(self, request_id: str, action: str):
        callbacks = self._callbacks.pop(request_id, [])
        for cb in callbacks:
            try:
                result = cb(action)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as e:
                logger.warning(f"Approval callback failed: {e}")


approval_engine = ApprovalEngine()
