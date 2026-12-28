from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from typing import Optional, List

router = APIRouter()


class CompetitorProductCreate(BaseModel):
    name: str = Field(..., min_length=1, description="竞品名称")
    company: str = Field(default="", description="药企名称")
    category: str = Field(default="", description="治疗领域")
    price: float = Field(default=0, ge=0, description="价格")
    market_share: float = Field(default=0, ge=0, le=100, description="市场份额(%)")
    approval_status: str = Field(default="", description="审批状态")
    strengths: List[str] = Field(default_factory=list, description="优势")
    weaknesses: List[str] = Field(default_factory=list, description="劣势")
    notes: str = Field(default="", description="备注")


@router.get("/api/competitor/products")
async def get_competitor_products(limit: int = Query(default=50)):
    from models.database import database
    try:
        conn = database._get_conn()
        cursor = conn.execute("SELECT * FROM competitor_analysis ORDER BY analysis_date DESC LIMIT ?", (limit,))
        columns = [desc[0] for desc in cursor.description]
        products = [dict(zip(columns, row)) for row in cursor.fetchall()]
        return {"success": True, "data": products}
    except Exception as e:
        return {"success": False, "error": str(e), "data": []}


@router.post("/api/competitor/products")
async def add_competitor_product(product: CompetitorProductCreate):
    from models.database import database
    import uuid
    from datetime import datetime
    try:
        conn = database._get_conn()
        product_id = f"comp_{uuid.uuid4().hex[:12]}"
        now = datetime.utcnow().isoformat()

        # 插入 competitor_analysis
        conn.execute(
            """INSERT INTO competitor_analysis
               (product_id, competitor_name, competitor_price, competitor_rating, competitor_reviews, analysis_date)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (product_id, product.name, product.price, None, None, now),
        )

        # 插入 competitor_metrics（市场份额）
        if product.market_share > 0:
            conn.execute(
                """INSERT INTO competitor_metrics (competitor_name, metric_type, metric_value, metric_note, record_date)
                   VALUES (?, ?, ?, ?, ?)""",
                (product.name, "market_share", product.market_share, f"公司: {product.company}; 领域: {product.category}; 审批: {product.approval_status}", now),
            )

        # 如果有公司信息，也记录
        if product.company:
            conn.execute(
                """INSERT INTO competitor_metrics (competitor_name, metric_type, metric_value, metric_note, record_date)
                   VALUES (?, ?, ?, ?, ?)""",
                (product.name, "company_info", 0, product.company, now),
            )

        conn.commit()
        return {"success": True, "data": {"id": product_id, "name": product.name}}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.get("/api/competitor/stats")
async def get_competitor_stats():
    from models.database import database
    try:
        conn = database._get_conn()
        cursor = conn.execute("SELECT COUNT(DISTINCT competitor_name) FROM competitor_analysis")
        total = cursor.fetchone()[0]

        cursor = conn.execute("SELECT COUNT(*) FROM competitor_analysis WHERE analysis_date >= datetime('now', '-7 days')")
        recent = cursor.fetchone()[0]

        cursor = conn.execute("SELECT MAX(analysis_date) FROM competitor_analysis")
        last_analysis = cursor.fetchone()[0]

        cursor = conn.execute("SELECT COUNT(*) FROM competitor_metrics WHERE metric_type = 'review' AND record_date >= datetime('now', '-7 days')")
        alert_count = cursor.fetchone()[0]

        cursor = conn.execute("SELECT COUNT(DISTINCT competitor_name) FROM competitor_metrics WHERE metric_type = 'market_share' AND metric_value > 10")
        trending_count = cursor.fetchone()[0]

        return {
            "success": True,
            "data": {
                "total_competitors": total,
                "monitoring_count": recent,
                "alert_count": alert_count,
                "trending_count": trending_count,
                "last_analysis": last_analysis,
            },
        }
    except Exception as e:
        return {"success": True, "data": {"total_competitors": 0, "monitoring_count": 0, "alert_count": 0, "trending_count": 0, "last_analysis": None}}


@router.get("/api/competitor/trends")
async def get_competitor_trends(limit: int = Query(default=30)):
    from models.database import database
    try:
        conn = database._get_conn()
        cursor = conn.execute(
            "SELECT competitor_name, competitor_price, competitor_rating, competitor_reviews, analysis_date FROM competitor_analysis ORDER BY analysis_date DESC LIMIT ?",
            (limit,),
        )
        columns = [desc[0] for desc in cursor.description]
        trends = [dict(zip(columns, row)) for row in cursor.fetchall()]
        return {"success": True, "data": trends}
    except Exception as e:
        return {"success": True, "data": []}
