"""
KOL 智能匹配引擎
- 根据产品类型、目标人群、预算，自动推荐最优 KOL 组合
"""

import json
from datetime import datetime
from loguru import logger
from utils.llm_client import get_llm_no_stream


KOL_MATCHING_PROMPT = """你是 KOL 运营专家。请根据以下需求，推荐最适合的 KOL 组合。

## 匹配需求
- 产品类型：{product_type}
- 目标人群：{target_audience}
- 预算范围：{budget_range}
- 指定平台：{platform}

## 推荐原则
1. 粉丝画像与目标人群匹配度高
2. 历史合作效果良好
3. 合规记录良好
4. 预算合理

请按照以下 JSON 格式返回 Top 10 推荐：
[
    {{
        "kol_name": "KOL 名称",
        "platform": "主要平台",
        "follower_count": 粉丝数,
        "match_score": 0.0-1.0,  # 匹配度评分
        "avg_engagement_rate": 0.0-1.0,  # 平均互动率
        "estimated_cost": 预估合作费用,
        "estimated_roi": 预估 ROI,
        "rationale": "推荐理由"
    }}
]

只返回 JSON 数组。
"""


class KOLMatchingEngine:
    """KOL 智能匹配引擎"""

    def __init__(self):
        self._recommendations: list[dict] = []

    async def match_kols(
        self,
        product_type: str = "",
        target_audience: str = "",
        budget_range: str = "",
        platform: str = "",
        limit: int = 10,
    ) -> list[dict]:
        """智能匹配 KOL"""
        prompt = KOL_MATCHING_PROMPT.format(
            product_type=product_type or "OTC 常用药",
            target_audience=target_audience or "25-45岁城市白领",
            budget_range=budget_range or "1-10万/月",
            platform=platform or "全平台",
        )

        logger.info(f"[KOLMatching] Matching KOLs for: {product_type}")

        try:
            llm = get_llm_no_stream()
            response = await llm.ainvoke(prompt)
            text = response.content.strip()

            if text.startswith("```"):
                text = text.split("\n", 1)[-1]
            if text.endswith("```"):
                text = text.rsplit("\n", 1)[0]

            kols = json.loads(text)
            result = kols[:limit]

            for kol in result:
                kol["matched_at"] = datetime.now().isoformat()

            self._recommendations.extend(result)
            return result

        except Exception as e:
            logger.error(f"[KOLMatching] KOL matching failed: {e}")
            return []

    def get_recommendation_history(self, limit: int = 10) -> list[dict]:
        """获取推荐历史"""
        return self._recommendations[-limit:]

    def get_stats(self) -> dict:
        """获取统计信息"""
        return {
            "total_matches": len(self._recommendations),
        }


kol_matching = KOLMatchingEngine()
