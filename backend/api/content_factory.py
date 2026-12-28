from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, List
from models.database import database
from services.content_factory import content_factory_db

router = APIRouter()


class ContentTopic(BaseModel):
    id: Optional[int] = None
    topic: str
    status: str = "pending"
    created_at: str = ""


class ContentTopicCreate(BaseModel):
    topic: str = Field(..., min_length=1, description="话题内容")
    category: str = Field(default="", description="分类")
    priority: int = Field(default=0, ge=0, le=10, description="优先级")
    tags: List[str] = Field(default_factory=list, description="标签")


class ContentScript(BaseModel):
    id: Optional[int] = None
    topic_id: int
    title: str
    content: str
    status: str = "draft"
    created_at: str = ""


class ContentScriptCreate(BaseModel):
    topic_id: int = Field(..., ge=1, description="关联话题ID")
    title: str = Field(..., min_length=1, description="脚本标题")
    content: str = Field(..., min_length=1, description="脚本内容")
    format: str = Field(default="", description="格式")
    duration: str = Field(default="", description="时长")


@router.get("/api/content/topics")
async def get_topics(
    status: str = Query(default="all"),
    limit: int = Query(default=50, ge=1, le=100),
):
    return {"success": True, "data": content_factory_db.get_topics(status, limit)}


@router.post("/api/content/topics")
async def add_topic(topic: ContentTopicCreate):
    topic_id = content_factory_db.add_topic(topic.topic, priority=str(topic.priority))
    return {"success": True, "data": {"id": topic_id, "topic": topic.topic}}


@router.get("/api/content/scripts")
async def get_scripts(
    status: str = Query(default="all"),
    limit: int = Query(default=50, ge=1, le=100),
):
    return {"success": True, "data": content_factory_db.get_scripts(status, limit)}


@router.post("/api/content/scripts")
async def add_script(script: ContentScriptCreate):
    topic = database.query_one_dict("SELECT platform FROM content_topics WHERE id = ?", (script.topic_id,))
    if topic is None:
        raise HTTPException(404, "找不到关联选题")
    script_id = content_factory_db.add_script(script.topic_id, script.title, script.content, topic["platform"] or "", script.format or "video")
    return {"success": True, "data": {"id": script_id, "title": script.title}}


@router.get("/api/content/calendar")
async def get_content_calendar():
    return {"success": True, "data": content_factory_db.get_calendar()}


@router.get("/api/content/stats")
async def get_content_stats():
    counts = database.query_one_dict("""SELECT
        (SELECT COUNT(*) FROM content_topics) AS total_topics,
        (SELECT COUNT(*) FROM content_scripts) AS total_scripts,
        (SELECT COUNT(*) FROM editorial_publications WHERE status = 'published') AS published,
        (SELECT COUNT(*) FROM editorial_versions WHERE status = 'in_review') AS pending,
        (SELECT COUNT(*) FROM editorial_versions WHERE status = 'scheduled') AS scheduled_count""")
    return {"success": True, "data": {**counts, "published_count": counts["published"]}}
