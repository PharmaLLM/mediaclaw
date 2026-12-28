"""爬虫管理 API - 爬取任务、策略管理、定时调度、历史记录"""

import asyncio
from fastapi import APIRouter
from pydantic import BaseModel, Field
from typing import Optional
from loguru import logger

from services.scheduler import (
    ScraperPipeline,
    ScraperScheduler,
    STRATEGY_REGISTRY,
    scheduler,
)
from services.scraper_persistence import get_scrape_history, detect_price_changes

router = APIRouter(tags=["scraper"])

# 全局流水线与调度器实例
_pipeline = ScraperPipeline()
_scraper_scheduler = scheduler.scraper_scheduler


# ─── 请求模型 ───

class ScrapeRequest(BaseModel):
    """单次爬取请求"""
    url: str = Field(..., description="目标 URL", min_length=1)
    platform: str = Field(default="douyin", description="平台: douyin/xiaohongshu/weibo")
    data_type: str = Field(default="products", description="数据类型: products/reviews/prices")
    max_items: int = Field(default=50, description="最大爬取条数")


class BatchScrapeRequest(BaseModel):
    """批量爬取请求"""
    urls: list[str] = Field(..., description="目标 URL 列表", min_length=1)
    platform: str = Field(default="douyin", description="平台: douyin/xiaohongshu/weibo")
    data_type: str = Field(default="products", description="数据类型: products/reviews/prices")
    max_items: int = Field(default=50, description="每个 URL 最大爬取条数")


class ProductScrapeRequest(BaseModel):
    """产品爬取请求"""
    url: str = Field(..., description="店铺/列表 URL", min_length=1)
    platform: str = Field(default="douyin", description="平台")
    max_items: int = Field(default=50, description="最大爬取条数")


class ReviewScrapeRequest(BaseModel):
    """评论爬取请求"""
    url: str = Field(..., description="产品 URL", min_length=1)
    platform: str = Field(default="douyin", description="平台")
    max_items: int = Field(default=50, description="最大爬取条数")


class PriceScrapeRequest(BaseModel):
    """价格爬取请求"""
    url: str = Field(..., description="产品 URL", min_length=1)
    platform: str = Field(default="douyin", description="平台")


class ScheduleCreateRequest(BaseModel):
    """创建定时任务请求"""
    platform: str = Field(default="douyin", description="平台")
    urls: list[str] = Field(..., description="目标 URL 列表", min_length=1)
    data_type: str = Field(default="products", description="数据类型: products/reviews/prices")
    interval_minutes: int = Field(default=60, description="间隔时间（分钟）", ge=5)
    max_items: int = Field(default=50, description="每次最大爬取条数")


class ScraperConfigUpdate(BaseModel):
    """爬虫配置更新"""
    default_platform: Optional[str] = Field(default=None, description="默认平台")
    default_interval_minutes: Optional[int] = Field(default=None, description="默认间隔（分钟）")
    max_concurrent_tasks: Optional[int] = Field(default=None, description="最大并发任务数")
    timeout_seconds: Optional[int] = Field(default=None, description="超时时间（秒）")


# ─── 爬虫配置（内存） ───

_scraper_config = {
    "default_platform": "douyin",
    "default_interval_minutes": 60,
    "max_concurrent_tasks": 3,
    "timeout_seconds": 120,
}

# 任务状态追踪
_task_status: dict[str, dict] = {}


def _track_task(task_id: str, result: dict):
    """追踪任务状态"""
    _task_status[task_id] = {
        "task_id": task_id,
        "status": "completed" if result.get("success") else "failed",
        "result": result,
    }


# ─── 接口 ───

@router.post("/api/scraper/scrape", summary="爬取单个 URL")
async def scrape_single(req: ScrapeRequest):
    """爬取单个 URL 的数据"""
    result = await _pipeline.run(
        platform=req.platform,
        url=req.url,
        data_type=req.data_type,
        max_items=req.max_items,
    )
    if result.get("task_id"):
        _track_task(result["task_id"], result)
    return {"success": result.get("success", False), "data": result}


@router.post("/api/scraper/scrape/batch", summary="批量爬取 URL")
async def scrape_batch(req: BatchScrapeRequest):
    """批量爬取多个 URL"""
    results = []
    for url in req.urls:
        result = await _pipeline.run(
            platform=req.platform,
            url=url,
            data_type=req.data_type,
            max_items=req.max_items,
        )
        if result.get("task_id"):
            _track_task(result["task_id"], result)
        results.append(result)
    total_stored = sum(r.get("stored_count", 0) for r in results)
    return {
        "success": True,
        "data": {
            "total_urls": len(req.urls),
            "total_stored": total_stored,
            "results": results,
        },
    }


@router.post("/api/scraper/products", summary="爬取店铺产品")
async def scrape_products(req: ProductScrapeRequest):
    """从店铺 URL 爬取产品列表"""
    result = await _pipeline.run(
        platform=req.platform,
        url=req.url,
        data_type="products",
        max_items=req.max_items,
    )
    if result.get("task_id"):
        _track_task(result["task_id"], result)
    return {"success": result.get("success", False), "data": result}


@router.post("/api/scraper/reviews", summary="爬取产品评论")
async def scrape_reviews(req: ReviewScrapeRequest):
    """从产品 URL 爬取评论数据"""
    result = await _pipeline.run(
        platform=req.platform,
        url=req.url,
        data_type="reviews",
        max_items=req.max_items,
    )
    if result.get("task_id"):
        _track_task(result["task_id"], result)
    return {"success": result.get("success", False), "data": result}


@router.post("/api/scraper/prices", summary="爬取产品价格")
async def scrape_prices(req: PriceScrapeRequest):
    """从产品 URL 爬取价格数据"""
    result = await _pipeline.run(
        platform=req.platform,
        url=req.url,
        data_type="prices",
    )
    if result.get("task_id"):
        _track_task(result["task_id"], result)
    return {"success": result.get("success", False), "data": result}


@router.get("/api/scraper/strategies", summary="获取可用平台策略")
async def get_strategies():
    """列出所有可用的爬虫平台策略"""
    strategies = []
    for key, strategy in STRATEGY_REGISTRY.items():
        strategies.append({
            "platform": key,
            "name": strategy.name,
            "supported_types": ["products", "reviews", "prices"],
        })
    return {"success": True, "data": strategies}


@router.get("/api/scraper/status/{task_id}", summary="获取任务状态")
async def get_task_status(task_id: str):
    """获取爬取任务的状态"""
    status = _task_status.get(task_id)
    if not status:
        return {"success": False, "error": f"任务不存在: {task_id}"}
    return {"success": True, "data": status}


@router.get("/api/scraper/config", summary="获取爬虫配置")
async def get_scraper_config():
    """获取当前爬虫配置"""
    return {"success": True, "data": _scraper_config}


@router.put("/api/scraper/config", summary="更新爬虫配置")
async def update_scraper_config(req: ScraperConfigUpdate):
    """更新爬虫配置"""
    if req.default_platform is not None:
        _scraper_config["default_platform"] = req.default_platform
    if req.default_interval_minutes is not None:
        _scraper_config["default_interval_minutes"] = req.default_interval_minutes
    if req.max_concurrent_tasks is not None:
        _scraper_config["max_concurrent_tasks"] = req.max_concurrent_tasks
    if req.timeout_seconds is not None:
        _scraper_config["timeout_seconds"] = req.timeout_seconds
    return {"success": True, "data": _scraper_config}


@router.post("/api/scraper/schedule", summary="创建定时爬取任务")
async def create_schedule(req: ScheduleCreateRequest):
    """创建定时爬取任务"""
    task = _scraper_scheduler.create_task(
        platform=req.platform,
        urls=req.urls,
        data_type=req.data_type,
        interval_minutes=req.interval_minutes,
        max_items=req.max_items,
    )
    return {"success": True, "data": task.to_dict()}


@router.get("/api/scraper/schedule", summary="获取定时任务列表")
async def list_schedules():
    """列出所有定时爬取任务"""
    tasks = _scraper_scheduler.get_all_tasks()
    return {"success": True, "data": tasks}


@router.delete("/api/scraper/schedule/{task_id}", summary="删除定时任务")
async def delete_schedule(task_id: str):
    """删除指定的定时爬取任务"""
    deleted = _scraper_scheduler.delete_task(task_id)
    if deleted:
        return {"success": True, "message": f"任务 {task_id} 已删除"}
    return {"success": False, "error": f"任务不存在: {task_id}"}


@router.put("/api/scraper/schedule/{task_id}/toggle", summary="切换任务激活状态")
async def toggle_schedule(task_id: str):
    """切换定时任务的激活/暂停状态"""
    result = _scraper_scheduler.toggle_task(task_id)
    if result:
        return {"success": True, "data": result}
    return {"success": False, "error": f"任务不存在: {task_id}"}


@router.post("/api/scraper/scheduler/start", summary="启动调度器")
async def start_scheduler():
    """启动爬虫调度器"""
    if _scraper_scheduler.is_running:
        return {"success": True, "message": "调度器已在运行中"}
    await _scraper_scheduler.start()
    return {"success": True, "message": "调度器已启动"}


@router.post("/api/scraper/scheduler/stop", summary="停止调度器")
async def stop_scheduler():
    """停止爬虫调度器"""
    await _scraper_scheduler.stop()
    return {"success": True, "message": "调度器已停止"}


@router.get("/api/scraper/history", summary="获取爬取历史")
async def get_history(limit: int = 50):
    """获取爬取历史记录"""
    history = get_scrape_history(limit=limit)
    return {"success": True, "data": history}


@router.get("/api/scraper/price-changes", summary="获取近期价格变动")
async def get_price_changes(platform: str = "", limit: int = 50):
    """获取近期检测到的价格变动"""
    from models.database import database
    conn = database._get_conn()

    query = """
        SELECT ph.product_id, dp.name AS product_name, ph.platform,
               ph.competitor_price, ph.recorded_at
        FROM price_history ph
        LEFT JOIN drug_products dp ON ph.product_id = dp.product_id
        WHERE 1=1
    """
    params = []
    if platform:
        query += " AND ph.platform = ?"
        params.append(platform)
    query += " ORDER BY ph.recorded_at DESC LIMIT ?"
    params.append(limit)

    cursor = conn.execute(query, params)
    columns = [desc[0] for desc in cursor.description]
    rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

    return {"success": True, "data": rows}
