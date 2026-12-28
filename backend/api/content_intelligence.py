"""
智能内容引擎 API 路由
- AI 选题推荐
- 智能内容生成
- 效果预测
- 批量生产流水线
"""

from typing import Optional
from fastapi import APIRouter, Query
from loguru import logger
from services.content_intelligence.topic_recommender import topic_recommender
from services.content_intelligence.content_generator import content_generator
from services.content_intelligence.effect_predictor import effect_predictor
from services.content_intelligence.batch_pipeline import batch_pipeline


router = APIRouter(prefix="/api/content-intelligence", tags=["智能内容引擎"])


# ========== AI 选题推荐 ==========

@router.post("/topics/recommend")
async def recommend_topics(
    product_context: str = Query(default=""),
    platform: str = Query(default=""),
    limit: int = Query(default=10, le=20),
    force_refresh: bool = Query(default=False),
):
    """AI 选题推荐"""
    topics = await topic_recommender.recommend_topics(
        product_context=product_context,
        platform=platform,
        limit=limit,
        force_refresh=force_refresh,
    )
    return {"success": True, "data": topics, "count": len(topics)}


@router.get("/topics/history")
async def get_topic_history(
    limit: int = Query(default=20, le=50),
):
    """获取推荐历史"""
    topics = topic_recommender.get_recommendation_history(limit)
    return {"success": True, "data": topics, "count": len(topics)}


@router.post("/topics/cache/clear")
async def clear_topic_cache():
    """清理推荐缓存"""
    topic_recommender.clear_cache()
    return {"success": True, "message": "缓存已清理"}


# ========== 智能内容生成 ==========

@router.post("/content/generate")
async def generate_content(
    topic: str,
    style: str = Query(default="patient_education"),
    platform: str = Query(default="抖音"),
    word_count: int = Query(default=300),
    extra_context: str = Query(default=""),
):
    """智能内容生成"""
    result = await content_generator.generate_content(
        topic=topic,
        style=style,
        platform=platform,
        word_count=word_count,
        extra_context=extra_context,
    )
    return {"success": True, "data": result}


@router.post("/content/generate-multi-platform")
async def generate_multi_platform(
    topic: str,
    style: str = Query(default="patient_education"),
    platforms: str = Query(default="抖音,小红书,视频号"),
):
    """一次选题，多平台适配生成"""
    platform_list = [p.strip() for p in platforms.split(",") if p.strip()]
    results = await content_generator.generate_multi_platform(
        topic=topic,
        style=style,
        platforms=platform_list,
    )
    return {"success": True, "data": results, "count": len(results)}


@router.get("/content/history")
async def get_generation_history(
    limit: int = Query(default=20, le=50),
):
    """获取生成历史"""
    history = content_generator.get_generation_history(limit)
    return {"success": True, "data": history, "count": len(history)}


@router.get("/content/stats")
async def get_content_stats():
    """获取内容生成统计"""
    return {"success": True, "data": content_generator.get_stats()}


# ========== 效果预测 ==========

@router.post("/effect/predict")
async def predict_effect(
    title: str,
    content: str,
    platform: str = Query(default="抖音"),
    content_type: str = Query(default="科普"),
):
    """预测内容效果"""
    result = await effect_predictor.predict_effect(
        title=title,
        content=content,
        platform=platform,
        content_type=content_type,
    )
    return {"success": True, "data": result}


@router.post("/effect/compare")
async def compare_predictions(
    variants: list[dict],
):
    """对比多个内容版本的预测效果"""
    result = await effect_predictor.compare_predictions(variants)
    return {"success": True, "data": result}


# ========== 批量生产流水线 ==========

@router.post("/pipeline/run")
async def run_pipeline(
    topic: str,
    style: str = Query(default="patient_education"),
    platforms: str = Query(default="抖音,小红书,视频号"),
    run_compliance_check: bool = Query(default=True),
    run_effect_prediction: bool = Query(default=True),
):
    """运行批量内容生产流水线"""
    platform_list = [p.strip() for p in platforms.split(",") if p.strip()]
    result = await batch_pipeline.run_pipeline(
        topic=topic,
        style=style,
        platforms=platform_list,
        run_compliance_check=run_compliance_check,
        run_effect_prediction=run_effect_prediction,
    )
    return {"success": result.get("status") == "completed", "data": result}


@router.get("/pipeline/history")
async def get_pipeline_history(
    limit: int = Query(default=10, le=50),
):
    """获取流水线历史"""
    history = batch_pipeline.get_pipeline_history(limit)
    return {"success": True, "data": history, "count": len(history)}


@router.get("/pipeline/stats")
async def get_pipeline_stats():
    """获取流水线统计"""
    return {"success": True, "data": batch_pipeline.get_stats()}
