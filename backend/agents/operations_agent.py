from agents.base import (
    BaseAgent, AgentRegistry, AgentResponse, AgentAction,
    IntentCategory, AgentCapability, AgentTask,
)
from loguru import logger


FALLBACK_PROMPTS = {
    IntentCategory.PHARMACY_OPERATION: """你是 MediaClaw 平台的药房运营专家。你负责库存监控、DTP药房联动、订单管理、补货预警。

当前业务数据：
{business_data}

相关记忆：
{memory_context}

用户问题：{user_input}

请根据以上信息，给出专业、结构化的回复。要求：
1. 基于库存数据给出具体数字和预警信息
2. 对低库存药品给出补货建议和预测
3. 如有DTP药房相关需求，给出联动建议
4. 用中文回答，保持专业简洁""",

    IntentCategory.COMPETITOR_ANALYSIS: """你是 MediaClaw 平台的竞品监测与舆情分析专家。你负责竞品动态追踪、价格对比、舆情趋势分析。

当前业务数据：
{business_data}

相关记忆：
{memory_context}

用户问题：{user_input}

请根据以上信息，给出专业、结构化的回复。要求：
1. 基于竞品数据给出具体数字和对比
2. 分析竞品策略变化和趋势
3. 给出可操作的应对建议
4. 用中文回答，保持专业简洁""",

    IntentCategory.DASHBOARD: """你是 MediaClaw 平台的数据分析与报表专家。你负责多维度数据概览、趋势分析、KPI监控和异常检测。

当前业务数据：
{business_data}

相关记忆：
{memory_context}

用户问题：{user_input}

请根据以上信息，给出专业、结构化的回复。要求：
1. 基于数据给出关键指标概览
2. 突出需要注意的异常和趋势变化
3. 给出可操作的数据驱动建议
4. 用中文回答，保持专业简洁""",
}


@AgentRegistry.register
class OperationsAgent(BaseAgent):
    """商业运营 Agent — 整合药房运营、竞品分析、数据概览三大能力"""

    @property
    def name(self) -> str:
        return "operations_agent"

    @property
    def description(self) -> str:
        return "商业运营 - 药房库存管理、竞品监测、数据分析与报表"

    @property
    def skills(self) -> list[str]:
        return [
            "pharmacy-inventory-manager",
            "competitor-intelligence",
            "operations-dashboard",
        ]

    @property
    def capabilities(self) -> list[AgentCapability]:
        return [
            AgentCapability(
                name="pharmacy_operation",
                description="药房运营：库存监控、DTP药房联动、订单管理、补货预警",
                input_schema={"user_input": {"type": "string"}},
                output_schema={"summary": {"type": "string"}, "data": {"type": "object"}},
                confidence_threshold=0.5,
            ),
            AgentCapability(
                name="competitor_analysis",
                description="竞品监测与舆情分析：竞品动态、价格对比、舆情趋势",
                input_schema={"user_input": {"type": "string"}},
                output_schema={"summary": {"type": "string"}, "data": {"type": "object"}},
                confidence_threshold=0.5,
            ),
            AgentCapability(
                name="dashboard",
                description="数据分析与报表：多维度数据概览、趋势分析、KPI监控",
                input_schema={"user_input": {"type": "string"}},
                output_schema={"summary": {"type": "string"}, "data": {"type": "object"}},
                confidence_threshold=0.5,
            ),
        ]

    @property
    def supported_intents(self) -> list[str]:
        return [
            IntentCategory.PHARMACY_OPERATION,
            IntentCategory.COMPETITOR_ANALYSIS,
            IntentCategory.DASHBOARD,
        ]

    def _select_skill(self, intent: str) -> str:
        skill_map = {
            IntentCategory.PHARMACY_OPERATION: "pharmacy-inventory-manager",
            IntentCategory.COMPETITOR_ANALYSIS: "competitor-intelligence",
            IntentCategory.DASHBOARD: "operations-dashboard",
        }
        return skill_map.get(intent, "operations-dashboard")

    # ── 数据获取方法 ──

    def _get_inventory_data(self) -> dict:
        from models.database import database
        inventory = []
        low_stock = []
        try:
            conn = database._get_conn()
            cursor = conn.execute("SELECT * FROM pharmacy_inventory")
            columns = [desc[0] for desc in cursor.description]
            inventory = [dict(zip(columns, row)) for row in cursor.fetchall()]
            low_stock = [i for i in inventory if i.get("quantity", 0) <= i.get("reorder_point", 10)]
        except Exception as e:
            logger.warning(f"Failed to get inventory: {e}")

        return {
            "inventory": inventory,
            "total_inventory": len(inventory),
            "low_stock": low_stock,
            "low_stock_count": len(low_stock),
        }

    def _get_competitor_data(self) -> dict:
        from models.database import database
        competitors = []
        try:
            conn = database._get_conn()
            cursor = conn.execute("SELECT * FROM competitor_analysis ORDER BY analysis_date DESC LIMIT 20")
            columns = [desc[0] for desc in cursor.description]
            competitors = [dict(zip(columns, row)) for row in cursor.fetchall()]
        except Exception as e:
            logger.warning(f"Failed to get competitor data: {e}")

        competitor_names = set(c.get("competitor_name", "") for c in competitors if c.get("competitor_name"))
        avg_competitor_price = sum(c.get("competitor_price", 0) for c in competitors if c.get("competitor_price")) / max(len(competitors), 1)

        return {
            "competitors": competitors,
            "competitor_names": competitor_names,
            "competitor_count": len(competitor_names),
            "avg_price": avg_competitor_price,
        }

    def _get_dashboard_data(self) -> dict:
        summary = {"sections": {}}

        try:
            from models.database import vector_store
            interactions = vector_store.get_interactions(limit=10)
            negative_count = sum(1 for i in interactions if i.get("sentiment") == "negative")
            summary["sections"]["patient_interactions"] = {
                "total": len(interactions),
                "negative": negative_count,
                "pending_reply": sum(1 for i in interactions if not i.get("replied")),
            }
        except Exception as e:
            logger.warning(f"Dashboard interactions fetch failed: {e}")
            summary["sections"]["patient_interactions"] = {"status": "unavailable"}

        try:
            from models.database import database
            conn = database._get_conn()
            cursor = conn.execute("SELECT COUNT(*) FROM content_campaigns WHERE status = 'active'")
            active_campaigns = cursor.fetchone()[0]
            cursor = conn.execute("SELECT COUNT(*) FROM pharmacy_inventory WHERE quantity <= reorder_point")
            low_stock = cursor.fetchone()[0]
            cursor = conn.execute("SELECT COUNT(*) FROM compliance_reviews WHERE review_result = 'failed'")
            compliance_failed = cursor.fetchone()[0]
            summary["sections"]["operations"] = {
                "active_campaigns": active_campaigns,
                "low_stock_count": low_stock,
                "compliance_failed": compliance_failed,
            }
        except Exception as e:
            logger.warning(f"Dashboard operations fetch failed: {e}")
            summary["sections"]["operations"] = {"status": "unavailable"}

        return summary

    # ── 数据格式化 ──

    def _format_business_data(self, intent: str, data: dict) -> str:
        if intent == IntentCategory.PHARMACY_OPERATION:
            lines = [
                f"总库存药品数: {data.get('total_inventory', 0)}",
                f"低库存药品数: {data.get('low_stock_count', 0)}",
            ]
            low_stock = data.get("low_stock", [])
            if low_stock:
                lines.append("低库存药品:")
                for item in low_stock[:3]:
                    lines.append(
                        f"  - {item.get('product_name', 'Unknown')} (库存: {item.get('quantity', 0)}, 药房: {item.get('pharmacy', '')})"
                    )
            return "\n".join(lines)

        elif intent == IntentCategory.COMPETITOR_ANALYSIS:
            names = data.get("competitor_names", set())
            avg_price = data.get("avg_price", 0)
            lines = [f"已监控竞品数: {data.get('competitor_count', 0)}"]
            if avg_price > 0:
                lines.append(f"竞品平均价格: {avg_price:.2f} 元")
            if names:
                lines.append("竞品列表: " + ", ".join(list(names)[:5]))
            return "\n".join(lines)

        elif intent == IntentCategory.DASHBOARD:
            sections = data.get("sections", {})
            lines = []
            if "patient_interactions" in sections:
                pi = sections["patient_interactions"]
                if pi.get("status") == "unavailable":
                    lines.append("患者互动: 数据不可用")
                else:
                    lines.append(f"患者互动: 总计 {pi.get('total', 0)} 条, 负面 {pi.get('negative', 0)} 条, 待回复 {pi.get('pending_reply', 0)} 条")
            if "operations" in sections:
                ops = sections["operations"]
                if ops.get("status") == "unavailable":
                    lines.append("运营数据: 数据不可用")
                else:
                    lines.append(f"运营: 活跃活动 {ops.get('active_campaigns', 0)} 个, 低库存 {ops.get('low_stock_count', 0)} 项, 合规未通过 {ops.get('compliance_failed', 0)} 条")
            return "\n".join(lines) if lines else "暂无数据"

        return str(data)

    # ── 生命周期方法 ──

    async def perceive(self, task: AgentTask) -> dict:
        intent = task.intent

        if intent == IntentCategory.PHARMACY_OPERATION:
            data = self._get_inventory_data()
        elif intent == IntentCategory.COMPETITOR_ANALYSIS:
            data = self._get_competitor_data()
        elif intent == IntentCategory.DASHBOARD:
            data = self._get_dashboard_data()
        else:
            data = self._get_dashboard_data()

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
        intent = perception.get("intent", IntentCategory.DASHBOARD)
        user_input = perception.get("user_input", "")
        business_data = perception.get("business_data", {})

        # 检查是否有数据
        has_data = True
        if intent == IntentCategory.PHARMACY_OPERATION and business_data.get("total_inventory", 0) == 0:
            has_data = False
        elif intent == IntentCategory.COMPETITOR_ANALYSIS and business_data.get("competitor_count", 0) == 0:
            has_data = False
        elif intent == IntentCategory.DASHBOARD:
            sections = business_data.get("sections", {})
            if all(v.get("status") == "unavailable" for v in sections.values()) or not sections:
                has_data = False

        if not has_data:
            return {"action": "no_data", "perception": perception}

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
                IntentCategory.PHARMACY_OPERATION: "你是药房运营专家，请基于数据给出专业库存分析和补货建议。",
                IntentCategory.COMPETITOR_ANALYSIS: "你是竞品监测与舆情分析专家，请基于数据给出专业分析。",
                IntentCategory.DASHBOARD: "你是数据分析与报表专家，请基于数据给出专业洞察。",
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
            logger.warning(f"OperationsAgent LLM reasoning failed, falling back: {e}")
            return {"action": "fallback", "perception": perception}

    async def act(self, plan: dict) -> AgentResponse:
        perception = plan.get("perception", {})
        intent = perception.get("intent", IntentCategory.DASHBOARD)
        business_data = perception.get("business_data", {})

        if plan.get("action") == "no_data":
            no_data_msgs = {
                IntentCategory.PHARMACY_OPERATION: ("当前无库存数据，请先导入药房库存信息。", ["导入库存数据", "查看系统状态"]),
                IntentCategory.COMPETITOR_ANALYSIS: ("当前无竞品数据，请先添加竞品监控。", ["添加竞品监控", "查看系统状态"]),
                IntentCategory.DASHBOARD: ("当前数据概览不可用，请检查系统状态。", ["检查数据源连接", "查看系统状态"]),
            }
            msg, suggestions = no_data_msgs.get(intent, ("暂无数据。", []))
            return AgentResponse(agent=self.name, intent=intent, summary=msg, suggestions=suggestions)

        if plan.get("action") == "llm_response" and plan.get("llm_output"):
            actions = self._build_actions(intent, business_data)
            data = self._build_data(intent, business_data)
            suggestions = self._build_suggestions(intent)
            return AgentResponse(
                agent=self.name, intent=intent, summary=plan["llm_output"],
                actions=actions, data=data, suggestions=suggestions,
            )

        return self._fallback_response(intent, business_data)

    def _build_actions(self, intent: str, data: dict) -> list[AgentAction]:
        actions = []
        if intent == IntentCategory.PHARMACY_OPERATION:
            for item in data.get("low_stock", [])[:3]:
                actions.append(AgentAction(
                    type="create_reorder",
                    params={"product_id": item.get("product_id", ""), "quantity": item.get("reorder_point", 10) * 2 - item.get("quantity", 0)},
                    description=f"补货 {item.get('product_name', 'Unknown')} (当前库存: {item.get('quantity', 0)}, 药房: {item.get('pharmacy', '')})",
                    requires_confirmation=True,
                ))
        elif intent == IntentCategory.COMPETITOR_ANALYSIS:
            for name in list(data.get("competitor_names", set()))[:3]:
                actions.append(AgentAction(
                    type="monitor_competitor",
                    params={"competitor_name": name},
                    description=f"持续监控 {name} 的动态",
                ))
        return actions

    def _build_data(self, intent: str, data: dict) -> dict:
        if intent == IntentCategory.PHARMACY_OPERATION:
            return {"total_inventory": data.get("total_inventory", 0), "low_stock_count": data.get("low_stock_count", 0), "low_stock_items": data.get("low_stock", [])[:5]}
        elif intent == IntentCategory.COMPETITOR_ANALYSIS:
            return {"competitor_count": data.get("competitor_count", 0), "competitors": list(data.get("competitor_names", set())), "avg_price": data.get("avg_price", 0)}
        elif intent == IntentCategory.DASHBOARD:
            return {"dashboard_summary": data}
        return {}

    def _build_suggestions(self, intent: str) -> list[str]:
        suggestion_map = {
            IntentCategory.PHARMACY_OPERATION: ["查看详细库存预测", "生成补货计划", "查看DTP药房状态"],
            IntentCategory.COMPETITOR_ANALYSIS: ["查看竞品本周动态", "对比竞品内容互动率", "分析竞品KOL投放策略"],
            IntentCategory.DASHBOARD: ["查看患者互动详情", "查看内容活动表现", "查看药房库存状态", "查看合规审核记录"],
        }
        return suggestion_map.get(intent, [])

    def _fallback_response(self, intent: str, data: dict) -> AgentResponse:
        if intent == IntentCategory.PHARMACY_OPERATION:
            low_stock = data.get("low_stock", [])
            summary = f"库存检查完成。总库存 {data.get('total_inventory', 0)} 个药品，其中 {data.get('low_stock_count', 0)} 个药品库存低于安全线。"
            return AgentResponse(
                agent=self.name, intent=intent, summary=summary,
                actions=self._build_actions(intent, data),
                data=self._build_data(intent, data),
                suggestions=self._build_suggestions(intent),
            )
        elif intent == IntentCategory.COMPETITOR_ANALYSIS:
            avg_price = data.get("avg_price", 0)
            summary = f"已监控 {data.get('competitor_count', 0)} 个竞品的最新动态。"
            if avg_price > 0:
                summary += f" 竞品平均价格: {avg_price:.2f} 元。"
            return AgentResponse(
                agent=self.name, intent=intent, summary=summary,
                actions=self._build_actions(intent, data),
                data=self._build_data(intent, data),
                suggestions=self._build_suggestions(intent),
            )
        elif intent == IntentCategory.DASHBOARD:
            sections = data.get("sections", {})
            summary_parts = []
            if "patient_interactions" in sections:
                pi = sections["patient_interactions"]
                if pi.get("status") != "unavailable":
                    summary_parts.append(f"患者互动 {pi.get('total', 0)} 条，负面 {pi.get('negative', 0)} 条。")
            if "operations" in sections:
                ops = sections["operations"]
                if ops.get("status") != "unavailable":
                    summary_parts.append(f"活跃活动 {ops.get('active_campaigns', 0)} 个，低库存 {ops.get('low_stock_count', 0)} 项。")
            return AgentResponse(
                agent=self.name, intent=intent,
                summary=" ".join(summary_parts) if summary_parts else "数据概览暂不可用",
                data=self._build_data(intent, data),
                suggestions=self._build_suggestions(intent),
            )

        return AgentResponse(agent=self.name, intent=intent, summary="暂无数据。")

    async def execute(self, user_input: str, intent: str, entities: dict = None) -> AgentResponse:
        task = AgentTask(user_input=user_input, intent=intent, entities=entities or {})
        return await self.execute_with_lifecycle(task)

    def get_suggestions(self, context: dict = None) -> list[str]:
        return ["查看今日库存预警", "生成本周补货计划", "分析竞品动态", "查看运营概览"]
