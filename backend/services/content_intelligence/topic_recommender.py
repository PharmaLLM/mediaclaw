"""
AI 选题推荐引擎
- 基于热点趋势 + 历史内容表现 + 竞品动态 + 季节性规律
- 输出每周 Top 10 选题建议 + 置信度评分
"""

import time
import json
from datetime import datetime
from typing import Optional
from loguru import logger
from models.database import database
from services.trend_aware_content import trend_aware_service
from utils.llm_client import get_llm_no_stream


TOPIC_RECOMMENDATION_PROMPT = """你是一个专业的医药新媒体内容策划专家。请根据以下数据，推荐本周最佳的内容选题。

## 当前热点趋势
{trending_data}

## 历史高表现内容特征
{history_data}

## 产品信息
{product_context}

## 平台特性
{platform_context}

请按照以下 JSON 格式返回 Top {limit} 个选题建议：
[
    {{
        "title": "选题标题",
        "description": "选题详细描述",
        "content_type": "内容类型（科普/用药指导/患者故事/节气健康/热点借势/医生学术）",
        "target_audience": "目标受众",
        "platforms": ["适合的平台：抖音/小红书/视频号/B站/公众号"],
        "keywords": ["关键词列表"],
        "confidence": 0.0-1.0,  # 置信度评分
        "rationale": "推荐理由",
        "estimated_engagement": "预期互动量（高/中/低）",
        "urgency": "紧急程度（high/normal/low）"
    }}
]

要求：
1. 选题必须符合医药合规要求（不得使用绝对化用语，不做疗效承诺）
2. 优先考虑 OTC 品种的内容（可直接关联产品）
3. 考虑季节性和时效性
4. 每个选题应该有明确的目标受众和内容类型

只返回 JSON 数组，不要有其他内容。
"""


class TopicRecommender:
    """AI 选题推荐引擎"""

    def __init__(self):
        self._recommendation_cache: dict = {}

    def _get_trending_data(self, platform: str = "", limit: int = 20) -> str:
        """获取热点趋势数据"""
        keywords = trend_aware_service.get_trending_keywords(platform=platform, limit=limit)
        if not keywords:
            return "暂无热点数据"

        lines = []
        for kw in keywords:
            direction = kw.get("trend_direction", "stable")
            volume = kw.get("search_volume", 0)
            arrow = "📈上升" if direction == "up" else "📉下降" if direction == "down" else "➡️稳定"
            lines.append(f"- {kw['keyword']}: {arrow}, 搜索量 {volume}")

        return "\n".join(lines)

    def _get_history_data(self, limit: int = 10) -> str:
        """获取历史高表现内容特征"""
        conn = database._get_conn()

        # 查询高互动内容
        cursor = conn.execute("""
            SELECT title, platform, engagement_rate 
            FROM content_metrics 
            WHERE engagement_rate > 0.05 
            ORDER BY engagement_rate DESC 
            LIMIT ?
        """, (limit,))
        rows = cursor.fetchall()

        if not rows:
            return "暂无历史表现数据"

        columns = [desc[0] for desc in cursor.description]
        top_content = [dict(zip(columns, row)) for row in rows]

        lines = ["历史高表现内容特征："]
        for item in top_content:
            lines.append(
                f"- 《{item.get('title', 'N/A')}》 ({item.get('platform', '')}) - 互动率 {item.get('engagement_rate', 0):.1%}"
            )

        # 统计高表现内容类型
        cursor = conn.execute("""
            SELECT content_type, COUNT(*) as count, AVG(engagement_rate) as avg_engagement
            FROM content_metrics
            WHERE engagement_rate > 0.03
            GROUP BY content_type
            ORDER BY avg_engagement DESC
        """)
        type_stats = cursor.fetchall()
        if type_stats:
            lines.append("\n高表现内容类型统计：")
            type_cols = [desc[0] for desc in cursor.description]
            for stat in [dict(zip(type_cols, row)) for row in type_stats]:
                lines.append(f"- {stat.get('content_type', '')}: {stat.get('count', 0)} 篇，平均互动率 {stat.get('avg_engagement', 0):.1%}")

        return "\n".join(lines)

    def _get_seasonal_context(self) -> str:
        """获取季节性上下文"""
        now = datetime.now()
        month = now.month

        seasonal_topics = {
            1: "冬季保暖/流感预防/新年健康",
            2: "春节健康/肠胃保养/节后调理",
            3: "春季过敏/换季感冒/养生保健",
            4: "春游健康/防晒指南/过敏防护",
            5: "夏日将至/防暑降温/皮肤保养",
            6: "夏季肠胃/儿童健康/旅行用药",
            7: "高温防护/中暑预防/暑期健康",
            8: "开学季健康/免疫力提升/秋季预防",
            9: "换季防护/秋季养生/开学健康",
            10: "秋冬交替/感冒高发/关节保养",
            11: "双十一健康购物/冬季储备/免疫力",
            12: "年终健康总结/冬季保养/新年规划",
        }

        return f"当前月份：{month}月\n季节性关注点：{seasonal_topics.get(month, '常规健康话题')}"

    async def recommend_topics(
        self,
        product_context: str = "",
        platform: str = "",
        limit: int = 10,
        force_refresh: bool = False,
    ) -> list[dict]:
        """推荐选题
        
        Args:
            product_context: 产品信息（品种、适应症、目标受众等）
            platform: 指定平台
            limit: 推荐数量
            force_refresh: 强制刷新（不使用缓存）
        """
        # 检查缓存
        cache_key = f"topics:{platform}:{product_context[:50]}"
        if not force_refresh and cache_key in self._recommendation_cache:
            cached = self._recommendation_cache[cache_key]
            # 缓存 4 小时
            if time.time() - cached.get("timestamp", 0) < 14400:
                logger.info(f"[TopicRecommender] Using cached recommendations")
                return cached.get("topics", [])

        # 收集数据
        trending = self._get_trending_data(platform=platform)
        history = self._get_history_data()
        seasonal = self._get_seasonal_context()

        platform_info = ""
        if platform:
            platform_map = {
                "抖音": "15-60秒短视频，前3秒必须抓住注意力，强调完播率",
                "小红书": "图文+短视频，强调收藏率和搜索排名，封面大字+高对比色",
                "视频号": "30-90秒短视频，社交推荐为主，引导转发到社群",
                "B站": "3-10分钟中长视频，知识型内容，弹幕互动+评论区讨论",
                "公众号": "推文+服务菜单，深度科普+患者服务",
            }
            platform_info = platform_map.get(platform, "")

        # 构建 Prompt
        prompt = TOPIC_RECOMMENDATION_PROMPT.format(
            trending_data=trending,
            history_data=history,
            product_context=product_context or "OTC 常用药（感冒药、胃药、皮肤外用药等）",
            platform_context=platform_info or "全平台（抖音、小红书、视频号、B站、公众号）",
            limit=limit,
        )

        logger.info(f"[TopicRecommender] Generating topic recommendations...")

        try:
            llm = get_llm_no_stream()
            response = await llm.ainvoke(prompt)
            response_text = response.content.strip()

            # 解析 JSON
            if response_text.startswith("```"):
                response_text = response_text.split("\n", 1)[-1]
            if response_text.endswith("```"):
                response_text = response_text.rsplit("\n", 1)[0]

            topics = json.loads(response_text)

            # 添加时间戳
            result = []
            for topic in topics[:limit]:
                topic["generated_at"] = datetime.now().isoformat()
                topic["source"] = "ai_recommender"
                result.append(topic)

            # 缓存结果
            self._recommendation_cache[cache_key] = {
                "topics": result,
                "timestamp": time.time(),
            }

            # 存储到数据库
            self._save_recommendations(result)

            logger.info(f"[TopicRecommender] Generated {len(result)} topic recommendations")
            return result

        except Exception as e:
            logger.error(f"[TopicRecommender] Failed to generate recommendations: {e}")
            return []

    def _save_recommendations(self, topics: list[dict]):
        """存储推荐选题到数据库"""
        conn = database._get_conn()
        for topic in topics:
            try:
                conn.execute(
                    """INSERT INTO content_topics (topic, platform, priority) 
                       VALUES (?, ?, ?)""",
                    (
                        topic.get("title", ""),
                        ",".join(topic.get("platforms", [])),
                        topic.get("urgency", "normal"),
                    ),
                )
            except Exception as e:
                logger.warning(f"[TopicRecommender] Failed to save topic: {e}")
        conn.commit()

    def get_recommendation_history(self, limit: int = 20) -> list[dict]:
        """获取推荐历史"""
        conn = database._get_conn()
        cursor = conn.execute(
            """SELECT * FROM content_topics 
               ORDER BY created_at DESC LIMIT ?""",
            (limit,),
        )
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def clear_cache(self):
        """清理缓存"""
        self._recommendation_cache.clear()
        logger.info("[TopicRecommender] Cache cleared")


topic_recommender = TopicRecommender()
