import json
import time
from loguru import logger
from utils.llm_client import get_llm_no_stream
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from services.event_bus import event_bus, Events
from services.tools import AVAILABLE_TOOLS, TOOL_FUNCTIONS
from services.observability import trace_collector
from agents.base import AgentAction, AgentResponse, IntentCategory, BaseAgent, AgentRegistry, AgentTask, AgentContext


SYSTEM_PROMPT = """你是 MediaClaw 医药新媒体平台 AI 助手，专注于帮助医药企业解决内容创作、合规审核、患者管理、竞品监控等问题。

你可以使用以下工具来获取实时业务数据并帮助用户：
- analyze_interactions: 分析患者互动数据（平台、情感分布、待处理数量）
- check_content_performance: 查询内容活动表现（互动率、转化率、预算）
- check_pharmacy_inventory: 查询药房库存状态（低库存预警、补货建议）
- analyze_competitors: 分析竞品动态和趋势
- check_compliance: 检查内容合规性
- get_dashboard_summary: 获取跨域数据汇总
- search_knowledge_base: 搜索医药知识库
- match_kol: 匹配KOL合作
- generate_hooks: 生成内容钩子、开头文案、标题优化建议

工作流程：
1. 分析用户问题，判断需要哪些工具
2. 调用工具获取数据
3. 基于工具返回的数据，用自然语言总结给用户
4. 如果需要多个维度数据，可以调用多个工具

请用简洁、专业的中文回答。

【合规约束 — 必须遵守】
1. 不得使用绝对化用语（最、第一、唯一、国家级等）
2. 不得承诺疗效或保证治愈
3. 不得暗示处方药可自行购买
4. 引用数据必须标明出处
5. 涉及患者信息必须脱敏处理
6. 保健品不得使用"治疗""治愈"等医疗用语
违反以上约束的内容将被自动拦截。"""

ENHANCE_PROMPT = """基于以下 Agent 的执行结果和用户问题，生成增强后的综合回复。

Agent 结果: {agent_result}
用户问题: {user_input}
意图类别: {intent}

请保持数据准确性，补充可操作建议，生成自然流畅的中文回复。"""


def _ensure_agents_registered():
    if AgentRegistry.get_all():
        return
    import agents.content_agent
    import agents.patient_agent
    import agents.operations_agent
    import agents.doctor_agent
    import agents.general_agent


class IntentRouter:
    """意图识别 + Agent 匹配"""

    SYSTEM_PROMPT = """你是一个医药新媒体平台AI助手的意图分类器。请分析用户输入，判断其意图类别。

可选的意图类别及对应 Agent：
- patient_analysis → patient_agent: 关于患者互动、随访、依从性的分析（关键词：患者、随访、依从性、分群、病程、SOP）
- content_creation, hook_generation, content_optimization, compliance_review → content_agent: 关于内容生成、文案、标题、钩子、优化、合规审核（关键词：文案、标题、内容、生成、创作、钩子、开头、hook、标题优化、吸引、开头文案、优化、互动率、发布、campaign、合规、审核、法规、违禁、广告法）
- competitor_analysis, pharmacy_operation, dashboard → operations_agent: 关于竞品分析、库存、补货、数据概览（关键词：竞品、分析、趋势、监控、对比、库存、补货、药房、DTP、断货、概览、汇总、今天、状态、dashboard）
- doctor_outreach → doctor_agent: 关于医生触达、学术推广（关键词：医生、拜访、学术、推广）
- general → general_agent: 其他通用对话

请只返回JSON格式：
{"intent": "intent_category", "confidence": 0.9, "entities": {"key": "value"}}
"""

    def __init__(self):
        self.llm = get_llm_no_stream()

    async def classify(self, user_input: str) -> dict:
        try:
            messages = [
                SystemMessage(content=self.SYSTEM_PROMPT),
                HumanMessage(content=f"用户输入:\n<user_input>\n{user_input}\n</user_input>"),
            ]
            response = await self.llm.ainvoke(messages)
            content = response.content.strip()
            start = content.find('{')
            end = content.rfind('}') + 1
            if start != -1 and end > start:
                return json.loads(content[start:end])
            return {"intent": IntentCategory.GENERAL, "confidence": 0.5, "entities": {}}
        except Exception as e:
            logger.error(f"Intent classification failed: {e}")
            return self._fallback_classify(user_input)

    def _fallback_classify(self, user_input: str) -> dict:
        user_input_lower = user_input.lower()
        rules = [
            (IntentCategory.PATIENT_ANALYSIS, ['患者', '随访', '依从性', '分群', '病程', 'SOP', '互动', '负面', '正面', '人工处理', '回复']),
            (IntentCategory.CONTENT_CREATION, ['文案', '标题', '内容', '生成', '创作', 'copy', 'content', '钩子', '开头', 'hook', '标题优化', '吸引', '开头文案', '互动率', '发布', 'campaign', '优化', '表现', '暂停', '选题', '合规', '审核', '法规', '违禁', '广告法', '处方药', '检查']),
            (IntentCategory.COMPETITOR_ANALYSIS, ['竞品', '分析', '趋势', '监控', '对比', 'competitor', '热门', '推荐', '库存', '补货', '药房', 'DTP', '断货', 'inventory', 'stock', '预测', '采购', '概览', '汇总', '今天', '状态', 'dashboard', 'summary', 'overview']),
            (IntentCategory.DOCTOR_OUTREACH, ['医生', '拜访', '学术', '推广', '数字化', '代表']),
        ]
        for intent, keywords in rules:
            if any(kw in user_input_lower for kw in keywords):
                return {"intent": intent, "confidence": 0.7, "entities": {}}
        return {"intent": IntentCategory.GENERAL, "confidence": 0.5, "entities": {}}


class SingleAgentExecutor:
    """单 Agent 执行器"""

    def __init__(self, agent_instances: dict[str, BaseAgent]):
        self._agent_instances = agent_instances

    def find_agent(self, intent: str) -> BaseAgent:
        for agent in self._agent_instances.values():
            if agent.can_handle(intent):
                return agent
        return self._agent_instances.get("general_agent")

    async def execute(self, agent: BaseAgent, task: AgentTask) -> AgentResponse:
        try:
            return await agent.execute_with_lifecycle(task)
        except Exception:
            return await agent.execute(task.user_input, task.intent, task.entities)


class ResponseEnhancer:
    """结果增强 + 合规检查"""

    def __init__(self):
        self.llm = get_llm_no_stream()

    @staticmethod
    def needs_enhancement(response: AgentResponse) -> bool:
        if not response.summary:
            return True
        if len(response.summary) < 30:
            return True
        return False

    async def enhance(self, response: AgentResponse, user_input: str, intent: str) -> AgentResponse:
        try:
            prompt = ENHANCE_PROMPT.format(
                agent_result=response.summary,
                user_input=user_input,
                intent=intent,
            )
            llm_response = await self.llm.ainvoke(prompt)
            response.summary = llm_response.content or response.summary
            return response
        except Exception as e:
            logger.warning(f"LLM enhancement failed: {e}")
            return response

    async def compliance_check(self, response: AgentResponse) -> AgentResponse:
        try:
            from services.guardrails import guardrails
            result = await guardrails.check_content_deep(response.summary)
            if not result.passed:
                response.data = response.data or {}
                response.data["compliance_warning"] = {
                    "violations": result.violations,
                    "severity": result.severity,
                }
                if result.suggestions:
                    response.suggestions = result.suggestions
        except Exception:
            pass
        return response


class Orchestrator:
    """统一编排器 — 三层架构：IntentRouter + ExecutionEngine + ResponseEnhancer"""

    def __init__(self):
        self.llm = get_llm_no_stream()
        self.llm_with_tools = self.llm.bind_tools(AVAILABLE_TOOLS)
        self._intent_router = IntentRouter()
        self._response_enhancer = ResponseEnhancer()
        _ensure_agents_registered()
        self._agent_instances: dict[str, BaseAgent] = {}
        for agent_cls in AgentRegistry.get_all():
            agent = agent_cls()
            self._agent_instances[agent.name] = agent
        self._single_executor = SingleAgentExecutor(self._agent_instances)
        logger.info(
            f"Orchestrator initialized with {len(self._agent_instances)} agents: "
            f"{list(self._agent_instances.keys())}"
        )

    async def route(self, user_input: str, intent_result: dict = None) -> AgentResponse:
        trace = trace_collector.start_trace("orchestrator", "routing", user_input)
        try:
            result = await self._orchestrate(user_input, intent_result)
            trace_collector.end_trace(trace, response=result.summary)
            return result
        except Exception as e:
            trace_collector.end_trace(trace, error=str(e))
            logger.error(f"Orchestration failed: {e}")
            return AgentResponse(
                agent="orchestrator", intent=IntentCategory.GENERAL,
                summary=f"处理请求时遇到错误: {str(e)}",
                suggestions=["请稍后重试", "检查后端服务是否正常运行"],
            )

    async def _orchestrate(self, user_input: str, intent_result: dict = None) -> AgentResponse:
        from services.guardrails import guardrails
        input_check = guardrails.check_input(user_input)
        if not input_check.passed:
            return AgentResponse(
                agent="orchestrator", intent=IntentCategory.GENERAL,
                summary=f"输入未通过合规检查: {input_check.reason}",
                suggestions=["请修改您的输入后重试"],
            )

        if intent_result is None:
            intent_result = await self._intent_router.classify(user_input)

        intent = intent_result.get("intent", IntentCategory.GENERAL)
        entities = intent_result.get("entities", {})
        confidence = intent_result.get("confidence", 0.5)

        task = AgentTask(
            user_input=user_input,
            intent=intent,
            entities=entities,
        )

        if confidence < 0.5:
            return await self._llm_with_tool_calling(user_input, intent, entities, "general_agent")

        agent = self._single_executor.find_agent(intent)
        agent_name = agent.name if agent else "general_agent"

        if confidence >= 0.7 and agent_name != "general_agent":
            response = await self._execute_single_agent(agent, task)
        else:
            response = await self._llm_with_tool_calling(user_input, intent, entities, agent_name)

        if self._response_enhancer.needs_enhancement(response):
            response = await self._response_enhancer.enhance(response, user_input, intent)

        response = await self._response_enhancer.compliance_check(response)

        return response

    async def _execute_single_agent(
        self, agent: BaseAgent, task: AgentTask
    ) -> AgentResponse:
        try:
            return await self._single_executor.execute(agent, task)
        except Exception as e:
            logger.error(f"Agent {agent.name} execution failed: {e}")
            return await self._llm_with_tool_calling(
                task.user_input, task.intent, task.entities, agent.name
            )

    async def _llm_with_tool_calling(
        self, user_input: str, intent: str, entities: dict, agent_name: str
    ) -> AgentResponse:
        tool_calls_map = {}
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=f"<user_input>\n{user_input}\n</user_input>"),
        ]

        max_rounds = 3
        for round_num in range(max_rounds):
            try:
                response = await self.llm_with_tools.ainvoke(messages)

                if not response.tool_calls:
                    summary = response.content or "已完成查询，暂无更多信息。"
                    return self._build_agent_response(summary, tool_calls_map, intent, agent_name)

                for tc in response.tool_calls:
                    tool_name = tc["name"]
                    tool_args = tc["args"]
                    tool_id = tc["id"]

                    start_time = time.time()
                    try:
                        tool_func = TOOL_FUNCTIONS.get(tool_name)
                        if tool_func:
                            result = tool_func(**tool_args)
                        else:
                            result = json.dumps({"error": f"Tool {tool_name} not found"})
                    except Exception as e:
                        result = json.dumps({"error": str(e)})

                    latency = time.time() - start_time
                    tool_calls_map[tool_name] = {
                        "args": tool_args,
                        "result_preview": result[:200] if len(result) > 200 else result,
                        "latency": round(latency, 3),
                    }

                    await event_bus.publish(
                        Events.AGENT_TOOL_CALL,
                        "orchestrator",
                        {
                            "tool_name": tool_name,
                            "input_params": tool_args,
                            "result_preview": result[:500],
                            "latency_ms": round(latency * 1000),
                        },
                    )

                    messages.append(ToolMessage(content=result, tool_call_id=tool_id))

            except Exception as e:
                logger.error(f"LLM tool call failed at round {round_num}: {e}")
                break

        final_summary = response.content if hasattr(response, "content") and response.content else "查询完成。"
        return self._build_agent_response(final_summary, tool_calls_map, intent, agent_name)

    def _build_agent_response(
        self, summary: str, tool_calls_map: dict, intent: str, agent_name: str
    ) -> AgentResponse:
        tool_names = list(tool_calls_map.keys())
        suggestions = self._build_suggestions(tool_names)

        return AgentResponse(
            agent=agent_name,
            intent=intent,
            summary=summary,
            data={"tools_used": tool_calls_map},
            suggestions=suggestions,
        )

    @staticmethod
    def _build_suggestions(tools: list[str]) -> list[str]:
        suggestions = []
        if "analyze_interactions" in tools:
            suggestions.extend(["查看待随访患者", "生成依从性干预建议"])
        if "check_content_performance" in tools:
            suggestions.extend(["优化低互动率内容", "调整发布时段"])
        if "analyze_competitors" in tools:
            suggestions.extend(["查看竞品动态", "分析竞品内容策略"])
        if "check_pharmacy_inventory" in tools or "check_inventory" in tools:
            suggestions.extend(["查看详细库存预测", "生成补货计划"])
        if "get_dashboard_summary" in tools:
            suggestions.extend(["查看各模块详情"])
        if "check_compliance" in tools:
            suggestions.extend(["查看合规审核记录", "导出合规报告"])
        if not suggestions:
            suggestions = ["分析最新患者互动", "优化内容表现", "检查药房库存"]
        return list(dict.fromkeys(suggestions))


QUICK_WORKFLOWS = {
    "content_compliance": {"name": "内容合规审核", "icon": "Shield", "description": "扫描待发布内容并检查合规性", "intent": IntentCategory.CONTENT_CREATION, "prompt": "帮我检查内容合规性并给出修改建议"},
    "patient_followup": {"name": "患者随访提醒", "icon": "Users", "description": "自动生成随访计划和提醒", "intent": IntentCategory.PATIENT_ANALYSIS, "prompt": "帮我查看待随访患者并生成随访计划"},
    "pharmacy_alert": {"name": "药房库存预警", "icon": "Package", "description": "检查低库存药品并预测断货时间", "intent": IntentCategory.PHARMACY_OPERATION, "prompt": "帮我检查药房库存状态，找出可能断货的药品"},
    "competitor_report": {"name": "竞品监控日报", "icon": "TrendingUp", "description": "生成竞品分析报告", "intent": IntentCategory.COMPETITOR_ANALYSIS, "prompt": "帮我分析竞品动态和内容策略"},
    "content_generate": {"name": "智能内容生成", "icon": "FileText", "description": "根据主题生成医药科普文案", "intent": IntentCategory.CONTENT_CREATION, "prompt": "帮我生成医药科普内容"},
}


agent_router = Orchestrator()
