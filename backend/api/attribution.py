from fastapi import APIRouter, HTTPException, Query
from datetime import datetime, timedelta
from models.database import DatabaseManager
from services.attribution import (
    AttributionEngine,
    AttributionModel,
    SUPPORTED_MODELS,
    TouchpointTracker,
    ConversionTracker,
    FunnelAnalyzer,
    KolAttributionAnalyzer,
    CacLtvAnalyzer,
    AttributionSnapshotService,
)
from pydantic import BaseModel, Field
from typing import Optional

router = APIRouter(prefix="/api/attribution", tags=["attribution"])


def get_db():
    mgr = DatabaseManager()
    return mgr._get_conn()


def get_engine(db):
    return AttributionEngine(db)


def get_touchpoint_tracker(db):
    return TouchpointTracker(db)


def get_conversion_tracker(db):
    return ConversionTracker(db)


def get_funnel_analyzer(db):
    return FunnelAnalyzer(db)


def get_kol_analyzer(db):
    return KolAttributionAnalyzer(db)


def get_cac_ltv_analyzer(db):
    return CacLtvAnalyzer(db)


def get_snapshot_service(db):
    return AttributionSnapshotService(db)


class RecordTouchpointRequest(BaseModel):
    patient_id: str
    touchpoint_type: str
    content_id: Optional[str] = None
    kol_id: Optional[str] = None
    channel: Optional[str] = None
    platform: Optional[str] = None
    session_id: Optional[str] = None
    metadata: Optional[dict] = None


class RecordConversionRequest(BaseModel):
    patient_id: str
    conversion_type: str
    value: float = 0.0
    product_id: Optional[str] = None
    pharmacy_id: Optional[str] = None
    attributed_content_ids: Optional[list[str]] = None
    attributed_channel: Optional[str] = None


class RunAttributionRequest(BaseModel):
    patient_id: str
    model: str = "last_touch"
    conversion_value: float = 0.0


class CreateSnapshotRequest(BaseModel):
    model_type: str = "last_touch"
    snapshot_date: Optional[str] = None


@router.get("/content", summary="内容归因分析")
def get_content_attribution(
    model: str = Query("last_touch", description="归因模型"),
    start_date: Optional[str] = Query(None, description="开始日期 YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYY-MM-DD"),
    channel: Optional[str] = Query(None, description="渠道筛选"),
    content_type: Optional[str] = Query(None, description="内容类型筛选"),
):
    if model not in SUPPORTED_MODELS:
        raise HTTPException(status_code=400, detail=f"不支持的归因模型: {model}")
    db = get_db()
    engine = get_engine(db)
    results = engine.get_content_attribution(model, start_date, end_date, channel, content_type)
    return {"model": model, "data": results, "total": len(results)}


@router.get("/content/{content_id}", summary="单条内容归因详情")
def get_content_attribution_detail(
    content_id: str,
    model: str = Query("last_touch", description="归因模型"),
):
    db = get_db()
    cursor = db.execute(
        """SELECT ca.content_id, ca.channel, ca.attribution_model,
                  ca.touchpoint_order, ca.attribution_weight, ca.conversions_attributed,
                  ca.revenue_attributed, ca.patient_id, ca.created_at
           FROM content_attribution ca
           WHERE ca.content_id = ? AND ca.attribution_model = ?
           ORDER BY ca.created_at DESC""",
        (content_id, model)
    )
    columns = ["content_id", "channel", "attribution_model", "touchpoint_order",
               "attribution_weight", "conversions_attributed", "revenue_attributed", "patient_id", "created_at"]
    results = [dict(zip(columns, row)) for row in cursor.fetchall()]
    if not results:
        raise HTTPException(status_code=404, detail="未找到该内容的归因数据")
    total_conversions = sum(r["conversions_attributed"] for r in results)
    total_revenue = sum(r["revenue_attributed"] for r in results)
    return {
        "content_id": content_id,
        "model": model,
        "total_conversions": total_conversions,
        "total_revenue": round(total_revenue, 2),
        "records": results,
    }


@router.get("/patient-journey/{patient_id}", summary="患者旅程")
def get_patient_journey(
    patient_id: str,
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
):
    db = get_db()
    tracker = get_touchpoint_tracker(db)
    journey = tracker.get_patient_journey(patient_id, start_date, end_date)
    conv_tracker = get_conversion_tracker(db)
    conversions = conv_tracker.get_conversions(patient_id=patient_id, start_date=start_date, end_date=end_date)
    return {
        "patient_id": patient_id,
        "journey": journey,
        "conversions": conversions,
        "total_touchpoints": len(journey),
        "total_conversions": len(conversions),
    }


@router.get("/patient-journey/summary", summary="患者旅程汇总")
def get_patient_journey_summary(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
):
    db = get_db()
    tracker = get_touchpoint_tracker(db)
    stats = tracker.get_touchpoint_stats(start_date, end_date)
    cursor = db.execute(
        """SELECT AVG(touchpoint_count) as avg_touchpoints, MAX(touchpoint_count) as max_touchpoints
           FROM (SELECT COUNT(*) as touchpoint_count FROM patient_touchpoints GROUP BY patient_id)"""
    )
    row = cursor.fetchone()
    return {
        "touchpoint_stats": stats,
        "avg_touchpoints_per_patient": round(row[0], 2) if row[0] else 0,
        "max_touchpoints": row[1] if row[1] else 0,
    }


@router.get("/multi-channel", summary="多渠道归因分析")
def get_multi_channel_attribution(
    model: str = Query("last_touch", description="归因模型"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
):
    if model not in SUPPORTED_MODELS:
        raise HTTPException(status_code=400, detail=f"不支持的归因模型: {model}")
    db = get_db()
    engine = get_engine(db)
    channels = engine.get_channel_attribution(model, start_date, end_date)
    total_revenue = sum(ch.get("total_revenue", 0) for ch in channels)
    total_conversions = sum(ch.get("total_conversions", 0) for ch in channels)
    for ch in channels:
        ch["revenue_share"] = round(ch["total_revenue"] / total_revenue * 100, 2) if total_revenue > 0 else 0
        ch["conversion_share"] = round(ch["total_conversions"] / total_conversions * 100, 2) if total_conversions > 0 else 0
    return {
        "model": model,
        "total_revenue": round(total_revenue, 2),
        "total_conversions": total_conversions,
        "channels": channels,
    }


@router.get("/channel-synergy", summary="渠道协同效应分析")
def get_channel_synergy(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
):
    db = get_db()
    query = """SELECT attributed_channel, COUNT(DISTINCT patient_id) as patients
               FROM conversion_events WHERE attributed_channel IS NOT NULL"""
    params: list = []
    if start_date:
        query += " AND timestamp >= ?"
        params.append(start_date)
    if end_date:
        query += " AND timestamp <= ?"
        params.append(end_date)
    query += " GROUP BY attributed_channel"
    cursor = db.execute(query, params)
    channel_patients = {}
    for row in cursor.fetchall():
        channel_patients[row[0]] = set(
            r[0] for r in db.execute(
                "SELECT DISTINCT patient_id FROM conversion_events WHERE attributed_channel = ?",
                (row[0],)
            ).fetchall()
        )
    channels = list(channel_patients.keys())
    synergy = []
    for i in range(len(channels)):
        for j in range(i + 1, len(channels)):
            overlap = len(channel_patients[channels[i]] & channel_patients[channels[j]])
            synergy.append({
                "channel_a": channels[i],
                "channel_b": channels[j],
                "overlap_patients": overlap,
                "channel_a_patients": len(channel_patients[channels[i]]),
                "channel_b_patients": len(channel_patients[channels[j]]),
            })
    synergy.sort(key=lambda x: x["overlap_patients"], reverse=True)
    return {"synergy_pairs": synergy}


@router.get("/funnel", summary="营销漏斗分析")
def get_funnel(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    channel: Optional[str] = Query(None),
):
    db = get_db()
    analyzer = get_funnel_analyzer(db)
    if channel:
        funnel = analyzer._get_funnel_for_filter(start_date, end_date, channel=channel)
    else:
        funnel = analyzer.get_overall_funnel(start_date, end_date)
    return {"funnel": funnel}


@router.get("/funnel/bottlenecks", summary="漏斗瓶颈识别")
def get_funnel_bottlenecks(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
):
    db = get_db()
    analyzer = get_funnel_analyzer(db)
    bottlenecks = analyzer.identify_bottlenecks(start_date, end_date)
    return {"bottlenecks": bottlenecks}


@router.get("/kol-performance", summary="KOL 效果归因")
def get_kol_performance(
    kol_id: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
):
    db = get_db()
    analyzer = get_kol_analyzer(db)
    if kol_id:
        report = analyzer.get_kol_attribution_report(kol_id, start_date, end_date)
        return {"kol_id": kol_id, "report": report}
    results = analyzer.track_kol_performance(None, start_date, end_date)
    return {"kols": results, "total": len(results)}


@router.get("/cac-ltv", summary="CAC/LTV 分析")
def get_cac_ltv(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    channel: Optional[str] = Query(None),
):
    db = get_db()
    analyzer = get_cac_ltv_analyzer(db)
    cac_results = analyzer.calculate_cac(start_date, end_date, channel)
    ltv_data = analyzer.calculate_ltv(start_date, end_date)
    ltv_cac_ratios = analyzer.get_ltv_cac_ratio(start_date, end_date, channel)
    payback = analyzer.get_payback_period(start_date, end_date)
    return {
        "cac": cac_results,
        "ltv": ltv_data,
        "ltv_cac_ratios": ltv_cac_ratios,
        "payback_period": payback,
    }


@router.get("/models", summary="可用归因模型列表")
def get_attribution_models():
    model_descriptions = {
        AttributionModel.FIRST_TOUCH: "首次触点归因：100% 归因给第一个触点",
        AttributionModel.LAST_TOUCH: "末次触点归因：100% 归因给最后一个触点",
        AttributionModel.LINEAR: "线性归因：平均分配给所有触点",
        AttributionModel.TIME_DECAY: "时间衰减归因：越接近转化的触点权重越高",
        AttributionModel.POSITION_BASED: "位置归因：首尾触点各 40%，中间平分 20%",
        AttributionModel.DATA_DRIVEN: "数据驱动归因：基于 Shapley Value 算法",
    }
    return {
        "models": [{"id": m, "name": m, "description": model_descriptions.get(m, "")} for m in SUPPORTED_MODELS]
    }


@router.get("/model-comparison", summary="不同归因模型对比")
def get_model_comparison(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
):
    db = get_db()
    engine = get_engine(db)
    comparison = engine.compare_models(start_date, end_date)
    return {"comparison": comparison}


@router.get("/roi-trend", summary="ROI 趋势分析")
def get_roi_trend(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    channel: Optional[str] = Query(None),
):
    if not start_date:
        start_date = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    if not end_date:
        end_date = datetime.now().strftime("%Y-%m-%d")
    db = get_db()
    snapshot_service = get_snapshot_service(db)
    trend = snapshot_service.get_trend_data(start_date, end_date, channel=channel)
    return {"start_date": start_date, "end_date": end_date, "trend": trend}


@router.get("/historical", summary="历史归因趋势")
def get_historical_attribution(
    start_date: str = Query(..., description="开始日期 YYYY-MM-DD"),
    end_date: str = Query(..., description="结束日期 YYYY-MM-DD"),
    metric: str = Query("total_revenue", description="指标类型"),
    model_type: Optional[str] = Query(None),
    channel: Optional[str] = Query(None),
):
    db = get_db()
    snapshot_service = get_snapshot_service(db)
    data = snapshot_service.get_historical_attribution(start_date, end_date, metric, model_type, channel)
    return {"data": data}


@router.post("/touchpoint", summary="记录触点")
def record_touchpoint(req: RecordTouchpointRequest):
    db = get_db()
    tracker = get_touchpoint_tracker(db)
    touchpoint_id = tracker.record_touchpoint(
        patient_id=req.patient_id,
        touchpoint_type=req.touchpoint_type,
        content_id=req.content_id,
        kol_id=req.kol_id,
        channel=req.channel,
        platform=req.platform,
        session_id=req.session_id,
        metadata=req.metadata,
    )
    return {"success": True, "touchpoint_id": touchpoint_id}


@router.post("/conversion", summary="记录转化事件")
def record_conversion(req: RecordConversionRequest):
    db = get_db()
    tracker = get_conversion_tracker(db)
    conversion_id = tracker.record_conversion(
        patient_id=req.patient_id,
        conversion_type=req.conversion_type,
        value=req.value,
        product_id=req.product_id,
        pharmacy_id=req.pharmacy_id,
        attributed_content_ids=req.attributed_content_ids,
        attributed_channel=req.attributed_channel,
    )
    return {"success": True, "conversion_id": conversion_id}


@router.post("/run-attribution", summary="执行归因计算")
def run_attribution(req: RunAttributionRequest):
    if req.model not in SUPPORTED_MODELS:
        raise HTTPException(status_code=400, detail=f"不支持的归因模型: {req.model}")
    db = get_db()
    engine = get_engine(db)
    results = engine.run_attribution(
        model=req.model,
        patient_id=req.patient_id,
        conversion_value=req.conversion_value,
    )
    engine.save_attribution(results)
    return {
        "success": True,
        "model": req.model,
        "patient_id": req.patient_id,
        "touchpoints_attributed": len(results),
        "results": results,
    }


@router.post("/snapshot", summary="创建归因快照")
def create_snapshot(req: CreateSnapshotRequest):
    if req.model_type not in SUPPORTED_MODELS:
        raise HTTPException(status_code=400, detail=f"不支持的归因模型: {req.model_type}")
    db = get_db()
    snapshot_service = get_snapshot_service(db)
    entries = snapshot_service.create_snapshot(req.snapshot_date, req.model_type)
    return {"success": True, "entries_created": entries}


@router.get("/conversions", summary="转化事件查询")
def get_conversions(
    patient_id: Optional[str] = Query(None),
    conversion_type: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
):
    db = get_db()
    tracker = get_conversion_tracker(db)
    conversions = tracker.get_conversions(patient_id, conversion_type, start_date, end_date)
    summary = tracker.get_conversion_summary(start_date, end_date)
    return {"conversions": conversions, "summary": summary}


@router.get("/conversions/by-content", summary="按内容查看转化")
def get_conversions_by_content(
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
):
    db = get_db()
    tracker = get_conversion_tracker(db)
    results = tracker.get_conversions_by_content(start_date, end_date)
    return {"content_conversions": results}
