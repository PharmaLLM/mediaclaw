import asyncio
import time
import uuid
import json
from enum import Enum
from typing import Any, Callable
from dataclasses import dataclass, field
from services.condition_evaluator import condition_evaluator
from loguru import logger


class WorkflowStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    WAITING_APPROVAL = "waiting_approval"


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class WorkflowDefinition:
    id: str
    name: str
    description: str
    trigger: str
    steps: list[dict] = field(default_factory=list)
    version: str = "1.0"
    metadata: dict = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict) -> "WorkflowDefinition":
        return cls(
            id=data.get("id", ""),
            name=data.get("name", ""),
            description=data.get("description", ""),
            trigger=data.get("trigger", ""),
            steps=data.get("steps", []),
            version=data.get("version", "1.0"),
            metadata=data.get("metadata", {}),
        )


@dataclass
class WorkflowStep:
    id: str
    name: str
    agent: str
    action: str
    params: dict = field(default_factory=dict)
    condition: dict = field(default_factory=dict)
    timeout: int = 300
    on_success: list[str] = field(default_factory=list)
    on_failure: list[str] = field(default_factory=list)
    parallel_group: str = ""
    compensation_action: str = ""
    requires_approval: bool = False
    status: StepStatus = StepStatus.PENDING
    result: dict = field(default_factory=dict)
    started_at: float = 0
    completed_at: float = 0
    error: str = ""


@dataclass
class WorkflowExecution:
    id: str
    name: str
    description: str
    trigger: str
    status: WorkflowStatus = WorkflowStatus.PENDING
    steps: list[WorkflowStep] = field(default_factory=list)
    context: dict = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    started_at: float = 0
    completed_at: float = 0
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "trigger": self.trigger,
            "status": self.status.value,
            "steps": [
                {
                    "id": s.id,
                    "name": s.name,
                    "agent": s.agent,
                    "action": s.action,
                    "status": s.status.value,
                    "result": s.result,
                    "error": s.error,
                }
                for s in self.steps
            ],
            "context": self.context,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
        }


WORKFLOW_DEFINITIONS = {
    "negative_comment_handling": {
        "name": "差评处理自动化",
        "description": "负面评论自动处理流程：分析→回复建议→库存检查→趋势监控",
        "trigger": "event:comment_negative",
        "steps": [
            {
                "id": "analyze_comment",
                "name": "评论情感分析",
                "agent": "customer_service",
                "action": "analyze_sentiment",
                "on_success": ["generate_reply"],
            },
            {
                "id": "generate_reply",
                "name": "生成回复建议",
                "agent": "customer_service",
                "action": "generate_reply",
                "on_success": ["check_product_trend"],
            },
            {
                "id": "check_product_trend",
                "name": "检查产品趋势",
                "agent": "product_analysis",
                "action": "analyze_trend",
                "condition": {"field": "context.negative_count", "op": "gt", "value": 3},
                "on_success": ["check_inventory"],
            },
            {
                "id": "check_inventory",
                "name": "检查库存状态",
                "agent": "supply_chain",
                "action": "check_inventory",
                "condition": {"field": "context.trend", "op": "eq", "value": "declining"},
            },
        ],
    },
    "ad_optimization_cycle": {
        "name": "广告优化循环",
        "description": "自动监控广告表现，低ROAS广告自动优化",
        "trigger": "event:ad_performance_drop",
        "steps": [
            {
                "id": "scan_ads",
                "name": "扫描广告表现",
                "agent": "ad_optimizer",
                "action": "scan_performance",
                "on_success": ["identify_low_roas"],
            },
            {   "id": "identify_low_roas",
                "name": "识别低ROAS广告",
                "agent": "ad_optimizer",
                "action": "identify_low_performers",
                "condition": {"field": "context.acos", "op": "gt", "value": 30},
                "on_success": ["optimize_keywords"],
            },
            {
                "id": "optimize_keywords",
                "name": "优化关键词",
                "agent": "ad_optimizer",
                "action": "optimize_keywords",
                "on_success": ["adjust_budget"],
            },
            {
                "id": "adjust_budget",
                "name": "调整预算",
                "agent": "ad_optimizer",
                "action": "adjust_budget",
                "condition": {"field": "context.roas", "op": "lt", "value": 1.5},
            },
        ],
    },
    "low_stock_reorder": {
        "name": "低库存自动补货",
        "description": "库存低于安全线时自动创建补货单",
        "trigger": "event:stock_low",
        "steps": [
            {
                "id": "check_stock",
                "name": "检查库存",
                "agent": "supply_chain",
                "action": "check_inventory",
                "on_success": ["predict_demand"],
            },
            {
                "id": "predict_demand",
                "name": "预测需求",
                "agent": "supply_chain",
                "action": "forecast_demand",
                "on_success": ["create_reorder"],
            },
            {
                "id": "create_reorder",
                "name": "创建补货单",
                "agent": "supply_chain",
                "action": "create_purchase_order",
                "condition": {"field": "context.days_remaining", "op": "lt", "value": 7},
            },
        ],
    },
}


class WorkflowEngine:

    def __init__(self):
        self._executions: dict[str, WorkflowExecution] = {}
        self._action_handlers: dict[str, Callable] = {}
        self._max_history = 200
        self._db = None
        self._workflow_definitions: dict[str, WorkflowDefinition] = {}
        self._load_builtin_workflows()

    def _get_db(self):
        if self._db is None:
            from models.database import DatabaseManager
            self._db = DatabaseManager()
        return self._db

    def _persist_execution(self, execution: WorkflowExecution):
        try:
            conn = self._get_db()._get_conn()
            conn.execute(
                """INSERT OR REPLACE INTO workflow_executions
                   (id, name, description, trigger, status, steps_json, context_json, error, created_at, started_at, completed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    execution.id,
                    execution.name,
                    execution.description,
                    execution.trigger,
                    execution.status.value,
                    json.dumps([{"id": s.id, "name": s.name, "agent": s.agent, "action": s.action, "status": s.status.value, "result": s.result, "error": s.error} for s in execution.steps]),
                    json.dumps(execution.context),
                    execution.error,
                    execution.created_at,
                    execution.started_at,
                    execution.completed_at,
                )
            )
            conn.commit()
        except Exception as e:
            logger.warning(f"Failed to persist workflow execution: {e}")

    def _load_executions_from_db(self):
        try:
            conn = self._get_db()._get_conn()
            cursor = conn.execute("SELECT id, name, description, trigger, status, steps_json, context_json, error, created_at, started_at, completed_at FROM workflow_executions ORDER BY created_at DESC LIMIT ?", (self._max_history,))
            for row in cursor.fetchall():
                eid, name, desc, trigger, status, steps_json, ctx_json, error, created_at, started_at, completed_at = row
                steps = [
                    WorkflowStep(
                        id=s.get("id", ""),
                        name=s.get("name", ""),
                        agent=s.get("agent", ""),
                        action=s.get("action", ""),
                        status=StepStatus(s.get("status", "pending")),
                        result=s.get("result", {}),
                        error=s.get("error", ""),
                    )
                    for s in json.loads(steps_json)
                ]
                execution = WorkflowExecution(
                    id=eid, name=name, description=desc, trigger=trigger,
                    status=WorkflowStatus(status), steps=steps,
                    context=json.loads(ctx_json), error=error or "",
                    created_at=created_at, started_at=started_at, completed_at=completed_at,
                )
                self._executions[eid] = execution
            logger.info(f"Loaded {len(self._executions)} workflow executions from database")
        except Exception as e:
            logger.warning(f"Failed to load workflow executions from database: {e}")

    def _load_builtin_workflows(self):
        for wf_id, wf_data in WORKFLOW_DEFINITIONS.items():
            definition = WorkflowDefinition(
                id=wf_id,
                name=wf_data.get("name", ""),
                description=wf_data.get("description", ""),
                trigger=wf_data.get("trigger", ""),
                steps=wf_data.get("steps", []),
            )
            self._workflow_definitions[wf_id] = definition

    def register_workflow(self, definition: WorkflowDefinition | dict):
        if isinstance(definition, dict):
            definition = WorkflowDefinition.from_dict(definition)
        self._workflow_definitions[definition.id] = definition
        logger.info(f"Registered workflow definition: {definition.id}")

    def remove_workflow(self, workflow_id: str) -> bool:
        if workflow_id in self._workflow_definitions:
            del self._workflow_definitions[workflow_id]
            return True
        return False

    def register_action(self, action_name: str, handler: Callable):
        self._action_handlers[action_name] = handler
        logger.debug(f"Registered action handler: {action_name}")

    async def execute_workflow(self, workflow_id: str, trigger: str = "manual",
                                context: dict | None = None) -> WorkflowExecution:
        definition = self._workflow_definitions.get(workflow_id)
        if not definition:
            raise ValueError(f"工作流 {workflow_id} 不存在")

        execution_id = f"wf_{uuid.uuid4().hex[:8]}"
        def _normalize_condition(cond):
            if isinstance(cond, str) and cond:
                return {"field": "context._legacy", "op": "eq", "value": cond}
            return cond if isinstance(cond, dict) else {}

        steps = [
            WorkflowStep(
                id=s["id"],
                name=s["name"],
                agent=s["agent"],
                action=s["action"],
                params=s.get("params", {}),
                condition=_normalize_condition(s.get("condition")),
                on_success=s.get("on_success", []),
                on_failure=s.get("on_failure", []),
                parallel_group=s.get("parallel_group", ""),
                compensation_action=s.get("compensation_action", ""),
                requires_approval=s.get("requires_approval", False),
            )
            for s in definition.steps
        ]

        execution = WorkflowExecution(
            id=execution_id,
            name=definition.name,
            description=definition.description,
            trigger=trigger,
            status=WorkflowStatus.RUNNING,
            steps=steps,
            context=context or {},
        )

        self._executions[execution_id] = execution
        execution.started_at = time.time()
        self._persist_execution(execution)

        from services.event_bus import event_bus, Events
        await event_bus.publish(
            event_type=Events.WORKFLOW_STARTED,
            source="workflow_engine",
            data={"workflow_id": workflow_id, "execution_id": execution_id},
        )

        logger.info(f"[Workflow] Started: {definition.name} (id={execution_id})")

        try:
            first_step_id = steps[0].id if steps else None
            if first_step_id:
                await self._execute_steps(execution, steps, first_step_id)

            if execution.status == WorkflowStatus.WAITING_APPROVAL:
                self._persist_execution(execution)
                return execution

            execution.status = WorkflowStatus.COMPLETED
            execution.completed_at = time.time()
            self._persist_execution(execution)

            await event_bus.publish(
                event_type=Events.WORKFLOW_COMPLETED,
                source="workflow_engine",
                data={"workflow_id": workflow_id, "execution_id": execution_id},
            )
        except Exception as e:
            execution.status = WorkflowStatus.FAILED
            execution.error = str(e)
            execution.completed_at = time.time()
            self._persist_execution(execution)

            await event_bus.publish(
                event_type=Events.WORKFLOW_FAILED,
                source="workflow_engine",
                data={"workflow_id": workflow_id, "execution_id": execution_id, "error": str(e)},
            )

            logger.error(f"[Workflow] Failed: {execution_id} - {e}")

        return execution

    async def _execute_steps(self, execution: WorkflowExecution, steps: list[WorkflowStep],
                              current_step_id: str):
        step = next((s for s in steps if s.id == current_step_id), None)
        if not step:
            return

        if step.parallel_group:
            parallel_steps = [s for s in steps if s.parallel_group == step.parallel_group]
            if any(s.status != StepStatus.PENDING for s in parallel_steps):
                return
            await self._execute_parallel_steps(execution, parallel_steps, steps)
            for completed_step in parallel_steps:
                if completed_step.status == StepStatus.COMPLETED:
                    for next_id in completed_step.on_success:
                        if execution.status == WorkflowStatus.WAITING_APPROVAL:
                            return
                        await self._execute_steps(execution, steps, next_id)
            return

        await self._execute_single_step(execution, step, steps)

    async def _execute_parallel_steps(self, execution: WorkflowExecution, steps: list[WorkflowStep],
                                       all_steps: list[WorkflowStep]):
        await asyncio.gather(
            *[self._execute_single_step(execution, step, all_steps) for step in steps],
            return_exceptions=True,
        )

    async def _execute_single_step(self, execution: WorkflowExecution, step: WorkflowStep,
                                    steps: list[WorkflowStep]):
        step.status = StepStatus.RUNNING
        step.started_at = time.time()

        if step.condition:
            try:
                result = condition_evaluator.evaluate(step.condition, execution.context)
                if not result:
                    step.status = StepStatus.SKIPPED
                    step.completed_at = time.time()
                    self._persist_execution(execution)
                    logger.info(f"[Workflow] Step skipped (condition not met): {step.id}")
                    return
            except Exception as e:
                logger.warning(f"[Workflow] Condition eval failed: {step.id} - {e}")
                step.status = StepStatus.SKIPPED
                step.completed_at = time.time()
                self._persist_execution(execution)
                return

        if step.requires_approval:
            execution.status = WorkflowStatus.WAITING_APPROVAL
            self._persist_execution(execution)
            from services.event_bus import event_bus, Events
            await event_bus.publish(
                event_type=Events.WORKFLOW_ACTION_PENDING,
                source="workflow_engine",
                data={"execution_id": execution.id, "step_id": step.id},
            )
            return

        handler = self._action_handlers.get(step.action)
        if handler:
            try:
                if asyncio.iscoroutinefunction(handler):
                    result = await handler(step.params, execution.context)
                else:
                    result = handler(step.params, execution.context)
                step.result = result or {}
                execution.context.update(result or {})
                step.status = StepStatus.COMPLETED
            except Exception as e:
                step.status = StepStatus.FAILED
                step.error = str(e)
                logger.error(f"[Workflow] Step failed: {step.id} - {e}")
                self._persist_execution(execution)
                if step.compensation_action:
                    await self._execute_compensation(step, execution)
                for next_id in step.on_failure:
                    await self._execute_steps(execution, steps, next_id)
                return
        else:
            step.status = StepStatus.SKIPPED
            step.result = {"note": "No handler registered"}

        step.completed_at = time.time()
        self._persist_execution(execution)

        for next_id in step.on_success:
            if execution.status == WorkflowStatus.WAITING_APPROVAL:
                break
            await self._execute_steps(execution, steps, next_id)

    async def _execute_compensation(self, failed_step: WorkflowStep, execution: WorkflowExecution):
        handler = self._action_handlers.get(failed_step.compensation_action)
        if handler:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(failed_step.params, execution.context)
                else:
                    handler(failed_step.params, execution.context)
                logger.info(f"[Workflow] Compensation succeeded for step {failed_step.id}: {failed_step.compensation_action}")
            except Exception as e:
                logger.error(f"[Workflow] Compensation failed for step {failed_step.id}: {e}")
        else:
            logger.warning(f"[Workflow] No handler for compensation action: {failed_step.compensation_action}")

    async def approve_step(self, execution_id: str, step_id: str, approved: bool,
                           comment: str = "") -> WorkflowExecution | None:
        execution = self._executions.get(execution_id)
        if not execution:
            return None

        step = next((s for s in execution.steps if s.id == step_id), None)
        if not step:
            return None

        if execution.status != WorkflowStatus.WAITING_APPROVAL:
            logger.warning(f"[Workflow] Cannot approve step {step_id}: execution status is {execution.status.value}")
            return None

        if step.status != StepStatus.RUNNING:
            logger.warning(f"[Workflow] Cannot approve step {step_id}: step status is {step.status.value}")
            return None

        if not approved:
            step.status = StepStatus.FAILED
            step.error = f"Approval rejected: {comment}"
            execution.status = WorkflowStatus.FAILED
            self._persist_execution(execution)
            return execution

        step.status = StepStatus.COMPLETED
        step.result = {"approved": True, "comment": comment}
        execution.status = WorkflowStatus.RUNNING
        self._persist_execution(execution)

        for next_id in step.on_success:
            await self._execute_steps(execution, execution.steps, next_id)

        all_done = all(
            s.status in (StepStatus.COMPLETED, StepStatus.SKIPPED)
            for s in execution.steps
        )
        if all_done:
            execution.status = WorkflowStatus.COMPLETED
            execution.completed_at = time.time()
            self._persist_execution(execution)

        return execution

    def get_execution(self, execution_id: str) -> WorkflowExecution | None:
        return self._executions.get(execution_id)

    def get_executions(self, status: str | None = None, limit: int = 50) -> list[dict]:
        executions = list(self._executions.values())
        if status:
            executions = [e for e in executions if e.status.value == status]
        executions.sort(key=lambda e: e.created_at, reverse=True)
        return [e.to_dict() for e in executions[:limit]]

    def get_workflow_definitions(self) -> list[dict]:
        return [
            {
                "id": defn.id,
                "name": defn.name,
                "description": defn.description,
                "trigger": defn.trigger,
                "version": defn.version,
                "step_count": len(defn.steps),
            }
            for defn in self._workflow_definitions.values()
        ]


workflow_engine = WorkflowEngine()
