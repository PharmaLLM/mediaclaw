"""Data Triggers - Periodically check business data, publish events to ContextBus when conditions are met"""
from services.event_bus import event_bus, Events
from models.database import database, vector_store
from loguru import logger
import time


class DataTrigger:
    """Data trigger: periodically checks data conditions, publishes events to ContextBus when conditions are met"""

    def __init__(self, name: str, check_interval_seconds: int, cooldown_seconds: int, check_fn, event_type: str, transform_fn=None):
        self.name = name
        self.check_interval = check_interval_seconds
        self.cooldown = cooldown_seconds
        self.check_fn = check_fn
        self.event_type = event_type
        self.transform_fn = transform_fn or (lambda data: data)
        self.last_check_time = 0
        self.trigger_count = 0
        self._last_triggered_at = database.get_trigger_last_triggered(name)
        logger.info(f"DataTrigger '{name}' initialized: interval={self.check_interval}s, cooldown={self.cooldown}s")

    async def check_and_maybe_publish(self):
        now = time.time()

        if now - self.last_check_time < self.check_interval:
            return

        self.last_check_time = now

        if self._last_triggered_at and (now - self._last_triggered_at) < self.cooldown:
            return

        try:
            result = self.check_fn()
            if result:
                data = self.transform_fn(result)
                event_result = await event_bus.publish(self.event_type, "trigger_scheduler", data)
                database.record_trigger(self.name, data)
                self._last_triggered_at = time.time()
                self.trigger_count += 1
                logger.info(f"[Trigger {self.name}] Published event: {self.event_type} (total triggers: {self.trigger_count})")
        except Exception as e:
            logger.error(f"[Trigger {self.name}] Check failed: {e}")

    def get_status(self) -> dict:
        return {
            "name": self.name,
            "enabled": True,
            "check_interval": self.check_interval,
            "cooldown": self.cooldown,
            "trigger_count": self.trigger_count,
            "last_triggered_at": self._last_triggered_at,
        }


class TriggerScheduler:
    def __init__(self):
        self._triggers: list[DataTrigger] = []
        self._setup_builtin_triggers()

    def add_trigger(self, trigger: DataTrigger):
        self._triggers.append(trigger)
        logger.info(f"Added trigger: {trigger.name}")

    async def check_all(self):
        import asyncio
        tasks = []
        for trigger in self._triggers:
            tasks.append(self._check_trigger(trigger))
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _check_trigger(self, trigger: DataTrigger):
        now = time.time()

        if now - trigger.last_check_time < trigger.check_interval:
            return

        trigger.last_check_time = now

        if trigger._last_triggered_at and (now - trigger._last_triggered_at) < trigger.cooldown:
            return

        try:
            result = trigger.check_fn()
            last_value = database.get_trigger_last_value(trigger.name)
            if result and result != last_value:
                data = trigger.transform_fn(result)
                event_result = await event_bus.publish(trigger.event_type, "trigger_scheduler", data)
                database.record_trigger(trigger.name, data, last_value=result)
                trigger._last_triggered_at = time.time()
                trigger.trigger_count += 1
                logger.info(f"[Trigger {trigger.name}] Published event: {trigger.event_type} (total triggers: {trigger.trigger_count})")
            else:
                database.record_trigger(trigger.name, None, last_value=result if result else last_value)
        except Exception as e:
            logger.error(f"[Trigger {trigger.name}] Check failed: {e}")

    def _setup_builtin_triggers(self):
        from services.guardrails import guardrails

        self.add_trigger(DataTrigger(
            name="low_compliance_score",
            check_interval_seconds=60,
            cooldown_seconds=3600,
            check_fn=lambda: self._check_compliance_score(),
            event_type=Events.COMPLIANCE_VIOLATION,
            transform_fn=lambda count: {"violation_count": count},
        ))

        self.add_trigger(DataTrigger(
            name="negative_sentiment_spike",
            check_interval_seconds=30,
            cooldown_seconds=1800,
            check_fn=lambda: self._check_negative_sentiment(),
            event_type=Events.PATIENT_NEGATIVE,
            transform_fn=lambda count: {"negative_count": count},
        ))

        self.add_trigger(DataTrigger(
            name="kol_blacklist_trigger",
            check_interval_seconds=60,
            cooldown_seconds=3600,
            check_fn=lambda: self._check_kol_blacklist(),
            event_type=Events.KOL_RISK_ALERT,
            transform_fn=lambda count: {"kol_risk_count": count},
        ))

        self.add_trigger(DataTrigger(
            name="patient_journey_stall",
            check_interval_seconds=60,
            cooldown_seconds=3600,
            check_fn=lambda: self._check_patient_journey(),
            event_type=Events.PATIENT_JOURNEY_STALL,
            transform_fn=lambda count: {"stalled_count": count},
        ))

        self.add_trigger(DataTrigger(
            name="content_performance_drop",
            check_interval_seconds=60,
            cooldown_seconds=3600,
            check_fn=lambda: self._check_content_performance(),
            event_type=Events.CONTENT_PERFORMANCE_DROP,
            transform_fn=lambda count: {"low_engagement_count": count},
        ))

        self.add_trigger(DataTrigger(
            name="pharmacy_stock_low",
            check_interval_seconds=30,
            cooldown_seconds=1800,
            check_fn=lambda: self._check_pharmacy_stock(),
            event_type=Events.STOCK_LOW,
            transform_fn=lambda count: {"low_stock_count": count},
        ))

    @staticmethod
    def _check_compliance_score() -> int:
        try:
            conn = database._get_conn()
            cursor = conn.execute("SELECT COUNT(*) FROM compliance_reviews WHERE review_result = 'failed'")
            return cursor.fetchone()[0]
        except Exception:
            return 0

    @staticmethod
    def _check_negative_sentiment() -> int:
        try:
            interactions = vector_store.get_interactions(sentiment="negative", limit=100)
            return len(interactions)
        except Exception:
            return 0

    @staticmethod
    def _check_kol_blacklist() -> int:
        try:
            conn = database._get_conn()
            cursor = conn.execute("SELECT COUNT(*) FROM kol_profiles WHERE status = 'blacklisted'")
            return cursor.fetchone()[0]
        except Exception:
            return 0

    @staticmethod
    def _check_patient_journey() -> int:
        try:
            conn = database._get_conn()
            cursor = conn.execute("SELECT COUNT(*) FROM patient_sessions WHERE status = 'active' AND updated_at < datetime('now', '-7 days')")
            return cursor.fetchone()[0]
        except Exception:
            return 0

    @staticmethod
    def _check_content_performance() -> int:
        try:
            conn = database._get_conn()
            cursor = conn.execute("SELECT COUNT(*) FROM content_campaigns WHERE status = 'active' AND engagement_rate < 0.01")
            return cursor.fetchone()[0]
        except Exception:
            return 0

    @staticmethod
    def _check_pharmacy_stock() -> int:
        try:
            conn = database._get_conn()
            cursor = conn.execute("SELECT COUNT(*) FROM pharmacy_inventory WHERE quantity <= reorder_point")
            return cursor.fetchone()[0]
        except Exception:
            return 0

    def get_all_trigger_statuses(self) -> list[dict]:
        return [t.get_status() for t in self._triggers]

    def get_status(self) -> dict:
        return {
            "running": True,
            "trigger_count": len(self._triggers),
            "triggers": self.get_all_trigger_statuses(),
        }


trigger_scheduler = TriggerScheduler()
