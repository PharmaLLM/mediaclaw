"""
自动决策与干预引擎
- 异常情况自动响应
- 基于规则 + AI 的智能决策
"""

import time
import json
from datetime import datetime
from enum import Enum
from typing import Optional
from loguru import logger
from models.database import database
from services.event_bus import event_bus, Message, MessageType


class AlertLevel(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class ActionType(str, Enum):
    AUTO_OFFLINE = "auto_offline"
    NOTIFICATION = "notification"
    PAUSE_PUBLISH = "pause_publish"
    ADJUST_BUDGET = "adjust_budget"
    ESCALATE = "escalate"


class AutoDecisionEngine:
    """自动决策与干预引擎"""

    def __init__(self):
        self._decision_history: list[dict] = []
        self._rules = self._init_rules()

    def _init_rules(self) -> list[dict]:
        """初始化决策规则"""
        return [
            {
                "name": "负面舆情干预",
                "condition": "negative_sentiment_spike",
                "threshold": 0.3,
                "actions": [ActionType.AUTO_OFFLINE, ActionType.NOTIFICATION, ActionType.ESCALATE],
                "description": "检测到负面舆情急剧上升",
            },
            {
                "name": "内容异常下架",
                "condition": "compliance_violation_detected",
                "threshold": 1,
                "actions": [ActionType.AUTO_OFFLINE, ActionType.PAUSE_PUBLISH, ActionType.NOTIFICATION],
                "description": "发现严重合规违规内容",
            },
            {
                "name": "预算超支预警",
                "condition": "budget_overrun",
                "threshold": 0.9,
                "actions": [ActionType.ADJUST_BUDGET, ActionType.NOTIFICATION],
                "description": "预算使用超过 90%",
            },
            {
                "name": "互动率异常告警",
                "condition": "engagement_drop",
                "threshold": -0.5,
                "actions": [ActionType.NOTIFICATION],
                "description": "互动率下降超过 50%",
            },
        ]

    async def evaluate_and_act(self, event_type: str, current_value: float, context: dict = None) -> dict:
        """评估事件并自动决策
        
        Args:
            event_type: 事件类型
            current_value: 当前值
            context: 额外上下文
        """
        context = context or {}
        decisions = []

        # 匹配规则
        for rule in self._rules:
            if rule["condition"] != event_type:
                continue

            triggered = False
            if current_value >= rule["threshold"]:
                triggered = True
            elif current_value <= rule["threshold"] and rule["threshold"] < 0:
                triggered = True

            if triggered:
                decision = {
                    "rule_name": rule["name"],
                    "event_type": event_type,
                    "current_value": current_value,
                    "threshold": rule["threshold"],
                    "actions": [a.value for a in rule["actions"]],
                    "description": rule["description"],
                    "executed_at": datetime.now().isoformat(),
                }

                # 执行动作
                await self._execute_actions(rule["actions"], context)

                decisions.append(decision)
                logger.warning(f"[AutoDecision] Rule triggered: {rule['name']} (value={current_value})")

        # 记录
        if decisions:
            self._decision_history.extend(decisions)
            # 持久化
            for d in decisions:
                database.save_brain_history(
                    "decision", d.get("rule_name", "unknown"),
                    f"event={event_type} value={current_value}",
                    json.dumps(d, ensure_ascii=False)[:3000],
                )

        return {
            "decisions": decisions,
            "total_actions": sum(len(d["actions"]) for d in decisions),
        }

    async def _execute_actions(self, actions: list[ActionType], context: dict):
        """执行决策动作"""
        for action in actions:
            if action == ActionType.NOTIFICATION:
                await self._send_notification(context)
            elif action == ActionType.AUTO_OFFLINE:
                await self._auto_offline_content(context)
            elif action == ActionType.PAUSE_PUBLISH:
                await self._pause_publishing(context)
            elif action == ActionType.ADJUST_BUDGET:
                await self._adjust_budget(context)
            elif action == ActionType.ESCALATE:
                await self._escalate(context)

    async def _send_notification(self, context: dict):
        """发送通知"""
        await event_bus.publish(MessageType.ALERT, "auto_decision", {"content": f"自动决策通知: {context.get('description', '系统检测到异常')}", **context})

    async def _auto_offline_content(self, context: dict):
        """自动下架内容"""
        content_id = context.get("content_id", "")
        if content_id:
            try:
                conn = database._get_conn()
                # content_campaigns 是实际存在的内容表
                conn.execute(
                    "UPDATE content_campaigns SET status = 'paused' WHERE campaign_id = ?",
                    (content_id,),
                )
                conn.commit()
                logger.info(f"[AutoDecision] Auto-offline content: {content_id}")
            except Exception as e:
                logger.error(f"[AutoDecision] Failed to offline content: {e}")

    async def _pause_publishing(self, context: dict):
        """暂停发布 - 设置全局发布暂停标志"""
        try:
            conn = database._get_conn()
            # 使用 INSERT OR REPLACE 确保标志存在
            conn.execute(
                "INSERT OR REPLACE INTO system_flags (key, value, updated_at) VALUES ('publishing_paused', '1', datetime('now'))"
            )
            conn.commit()
            logger.warning("[AutoDecision] Publishing paused - system flag set")
            await event_bus.publish(MessageType.ALERT, "auto_decision", {
                "content": "发布已暂停，等待人工审核确认",
                "action": "pause_publishing",
                **context,
            })
        except Exception as e:
            # 表可能不存在，尝试创建
            try:
                conn = database._get_conn()
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS system_flags (
                        key TEXT PRIMARY KEY,
                        value TEXT,
                        updated_at TIMESTAMP
                    )
                """)
                conn.execute(
                    "INSERT OR REPLACE INTO system_flags (key, value, updated_at) VALUES ('publishing_paused', '1', datetime('now'))"
                )
                conn.commit()
                logger.warning("[AutoDecision] Publishing paused - system flag set (table created)")
            except Exception as e2:
                logger.error(f"[AutoDecision] Failed to pause publishing: {e2}")

    async def _adjust_budget(self, context: dict):
        """调整预算 - 触发预算重新分配"""
        try:
            from services.brain.budget_allocator import budget_allocator
            result = await budget_allocator.allocate_budget(use_attribution=True)
            logger.info(f"[AutoDecision] Budget auto-adjusted: {result.get('summary', 'done')}")
            await event_bus.publish(MessageType.ALERT, "auto_decision", {
                "content": f"预算已自动调整：{result.get('summary', '调整完成')}",
                "action": "adjust_budget",
                **context,
            })
        except Exception as e:
            logger.error(f"[AutoDecision] Failed to adjust budget: {e}")

    async def _escalate(self, context: dict):
        """升级处理 - 创建审批请求并通知"""
        try:
            import uuid
            import time as _time
            conn = database._get_conn()
            description = context.get("description", "系统检测到异常，需要人工干预")
            conn.execute(
                "INSERT INTO approval_requests (id, agent, action_type, description, risk_level, status, created_at) VALUES (?, ?, ?, ?, ?, 'pending', ?)",
                (
                    str(uuid.uuid4()),
                    "auto_decision",
                    "escalation",
                    description,
                    context.get("risk_level", "high"),
                    _time.time(),
                ),
            )
            conn.commit()
            logger.info("[AutoDecision] Escalation - approval request created")
        except Exception as e:
            logger.error(f"[AutoDecision] Failed to create approval request: {e}")

        await event_bus.publish(MessageType.ALERT, "auto_decision", {"content": "升级通知：需要人工干预处理", "escalated": True, **context})

    def get_decision_history(self, limit: int = 20) -> list[dict]:
        """获取决策历史（优先从数据库读取）"""
        try:
            return database.get_brain_history("decision", limit)
        except Exception:
            return self._decision_history[-limit:]

    def get_stats(self) -> dict:
        """获取统计信息"""
        total = len(self._decision_history)
        by_action = {}
        for d in self._decision_history:
            for action in d.get("actions", []):
                by_action[action] = by_action.get(action, 0) + 1

        return {
            "total_decisions": total,
            "by_action": by_action,
        }


auto_decision = AutoDecisionEngine()
