"""爬虫调度器 - 管理定时爬取任务与数据处理流水线"""

import asyncio
import uuid
import time
from datetime import datetime
from typing import Optional
from loguru import logger

from models.database import database
from services.event_bus import event_bus, Events
from services.scraper_persistence import (
    save_scraped_products,
    save_scraped_reviews,
    save_scraped_prices,
    record_scrape_run,
)
from services.triggers import TriggerScheduler


# ─── 爬虫策略基类 ───

class BaseScraperStrategy:
    """爬虫策略基类，各平台需实现具体策略"""

    name: str = "base"
    platform: str = "base"

    async def scrape_products(self, url: str, **kwargs) -> list[dict]:
        """爬取产品列表"""
        raise NotImplementedError

    async def scrape_reviews(self, url: str, **kwargs) -> list[dict]:
        """爬取评论数据"""
        raise NotImplementedError

    async def scrape_prices(self, url: str, **kwargs) -> list[dict]:
        """爬取价格数据"""
        raise NotImplementedError


class DouyinStrategy(BaseScraperStrategy):
    """抖音平台爬虫策略"""

    name = "抖音"
    platform = "douyin"

    async def scrape_products(self, url: str, **kwargs) -> list[dict]:
        logger.info(f"[抖音策略] 爬取产品: {url}")
        # 实际实现需对接抖音数据接口
        return []

    async def scrape_reviews(self, url: str, **kwargs) -> list[dict]:
        logger.info(f"[抖音策略] 爬取评论: {url}")
        return []

    async def scrape_prices(self, url: str, **kwargs) -> list[dict]:
        logger.info(f"[抖音策略] 爬取价格: {url}")
        return []


class XiaohongshuStrategy(BaseScraperStrategy):
    """小红书平台爬虫策略"""

    name = "小红书"
    platform = "xiaohongshu"

    async def scrape_products(self, url: str, **kwargs) -> list[dict]:
        logger.info(f"[小红书策略] 爬取产品: {url}")
        return []

    async def scrape_reviews(self, url: str, **kwargs) -> list[dict]:
        logger.info(f"[小红书策略] 爬取评论: {url}")
        return []

    async def scrape_prices(self, url: str, **kwargs) -> list[dict]:
        logger.info(f"[小红书策略] 爬取价格: {url}")
        return []


class WeiboStrategy(BaseScraperStrategy):
    """微博平台爬虫策略"""

    name = "微博"
    platform = "weibo"

    async def scrape_products(self, url: str, **kwargs) -> list[dict]:
        logger.info(f"[微博策略] 爬取产品: {url}")
        return []

    async def scrape_reviews(self, url: str, **kwargs) -> list[dict]:
        logger.info(f"[微博策略] 爬取评论: {url}")
        return []

    async def scrape_prices(self, url: str, **kwargs) -> list[dict]:
        logger.info(f"[微博策略] 爬取价格: {url}")
        return []


# ─── 策略注册表 ───

STRATEGY_REGISTRY: dict[str, BaseScraperStrategy] = {
    "douyin": DouyinStrategy(),
    "xiaohongshu": XiaohongshuStrategy(),
    "weibo": WeiboStrategy(),
}


def get_strategy(platform: str) -> Optional[BaseScraperStrategy]:
    """根据平台名称获取爬虫策略"""
    return STRATEGY_REGISTRY.get(platform)


# ─── 爬虫流水线 ───

class ScraperPipeline:
    """爬虫数据处理流水线：爬取 → 清洗 → 存储 → 分析 → 事件发布"""

    def __init__(self):
        self.db = database

    async def run(self, platform: str, url: str, data_type: str = "products", **kwargs) -> dict:
        """执行完整爬取流水线"""
        strategy = get_strategy(platform)
        if not strategy:
            logger.error(f"未找到平台策略: {platform}")
            return {"success": False, "error": f"不支持的平台: {platform}"}

        task_id = f"scrape_{uuid.uuid4().hex[:8]}"
        start_time = time.time()
        logger.info(f"[流水线] 开始爬取任务: task_id={task_id}, platform={platform}, url={url}, type={data_type}")

        try:
            # 1. 爬取数据
            raw_data = await self._scrape(strategy, url, data_type, **kwargs)

            # 2. 存储并分析
            result = await self.analyze_and_store(platform, data_type, raw_data)

            # 3. 记录运行
            elapsed = round(time.time() - start_time, 2)
            record_scrape_run(
                source=platform,
                data_type=data_type,
                record_count=len(raw_data),
                status="success",
                details=f"task_id={task_id}, elapsed={elapsed}s",
            )

            result["task_id"] = task_id
            result["elapsed_seconds"] = elapsed
            logger.info(f"[流水线] 爬取任务完成: task_id={task_id}, 记录数={len(raw_data)}")
            return result

        except Exception as e:
            elapsed = round(time.time() - start_time, 2)
            record_scrape_run(
                source=platform,
                data_type=data_type,
                record_count=0,
                status="failed",
                details=f"task_id={task_id}, error={str(e)}",
            )
            logger.error(f"[流水线] 爬取任务失败: task_id={task_id}, error={e}")
            return {"success": False, "task_id": task_id, "error": str(e), "elapsed_seconds": elapsed}

    async def _scrape(self, strategy: BaseScraperStrategy, url: str, data_type: str, **kwargs):
        """执行爬取"""
        if data_type == "products":
            return await strategy.scrape_products(url, **kwargs)
        elif data_type == "reviews":
            return await strategy.scrape_reviews(url, **kwargs)
        elif data_type == "prices":
            return await strategy.scrape_prices(url, **kwargs)
        else:
            return await strategy.scrape_products(url, **kwargs)

    async def analyze_and_store(self, platform: str, data_type: str, raw_data: list[dict]) -> dict:
        """存储数据并发布事件"""
        if not raw_data:
            return {"success": True, "stored_count": 0, "changes": []}

        if data_type == "products":
            count = save_scraped_products(platform, raw_data)
            # 发布竞品数据更新事件
            await event_bus.publish(
                Events.COMPETITOR_TRENDING,
                "scraper_pipeline",
                {"platform": platform, "product_count": count, "data_type": "products"},
            )
            return {"success": True, "stored_count": count, "changes": []}

        elif data_type == "reviews":
            count = save_scraped_reviews(platform, raw_data)
            return {"success": True, "stored_count": count, "changes": []}

        elif data_type == "prices":
            changes = save_scraped_prices(platform, raw_data)
            # 检测到价格变动时发布事件
            if changes:
                await event_bus.publish(
                    Events.COMPETITOR_PRICE_CHANGE,
                    "scraper_pipeline",
                    {"platform": platform, "change_count": len(changes), "changes": changes},
                )
            return {"success": True, "stored_count": len(raw_data), "changes": changes}

        return {"success": True, "stored_count": 0, "changes": []}


# ─── 定时爬取任务 ───

class ScheduledTask:
    """定时爬取任务"""

    def __init__(self, task_id: str, platform: str, urls: list[str],
                 data_type: str, interval_minutes: int, max_items: int = 50):
        self.task_id = task_id
        self.platform = platform
        self.urls = urls
        self.data_type = data_type
        self.interval_minutes = interval_minutes
        self.max_items = max_items
        self.active = True
        self.last_run = None
        self.run_count = 0
        self.created_at = datetime.utcnow().isoformat()

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "platform": self.platform,
            "urls": self.urls,
            "data_type": self.data_type,
            "interval_minutes": self.interval_minutes,
            "max_items": self.max_items,
            "active": self.active,
            "last_run": self.last_run,
            "run_count": self.run_count,
            "created_at": self.created_at,
        }


# ─── 爬虫调度器 ───

class ScraperScheduler:
    """爬虫调度器：管理定时爬取任务的创建、执行与停止"""

    def __init__(self):
        self.pipeline = ScraperPipeline()
        self._tasks: dict[str, ScheduledTask] = {}
        self._running = False
        self._loop_task = None
        logger.info("ScraperScheduler 初始化完成")

    def create_task(self, platform: str, urls: list[str], data_type: str = "products",
                    interval_minutes: int = 60, max_items: int = 50) -> ScheduledTask:
        """创建定时爬取任务"""
        task_id = f"sched_{uuid.uuid4().hex[:8]}"
        task = ScheduledTask(
            task_id=task_id,
            platform=platform,
            urls=urls,
            data_type=data_type,
            interval_minutes=interval_minutes,
            max_items=max_items,
        )
        self._tasks[task_id] = task
        logger.info(f"创建定时爬取任务: task_id={task_id}, platform={platform}, interval={interval_minutes}min")
        return task

    def delete_task(self, task_id: str) -> bool:
        """删除定时任务"""
        if task_id in self._tasks:
            del self._tasks[task_id]
            logger.info(f"删除定时任务: task_id={task_id}")
            return True
        return False

    def toggle_task(self, task_id: str) -> Optional[dict]:
        """切换任务激活状态"""
        task = self._tasks.get(task_id)
        if task:
            task.active = not task.active
            logger.info(f"切换任务状态: task_id={task_id}, active={task.active}")
            return task.to_dict()
        return None

    def get_task(self, task_id: str) -> Optional[dict]:
        """获取任务信息"""
        task = self._tasks.get(task_id)
        return task.to_dict() if task else None

    def get_all_tasks(self) -> list[dict]:
        """获取所有任务"""
        return [t.to_dict() for t in self._tasks.values()]

    async def start(self):
        """启动调度器循环"""
        if self._running:
            logger.warning("调度器已在运行中")
            return
        self._running = True
        logger.info("爬虫调度器已启动")
        self._loop_task = asyncio.create_task(self._run_loop())

    async def stop(self):
        """停止调度器"""
        self._running = False
        if self._loop_task:
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
            self._loop_task = None
        logger.info("爬虫调度器已停止")

    async def _run_loop(self):
        """调度循环"""
        while self._running:
            try:
                await self._tick()
            except Exception as e:
                logger.error(f"调度器循环异常: {e}")
            await asyncio.sleep(60)  # 每分钟检查一次

    async def _tick(self):
        """执行一次调度检查"""
        now = datetime.utcnow()

        for task in list(self._tasks.values()):
            if not task.active:
                continue

            # 检查是否到达执行时间
            if task.last_run:
                last_run_dt = datetime.fromisoformat(task.last_run)
                elapsed_minutes = (now - last_run_dt).total_seconds() / 60
                if elapsed_minutes < task.interval_minutes:
                    continue

            # 执行爬取
            logger.info(f"执行定时任务: task_id={task.task_id}, platform={task.platform}")
            for url in task.urls:
                try:
                    result = await self.pipeline.run(
                        platform=task.platform,
                        url=url,
                        data_type=task.data_type,
                        max_items=task.max_items,
                    )
                    task.run_count += 1
                    task.last_run = now.isoformat()
                except Exception as e:
                    logger.error(f"定时任务执行失败: task_id={task.task_id}, url={url}, error={e}")

    @property
    def is_running(self) -> bool:
        return self._running


# ─── 统一调度器（兼容原有触发器调度） ───

class Scheduler:
    """统一调度器：管理数据触发器任务 + 爬虫定时任务"""

    def __init__(self):
        self.trigger_scheduler = TriggerScheduler()
        self.scraper_scheduler = ScraperScheduler()
        self._running = False
        self._task = None
        logger.info("Scheduler 初始化完成（触发器 + 爬虫调度）")

    async def start(self):
        """启动调度器"""
        self._running = True
        await self.scraper_scheduler.start()
        logger.info("Scheduler 已启动")

        while self._running:
            try:
                await self.trigger_scheduler.check_all()
            except Exception as e:
                logger.error(f"触发器调度检查失败: {e}")
            await asyncio.sleep(30)

    async def stop(self):
        """停止调度器"""
        self._running = False
        await self.scraper_scheduler.stop()
        logger.info("Scheduler 已停止")

    def get_trigger_status(self):
        """获取触发器状态"""
        return self.trigger_scheduler.get_all_trigger_statuses()

    def get_task_status(self):
        """获取爬虫任务状态"""
        return self.scraper_scheduler.get_all_tasks()


scheduler = Scheduler()
