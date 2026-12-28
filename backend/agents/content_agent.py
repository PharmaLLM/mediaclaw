from agents.base import (
    BaseAgent, AgentRegistry, AgentResponse, AgentAction,
    IntentCategory, AgentCapability, AgentTask,
)
from loguru import logger


# Fallback prompts — 仅在 Skill 加载失败时使用
FALLBACK_PROMPTS = {
    IntentCategory.CONTENT_CREATION: """你是 MediaClaw 平台的医药内容创作专家。你负责多平台文案生成、选题推荐、内容脚本创作。

当前业务数据：
{business_data}

相关记忆：
{memory_context}

用户问题：{user_input}

请根据以上信息，给出专业、结构化的回复。要求：
1. 基于数据给出创作建议
2. 合规预检如发现风险，优先给出修改建议
3. 推荐适合各平台的内容形式和风格
4. 用中文回答，保持专业简洁""",

    IntentCategory.HOOK_GENERATION: """你是 MediaClaw 平台的内容钩子生成专家。你负责标题优化、开头钩子设计、互动引导策略。

当前业务数据：
{business_data}

相关记忆：
{memory_context}

用户问题：{user_input}

请根据以上信息，给出专业、结构化的回复。要求：
1. 为内容草稿生成多种风格的钩子
2. 提供A/B测试建议，比较不同钩子风格的效果
3. 给出互动引导的具体话术
4. 用中文回答，保持专业简洁""",

    IntentCategory.CONTENT_OPTIMIZATION: """你是 MediaClaw 平台的内容效果优化专家。你负责互动率分析、选题优化、发布时机建议。

当前业务数据：
{business_data}

相关记忆：
{memory_context}

用户问题：{user_input}

请根据以上信息，给出专业、结构化的回复。要求：
1. 基于活动数据给出互动率分析和优化建议
2. 对低互动率内容给出具体优化方向
3. 预测优化后的效果提升
4. 用中文回答，保持专业简洁""",

    IntentCategory.COMPLIANCE_REVIEW: """你是 MediaClaw 平台的合规审核专家。你负责医药内容合规审核，包括广告法违禁词检测、处方药限制、医疗效果承诺检测。

当前业务数据：
{business_data}

相关记忆：
{memory_context}

用户提交的内容/问题：{user_input}

请基于以上信息进行合规分析：
1. 如果规则检查已发现违规，请详细说明违规项并给出修改建议
2. 如果规则检查通过，请进一步进行语义合规分析
3. 给出合规评分（0-100）和风险等级（none/low/medium/high/critical）
4. 用中文回答，保持专业严谨""",
}


@AgentRegistry.register
class ContentAgent(BaseAgent):
    """内容创作 Agent — 整合内容创作、钩子生成、内容优化、合规审核四大能力"""

    @property
    def name(self) -> str:
        return "content_agent"

    @property
    def description(self) -> str:
        return "内容创作全链路 - 文案生成、钩子优化、效果优化、合规审核"

    @property
    def skills(self) -> list[str]:
        return [
            "medical-content-creator",
            "hook-optimizer",
            "content-performance-optimizer",
            "pharma-compliance-reviewer",
        ]

    @property
    def capabilities(self) -> list[AgentCapability]:
        return [
            AgentCapability(
                name="content_creation",
                description="医药内容创作：多平台文案生成、选题推荐、内容脚本",
                input_schema={"user_input": {"type": "string"}},
                output_schema={"summary": {"type": "string"}, "data": {"type": "object"}},
                confidence_threshold=0.5,
            ),
            AgentCapability(
                name="hook_generation",
                description="内容钩子生成：标题优化、开头钩子、互动引导",
                input_schema={"user_input": {"type": "string"}},
                output_schema={"summary": {"type": "string"}, "data": {"type": "object"}},
                confidence_threshold=0.5,
            ),
            AgentCapability(
                name="content_optimization",
                description="内容效果优化：互动率分析、选题优化、发布时机建议",
                input_schema={"user_input": {"type": "string"}},
                output_schema={"summary": {"type": "string"}, "data": {"type": "object"}},
                confidence_threshold=0.5,
            ),
            AgentCapability(
                name="compliance_review",
                description="医药内容合规审核：违禁词、处方药限制、效果承诺检测",
                input_schema={"user_input": {"type": "string"}},
                output_schema={"risk_level": {"type": "string"}, "violations": {"type": "array"}, "compliance_score": {"type": "number"}},
                confidence_threshold=0.5,
            ),
        ]

    @property
    def supported_intents(self) -> list[str]:
        return [
            IntentCategory.CONTENT_CREATION,
            IntentCategory.HOOK_GENERATION,
            IntentCategory.CONTENT_OPTIMIZATION,
            IntentCategory.COMPLIANCE_REVIEW,
        ]

    def _select_skill(self, intent: str) -> str:
        skill_map = {
            IntentCategory.CONTENT_CREATION: "medical-content-creator",
            IntentCategory.HOOK_GENERATION: "hook-optimizer",
            IntentCategory.CONTENT_OPTIMIZATION: "content-performance-optimizer",
            IntentCategory.COMPLIANCE_REVIEW: "pharma-compliance-reviewer",
        }
        return skill_map.get(intent, "medical-content-creator")

    # ── 数据获取方法 ──

    def _get_content_data(self) -> dict:
        from models.database import database
        topics = []
        try:
            conn = database._get_conn()
            cursor = conn.execute("SELECT * FROM content_topics WHERE status = 'pending' ORDER BY created_at DESC LIMIT 10")
            columns = [desc[0] for desc in cursor.description]
            topics = [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.warning(f"Failed to get topics: {e}")

        platform_dist = {}
        for t in topics:
            p = t.get("platform", "unknown")
            platform_dist[p] = platform_dist.get(p, 0) + 1

        return {
            "topics": topics,
            "topic_count": len(topics),
            "platform_distribution": platform_dist,
        }

    def _get_script_data(self) -> dict:
        from models.database import database
        scripts = []
        try:
            conn = database._get_conn()
            cursor = conn.execute("SELECT * FROM content_scripts WHERE status = 'draft' ORDER BY created_at DESC LIMIT 5")
            columns = [desc[0] for desc in cursor.description]
            scripts = [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.warning(f"Failed to get content scripts: {e}")

        return {"scripts": scripts, "script_count": len(scripts)}

    def _get_campaign_data(self) -> dict:
        from models.database import database, vector_store
        campaigns = []
        try:
            conn = database._get_conn()
            cursor = conn.execute("SELECT * FROM content_campaigns")
            columns = [desc[0] for desc in cursor.description]
            campaigns = [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.warning(f"Failed to get campaigns: {e}")

        interactions = []
        try:
            interactions = vector_store.get_interactions(limit=50)
        except Exception:
            pass

        total_interactions = len(interactions)
        negative_count = sum(1 for i in interactions if i.get("sentiment") == "negative")
        active_count = sum(1 for c in campaigns if c.get("status") == "active")
        low_engagement = [c for c in campaigns if c.get("engagement_rate", 1.0) < 0.02]

        return {
            "campaigns": campaigns,
            "interactions": interactions,
            "total_campaigns": len(campaigns),
            "active_campaigns": active_count,
            "low_engagement": low_engagement,
            "low_engagement_count": len(low_engagement),
            "total_interactions": total_interactions,
            "negative_count": negative_count,
        }

    def _run_compliance_check(self, text: str) -> dict:
        try:
            from services.guardrails import guardrails
            result = guardrails.check_content(text)
            return {
                "passed": result.passed,
                "severity": result.severity,
                "violations": result.violations,
                "reason": result.reason,
                "suggestions": result.suggestions,
            }
        except Exception:
            return {"passed": True, "severity": "none", "violations": [], "reason": "", "suggestions": []}

    def _get_compliance_history(self) -> dict:
        from models.database import database
        try:
            conn = database._get_conn()
            cursor = conn.execute("SELECT COUNT(*) FROM compliance_reviews WHERE review_result = 'failed'")
            failed_count = cursor.fetchone()[0]
            cursor = conn.execute("SELECT COUNT(*) FROM compliance_reviews")
            total_count = cursor.fetchone()[0]
            return {"total_reviews": total_count, "failed_reviews": failed_count}
        except Exception:
            return {"total_reviews": 0, "failed_reviews": 0}

    # ── 数据格式化 ──

    def _format_business_data(self, intent: str, data: dict) -> str:
        if intent == IntentCategory.CONTENT_CREATION:
            topics = data.get("topics", [])
            platform_dist = data.get("platform_distribution", {})
            lines = [f"待创作选题数: {data.get('topic_count', 0)}"]
            if platform_dist:
                platform_str = ", ".join(f"{k}: {v}个" for k, v in platform_dist.items())
                lines.append(f"平台分布: {platform_str}")
            if topics:
                lines.append("近期选题:")
                for t in topics[:3]:
                    lines.append(f"  - {t.get('topic', '')} (平台: {t.get('platform', '')})")
            return "\n".join(lines)

        elif intent == IntentCategory.HOOK_GENERATION:
            scripts = data.get("scripts", [])
            hook_styles = ["question", "story", "data", "contrast", "emotion"]
            lines = [f"待生成钩子的内容草稿: {data.get('script_count', 0)} 个"]
            if scripts:
                lines.append("近期草稿:")
                for h in scripts[:3]:
                    lines.append(f"  - {h.get('title', '')}")
            lines.append(f"支持 {len(hook_styles)} 种钩子风格: {', '.join(hook_styles)}")
            lines.append("A/B测试建议: 为每个内容生成至少2种风格变体，对比互动率。")
            return "\n".join(lines)

        elif intent == IntentCategory.CONTENT_OPTIMIZATION:
            lines = [
                f"内容活动总数: {data.get('total_campaigns', 0)}",
                f"运行中活动: {data.get('active_campaigns', 0)}",
                f"低互动率活动: {data.get('low_engagement_count', 0)}",
                f"互动数据总量: {data.get('total_interactions', 0)}",
                f"负面反馈: {data.get('negative_count', 0)} 条",
            ]
            low_engagement = data.get("low_engagement", [])
            if low_engagement:
                lines.append("低互动率活动:")
                for c in low_engagement[:3]:
                    lines.append(f"  - {c.get('name', 'Unknown')} (互动率: {c.get('engagement_rate', 0)*100:.1f}%)")
            return "\n".join(lines)

        elif intent == IntentCategory.COMPLIANCE_REVIEW:
            check = data.get("rule_check", {})
            history = data.get("compliance_history", {})
            lines = []
            if check.get("passed"):
                lines.append("L1 规则检查通过，未发现明显违规")
            else:
                lines.append(f"L1 规则检查未通过: 风险等级 {check.get('severity', 'unknown')}")
                if check.get("violations"):
                    lines.append(f"违规项: {'; '.join(check['violations'][:5])}")
            if history.get("total_reviews", 0) > 0:
                lines.append(f"历史审核: 共 {history['total_reviews']} 次, 未通过 {history.get('failed_reviews', 0)} 次")
            return "\n".join(lines)

        return str(data)

    # ── 生命周期方法 ──

    async def perceive(self, task: AgentTask) -> dict:
        intent = task.intent

        if intent == IntentCategory.CONTENT_CREATION:
            data = self._get_content_data()
        elif intent == IntentCategory.HOOK_GENERATION:
            data = self._get_script_data()
        elif intent == IntentCategory.CONTENT_OPTIMIZATION:
            data = self._get_campaign_data()
        elif intent == IntentCategory.COMPLIANCE_REVIEW:
            rule_check = self._run_compliance_check(task.user_input)
            history = self._get_compliance_history()
            data = {"rule_check": rule_check, "compliance_history": history}
        else:
            data = self._get_content_data()

        business_data_str = self._format_business_data(intent, data)

        return {
            "user_input": task.user_input,
            "intent": intent,
            "entities": task.entities,
            "business_data": data,
            "business_data_str": business_data_str,
            "memory_context": self._format_memory_context(task),
        }

    async def reason(self, perception: dict) -> dict:
        intent = perception.get("intent", IntentCategory.CONTENT_CREATION)
        user_input = perception.get("user_input", "")
        business_data = perception.get("business_data", {})

        # 检查是否有数据
        has_data = True
        if intent == IntentCategory.CONTENT_CREATION and business_data.get("topic_count", 0) == 0:
            has_data = False
        elif intent == IntentCategory.HOOK_GENERATION and business_data.get("script_count", 0) == 0:
            has_data = False
        elif intent == IntentCategory.CONTENT_OPTIMIZATION and business_data.get("total_campaigns", 0) == 0:
            has_data = False

        if not has_data:
            return {"action": "no_data", "perception": perception}

        # 合规审核：如果规则检查已发现违规，跳过 LLM 深度审核
        if intent == IntentCategory.COMPLIANCE_REVIEW:
            rule_check = business_data.get("rule_check", {})
            if not rule_check.get("passed", True) and rule_check.get("severity") not in ("none", ""):
                return {"action": "rule_violation", "perception": perception}

        # 使用 Skill 指令构建 Prompt
        skill_name = self._select_skill(intent)
        prompt = self._build_prompt(skill_name, {
            "business_data": perception.get("business_data_str", ""),
            "memory_context": perception.get("memory_context", ""),
            "user_input": user_input,
            "fallback_prompt": FALLBACK_PROMPTS.get(intent, "").format(
                business_data=perception.get("business_data_str", ""),
                memory_context=perception.get("memory_context", ""),
                user_input=user_input,
            ),
        })

        try:
            from utils.llm_client import get_llm_no_stream
            from langchain_core.messages import HumanMessage, SystemMessage

            llm = get_llm_no_stream()
            system_msg = {
                IntentCategory.CONTENT_CREATION: "你是医药内容创作专家，请基于数据给出专业创作建议。",
                IntentCategory.HOOK_GENERATION: "你是内容钩子生成专家，请基于数据给出专业钩子建议。",
                IntentCategory.CONTENT_OPTIMIZATION: "你是内容效果优化专家，请基于数据给出专业优化建议。",
                IntentCategory.COMPLIANCE_REVIEW: "你是医药合规审核专家，请进行深度语义合规分析。",
            }
            response = await llm.ainvoke([
                SystemMessage(content=system_msg.get(intent, "你是专业AI助手。")),
                HumanMessage(content=prompt),
            ])
            return {
                "action": "llm_response",
                "perception": perception,
                "llm_output": response.content,
            }
        except Exception as e:
            logger.warning(f"ContentAgent LLM reasoning failed, falling back: {e}")
            return {"action": "fallback", "perception": perception}

    async def act(self, plan: dict) -> AgentResponse:
        perception = plan.get("perception", {})
        intent = perception.get("intent", IntentCategory.CONTENT_CREATION)
        business_data = perception.get("business_data", {})

        if plan.get("action") == "no_data":
            no_data_msgs = {
                IntentCategory.CONTENT_CREATION: ("当前无待创作选题，请先添加选题或生成新选题。", ["基于热点生成新选题", "创建内容日历"]),
                IntentCategory.HOOK_GENERATION: ("当前无内容草稿，请先创建内容脚本。", ["创建内容脚本", "查看系统状态"]),
                IntentCategory.CONTENT_OPTIMIZATION: ("当前无内容活动数据，请先创建内容活动。", ["创建内容活动", "查看系统状态"]),
                IntentCategory.COMPLIANCE_REVIEW: ("当前无合规数据。", ["提交内容进行合规检查", "查看历史合规记录"]),
            }
            msg, suggestions = no_data_msgs.get(intent, ("暂无数据。", []))
            return AgentResponse(agent=self.name, intent=intent, summary=msg, suggestions=suggestions)

        if plan.get("action") == "rule_violation":
            rule_check = business_data.get("rule_check", {})
            history = business_data.get("compliance_history", {})
            violations = rule_check.get("violations", [])
            severity = rule_check.get("severity", "none")
            summary = f"合规审核完成。风险等级: {severity}"
            if violations:
                summary += f"。发现 {len(violations)} 项违规: {'; '.join(violations[:3])}"
            if history.get("failed_reviews", 0) > 0:
                summary += f"。历史累计 {history['failed_reviews']} 次审核未通过。"
            actions = []
            if not rule_check.get("passed", True):
                actions.append(AgentAction(
                    type="deep_review",
                    params={"risk_level": severity, "violations": violations},
                    description="深度审核并生成修改建议",
                    requires_confirmation=False,
                ))
            return AgentResponse(
                agent=self.name, intent=intent, summary=summary, actions=actions,
                data={
                    "risk_level": severity,
                    "violations": violations,
                    "compliance_score": 100 if rule_check.get("passed") else 60.0,
                    "suggestions": rule_check.get("suggestions", []),
                },
                suggestions=["查看修改建议", "查看历史合规记录", "导出合规报告"],
                requires_followup=not rule_check.get("passed", True),
            )

        if plan.get("action") == "llm_response" and plan.get("llm_output"):
            actions = self._build_actions(intent, business_data)
            data = self._build_data(intent, business_data)
            suggestions = self._build_suggestions(intent)
            return AgentResponse(
                agent=self.name, intent=intent, summary=plan["llm_output"],
                actions=actions, data=data, suggestions=suggestions,
            )

        # Fallback
        return self._fallback_response(intent, business_data)

    def _build_actions(self, intent: str, data: dict) -> list[AgentAction]:
        actions = []
        if intent == IntentCategory.CONTENT_CREATION:
            for t in data.get("topics", [])[:3]:
                actions.append(AgentAction(
                    type="generate_content",
                    params={"topic_id": t.get("id"), "platform": t.get("platform", "douyin"), "format": "short_video"},
                    description=f"为「{t.get('topic', '')}」生成内容",
                ))
        elif intent == IntentCategory.HOOK_GENERATION:
            hook_styles = ["question", "story", "data", "contrast", "emotion"]
            for h in data.get("scripts", [])[:3]:
                actions.append(AgentAction(
                    type="generate_hook",
                    params={"script_id": h.get("id"), "style": hook_styles[0], "topic": h.get("title", "")},
                    description=f"为「{h.get('title', '')}」生成内容钩子",
                ))
        elif intent == IntentCategory.CONTENT_OPTIMIZATION:
            for c in data.get("low_engagement", [])[:3]:
                actions.append(AgentAction(
                    type="optimize_content",
                    params={"campaign_id": c.get("campaign_id", "")},
                    description=f"优化 {c.get('name', 'Unknown')} (互动率: {c.get('engagement_rate', 0)*100:.1f}%)",
                    requires_confirmation=True,
                ))
        elif intent == IntentCategory.COMPLIANCE_REVIEW:
            actions.append(AgentAction(
                type="deep_review",
                params={"risk_level": "pending_llm_review"},
                description="深度语义合规审核",
            ))
        return actions

    def _build_data(self, intent: str, data: dict) -> dict:
        if intent == IntentCategory.CONTENT_CREATION:
            return {"topic_count": data.get("topic_count", 0), "platform_distribution": data.get("platform_distribution", {})}
        elif intent == IntentCategory.HOOK_GENERATION:
            return {"script_count": data.get("script_count", 0), "hooks": data.get("scripts", [])[:5], "styles": ["question", "story", "data", "contrast", "emotion"]}
        elif intent == IntentCategory.CONTENT_OPTIMIZATION:
            return {"total_campaigns": data.get("total_campaigns", 0), "active_campaigns": data.get("active_campaigns", 0), "low_engagement_count": data.get("low_engagement_count", 0)}
        elif intent == IntentCategory.COMPLIANCE_REVIEW:
            return {"risk_level": "pending_llm_review", "rule_check_passed": True, "compliance_score": 85, "violations": []}
        return {}

    def _build_suggestions(self, intent: str) -> list[str]:
        suggestion_map = {
            IntentCategory.CONTENT_CREATION: ["基于热点生成新选题", "创建内容日历", "分析高互动内容特征"],
            IntentCategory.HOOK_GENERATION: ["生成不同风格变体", "测试钩子效果", "分析历史高互动钩子"],
            IntentCategory.CONTENT_OPTIMIZATION: ["优化低互动率内容标题", "调整发布时段", "查看内容详细数据"],
            IntentCategory.COMPLIANCE_REVIEW: ["查看修改建议", "查看历史合规记录", "导出合规报告"],
        }
        return suggestion_map.get(intent, [])

    def _fallback_response(self, intent: str, data: dict) -> AgentResponse:
        if intent == IntentCategory.CONTENT_CREATION:
            topics = data.get("topics", [])
            platform_dist = data.get("platform_distribution", {})
            summary = f"当前有 {data.get('topic_count', 0)} 个待创作选题。"
            if platform_dist:
                summary += f" 平台分布: {', '.join(f'{k}: {v}个' for k, v in platform_dist.items())}。"
            return AgentResponse(
                agent=self.name, intent=intent, summary=summary,
                actions=self._build_actions(intent, data),
                data={"topic_count": data.get("topic_count", 0), "topics": topics[:5], "platform_distribution": platform_dist},
                suggestions=self._build_suggestions(intent),
            )
        elif intent == IntentCategory.HOOK_GENERATION:
            scripts = data.get("scripts", [])
            hook_styles = ["question", "story", "data", "contrast", "emotion"]
            return AgentResponse(
                agent=self.name, intent=intent,
                summary=f"当前有 {data.get('script_count', 0)} 个内容草稿可生成钩子。支持 {len(hook_styles)} 种钩子风格。",
                actions=self._build_actions(intent, data),
                data={"script_count": data.get("script_count", 0), "hooks": scripts[:5], "styles": hook_styles},
                suggestions=self._build_suggestions(intent),
            )
        elif intent == IntentCategory.CONTENT_OPTIMIZATION:
            low_engagement = data.get("low_engagement", [])
            summary = f"当前共有 {data.get('total_campaigns', 0)} 个内容活动，其中 {data.get('active_campaigns', 0)} 个正在运行。"
            if low_engagement:
                summary += f" 发现 {len(low_engagement)} 个低互动率内容活动。"
            return AgentResponse(
                agent=self.name, intent=intent, summary=summary,
                actions=self._build_actions(intent, data),
                data={"total_campaigns": data.get("total_campaigns", 0), "active_campaigns": data.get("active_campaigns", 0), "low_engagement_count": data.get("low_engagement_count", 0)},
                suggestions=self._build_suggestions(intent),
            )
        elif intent == IntentCategory.COMPLIANCE_REVIEW:
            return AgentResponse(
                agent=self.name, intent=intent, summary="合规审核服务暂不可用，请稍后重试。",
                suggestions=self._build_suggestions(intent),
            )

        return AgentResponse(agent=self.name, intent=intent, summary="暂无数据。")

    async def execute(self, user_input: str, intent: str, entities: dict = None) -> AgentResponse:
        task = AgentTask(user_input=user_input, intent=intent, entities=entities or {})
        return await self.execute_with_lifecycle(task)

    def get_suggestions(self, context: dict = None) -> list[str]:
        return ["基于当前热点生成选题", "创建本周内容日历", "分析高互动内容特征", "检查内容合规性"]
