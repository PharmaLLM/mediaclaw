"""价格监控 API - 价格趋势、异常检测、价格对比、预警"""

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from typing import Optional

from services.price_monitor import price_monitor

router = APIRouter(tags=["price-monitor"])


class PriceRecordRequest(BaseModel):
    """价格记录请求"""
    product_id: str = Field(..., description="产品 ID", min_length=1)
    platform: str = Field(default="douyin", description="平台")
    our_price: Optional[float] = Field(default=None, description="我方价格")
    competitor_price: Optional[float] = Field(default=None, description="竞品价格")
    source: str = Field(default="manual", description="数据来源: manual/scraper/api")


@router.get("/api/price-monitor/trend/{product_id}", summary="获取价格趋势")
async def get_price_trend(
    product_id: str,
    days: int = Query(default=30, description="查询天数", ge=1, le=365),
):
    """获取指定产品的价格趋势数据"""
    trend = price_monitor.get_price_trend(product_id, days=days)
    return {"success": True, "data": trend}


@router.get("/api/price-monitor/anomalies", summary="检测价格异常")
async def detect_anomalies(
    threshold_percent: float = Query(default=15.0, description="异常变动阈值(%)", ge=1),
    days: int = Query(default=7, description="检测天数", ge=1, le=90),
):
    """检测近期价格异常（短期内大幅波动）"""
    anomalies = price_monitor.detect_anomalies(
        threshold_percent=threshold_percent,
        days=days,
    )
    return {"success": True, "data": anomalies}


@router.get("/api/price-monitor/comparison", summary="获取价格对比")
async def get_price_comparison(
    product_ids: Optional[str] = Query(default=None, description="产品 ID 列表（逗号分隔）"),
    category: Optional[str] = Query(default=None, description="产品分类"),
):
    """获取我方与竞品的价格对比数据"""
    ids_list = product_ids.split(",") if product_ids else None
    comparison = price_monitor.get_price_comparison(
        product_ids=ids_list,
        category=category,
    )
    return {"success": True, "data": comparison}


@router.get("/api/price-monitor/alerts", summary="获取价格预警")
async def get_price_alerts(
    direction: str = Query(default="all", description="变动方向: all/up/down"),
    min_change_percent: float = Query(default=5.0, description="最小变动百分比", ge=0),
    days: int = Query(default=7, description="查询天数", ge=1, le=90),
):
    """获取近期价格预警信息"""
    alerts = price_monitor.get_price_alerts(
        direction=direction,
        min_change_percent=min_change_percent,
        days=days,
    )
    return {"success": True, "data": alerts}


@router.post("/api/price-monitor/record", summary="记录价格数据")
async def record_price(req: PriceRecordRequest):
    """手动记录一条价格数据点"""
    result = price_monitor.record_price(
        product_id=req.product_id,
        platform=req.platform,
        our_price=req.our_price,
        competitor_price=req.competitor_price,
        source=req.source,
    )
    return {"success": True, "data": result}
