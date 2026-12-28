"""
智能数据分析 API 路由
"""

from fastapi import APIRouter, Query
from loguru import logger
from services.analytics.anomaly_detector import anomaly_detector
from services.kol_intelligence.matching_engine import kol_matching
from services.patient_intelligence.segmentation_engine import patient_segmentation


router = APIRouter(prefix="/api/smart-analytics", tags=["智能数据分析"])


# ========== 异常检测 ==========

@router.get("/anomalies/sales")
async def detect_sales_anomaly(days: int = Query(default=30)):
    """检测销量异常"""
    alerts = anomaly_detector.detect_sales_anomaly(days)
    return {"success": True, "data": alerts, "count": len(alerts)}


@router.get("/anomalies/engagement")
async def detect_engagement_anomaly(
    platform: str = Query(default=""),
    days: int = Query(default=30),
):
    """检测互动率异常"""
    alerts = anomaly_detector.detect_engagement_anomaly(platform, days)
    return {"success": True, "data": alerts, "count": len(alerts)}


@router.get("/anomalies/compliance")
async def detect_compliance_drop(threshold: float = Query(default=0.85)):
    """检测合规通过率下降"""
    alerts = anomaly_detector.detect_compliance_drop(threshold)
    return {"success": True, "data": alerts, "count": len(alerts)}


@router.get("/anomalies")
async def get_alerts(limit: int = Query(default=20, le=100)):
    """获取活跃告警"""
    alerts = anomaly_detector.get_active_alerts(limit)
    return {"success": True, "data": alerts, "count": len(alerts)}


@router.get("/anomalies/stats")
async def get_anomaly_stats():
    """获取异常检测统计"""
    return {"success": True, "data": anomaly_detector.get_stats()}


# ========== KOL 智能匹配 ==========

@router.post("/kol/match")
async def match_kols(
    product_type: str = Query(default=""),
    target_audience: str = Query(default=""),
    budget_range: str = Query(default=""),
    platform: str = Query(default=""),
    limit: int = Query(default=10, le=20),
):
    """KOL 智能匹配"""
    kols = await kol_matching.match_kols(product_type, target_audience, budget_range, platform, limit)
    return {"success": True, "data": kols, "count": len(kols)}


@router.get("/kol/history")
async def get_kol_history(limit: int = Query(default=10, le=50)):
    """获取 KOL 推荐历史"""
    history = kol_matching.get_recommendation_history(limit)
    return {"success": True, "data": history, "count": len(history)}


@router.get("/kol/stats")
async def get_kol_stats():
    """获取 KOL 统计"""
    return {"success": True, "data": kol_matching.get_stats()}


# ========== 患者智能分群 ==========

@router.post("/patients/segment")
async def segment_patients(context: str = Query(default="")):
    """智能患者分群"""
    segments = await patient_segmentation.segment_patients(context)
    return {"success": True, "data": segments, "count": len(segments)}


@router.get("/patients/segments")
async def get_segments():
    """获取分群结果"""
    segments = patient_segmentation.get_segments()
    return {"success": True, "data": segments, "count": len(segments)}


@router.get("/patients/stats")
async def get_patient_stats():
    """获取患者分群统计"""
    return {"success": True, "data": patient_segmentation.get_stats()}
