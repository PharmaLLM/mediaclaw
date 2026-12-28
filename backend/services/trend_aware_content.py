from typing import Optional
from loguru import logger
from models.database import DatabaseManager, database


class TrendAwareContentService:
    """趋势感知内容生成服务 - 集成 trend_data + trend_data 表数据用于内容生成上下文"""

    def __init__(self):
        self._mgr = DatabaseManager()

    def _get_conn(self):
        return self._mgr._get_conn()

    def get_trending_keywords(self, platform: str = "", limit: int = 20) -> list[dict]:
        conn = self._get_conn()
        query = "SELECT keyword, platform, search_volume, trend_direction, recorded_at FROM trend_data WHERE 1=1"
        params = []
        if platform:
            query += " AND platform = ?"
            params.append(platform)
        query += " ORDER BY search_volume DESC LIMIT ?"
        params.append(limit)
        cursor = conn.execute(query, params)
        columns = [desc[0] for desc in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def get_trend_context_for_generation(self, platform: str = "", limit: int = 10) -> str:
        trending = self.get_trending_keywords(platform=platform, limit=limit)
        if not trending:
            return ""

        lines = []
        for item in trending:
            direction = item.get("trend_direction", "stable")
            volume = item.get("search_volume", 0)
            arrow = "📈" if direction == "up" else "📉" if direction == "down" else "➡️"
            lines.append(f"{arrow} {item['keyword']} (搜索量: {volume}, 趋势: {direction})")

        return "\n".join(lines)

    def get_trend_enhanced_prompt(self, base_prompt: str, platform: str = "",
                                   tone: str = "", topic: str = "") -> str:
        trend_context = self.get_trend_context_for_generation(platform=platform)

        if not trend_context:
            return base_prompt

        trend_section = f"""
## 当前趋势数据
以下关键词/趋势在最近的数据中表现活跃，请在生成内容时适当融入这些元素，
让内容更有时代感和吸引力：

{trend_context}

请基于以上趋势，让生成的 Hook/文案更具时效性和吸引力。
"""
        return base_prompt + trend_section

    async def get_ab_test_variants(self, hook: str, platform: str = "", tone: str = "",
                              num_variants: int = 3) -> list[dict]:
        """生成 A/B 测试变体 - 为同一个 Hook 生成不同版本"""
        from utils.llm_client import get_llm_no_stream
        from langchain_core.messages import HumanMessage, SystemMessage

        system_prompt = """你是 A/B 测试文案优化专家。请为同一个 Hook 生成多个不同版本，
每个版本应该有独特的切入点和表达方式，用于 A/B 测试效果对比。"""

        variant_prompt = (
            f"请为以下 Hook 生成 {num_variants} 个 A/B 测试变体：\n\n"
            f"**原始 Hook**: {hook}\n"
            f"**平台**: {platform}\n"
            f"**语气**: {tone}\n\n"
            f"每个变体应该:\n"
            f"1. 保持核心信息不变\n"
            f"2. 使用不同的切入点和表达方式\n"
            f"3. 有明显的情绪/风格差异\n"
            f"4. 返回 JSON 格式: [{{\"variant\": \"变体文案\", \"style\": \"风格描述\", \"rationale\": \"设计理由\"}}]"
        )

        try:
            llm = get_llm_no_stream()
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=variant_prompt),
            ]
            response = await llm.ainvoke(messages)
            content = response.content
            return content
        except Exception as e:
            logger.error(f"AB test variant generation failed: {e}")
            return ""

    async def generate_script_starter(self, hook: str, platform: str = "",
                                 tone: str = "", topic: str = "") -> str:
        """生成 Script Starter - 基于 Hook 生成后续 3-5 句话"""
        from utils.llm_client import get_llm_no_stream
        from langchain_core.messages import HumanMessage, SystemMessage

        system_prompt = """你是短视频脚本创作专家。请根据给定的 Hook（开头语），
生成一段包含 3-5 句话的 Script Starter（脚本开头），建立 momentum 并引导观众继续观看。"""

        starter_prompt = (
            f"请基于以下 Hook 生成 Script Starter：\n\n"
            f"**Hook**: {hook}\n"
            f"**平台**: {platform}\n"
            f"**语气**: {tone}\n"
            f"**主题**: {topic}\n\n"
            f"要求:\n"
            f"1. 生成 3-5 句话，建立 momentum\n"
            f"2. 自然过渡到核心内容\n"
            f"3. 保持观众好奇心\n"
            f"4. 符合 {platform} 的叙事节奏\n"
            f"5. 使用 {tone} 的语气"
        )

        try:
            llm = get_llm_no_stream()
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=starter_prompt),
            ]
            response = await llm.ainvoke(messages)
            return response.content if hasattr(response, 'content') else str(response)
        except Exception as e:
            logger.error(f"Script starter generation failed: {e}")
            return ""


trend_aware_service = TrendAwareContentService()
