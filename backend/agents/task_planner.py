"""
Task Planner Agent - 任务规划 Agent
- 接收用户自然语言指令
- 分解为可执行子任务（DAG）
- 分配给合适的 Agent 执行
- 支持依赖关系和并行执行
"""

import uuid
import time
import json
import asyncio
from enum import Enum
from typing import Optional
from dataclasses import dataclass, field
from loguru import logger
from agents.base import BaseAgent, AgentResponse, IntentCategory, AgentRegistry
from services.event_bus import event_bus, Message, MessageType
from agents.memory_manager import memory_manager, MemoryType
from utils.llm_client import get_llm_no_stream


class TaskPriority(str, Enum):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


class TaskStatus(str, Enum):
    PENDING = "pending"
    PLANNED = "planned"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    NEEDS_CLARIFICATION = "needs_clarification"


@dataclass
class SubTask:
    """子任务"""
    id: str
    name: str
    description: str
    assigned_agent: str = ""
    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.NORMAL
    dependencies: list[str] = field(default_factory=list)  # 依赖的子任务 ID
    input_data: dict = field(default_factory=dict)
    output_data: dict = field(default_factory=dict)
    error_message: str = ""
    created_at: float = field(default_factory=time.time)
    started_at: float = 0
    completed_at: float = 0
    retry_count: int = 0
    max_retries: int = 3


@dataclass
class TaskPlan:
    """任务计划"""
    id: str
    user_input: str
    summary: str
    subtasks: list[SubTask] = field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.NORMAL
    created_at: float = field(default_factory=time.time)
    started_at: float = 0
    completed_at: float = 0
    context: dict = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)
    
    def get_ready_tasks(self) -> list[SubTask]:
        """获取可以执行的任务（依赖已满足）"""
        ready = []
        for task in self.subtasks:
            if task.status != TaskStatus.PENDING:
                continue
            # 检查依赖
            deps_met = all(
                any(t.id == dep and t.status == TaskStatus.COMPLETED for t in self.subtasks)
                for dep in task.dependencies
            )
            if deps_met or not task.dependencies:
                ready.append(task)
        return ready
    
    def is_complete(self) -> bool:
        """是否所有任务已完成"""
        return all(t.status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED) for t in self.subtasks)
    
    def has_failed(self) -> bool:
        """是否有任务失败且无法重试"""
        return any(
            t.status == TaskStatus.FAILED and t.retry_count >= t.max_retries
            for t in self.subtasks
        )
    
    def has_cycle(self) -> bool:
        visited = set()
        rec_stack = set()
        
        def dfs(task_id):
            visited.add(task_id)
            rec_stack.add(task_id)
            task = next((t for t in self.subtasks if t.id == task_id), None)
            if task:
                for dep in task.dependencies:
                    if dep not in visited:
                        if dfs(dep):
                            return True
                    elif dep in rec_stack:
                        return True
            rec_stack.discard(task_id)
            return False
        
        for task in self.subtasks:
            if task.id not in visited:
                if dfs(task.id):
                    return True
        return False
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_input": self.user_input,
            "summary": self.summary,
            "status": self.status,
            "priority": self.priority,
            "subtasks": [
                {
                    "id": t.id,
                    "name": t.name,
                    "description": t.description,
                    "assigned_agent": t.assigned_agent,
                    "status": t.status,
                    "priority": t.priority,
                    "dependencies": t.dependencies,
                    "output_data": t.output_data,
                    "error_message": t.error_message,
                }
                for t in self.subtasks
            ],
            "created_at": self.created_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "metadata": self.metadata,
        }


# 任务分解 Prompt 模板
TASK_PLANNING_PROMPT = """你是一个专业的任务规划师。请将用户的请求分解为可执行的子任务。

系统可用的 Agent 及其能力：
{agent_capabilities}

当前上下文：
{context}

请按照以下 JSON 格式返回任务计划（不要返回其他内容）：
{{
    "summary": "任务总体描述",
    "subtasks": [
        {{
            "name": "子任务名称",
            "description": "子任务详细描述",
            "assigned_agent": "分配的 Agent 类型",
            "priority": "low|normal|high|urgent",
            "dependencies": ["依赖的子任务索引，从0开始，无依赖则为空数组"],
            "input_data": {{"key": "value"}}
        }}
    ]
}}

用户请求：{user_input}

注意：
1. 依赖索引必须指向 subtasks 数组中的索引
2. 没有依赖的任务 dependencies 设为 []
3. 确保任务分解合理，符合实际执行顺序
4. 只返回 JSON，不要有其他内容
"""


@AgentRegistry.register
class TaskPlannerAgent(BaseAgent):
    """任务规划 Agent"""
    
    def __init__(self):
        self._plans: dict[str, TaskPlan] = {}
        self._agent_capabilities: dict[str, str] = {}
    
    @property
    def name(self) -> str:
        return "task_planner"
    
    @property
    def description(self) -> str:
        return "任务规划 Agent - 接收自然语言指令，分解为可执行子任务"
    
    @property
    def supported_intents(self) -> list[str]:
        return list(IntentCategory.ALL)
    
    def register_agent_capability(self, agent_name: str, capability: str):
        """注册 Agent 能力"""
        self._agent_capabilities[agent_name] = capability
        logger.info(f"[TaskPlanner] Registered agent: {agent_name} - {capability}")
    
    def _format_agent_capabilities(self) -> str:
        """格式化 Agent 能力描述"""
        if not self._agent_capabilities:
            return "暂无可用 Agent"
        return "\n".join(f"- {name}: {cap}" for name, cap in self._agent_capabilities.items())
    
    async def plan_task(self, user_input: str, context: dict = None) -> Optional[TaskPlan]:
        """规划任务"""
        plan_id = str(uuid.uuid4())
        context = context or {}
        
        # 构建 Prompt
        prompt = TASK_PLANNING_PROMPT.format(
            agent_capabilities=self._format_agent_capabilities(),
            context=json.dumps(context, ensure_ascii=False, indent=2),
            user_input=user_input,
        )
        
        logger.info(f"[TaskPlanner] Planning task for: {user_input[:100]}...")
        
        try:
            # 调用 LLM 进行任务分解
            llm = get_llm_no_stream()
            response = await llm.ainvoke(prompt)
            response_text = response.content.strip()
            
            # 解析 JSON
            # 移除可能的 Markdown 代码块
            if response_text.startswith("```"):
                response_text = response_text.split("\n", 1)[-1]
            if response_text.endswith("```"):
                response_text = response_text.rsplit("\n", 1)[0]
            
            plan_data = json.loads(response_text)
            
            # 创建任务计划
            plan = TaskPlan(
                id=plan_id,
                user_input=user_input,
                summary=plan_data.get("summary", ""),
                status=TaskStatus.PLANNED,
                context=context,
            )
            
            # 创建子任务
            for idx, subtask_data in enumerate(plan_data.get("subtasks", [])):
                subtask = SubTask(
                    id=f"{plan_id}:sub_{idx}",
                    name=subtask_data.get("name", ""),
                    description=subtask_data.get("description", ""),
                    assigned_agent=subtask_data.get("assigned_agent", ""),
                    priority=TaskPriority(subtask_data.get("priority", "normal")),
                    dependencies=[
                        f"{plan_id}:sub_{i}" for i in subtask_data.get("dependencies", [])
                    ],
                    input_data=subtask_data.get("input_data", {}),
                )
                plan.subtasks.append(subtask)
            
            # 存储计划
            self._plans[plan_id] = plan
            
            if plan.has_cycle():
                logger.warning(f"[TaskPlanner] Detected cycle in task plan, simplifying")
                for subtask in plan.subtasks:
                    subtask.dependencies = []
            
            # 存储到记忆
            memory_manager.add_memory(
                content=f"Task plan created: {plan.summary}",
                agent_id=self.name,
                memory_type=MemoryType.WORKING,
                metadata={"plan_id": plan_id, "subtask_count": len(plan.subtasks)},
                tags=["task_plan", "planning"],
                importance=0.7,
            )
            
            logger.info(f"[TaskPlanner] Task plan created: {plan_id} with {len(plan.subtasks)} subtasks")
            return plan
            
        except Exception as e:
            logger.error(f"[TaskPlanner] Failed to plan task: {e}")
            
            # 创建简单任务计划（单任务）
            plan = TaskPlan(
                id=plan_id,
                user_input=user_input,
                summary=user_input,
                status=TaskStatus.PLANNED,
                context=context,
            )
            plan.subtasks.append(SubTask(
                id=f"{plan_id}:sub_0",
                name="执行任务",
                description=user_input,
                priority=TaskPriority.NORMAL,
            ))
            self._plans[plan_id] = plan
            return plan
    
    async def execute_plan(self, plan: TaskPlan) -> TaskPlan:
        """执行任务计划"""
        plan.status = TaskStatus.IN_PROGRESS
        plan.started_at = time.time()
        
        logger.info(f"[TaskPlanner] Executing plan: {plan.id}")
        
        # 发布任务开始消息
        await event_bus.publish(
            MessageType.TASK_ASSIGN,
            self.name,
            {
                "content": f"Task plan started: {plan.summary}",
                "task_id": plan.id,
                "plan": plan.to_dict(),
            },
        )
        
        # 循环执行直到完成或失败
        max_iterations = 50  # 防止无限循环
        iteration = 0
        
        while not plan.is_complete() and not plan.has_failed() and iteration < max_iterations:
            iteration += 1
            ready_tasks = plan.get_ready_tasks()
            
            if not ready_tasks:
                await asyncio.sleep(0.5)
                continue
            
            # 并行执行可执行的任务
            tasks = []
            for subtask in ready_tasks:
                tasks.append(self._execute_subtask(plan, subtask))
            
            await asyncio.gather(*tasks, return_exceptions=True)
            
            # 检查进度
            completed = sum(1 for t in plan.subtasks if t.status == TaskStatus.COMPLETED)
            logger.info(f"[TaskPlanner] Plan progress: {completed}/{len(plan.subtasks)}")
        
        # 更新计划状态
        if plan.is_complete():
            plan.status = TaskStatus.COMPLETED
            plan.completed_at = time.time()
            logger.info(f"[TaskPlanner] Plan completed: {plan.id}")
        elif plan.has_failed():
            plan.status = TaskStatus.FAILED
            plan.completed_at = time.time()
            logger.error(f"[TaskPlanner] Plan failed: {plan.id}")
        
        # 存储到记忆
        memory_manager.add_memory(
            content=f"Task plan {plan.status.value}: {plan.summary}",
            agent_id=self.name,
            memory_type=MemoryType.EPISODIC,
            metadata={
                "plan_id": plan.id,
                "status": plan.status.value,
                "duration": plan.completed_at - plan.started_at if plan.completed_at else 0,
            },
            tags=["task_plan", "execution"],
            importance=0.8,
        )
        
        return plan
    
    async def _execute_subtask(self, plan: TaskPlan, subtask: SubTask):
        """执行子任务"""
        subtask.status = TaskStatus.IN_PROGRESS
        subtask.started_at = time.time()
        
        logger.info(f"[TaskPlanner] Executing subtask: {subtask.name} -> {subtask.assigned_agent}")
        
        await event_bus.send(
            subtask.assigned_agent,
            Message(
                msg_type=MessageType.TASK_ASSIGN,
                content=subtask.description,
                task_id=plan.id,
                metadata={
                    "subtask_id": subtask.id,
                    "subtask_name": subtask.name,
                    "input_data": subtask.input_data,
                    "plan_summary": plan.summary,
                },
                requires_response=True,
            ),
        )
        
        try:
            from services.orchestrator import agent_router
            result = await agent_router.route(subtask.description)
            subtask.status = TaskStatus.COMPLETED
            subtask.completed_at = time.time()
            subtask.output_data = result.model_dump() if hasattr(result, 'model_dump') else {"result": str(result)}
        except Exception as e:
            logger.error(f"[TaskPlanner] Subtask execution failed: {e}")
            subtask.status = TaskStatus.FAILED
            subtask.error_message = str(e)
            subtask.retry_count += 1
            if subtask.retry_count < subtask.max_retries:
                subtask.status = TaskStatus.PENDING
        
        await event_bus.publish(
            MessageType.TASK_COMPLETE if subtask.status == TaskStatus.COMPLETED else MessageType.TASK_FAILED,
            subtask.assigned_agent or self.name,
            {
                "content": f"Subtask {subtask.status.value}: {subtask.name}",
                "task_id": plan.id,
                "subtask_id": subtask.id,
                "output_data": subtask.output_data,
                "error_message": subtask.error_message,
            },
        )
    
    def get_plan(self, plan_id: str) -> Optional[TaskPlan]:
        """获取任务计划"""
        return self._plans.get(plan_id)
    
    def get_all_plans(self, limit: int = 20) -> list[dict]:
        """获取所有任务计划"""
        plans = sorted(
            self._plans.values(),
            key=lambda p: p.created_at,
            reverse=True,
        )[:limit]
        return [p.to_dict() for p in plans]
    
    async def update_subtask_status(
        self,
        plan_id: str,
        subtask_id: str,
        status: TaskStatus,
        output_data: dict = None,
        error_message: str = "",
    ):
        """更新子任务状态（由执行 Agent 调用）"""
        plan = self._plans.get(plan_id)
        if not plan:
            logger.warning(f"[TaskPlanner] Plan not found: {plan_id}")
            return
        
        subtask = next((t for t in plan.subtasks if t.id == subtask_id), None)
        if not subtask:
            logger.warning(f"[TaskPlanner] Subtask not found: {subtask_id}")
            return
        
        subtask.status = status
        if output_data:
            subtask.output_data = output_data
        if error_message:
            subtask.error_message = error_message
        
        if status == TaskStatus.COMPLETED:
            subtask.completed_at = time.time()
        elif status == TaskStatus.FAILED:
            subtask.retry_count += 1
            if subtask.retry_count < subtask.max_retries:
                subtask.status = TaskStatus.PENDING
                subtask.error_message = f"{error_message} (will retry {subtask.retry_count}/{subtask.max_retries})"
                logger.info(f"[TaskPlanner] Subtask will retry: {subtask_id} ({subtask.retry_count}/{subtask.max_retries})")
        
        logger.info(f"[TaskPlanner] Subtask status updated: {subtask_id} -> {status.value}")
    
    async def detect_conflicts(self, plan: TaskPlan) -> list[dict]:
        """检测子任务结果间的冲突"""
        summaries = []
        for task in plan.subtasks:
            if task.status == TaskStatus.COMPLETED and task.output_data:
                summaries.append(task.output_data.get("summary", ""))

        if not summaries:
            return []

        conflicts = []
        conflict_prompt = f"""检查以下 Agent 输出是否存在矛盾:

输出列表:
{json.dumps(summaries, ensure_ascii=False)}

如果有矛盾，返回 JSON: {{"has_conflict": true, "description": "..."}}
如果没有，返回: {{"has_conflict": false}}"""

        try:
            llm = get_llm_no_stream()
            response = await llm.ainvoke(conflict_prompt)
            content = response.content.strip()
            start = content.find("{")
            end = content.rfind("}") + 1
            if start != -1 and end > start:
                result = json.loads(content[start:end])
                if result.get("has_conflict"):
                    conflicts.append({"rule": "LLM detected", "description": result.get("description", "")})
        except Exception:
            pass

        return conflicts

    async def resolve_conflicts(self, plan: TaskPlan, conflicts: list[dict]):
        """解决子任务结果间的冲突"""
        for conflict in conflicts:
            logger.info(f"[TaskPlanner] Resolving conflict: {conflict.get('description', '')}")

    async def aggregate(self, plan: TaskPlan, user_input: str) -> str:
        """聚合子任务结果为最终回复"""
        results_text = ""
        for task in plan.subtasks:
            status = "✓" if task.status == TaskStatus.COMPLETED else "✗"
            summary = task.output_data.get("summary", task.error_message or "N/A") if task.output_data else task.error_message or "N/A"
            results_text += f"\n[{status}] {task.assigned_agent}: {summary}"[:500]

        if len(plan.subtasks) == 1 and plan.subtasks[0].status == TaskStatus.COMPLETED:
            return plan.subtasks[0].output_data.get("summary", "处理完成。") if plan.subtasks[0].output_data else "处理完成。"

        aggregation_prompt = f"""基于以下子任务执行结果，生成一个综合性的最终回复。

用户原始问题: {user_input}

各 Agent 执行结果:
{results_text}

请将所有结果整合为清晰、结构化、可操作的综合回复。保持专业、中文表达。"""

        try:
            llm = get_llm_no_stream()
            response = await llm.ainvoke(aggregation_prompt)
            return response.content or "整合完成。"
        except Exception as e:
            logger.error(f"[TaskPlanner] Aggregation failed: {e}")
            return "\n\n".join(
                t.output_data.get("summary", "") if t.output_data else ""
                for t in plan.subtasks if t.status == TaskStatus.COMPLETED
            )

    async def execute(self, user_input: str, intent: str, entities: dict = None) -> AgentResponse:
        """执行任务规划"""
        context = entities or {}
        
        plan = await self.plan_task(user_input, context)
        
        if not plan:
            return AgentResponse(
                agent=self.name,
                intent=intent,
                summary="任务规划失败",
                requires_followup=True,
            )
        
        return AgentResponse(
            agent=self.name,
            intent=intent,
            summary=f"任务计划已创建: {plan.summary} ({len(plan.subtasks)}个子任务)",
            data={"plan": plan.to_dict()},
            suggestions=["执行此计划", "修改计划", "取消"],
        )
    
    def get_stats(self) -> dict:
        """获取统计信息"""
        total = len(self._plans)
        by_status = {}
        for plan in self._plans.values():
            status = plan.status.value
            by_status[status] = by_status.get(status, 0) + 1
        
        total_subtasks = sum(len(p.subtasks) for p in self._plans.values())
        completed_subtasks = sum(
            sum(1 for t in p.subtasks if t.status == TaskStatus.COMPLETED)
            for p in self._plans.values()
        )
        
        return {
            "total_plans": total,
            "by_status": by_status,
            "total_subtasks": total_subtasks,
            "completed_subtasks": completed_subtasks,
            "completion_rate": round(completed_subtasks / total_subtasks * 100, 1) if total_subtasks > 0 else 0,
        }


# 全局实例
task_planner = TaskPlannerAgent()
