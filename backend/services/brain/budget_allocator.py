"""
智能预算分配引擎
- 基于各渠道 ROI 实时数据，自动调整预算分配
- 数值优化为主，LLM 仅辅助生成自然语言解释
"""

import json
import time
from datetime import datetime
from typing import Optional
from loguru import logger
from utils.llm_client import get_llm_no_stream
from models.database import database


BUDGET_ALLOCATION_PROMPT = """你是一个预算优化顾问。以下是基于数据计算出的预算分配方案，请为每个渠道的调整提供简短的理由说明。

## 数据驱动的分配方案
{allocation_summary}

## 各渠道 ROI 数据
{roi_data}

请按照以下 JSON 格式返回，只需补充 rationale 字段：
{{
    "allocations": {allocations_json},
    "summary": "用一句话总结分配策略"
}}

只返回 JSON，不要有其他内容。"""


class BudgetAllocator:
    """智能预算分配引擎"""

    def __init__(self):
        self._allocation_history: list[dict] = []

    def _get_roi_data(self, use_attribution: bool = False) -> list[dict]:
        """获取各渠道 ROI 数据"""
        conn = database._get_conn()
        channels = []

        if use_attribution:
            try:
                from services.attribution import AttributionEngine, AttributionModel
                engine = AttributionEngine(conn)
                attribution_data = engine.get_channel_attribution()
                if attribution_data:
                    for ch in attribution_data:
                        channels.append({
                            "channel": ch["channel"],
                            "avg_roi": ch.get("total_revenue", 0) / max(ch.get("total_touchpoints", 1), 1),
                            "total_spend": ch.get("total_revenue", 0) * 0.3,
                            "total_revenue": ch.get("total_revenue", 0),
                            "total_conversions": ch.get("total_conversions", 0),
                            "total_touchpoints": ch.get("total_touchpoints", 0),
                        })
                    return channels
            except Exception as e:
                logger.warning(f"[BudgetAllocator] Attribution data not available, falling back: {e}")

        # 从 content_campaigns + content_metrics 获取各平台 ROI
        try:
            cursor = conn.execute("""
                SELECT
                    cc.platform as channel,
                    COALESCE(SUM(cm.revenue), 0) / NULLIF(COALESCE(SUM(cm.spend), 0), 0) as avg_roi,
                    COALESCE(SUM(cm.spend), 0) as total_spend,
                    COALESCE(SUM(cm.revenue), 0) as total_revenue
                FROM content_campaigns cc
                LEFT JOIN content_metrics cm ON cc.campaign_id = cm.campaign_id
                GROUP BY cc.platform
            """)
            rows = cursor.fetchall()
            if rows:
                cols = [desc[0] for desc in cursor.description]
                for row in rows:
                    ch = dict(zip(cols, row))
                    if ch.get("avg_roi") is None:
                        ch["avg_roi"] = 0
                    channels.append(ch)
        except Exception:
            pass

        return channels

    def proportional_allocate(self, total_budget: float, roi_data: list[dict] = None) -> dict:
        """基于历史 ROI 的加权比例分配（纯数值计算，无需 LLM）

        按 ROI 加权分配：ROI 越高，分配比例越大。
        使用 softmax 归一化避免极端分配。
        """
        import math

        channels = roi_data or []
        if not channels:
            return {
                "allocations": [],
                "total_allocated": 0,
                "expected_overall_roi": 0,
                "summary": "数据不足，无法进行比例分配。请先录入渠道 ROI 数据。",
                "method": "proportional",
                "generated_at": datetime.now().isoformat(),
            }

        # 提取 ROI 值，确保非负
        roi_values = []
        for ch in channels:
            roi = max(ch.get("avg_roi", 0), 0.01)  # 最低 0.01 避免除零
            roi_values.append(roi)

        # Softmax 归一化（温度参数=1，避免极端分配）
        exp_values = [math.exp(r) for r in roi_values]
        sum_exp = sum(exp_values)
        weights = [e / sum_exp for e in exp_values]

        # 按权重分配预算
        allocations = []
        total_expected_revenue = 0
        for i, ch in enumerate(channels):
            allocated = total_budget * weights[i]
            expected_revenue = allocated * roi_values[i]
            total_expected_revenue += expected_revenue
            allocations.append({
                "channel": ch.get("channel", "unknown"),
                "current_allocation": ch.get("total_spend", 0),
                "recommended_allocation": round(allocated, 2),
                "weight": round(weights[i], 4),
                "roi": round(roi_values[i], 2),
                "expected_revenue": round(expected_revenue, 2),
                "rationale": "",
            })

        overall_roi = total_expected_revenue / total_budget if total_budget > 0 else 0

        return {
            "allocations": allocations,
            "total_allocated": total_budget,
            "expected_overall_roi": round(overall_roi, 2),
            "expected_total_revenue": round(total_expected_revenue, 2),
            "summary": f"基于 ROI 加权比例分配，预期整体 ROI {overall_roi:.2f}",
            "method": "proportional",
            "generated_at": datetime.now().isoformat(),
        }

    def equal_allocate(self, total_budget: float, channel_names: list[str] = None) -> dict:
        """等额分配（无数据时的降级方案）"""
        if not channel_names:
            channel_names = ["抖音", "小红书", "视频号", "KOL 合作", "投流"]

        per_channel = total_budget / len(channel_names) if channel_names else total_budget
        allocations = [
            {
                "channel": ch,
                "current_allocation": 0,
                "recommended_allocation": round(per_channel, 2),
                "weight": round(1 / len(channel_names), 4),
                "roi": 0,
                "expected_revenue": 0,
                "rationale": "数据不足，使用等额分配",
            }
            for ch in channel_names
        ]

        return {
            "allocations": allocations,
            "total_allocated": total_budget,
            "expected_overall_roi": 0,
            "summary": "数据不足，使用等额分配。建议录入渠道 ROI 数据以获得更优分配方案。",
            "method": "equal",
            "generated_at": datetime.now().isoformat(),
        }

    async def allocate_budget(self, total_budget: float = 100000, min_compliance_pct: float = 5.0, use_attribution: bool = True) -> dict:
        """生成预算分配方案

        优先使用数值分配（proportional_allocate），LLM 仅作为"解释理由"的辅助。
        """
        roi_data = self._get_roi_data(use_attribution=use_attribution)

        # 第一步：数值分配
        if roi_data:
            result = self.proportional_allocate(total_budget, roi_data)
        else:
            # 无数据时等额分配
            result = self.equal_allocate(total_budget)

        # 预留合规预算
        compliance_budget = total_budget * min_compliance_pct / 100
        if result["allocations"] and compliance_budget > 0:
            result["compliance_budget"] = round(compliance_budget, 2)
            result["remaining_for_channels"] = round(total_budget - compliance_budget, 2)

        # 第二步：用 LLM 补充理由说明（可选，失败不影响结果）
        if roi_data and result["allocations"]:
            try:
                llm = get_llm_no_stream()
                roi_lines = []
                for ch in roi_data:
                    roi_lines.append(
                        f"- {ch.get('channel', 'unknown')}: ROI {ch.get('avg_roi', 0):.2f}, 已投入 {ch.get('total_spend', 0):.0f} 元"
                    )

                allocation_summary = "\n".join(
                    f"- {a['channel']}: 分配 {a['recommended_allocation']:.0f} 元 (权重 {a['weight']:.2%})"
                    for a in result["allocations"]
                )

                # 准备 allocations 模板供 LLM 填充 rationale
                allocations_template = []
                for a in result["allocations"]:
                    allocations_template.append({
                        "channel": a["channel"],
                        "recommended_allocation": a["recommended_allocation"],
                        "roi": a["roi"],
                        "rationale": "",  # 待 LLM 填充
                    })

                prompt = BUDGET_ALLOCATION_PROMPT.format(
                    allocation_summary=allocation_summary,
                    roi_data="\n".join(roi_lines),
                    allocations_json=json.dumps(allocations_template, ensure_ascii=False),
                )

                response = await llm.ainvoke(prompt)
                text = response.content.strip()

                if text.startswith("```"):
                    text = text.split("\n", 1)[-1]
                if text.endswith("```"):
                    text = text.rsplit("\n", 1)[0]

                llm_result = json.loads(text)
                if "allocations" in llm_result:
                    # 用 LLM 生成的理由更新结果
                    for i, llm_alloc in enumerate(llm_result["allocations"]):
                        if i < len(result["allocations"]) and llm_alloc.get("rationale"):
                            result["allocations"][i]["rationale"] = llm_alloc["rationale"]

                if llm_result.get("summary"):
                    result["llm_summary"] = llm_result["summary"]

            except Exception as e:
                logger.warning(f"[BudgetAllocator] LLM rationale generation failed (non-critical): {e}")
                # 为每个渠道添加默认理由
                for a in result["allocations"]:
                    if not a.get("rationale"):
                        a["rationale"] = f"基于 ROI {a.get('roi', 0):.2f} 的加权分配"

        result["total_budget"] = total_budget
        result["use_attribution"] = use_attribution
        result["generated_at"] = datetime.now().isoformat()

        self._allocation_history.append(result)
        # 持久化
        database.save_brain_history("budget", "allocate", f"total={total_budget}", json.dumps(result, ensure_ascii=False)[:5000])
        return result

    def get_allocation_history(self, limit: int = 10) -> list[dict]:
        """获取分配历史（优先从数据库读取）"""
        try:
            return database.get_brain_history("budget", limit)
        except Exception:
            return self._allocation_history[-limit:]


budget_allocator = BudgetAllocator()
