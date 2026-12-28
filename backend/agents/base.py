from abc import ABC, abstractmethod
from enum import Enum
from typing import Optional
from dataclasses import dataclass, field
import json
import time
import uuid

from pydantic import BaseModel
from loguru import logger

from agents.reasoning_schema import ReasoningStep, StructuredReasoning, build_reasoning_prompt_suffix
from agents.capability import CapabilityDeclaration, get_capability, check_capability_boundary
from services.trace_recorder import TraceRecorder, AgentTraceRecord


class AgentAction(BaseModel):
    type: str
    params: dict = {}
    description: str = ""
    requires_confirmation: bool = False


class AgentResponse(BaseModel):
    agent: str
    intent: str
    summary: str
    actions: list[AgentAction] = []
    data: dict = {}
    suggestions: list[str] = []
    requires_followup: bool = False
    reasoning: dict = {}
    trace_id: str = ""


class IntentCategory:
    PATIENT_ANALYSIS = "patient_analysis"
    CONTENT_OPTIMIZATION = "content_optimization"
    COMPETITOR_ANALYSIS = "competitor_analysis"
    PHARMACY_OPERATION = "pharmacy_operation"
    CONTENT_CREATION = "content_creation"
    HOOK_GENERATION = "hook_generation"
    COMPLIANCE_REVIEW = "compliance_review"
    DOCTOR_OUTREACH = "doctor_outreach"
    DASHBOARD = "dashboard"
    GENERAL = "general"

    ALL = [
        PATIENT_ANALYSIS,
        CONTENT_OPTIMIZATION,
        COMPETITOR_ANALYSIS,
        PHARMACY_OPERATION,
        CONTENT_CREATION,
        HOOK_GENERATION,
        COMPLIANCE_REVIEW,
        DOCTOR_OUTREACH,
        DASHBOARD,
        GENERAL,
    ]


@dataclass
class AgentCapability:
    name: str
    description: str
    input_schema: dict = field(default_factory=dict)
    output_schema: dict = field(default_factory=dict)
    required_context: list[str] = field(default_factory=list)
    confidence_threshold: float = 0.5
    examples: list[dict] = field(default_factory=list)


class ResultStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    NEEDS_APPROVAL = "needs_approval"


@dataclass
class AgentContext:
    working: list[dict] = field(default_factory=list)
    episodes: list[dict] = field(default_factory=list)
    knowledge: list[dict] = field(default_factory=list)
    procedures: list[dict] = field(default_factory=list)
    blackboard: dict = field(default_factory=dict)


@dataclass
class AgentTask:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_input: str = ""
    intent: str = ""
    entities: dict = field(default_factory=dict)
    context: AgentContext = field(default_factory=AgentContext)
    priority: str = "normal"
    parent_task_id: str | None = None
    deadline: float | None = None


@dataclass
class ToolCall:
    tool_name: str
    args: dict
    result_preview: str
    latency_ms: float = 0


@dataclass
class AgentResult:
    task_id: str
    agent_name: str
    status: ResultStatus = ResultStatus.SUCCESS
    output: str = ""
    data: dict = field(default_factory=dict)
    confidence: float = 0.0
    tools_used: list[ToolCall] = field(default_factory=list)
    artifacts: dict = field(default_factory=dict)
    follow_up_actions: list[AgentAction] = field(default_factory=list)
    compliance_check: dict | None = None

    def to_agent_response(self, intent: str = "") -> AgentResponse:
        actions = self.follow_up_actions
        return AgentResponse(
            agent=self.agent_name,
            intent=intent,
            summary=self.output,
            actions=actions,
            data=self.data,
            suggestions=[],
            requires_followup=self.status == ResultStatus.NEEDS_APPROVAL,
        )


_trace_recorder: TraceRecorder | None = None


def get_trace_recorder() -> TraceRecorder:
    global _trace_recorder
    if _trace_recorder is None:
        try:
            from models.database import database
            _trace_recorder = TraceRecorder(database._get_conn())
        except Exception:
            _trace_recorder = TraceRecorder()
    return _trace_recorder


class BaseAgent(ABC):
    """统一 Agent 抽象基类 — 支持 Perceive-Reason-Act 生命周期 + Skill 集成 + 结构化推理 + Trace 记录"""

    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        ...

    @property
    def version(self) -> str:
        return "1.0.0"

    @property
    def skills(self) -> list[str]:
        """Agent 关联的 Skill 名称列表"""
        return []

    @property
    def capabilities(self) -> list[AgentCapability]:
        return []

    @property
    def supported_intents(self) -> list[str]:
        if self.capabilities:
            return [c.name for c in self.capabilities]
        return []

    @property
    def capability_declaration(self) -> CapabilityDeclaration:
        return get_capability(self.name) or CapabilityDeclaration()

    def can_handle(self, intent: str) -> bool:
        return intent in self.supported_intents

    async def initialize(self):
        pass

    async def shutdown(self):
        pass

    @abstractmethod
    async def execute(self, user_input: str, intent: str, entities: dict = None) -> AgentResponse:
        ...

    def _format_memory_context(self, task: AgentTask) -> str:
        """通用记忆上下文格式化（提升到基类，消除子类重复代码）"""
        parts = []
        if task.context.working:
            parts.append("工作记忆: " + "; ".join(
                m.get("content", "")[:100] for m in task.context.working[:3]
            ))
        if task.context.episodes:
            parts.append("历史案例: " + "; ".join(
                m.get("content", "")[:100] for m in task.context.episodes[:2]
            ))
        if task.context.knowledge:
            parts.append("知识记忆: " + "; ".join(
                m.get("content", "")[:100] for m in task.context.knowledge[:2]
            ))
        if task.context.procedures:
            parts.append("行为策略: " + "; ".join(
                str(m)[:100] for m in task.context.procedures[:2]
            ))
        return "\n".join(parts) if parts else "暂无相关记忆"

    def _load_skill_prompt(self, skill_name: str) -> str | None:
        """从 SkillLoader L2 层加载 Skill 指令作为 Prompt"""
        try:
            from services.skill_loader import skill_loader
            content = skill_loader.activate_skill(skill_name)
            return content.body if content else None
        except Exception as e:
            logger.warning(f"Failed to load skill prompt '{skill_name}': {e}")
            return None

    def _load_skill_resource(self, skill_name: str, resource_path: str) -> str | None:
        """从 SkillLoader L3 层按需加载参考资源"""
        try:
            from services.skill_loader import skill_loader
            resource = skill_loader.load_resource(skill_name, resource_path)
            return resource.content if resource else None
        except Exception as e:
            logger.warning(f"Failed to load skill resource '{skill_name}/{resource_path}': {e}")
            return None

    def _build_prompt(self, skill_name: str, context_vars: dict) -> str:
        """构建完整 Prompt（Skill 指令 + 上下文变量插值）"""
        skill_body = self._load_skill_prompt(skill_name)
        if skill_body:
            try:
                return skill_body.format(**context_vars)
            except (KeyError, IndexError):
                return skill_body
        return context_vars.get("fallback_prompt", "")

    def _select_skill(self, intent: str) -> str:
        """根据意图选择对应的 Skill（子类可覆盖）"""
        return self.skills[0] if self.skills else ""

    async def perceive(self, task: AgentTask) -> dict:
        return {
            "user_input": task.user_input,
            "intent": task.intent,
            "entities": task.entities,
            "context": {
                "working": task.context.working,
                "episodes": task.context.episodes,
                "knowledge": task.context.knowledge,
                "procedures": task.context.procedures,
                "blackboard": task.context.blackboard,
            },
        }

    async def reason(self, perception: dict) -> dict:
        return {"action": "execute", "perception": perception}

    async def act(self, plan: dict) -> AgentResponse:
        perception = plan.get("perception", {})
        return await self.execute(
            perception.get("user_input", ""),
            perception.get("intent", ""),
            perception.get("entities"),
        )

    async def execute_with_lifecycle(self, task: AgentTask) -> AgentResponse:
        trace = AgentTraceRecord(agent_name=self.name, task_input=task.user_input, intent=task.intent)
        start_time = time.time()

        try:
            boundary = check_capability_boundary(self.name, task.intent, task.user_input)
            if not boundary["within_boundary"] and boundary.get("handoff_target"):
                logger.info(f"[BaseAgent] {self.name} boundary check: {boundary['reason']}")
                handoff_agent_name = boundary["handoff_target"]
                handoff_cls = AgentRegistry.get(handoff_agent_name)
                if handoff_cls:
                    try:
                        handoff_instance = handoff_cls()
                        handoff_response = await handoff_instance.execute_with_lifecycle(task)
                        handoff_response.data["handoff_from"] = self.name
                        handoff_response.data["handoff_reason"] = boundary["reason"]
                        return handoff_response
                    except Exception as e:
                        logger.warning(f"[BaseAgent] Handoff to {handoff_agent_name} failed: {e}")

            perception = await self.perceive(task)
            trace.perceive_result = perception

            plan = await self.reason(perception)
            reasoning_data = plan.get("reasoning")
            if reasoning_data:
                if isinstance(reasoning_data, StructuredReasoning):
                    trace.reasoning_steps = reasoning_data.to_dict().get("steps", [])
                elif isinstance(reasoning_data, dict):
                    trace.reasoning_steps = reasoning_data.get("steps", [])

            response = await self.act(plan)
            trace.act_result = {"summary": response.summary, "data_keys": list(response.data.keys())}

            if reasoning_data:
                if isinstance(reasoning_data, StructuredReasoning):
                    response.reasoning = reasoning_data.to_dict()
                elif isinstance(reasoning_data, dict):
                    response.reasoning = reasoning_data

            trace_id = trace.trace_id
            response.trace_id = trace_id

            reflection = await self.reflect(response, task)
            trace.reflect_score = reflection

            await self.learn(reflection)

            return response

        except Exception as e:
            trace.status = "error"
            trace.error_message = str(e)
            logger.error(f"[BaseAgent] {self.name} lifecycle error: {e}")
            return AgentResponse(
                agent=self.name,
                intent=task.intent,
                summary=f"执行过程中遇到错误: {str(e)}",
            )
        finally:
            trace.total_latency_ms = int((time.time() - start_time) * 1000)
            try:
                get_trace_recorder().record(trace)
            except Exception:
                pass

    async def reflect(self, result: AgentResponse, task: AgentTask) -> dict:
        return {
            "agent": self.name,
            "success": not result.requires_followup,
            "intent": task.intent,
            "output_length": len(result.summary) if result.summary else 0,
        }

    async def learn(self, reflection: dict) -> None:
        if reflection.get("success"):
            try:
                from agents.memory_manager import memory_manager, MemoryType
                memory_manager.add_memory(
                    content=f"Successful pattern for {reflection.get('intent', '')}: {reflection}",
                    agent_id=self.name,
                    memory_type=MemoryType.LONG_TERM,
                    tags=["procedural", "learned_pattern"],
                    importance=0.6,
                )
            except Exception:
                pass

    def get_suggestions(self, context: dict = None) -> list[str]:
        return []


class ToolCapableBaseAgent(BaseAgent):
    """具备 Tool Calling 能力的 Agent 基类 — 支持动态迭代轮次与早停"""

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        ...

    def get_default_tools(self) -> list:
        return []

    def _compute_max_iterations(self, task_complexity: str = "moderate") -> int:
        mapping = {"simple": 1, "moderate": 3, "complex": 5}
        return mapping.get(task_complexity, 3)

    def _assess_complexity(self, user_input: str) -> str:
        complex_indicators = ["分析", "对比", "优化", "策略", "规划", "综合", "评估", "多平台", "批量"]
        simple_indicators = ["查询", "查看", "多少", "是否", "有没有", "列表"]

        complex_count = sum(1 for ind in complex_indicators if ind in user_input)
        simple_count = sum(1 for ind in simple_indicators if ind in user_input)

        if complex_count > simple_count and complex_count >= 2:
            return "complex"
        if simple_count > complex_count and simple_count >= 1:
            return "simple"
        return "moderate"

    async def execute_with_tools(
        self, user_input: str, intent: str, entities: dict = None
    ) -> AgentResponse:
        from utils.llm_client import get_llm_no_stream
        from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage

        llm = get_llm_no_stream()
        tools = self.get_default_tools()
        tool_calls_map = {}
        agent_name = self.name
        response_content = ""
        trace_tool_calls = []

        if not tools:
            response = await self.execute(user_input, intent, entities)
            return response

        try:
            llm_with_tools = llm.bind_tools(tools)

            messages = [
                SystemMessage(content=self.system_prompt),
                HumanMessage(content=user_input),
            ]

            task_complexity = self._assess_complexity(user_input)
            max_rounds = self._compute_max_iterations(task_complexity)
            no_tool_count = 0
            total_tokens = 0

            for round_idx in range(max_rounds):
                response = await llm_with_tools.ainvoke(messages)

                if not response.tool_calls:
                    response_content = response.content or response_content
                    no_tool_count += 1
                    if no_tool_count >= 2:
                        break
                    continue
                else:
                    no_tool_count = 0

                for tc in response.tool_calls:
                    tool_name = tc["name"]
                    tool_args = tc["args"]
                    tool_id = tc["id"]
                    tool_start = time.time()
                    try:
                        result = await self._execute_named_tool(tool_name, tool_args)
                    except Exception as e:
                        result = json.dumps({"error": str(e)})
                    tool_latency = int((time.time() - tool_start) * 1000)
                    tool_calls_map[tool_name] = {"args": tool_args, "result_preview": str(result)[:200]}
                    trace_tool_calls.append({
                        "tool_name": tool_name,
                        "args": tool_args,
                        "result_preview": str(result)[:200],
                        "latency_ms": tool_latency,
                    })
                    messages.append(ToolMessage(content=str(result), tool_call_id=tool_id))

            if not response_content:
                response_content = response.content if hasattr(response, "content") and response.content else "分析完成。"

        except Exception as e:
            logger.error(f"Tool calling failed for {agent_name}: {e}")
            response_content = f"执行过程中遇到错误: {str(e)}"

        return AgentResponse(
            agent=agent_name,
            intent=intent,
            summary=response_content,
            data={"tools_used": tool_calls_map, "task_complexity": task_complexity, "tool_rounds": round_idx + 1 if 'round_idx' in dir() else 0},
            suggestions=self.get_suggestions(),
        )

    async def _execute_named_tool(self, tool_name: str, args: dict) -> str:
        for tool in self.get_default_tools():
            if getattr(tool, "name", "") == tool_name:
                import asyncio
                result = tool(**args)
                if asyncio.iscoroutine(result):
                    return await result
                return result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, default=str)
        return json.dumps({"error": f"Tool '{tool_name}' not found"})


class AgentRegistry:
    """Agent 注册中心"""

    _agents: dict[str, type[BaseAgent]] = {}

    @classmethod
    def register(cls, agent_cls: type[BaseAgent]):
        cls._agents[agent_cls.__name__] = agent_cls
        return agent_cls

    @classmethod
    def get_all(cls) -> list[type[BaseAgent]]:
        return list(cls._agents.values())

    @classmethod
    def get(cls, name: str) -> type[BaseAgent] | None:
        return cls._agents.get(name)

    @classmethod
    def get_by_name(cls, name: str) -> type[BaseAgent] | None:
        """按 agent.name 属性查找 Agent 类"""
        for agent_cls in cls._agents.values():
            try:
                instance = agent_cls()
                if instance.name == name:
                    return agent_cls
            except Exception:
                pass
        return None

    @classmethod
    def find_by_capability(cls, capability_name: str) -> list[type[BaseAgent]]:
        result = []
        for agent_cls in cls._agents.values():
            try:
                instance = agent_cls()
                if any(c.name == capability_name for c in instance.capabilities):
                    result.append(agent_cls)
            except Exception:
                pass
        return result

    @classmethod
    def clear(cls):
        cls._agents.clear()
