"""
Telegram Notification Service - 外部通知通道

- 紧急差评 → 即时推送
- 库存低于安全线 → 即时推送
- 日报摘要 → 每天定时发送
"""

import httpx
import json
from typing import Optional
from loguru import logger
from pydantic import BaseModel


class TelegramConfig(BaseModel):
    """Telegram Bot 配置"""
    enabled: bool = False
    bot_token: str = ""  # 从环境变量或配置文件读取
    chat_id: str = ""


class TelegramNotifier:
    """Telegram 通知服务"""

    def __init__(self, config: TelegramConfig | None = None):
        self.config = config or TelegramConfig()
        self._base_url = "https://api.telegram.org/bot"

    @property
    def is_enabled(self) -> bool:
        return self.config.enabled and bool(self.config.bot_token) and bool(self.config.chat_id)

    async def send_message(self, text: str, parse_mode: str = "HTML") -> bool:
        """发送 Telegram 消息"""
        if not self.is_enabled:
            logger.debug("[Telegram] Not enabled, skipping message")
            return False

        url = f"{self._base_url}{self.config.bot_token}/sendMessage"
        payload = {
            "chat_id": self.config.chat_id,
            "text": text,
            "parse_mode": parse_mode,
        }

        try:
            async with httpx.AsyncClient(timeout=10) as client:
                response = await client.post(url, json=payload)
                if response.status_code == 200:
                    logger.info(f"[Telegram] Message sent successfully")
                    return True
                else:
                    logger.error(f"[Telegram] Failed: {response.status_code} - {response.text}")
                    return False
        except Exception as e:
            logger.error(f"[Telegram] Send error: {e}")
            return False

    async def send_stock_alert(self, low_stock_count: int, items: list[dict]) -> bool:
        """发送库存预警通知"""
        text = (
            f"📦 <b>库存预警</b>\n\n"
            f"发现 <b>{low_stock_count}</b> 个商品库存低于安全线\n\n"
            f"⚠️ 需要关注的商品：\n"
        )
        for item in items[:5]:
            text += f"• {item.get('product_name', 'Unknown')} (库存: {item.get('quantity', 0)})\n"

        text += f"\n请及时补货避免影响销售！"
        return await self.send_message(text)

    async def send_comment_alert(self, negative_count: int, total_analyzed: int) -> bool:
        """发送评论预警通知"""
        text = (
            f"💬 <b>评论预警</b>\n\n"
            f"最新扫描发现 <b>{negative_count}</b> 条负面评论\n"
            f"（共分析 {total_analyzed} 条评论）\n\n"
            f"建议立即处理高严重度评论，避免影响转化率。"
        )
        return await self.send_message(text)

    async def send_ad_alert(self, high_acos_count: int, campaigns: list[dict]) -> bool:
        """发送广告预警通知"""
        text = (
            f"📊 <b>广告预警</b>\n\n"
            f"发现 <b>{high_acos_count}</b> 个广告 ACOS 超过 35%\n\n"
            f"⚠️ 需要优化的广告：\n"
        )
        for c in campaigns[:5]:
            text += f"• {c.get('name', 'Unknown')} (ACOS: {c.get('acos', 0)}%)\n"

        text += f"\n建议暂停低效广告或优化关键词。"
        return await self.send_message(text)

    async def send_daily_report(self, report_data: dict) -> bool:
        """发送日报摘要"""
        text = (
            f"📋 <b>MediaClaw 医药新媒体日报</b>\n\n"
            f"📊 今日数据摘要：\n"
            f"• 患者互动: {report_data.get('patient_interactions', 0)}\n"
            f"• 内容发布: {report_data.get('content_published', 0)}\n"
            f"• 合规审核: {report_data.get('compliance_checks', 0)}\n"
            f"• 互动率: {report_data.get('engagement_rate', 0):.1f}%\n\n"
            f"⚠️ 待处理事项：\n"
            f"• 待审核内容: {report_data.get('pending_content', 0)}\n"
            f"• 药品库存预警: {report_data.get('stock_alerts', 0)}\n"
            f"• 负面反馈: {report_data.get('negative_feedback', 0)}\n\n"
            f"查看详情: MediaClaw Dashboard"
        )
        return await self.send_message(text)


# ─── 全局实例 ─────────────────────────────────────────

def get_telegram_notifier() -> TelegramNotifier:
    """获取 Telegram 通知器实例"""
    import os
    config = TelegramConfig(
        enabled=os.getenv("TELEGRAM_ENABLED", "false").lower() == "true",
        bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        chat_id=os.getenv("TELEGRAM_CHAT_ID", ""),
    )
    return TelegramNotifier(config)


telegram_notifier = get_telegram_notifier()
