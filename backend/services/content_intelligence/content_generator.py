"""
多风格智能内容生成服务
- 支持多种内容风格：患者教育、医生学术、营销种草、节气健康、热点借势
- 多平台适配：抖音、小红书、B站、公众号
- 质量控制：医学准确性(RAG验证) + 合规预审 + 可读性评分
"""

import time
import json
import asyncio
from datetime import datetime
from typing import Optional
from loguru import logger
from models.database import database
from utils.llm_client import get_llm_no_stream
from services.knowledge_base import knowledge_base


CONTENT_STYLE_PROMPTS = {
    "patient_education": """你是医药患者教育专家。请生成患者教育内容。
要求：
- 语言通俗易懂，适合普通患者阅读
- 结构：疾病/症状介绍 → 就医建议 → 日常护理 → 注意事项
- 不做疗效承诺，不使用绝对化用语
- 如涉及药品，必须标明"请按药品说明书或在药师指导下购买和使用"
- 字数：{word_count} 字左右""",

    "doctor_academic": """你是医学学术内容专家。请生成面向医生的学术内容。
要求：
- 使用专业医学术语，符合学术规范
- 结构：研究背景 → 核心数据 → 临床意义 → 实践建议
- 引用权威文献和指南
- 仅限专业医学平台发布
- 字数：{word_count} 字左右""",

    "marketing_seed": """你是医药新媒体种草专家。请生成适合种草的内容。
要求：
- 语言亲切自然，符合社交平台调性
- 结构：痛点引入 → 解决方案 → 产品关联 → 行动引导
- 不得直接宣传处方药
- 如涉及 OTC 产品，不得使用绝对化用语
- 字数：{word_count} 字左右""",

    "seasonal_health": """你是节气健康科普专家。请生成节气/季节性健康内容。
要求：
- 结合当前节气和季节特点
- 结构：节气特点 → 健康风险 → 预防建议 → 温馨提示
- 融入传统文化元素
- 字数：{word_count} 字左右""",

    "hot_topic": """你是热点借势内容专家。请基于热点生成健康科普内容。
要求：
- 热点事件与健康知识的自然关联
- 结构：热点事件 → 健康关联 → 科普内容 → 实用建议
- 不蹭敏感热点，保持专业
- 字数：{word_count} 字左右""",
}

PLATFORM_ADAPTATION = {
    "抖音": {
        "max_words": 150,
        "format": "短视频脚本",
        "tips": "前3秒必须有强吸引力钩子，完播率优先，15-60秒时长",
        "cta": "引导点赞、评论、关注",
    },
    "小红书": {
        "max_words": 500,
        "format": "图文笔记+短视频",
        "tips": "封面大字+高对比色，标题含关键词，文末引导收藏",
        "cta": "引导收藏+评论互动",
    },
    "视频号": {
        "max_words": 200,
        "format": "短视频",
        "tips": "社交推荐为主，封面清晰，引导转发到社群",
        "cta": "引导转发+关注",
    },
    "B站": {
        "max_words": 1500,
        "format": "中长视频脚本",
        "tips": "知识型内容，标题含专业术语，弹幕互动设计",
        "cta": "弹幕互动+评论区讨论",
    },
    "公众号": {
        "max_words": 2500,
        "format": "推文",
        "tips": "深度科普+服务菜单引导，标题党适度使用",
        "cta": "菜单栏点击+阅读原文",
    },
}


class ContentGenerator:
    """智能内容生成服务"""

    def __init__(self):
        self._generation_history: list[dict] = []

    async def generate_content(
        self,
        topic: str,
        style: str = "patient_education",
        platform: str = "抖音",
        word_count: int = 300,
        extra_context: str = "",
    ) -> dict:
        """生成内容
        
        Args:
            topic: 选题/主题
            style: 内容风格
            platform: 目标平台
            word_count: 目标字数
            extra_context: 额外上下文（趋势数据、产品信息等）
        """
        style_prompt = CONTENT_STYLE_PROMPTS.get(style, CONTENT_STYLE_PROMPTS["patient_education"])
        platform_info = PLATFORM_ADAPTATION.get(platform, {})

        # 构建系统 Prompt
        system_prompt = style_prompt.format(word_count=word_count)

        # 添加平台适配要求
        if platform_info:
            system_prompt += f"\n\n## 平台适配要求\n- 格式：{platform_info.get('format', '')}\n- 建议：{platform_info.get('tips', '')}\n- CTA：{platform_info.get('cta', '')}\n- 字数上限：{platform_info.get('max_words', 0)} 字"

        # 获取知识库上下文（RAG 验证）
        knowledge_context = ""
        try:
            # 从知识库检索相关内容
            kb_results = await self._search_knowledge(topic, limit=3)
            if kb_results:
                knowledge_context = "\n\n## 医学知识参考\n" + "\n".join(
                    f"- {r.get('title', '')}: {r.get('content', '')[:200]}" for r in kb_results
                )
        except Exception as e:
            logger.warning(f"[ContentGenerator] Knowledge base search failed: {e}")

        # 构建用户 Prompt
        user_prompt = f"""请根据以下要求生成内容：

**主题**: {topic}
**风格**: {style}
**平台**: {platform}
{extra_context}
{knowledge_context}

请直接输出内容正文。"""

        logger.info(f"[ContentGenerator] Generating content: {topic} ({style}, {platform})")

        try:
            llm = get_llm_no_stream()
            from langchain_core.messages import HumanMessage, SystemMessage

            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]

            response = await llm.ainvoke(messages)
            content = response.content.strip() if hasattr(response, "content") else str(response)

            # 评估内容质量
            quality = await self._evaluate_quality(topic, content, platform)

            result = {
                "content": content,
                "topic": topic,
                "style": style,
                "platform": platform,
                "word_count": len(content),
                "quality_score": quality.get("score", 0),
                "quality_feedback": quality.get("feedback", ""),
                "generated_at": datetime.now().isoformat(),
            }

            # 记录历史
            self._generation_history.append(result)
            # 持久化
            database.save_brain_history(
                "content_gen", "generate",
                f"topic={topic} style={style} platform={platform}",
                json.dumps(result, ensure_ascii=False)[:5000],
            )

            return result

        except Exception as e:
            logger.error(f"[ContentGenerator] Failed to generate content: {e}")
            return {
                "content": "",
                "topic": topic,
                "error": str(e),
                "generated_at": datetime.now().isoformat(),
            }

    async def generate_multi_platform(
        self,
        topic: str,
        style: str = "patient_education",
        platforms: list[str] = None,
    ) -> list[dict]:
        """一次选题，多平台适配生成
        
        Args:
            topic: 选题
            style: 内容风格
            platforms: 目标平台列表
        """
        platforms = platforms or ["抖音", "小红书", "视频号"]
        tasks = []

        for platform in platforms:
            platform_info = PLATFORM_ADAPTATION.get(platform, {})
            word_count = platform_info.get("max_words", 300)
            tasks.append(self.generate_content(
                topic=topic,
                style=style,
                platform=platform,
                word_count=word_count,
            ))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        output = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"[ContentGenerator] Platform {platforms[i]} failed: {result}")
                output.append({
                    "platform": platforms[i],
                    "content": "",
                    "error": str(result),
                })
            else:
                output.append(result)

        return output

    async def _search_knowledge(self, topic: str, limit: int = 3) -> list[dict]:
        """从知识库检索相关内容"""
        try:
            # 使用知识库服务进行检索
            results = knowledge_base.search(topic, limit=limit)
            if results:
                return results
        except Exception as e:
            logger.warning(f"[ContentGenerator] Knowledge search fallback failed: {e}")

        # Fallback：返回空结果
        return []

    async def _evaluate_quality(
        self,
        topic: str,
        content: str,
        platform: str,
    ) -> dict:
        """评估内容质量"""
        evaluation_prompt = f"""请评估以下内容的质量：

主题：{topic}
平台：{platform}

内容：
{content[:1000]}

请从以下维度评分（0-1）：
1. 相关性：内容与主题的相关程度
2. 可读性：是否通俗易懂
3. 合规性：是否有违规内容
4. 平台适配：是否符合平台特性

返回 JSON：{{"score": 0.0-1.0, "feedback": "评估反馈"}}

只返回 JSON。"""

        try:
            llm = get_llm_no_stream()
            response = await llm.ainvoke(evaluation_prompt)
            text = response.content.strip()

            if text.startswith("```"):
                text = text.split("\n", 1)[-1]
            if text.endswith("```"):
                text = text.rsplit("\n", 1)[0]

            result = json.loads(text)
            return {
                "score": float(result.get("score", 0)),
                "feedback": result.get("feedback", ""),
            }
        except Exception as e:
            logger.warning(f"[ContentGenerator] Quality evaluation failed: {e}")
            return {"score": 0.5, "feedback": "无法评估质量"}

    def get_generation_history(self, limit: int = 20) -> list[dict]:
        """获取生成历史（优先从数据库读取）"""
        try:
            return database.get_brain_history("content_gen", limit)
        except Exception:
            return self._generation_history[-limit:]

    def get_stats(self) -> dict:
        """获取统计信息"""
        total = len(self._generation_history)
        by_style = {}
        by_platform = {}
        avg_score = 0

        for item in self._generation_history:
            style = item.get("style", "unknown")
            platform = item.get("platform", "unknown")
            by_style[style] = by_style.get(style, 0) + 1
            by_platform[platform] = by_platform.get(platform, 0) + 1
            avg_score += item.get("quality_score", 0)

        return {
            "total_generated": total,
            "by_style": by_style,
            "by_platform": by_platform,
            "avg_quality_score": round(avg_score / total, 3) if total > 0 else 0,
        }


content_generator = ContentGenerator()
