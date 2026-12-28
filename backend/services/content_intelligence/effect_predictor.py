"""
内容效果预测服务
- 基于内容特征 + 历史表现 + 发布时间 + 平台算法
- 输出预期播放量/互动率/转化率 + 优化建议
"""

import json
from datetime import datetime
from typing import Optional
from loguru import logger
from models.database import database
from utils.llm_client import get_llm_no_stream


EFFECT_PREDICTION_PROMPT = """你是医药新媒体效果预测专家。请基于以下信息，预测这条内容的发布效果。

## 内容信息
- 标题：{title}
- 平台：{platform}
- 内容类型：{content_type}
- 内容字数：{word_count}

## 内容正文（摘要）
{content_preview}

## 历史表现参考（同平台/同类型平均数据）
{history_stats}

请按照以下 JSON 格式返回预测结果：
{{
    "estimated_views": {{
        "min": 100,
        "max": 1000,
        "most_likely": 500
    }},
    "estimated_likes": {{
        "min": 10,
        "max": 100,
        "most_likely": 50
    }},
    "estimated_comments": {{
        "min": 1,
        "max": 20,
        "most_likely": 10
    }},
    "estimated_shares": {{
        "min": 1,
        "max": 50,
        "most_likely": 20
    }},
    "predicted_engagement_rate": 0.05,  # 预期互动率
    "confidence": 0.7,  # 预测置信度 0-1
    "optimization_suggestions": [
        "具体优化建议1",
        "具体优化建议2"
    ],
    "best_publish_time": "建议发布时间"
}}

注意：
1. 数据必须合理，符合平台常态范围
2. 考虑季节性、周末/工作日因素
3. 给出具体可执行的优化建议

只返回 JSON，不要有其他内容。
"""


class EffectPredictor:
    """内容效果预测服务"""

    def __init__(self):
        pass

    def _get_history_stats(self, platform: str, content_type: str) -> str:
        """获取历史统计数据"""
        conn = database._get_conn()

        # 从 content_metrics 获取平均数据（使用实际存在的列）
        cursor = conn.execute("""
            SELECT
                AVG(impressions) as avg_views,
                AVG(clicks) as avg_clicks,
                AVG(conversions) as avg_conversions,
                AVG(revenue) as avg_revenue,
                AVG(engagement_rate) as avg_engagement,
                AVG(ctr) as avg_ctr,
                COUNT(*) as count
            FROM content_metrics
        """)
        row = cursor.fetchone()
        if row and row[6] and row[6] > 0:
            cols = [desc[0] for desc in cursor.description]
            stats = dict(zip(cols, row))
            return (
                f"历史内容表现数据（{int(stats.get('count', 0))} 条记录）：\n"
                f"- 平均曝光量：{stats.get('avg_views', 0):.0f}\n"
                f"- 平均点击数：{stats.get('avg_clicks', 0):.0f}\n"
                f"- 平均转化数：{stats.get('avg_conversions', 0):.0f}\n"
                f"- 平均收入：{stats.get('avg_revenue', 0):.2f}\n"
                f"- 平均互动率：{stats.get('avg_engagement', 0):.2%}\n"
                f"- 平均CTR：{stats.get('avg_ctr', 0):.2%}"
            )

        return "暂无历史数据，请基于平台常规表现进行预测"

    async def predict_effect(
        self,
        title: str,
        content: str,
        platform: str,
        content_type: str = "科普",
    ) -> dict:
        """预测内容效果
        
        Args:
            title: 标题
            content: 正文
            platform: 目标平台
            content_type: 内容类型
        """
        history_stats = self._get_history_stats(platform, content_type)

        prompt = EFFECT_PREDICTION_PROMPT.format(
            title=title,
            platform=platform,
            content_type=content_type,
            word_count=len(content),
            content_preview=content[:300],
            history_stats=history_stats,
        )

        logger.info(f"[EffectPredictor] Predicting effect for: {title}")

        try:
            llm = get_llm_no_stream()
            response = await llm.ainvoke(prompt)
            text = response.content.strip()

            if text.startswith("```"):
                text = text.split("\n", 1)[-1]
            if text.endswith("```"):
                text = text.rsplit("\n", 1)[0]

            result = json.loads(text)
            result["predicted_at"] = datetime.now().isoformat()
            return result

        except Exception as e:
            logger.error(f"[EffectPredictor] Prediction failed: {e}")
            return {
                "estimated_views": {"min": 0, "max": 0, "most_likely": 0},
                "estimated_likes": {"min": 0, "max": 0, "most_likely": 0},
                "estimated_comments": {"min": 0, "max": 0, "most_likely": 0},
                "estimated_shares": {"min": 0, "max": 0, "most_likely": 0},
                "predicted_engagement_rate": 0,
                "confidence": 0,
                "optimization_suggestions": ["预测失败，请检查输入"],
                "error": str(e),
                "predicted_at": datetime.now().isoformat(),
            }

    async def compare_predictions(self, variants: list[dict]) -> dict:
        """对比多个内容版本的预测效果

        Args:
            variants: [{"title": "...", "content": "...", "version": "A", "platform": "抖音", "content_type": "科普"}, ...]
        """
        import asyncio

        async def predict(variant):
            return await self.predict_effect(
                title=variant.get("title", ""),
                content=variant.get("content", ""),
                platform=variant.get("platform", "抖音"),
                content_type=variant.get("content_type", "科普"),
            )

        # 并行预测所有版本
        results = await asyncio.gather(
            *[predict(v) for v in variants],
            return_exceptions=True,
        )

        # 汇总对比
        comparisons = []
        best_version = None
        best_engagement = -1

        for i, result in enumerate(results):
            variant = variants[i]
            version = variant.get("version", f"V{i+1}")

            if isinstance(result, Exception):
                comparisons.append({
                    "version": version,
                    "title": variant.get("title", ""),
                    "prediction": None,
                    "error": str(result),
                })
            else:
                engagement = result.get("predicted_engagement_rate", 0)
                confidence = result.get("confidence", 0)
                comparisons.append({
                    "version": version,
                    "title": variant.get("title", ""),
                    "prediction": result,
                    "predicted_engagement_rate": engagement,
                    "confidence": confidence,
                })
                if engagement > best_engagement:
                    best_engagement = engagement
                    best_version = version

        return {
            "variants": comparisons,
            "recommendation": f"推荐版本 {best_version}（预期互动率 {best_engagement:.2%}）" if best_version else "所有版本预测失败",
            "best_version": best_version,
            "note": "置信度基于历史数据量，数据不足时置信度较低，建议以实际测试结果为准",
        }


effect_predictor = EffectPredictor()
