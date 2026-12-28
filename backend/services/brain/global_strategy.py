"""
全局策略引擎
- 综合内容、KOL、患者、销售、合规数据，制定全局最优策略
- 输出：本周内容方向、KOL合作清单、预算分配建议
"""

import json
from datetime import datetime
from typing import Optional
from loguru import logger
from utils.llm_client import get_llm_no_stream
from models.database import database


STRATEGY_GENERATION_PROMPT = """你是一个医药新媒体战略顾问。请基于以下系统数据，制定本周的全局运营策略。

## 系统状态概览

### 内容表现
- 近7天发布内容数：{content_count}
- 平均互动率：{avg_engagement}
- Top 3 高表现内容类型：{top_content_types}

### 销售数据
- 近7天销售额：{sales_amount} 元
- 环比变化：{sales_change}%

### 合规状态
- 内容合规通过率：{compliance_rate}%
- 待审核内容数：{pending_review}

### 预算使用
- 总预算：{total_budget} 元
- 已使用：{used_budget} 元
- 剩余：{remaining_budget} 元

## 请制定本周策略

请按照以下 JSON 格式返回策略建议：
{{
    "content_strategy": {{
        "focus_topics": ["本周重点选题方向"],
        "recommended_styles": ["推荐内容风格"],
        "publish_frequency": "每日/每周发布频率建议",
        "platform_priority": ["平台优先级排序"]
    }},
    "kol_strategy": {{
        "cooperation_focus": "合作重点",
        "budget_allocation": "KOL 预算分配建议"
    }},
    "budget_strategy": {{
        "content_production": "内容生产预算比例",
        "kol_cooperation": "KOL 合作预算比例",
        "ad_placement": "投流预算比例",
        "patient_operation": "患者运营预算比例"
    }},
    "compliance_focus": [
        "本周合规重点关注事项"
    ],
    "key_actions": [
        "本周关键行动项1",
        "本周关键行动项2",
        "本周关键行动项3"
    ],
    "risk_warnings": [
        "风险预警"
    ]
}}

只返回 JSON，不要有其他内容。
"""


class GlobalStrategyEngine:
    """全局策略引擎"""

    def __init__(self):
        self._strategy_cache: list[dict] = []

    def _get_content_stats(self) -> dict:
        """获取内容统计数据"""
        conn = database._get_conn()
        try:
            cursor = conn.execute("""
                SELECT COUNT(*) as count, AVG(engagement_rate) as avg_engagement
                FROM content_metrics
            """)
            row = cursor.fetchone()
            if row:
                cols = [desc[0] for desc in cursor.description]
                return dict(zip(cols, row))
        except Exception as e:
            logger.warning(f"[GlobalStrategy] Failed to get content stats: {e}")
        return {"count": 0, "avg_engagement": 0}

    def _get_top_content_types(self) -> str:
        """从数据库获取高表现内容类型"""
        conn = database._get_conn()
        try:
            # content_metrics 没有 content_type 列，从 content_campaigns 获取
            cursor = conn.execute("""
                SELECT cc.platform, COUNT(*) as count
                FROM content_campaigns cc
                JOIN content_metrics cm ON cc.campaign_id = cm.campaign_id
                WHERE cm.engagement_rate > 0.03
                GROUP BY cc.platform
                ORDER BY count DESC
                LIMIT 3
            """)
            rows = cursor.fetchall()
            if rows:
                types = [row[0] for row in rows if row[0]]
                return "、".join(types) if types else "暂无数据"
        except Exception as e:
            logger.warning(f"[GlobalStrategy] Failed to get top content types: {e}")
        return "暂无数据"

    def _get_sales_data(self) -> dict:
        """获取销售数据 — 从 content_metrics 的 revenue 聚合"""
        conn = database._get_conn()
        try:
            cursor = conn.execute("""
                SELECT COALESCE(SUM(revenue), 0) as total, COALESCE(AVG(revenue), 0) as avg_daily
                FROM content_metrics
            """)
            row = cursor.fetchone()
            if row:
                return {"total": row[0], "avg_daily": row[1]}
        except Exception as e:
            logger.warning(f"[GlobalStrategy] Failed to get sales data: {e}")
        return {"total": 0, "avg_daily": 0}

    def _get_sales_change(self) -> str:
        """计算收入环比变化 — 从 content_metrics 的 revenue 聚合"""
        conn = database._get_conn()
        try:
            # 本周收入
            cursor = conn.execute("""
                SELECT COALESCE(SUM(revenue), 0) as total
                FROM content_metrics
                WHERE date >= date('now', '-7 days')
            """)
            row = cursor.fetchone()
            this_week = row[0] if row else 0

            # 上周收入
            cursor = conn.execute("""
                SELECT COALESCE(SUM(revenue), 0) as total
                FROM content_metrics
                WHERE date >= date('now', '-14 days')
                  AND date < date('now', '-7 days')
            """)
            row = cursor.fetchone()
            last_week = row[0] if row else 0

            if last_week > 0:
                change = round((this_week - last_week) / last_week * 100, 1)
                return str(change)
        except Exception as e:
            logger.warning(f"[GlobalStrategy] Failed to calculate sales change: {e}")
        return "0"

    def _get_compliance_stats(self) -> dict:
        """获取合规统计 — 从 compliance_reviews 表"""
        conn = database._get_conn()
        try:
            cursor = conn.execute("""
                SELECT
                    SUM(CASE WHEN review_result = 'approved' THEN 1 ELSE 0 END) as approved,
                    SUM(CASE WHEN review_result = 'pending' OR review_result IS NULL THEN 1 ELSE 0 END) as pending,
                    COUNT(*) as total
                FROM compliance_reviews
            """)
            row = cursor.fetchone()
            if row and row[2] and row[2] > 0:
                return {
                    "approved": row[0] or 0,
                    "pending": row[1] or 0,
                    "total": row[2],
                    "rate": round((row[0] or 0) / row[2] * 100, 1),
                }
        except Exception as e:
            logger.warning(f"[GlobalStrategy] Failed to get compliance stats: {e}")
        return {"approved": 0, "pending": 0, "total": 0, "rate": 100}

    def _get_budget_data(self) -> dict:
        """获取预算数据 — 从 content_campaigns 的 budget 聚合"""
        conn = database._get_conn()
        try:
            cursor = conn.execute("""
                SELECT
                    COALESCE(SUM(budget), 0) as total_budget,
                    COALESCE(SUM(CASE WHEN status = 'completed' THEN budget ELSE 0 END), 0) as used_budget
                FROM content_campaigns
            """)
            row = cursor.fetchone()
            if row:
                total = row[0] or 0
                used = row[1] or 0
                return {
                    "total_budget": total,
                    "used_budget": used,
                    "remaining_budget": total - used,
                }
        except Exception as e:
            logger.warning(f"[GlobalStrategy] Failed to get budget data: {e}")
        return {"total_budget": 0, "used_budget": 0, "remaining_budget": 0}

    async def generate_strategy(self, context: str = "") -> dict:
        """生成本周策略
        
        Args:
            context: 额外上下文信息
        """
        # 收集数据
        content_stats = self._get_content_stats()
        sales_data = self._get_sales_data()
        compliance_stats = self._get_compliance_stats()
        budget_data = self._get_budget_data()

        prompt = STRATEGY_GENERATION_PROMPT.format(
            content_count=content_stats.get("count", 0),
            avg_engagement=f"{content_stats.get('avg_engagement', 0):.2%}",
            top_content_types=self._get_top_content_types(),
            sales_amount=f"{sales_data.get('total', 0):.0f}",
            sales_change=self._get_sales_change(),
            compliance_rate=compliance_stats.get("rate", 100),
            pending_review=compliance_stats.get("pending", 0),
            **budget_data,
        )

        logger.info("[GlobalStrategy] Generating weekly strategy")

        try:
            llm = get_llm_no_stream()
            response = await llm.ainvoke(prompt)
            text = response.content.strip()

            if text.startswith("```"):
                text = text.split("\n", 1)[-1]
            if text.endswith("```"):
                text = text.rsplit("\n", 1)[0]

            strategy = json.loads(text)
            strategy["generated_at"] = datetime.now().isoformat()
            strategy["context"] = context

            # 缓存 + 持久化
            self._strategy_cache.append(strategy)
            database.save_brain_history("strategy", "generate", context[:200], json.dumps(strategy, ensure_ascii=False)[:5000])

            return strategy

        except Exception as e:
            logger.error(f"[GlobalStrategy] Strategy generation failed: {e}")
            return {
                "error": str(e),
                "generated_at": datetime.now().isoformat(),
            }

    def get_strategy_history(self, limit: int = 5) -> list[dict]:
        """获取策略历史（优先从数据库读取）"""
        try:
            return database.get_brain_history("strategy", limit)
        except Exception:
            return self._strategy_cache[-limit:]

    def get_current_strategy(self) -> Optional[dict]:
        """获取当前策略"""
        if self._strategy_cache:
            return self._strategy_cache[-1]
        try:
            history = database.get_brain_history("strategy", 1)
            if history:
                return json.loads(history[0].get("result_json", "{}"))
        except Exception:
            pass
        return None


global_strategy = GlobalStrategyEngine()
