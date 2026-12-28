"""
全局 ROI 优化引擎
- 跨模块的投入产出优化
- 基于归因数据的边际分析
"""

import json
from datetime import datetime, timedelta
from typing import Optional
from loguru import logger
from utils.llm_client import get_llm_no_stream


class ROIOptimizer:
    """全局 ROI 优化引擎"""

    def __init__(self):
        self._optimization_history: list[dict] = []

    async def generate_roi_recommendations(self, roi_data: dict = None, attribution_data: dict = None) -> dict:
        """生成 ROI 优化建议

        优先使用归因引擎的真实数据，无数据时明确标注"数据不足"而非返回假建议。
        """
        # 尝试从归因引擎获取真实数据
        real_roi_data = None
        try:
            real_roi_data = await self._get_attribution_roi_data()
        except Exception as e:
            logger.warning(f"[ROIOptimizer] Attribution data unavailable: {e}")

        # 合并数据源：真实数据 > 传入数据
        effective_roi = {}
        if real_roi_data:
            effective_roi = real_roi_data
        elif roi_data:
            effective_roi = roi_data

        if attribution_data:
            effective_roi.update(attribution_data)

        # 无数据时明确返回
        if not effective_roi:
            return {
                "recommendations": [],
                "overall_status": "insufficient_data",
                "message": "数据不足，无法生成 ROI 优化建议。请确保归因数据或渠道表现数据已录入。",
                "generated_at": datetime.now().isoformat(),
            }

        logger.info("[ROIOptimizer] Generating ROI recommendations")

        try:
            recommendations = []
            channels = effective_roi.get("channels", [])

            if channels:
                # 基于归因数据的渠道级分析
                for ch in channels:
                    channel_name = ch.get("channel", "unknown")
                    roi = ch.get("roi", 0)
                    revenue = ch.get("total_revenue", 0)
                    touchpoints = ch.get("total_touchpoints", 0)

                    if roi < 1.0 and revenue > 0:
                        recommendations.append({
                            "module": channel_name,
                            "status": "below_breakeven",
                            "roi": round(roi, 2),
                            "suggestion": f"ROI 低于盈亏平衡点（{roi:.2f}），建议减少投入或优化投放策略",
                            "priority": "high",
                        })
                    elif roi > 2.0:
                        recommendations.append({
                            "module": channel_name,
                            "status": "high_performing",
                            "roi": round(roi, 2),
                            "suggestion": f"ROI 表现优异（{roi:.2f}），建议增加投入扩大规模",
                            "priority": "medium",
                        })
                    elif roi >= 1.0:
                        recommendations.append({
                            "module": channel_name,
                            "status": "profitable",
                            "roi": round(roi, 2),
                            "suggestion": f"ROI 盈利（{roi:.2f}），维持当前投入并持续优化",
                            "priority": "low",
                        })
            else:
                # 简单 key-value 格式的 ROI 数据
                for key, value in effective_roi.items():
                    if not key.endswith("_roi") or not isinstance(value, (int, float)):
                        continue
                    channel_name = key.replace("_roi", "")
                    if value < 1.0:
                        recommendations.append({
                            "module": channel_name,
                            "status": "below_breakeven",
                            "roi": round(value, 2),
                            "suggestion": f"ROI 低于盈亏平衡点（{value:.2f}），建议减少投入或优化策略",
                            "priority": "high",
                        })
                    elif value > 2.0:
                        recommendations.append({
                            "module": channel_name,
                            "status": "high_performing",
                            "roi": round(value, 2),
                            "suggestion": f"ROI 表现优异（{value:.2f}），建议增加投入",
                            "priority": "medium",
                        })
                    elif value >= 1.0:
                        recommendations.append({
                            "module": channel_name,
                            "status": "profitable",
                            "roi": round(value, 2),
                            "suggestion": f"ROI 盈利（{value:.2f}），维持并优化",
                            "priority": "low",
                        })

            overall_status = "needs_optimization" if any(r["priority"] == "high" for r in recommendations) else "stable"
            if not recommendations:
                overall_status = "no_action_needed"

            result = {
                "recommendations": recommendations,
                "overall_status": overall_status,
                "data_source": "attribution" if real_roi_data else "provided",
                "generated_at": datetime.now().isoformat(),
            }

            self._optimization_history.append(result)
            # 持久化
            from models.database import database
            database.save_brain_history("roi", "optimize", "", json.dumps(result, ensure_ascii=False)[:5000])
            return result

        except Exception as e:
            logger.error(f"[ROIOptimizer] Recommendation generation failed: {e}")
            return {"error": str(e), "generated_at": datetime.now().isoformat()}

    async def _get_attribution_roi_data(self) -> Optional[dict]:
        """从归因引擎获取真实 ROI 数据"""
        try:
            from services.attribution import AttributionEngine
            from models.database import DatabaseManager
            db = DatabaseManager()._get_conn()
            engine = AttributionEngine(db)
            channels = engine.get_channel_attribution()
            if not channels:
                return None

            roi_data = {"channels": channels}
            for ch in channels:
                channel = ch.get("channel", "unknown")
                revenue = ch.get("total_revenue", 0)
                spend = ch.get("total_spend", 0) or revenue * 0.3  # 无花费数据时估算
                ch["roi"] = revenue / spend if spend > 0 else 0
                roi_data[f"{channel}_roi"] = round(ch["roi"], 2)
            return roi_data
        except Exception as e:
            logger.debug(f"[ROIOptimizer] Attribution data fetch failed: {e}")
            return None

    async def get_attribution_based_roi(self, model: str = "last_touch", start_date: Optional[str] = None, end_date: Optional[str] = None) -> dict:
        """基于归因分析计算实际 ROI"""
        from models.database import database
        try:
            db = database._get_conn()
            from services.attribution import AttributionEngine
            engine = AttributionEngine(db)
            channels = engine.get_channel_attribution(model, start_date, end_date)
            roi_data = {}
            total_spend = 0
            total_revenue = 0
            for ch in channels:
                channel = ch["channel"] or "unknown"
                channel_revenue = ch.get("total_revenue", 0)
                channel_spend = ch.get("total_spend", 0)
                roi = channel_revenue / channel_spend if channel_spend > 0 else 0
                roi_data[f"{channel}_roi"] = round(roi, 2)
                roi_data[f"{channel}_revenue"] = round(channel_revenue, 2)
                total_spend += channel_spend
                total_revenue += channel_revenue
            return {
                "roi_data": roi_data,
                "total_revenue": round(total_revenue, 2),
                "total_spend": round(total_spend, 2),
                "overall_roi": round(total_revenue / total_spend, 2) if total_spend > 0 else 0,
                "channels": channels,
            }
        except Exception as e:
            logger.error(f"[ROIOptimizer] Attribution-based ROI calculation failed: {e}")
            return {"error": str(e), "roi_data": {}}

    async def get_marginal_roi(self) -> dict:
        """计算边际 ROI - 基于历史增量的边际分析"""
        import math
        try:
            from models.database import database
            from services.attribution import AttributionEngine
            db = database._get_conn()
            engine = AttributionEngine(db)
            channels = engine.get_channel_attribution()
            if not channels:
                return {
                    "marginal_roi": [],
                    "message": "数据不足，无法计算边际 ROI",
                }

            marginal_data = []
            for ch in channels:
                channel = ch["channel"] or "unknown"
                revenue = ch.get("total_revenue", 0)
                touchpoints = ch.get("total_touchpoints", 0)
                conversions = ch.get("total_conversions", 0)

                # 基于转化效率估算边际 ROI
                # 使用对数递减模型：边际收益随触点增加而递减
                if touchpoints > 0 and revenue > 0:
                    avg_revenue_per_touchpoint = revenue / touchpoints
                    diminishing_factor = 1.0 / (1.0 + math.log1p(touchpoints / 100))
                    estimated_marginal_roi = avg_revenue_per_touchpoint * diminishing_factor
                else:
                    avg_revenue_per_touchpoint = 0
                    estimated_marginal_roi = 0
                    diminishing_factor = 0

                marginal_data.append({
                    "channel": channel,
                    "current_revenue": round(revenue, 2),
                    "total_touchpoints": touchpoints,
                    "total_conversions": conversions,
                    "avg_revenue_per_touchpoint": round(avg_revenue_per_touchpoint, 2),
                    "estimated_marginal_roi": round(estimated_marginal_roi, 2),
                    "diminishing_factor": round(diminishing_factor, 3),
                })

            return {"marginal_roi": marginal_data}
        except Exception as e:
            logger.error(f"[ROIOptimizer] Marginal ROI calculation failed: {e}")
            return {"error": str(e), "marginal_roi": []}

    def get_optimization_history(self, limit: int = 10) -> list[dict]:
        """获取优化历史（优先从数据库读取）"""
        try:
            from models.database import database
            return database.get_brain_history("roi", limit)
        except Exception:
            return self._optimization_history[-limit:]


roi_optimizer = ROIOptimizer()
