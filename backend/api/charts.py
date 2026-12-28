from fastapi import APIRouter
from models.database import vector_store

router = APIRouter()


@router.get("/api/dashboard/trends")
async def get_dashboard_trends(days: int = 7):
    interactions = vector_store.get_interactions(limit=500)
    from collections import defaultdict
    daily = defaultdict(lambda: {"评论数": 0, "正面": 0, "中性": 0, "负面": 0})
    for c in interactions:
        ts = c.get("timestamp", "")
        date = ts[:10] if len(ts) >= 10 else ""
        if date:
            daily[date]["评论数"] += 1
            sentiment = c.get("sentiment", "neutral")
            mapping = {"positive": "正面", "neutral": "中性", "negative": "负面"}
            key = mapping.get(sentiment, "中性")
            if key in daily[date]:
                daily[date][key] += 1
    sorted_days = sorted(daily.keys())
    return [{"name": d[-5:], **daily[d]} for d in sorted_days]


@router.get("/api/dashboard/platform-distribution")
async def get_platform_distribution():
    interactions = vector_store.get_interactions(limit=1000)
    from collections import Counter
    counts = Counter(c.get("platform", "unknown") for c in interactions)
    return [{"name": k, "value": v} for k, v in counts.most_common()]


@router.get("/api/comments/sentiment-chart")
async def get_sentiment_chart():
    interactions = vector_store.get_interactions(limit=500)
    from collections import defaultdict
    daily = defaultdict(lambda: {"正面": 0, "中性": 0, "负面": 0})
    for c in interactions:
        ts = c.get("timestamp", "")
        date = ts[:10] if len(ts) >= 10 else ""
        if date:
            sentiment = c.get("sentiment", "neutral")
            mapping = {"positive": "正面", "neutral": "中性", "negative": "负面"}
            key = mapping.get(sentiment, "中性")
            if key in daily[date]:
                daily[date][key] += 1
    sorted_days = sorted(daily.keys())[-30:]
    return [{"name": d[-5:], **daily[d]} for d in sorted_days]


@router.get("/api/product-analysis/trends-chart")
async def get_product_trends_chart():
    from services.product_analysis import product_analysis_db
    products = product_analysis_db.get_products(limit=10)
    return [
        {"name": (p.get("name") or p.get("product_id", ""))[:15], "价格": p.get("price", 0), "利润率": p.get("profit_margin", 0), "评分": p.get("rating", 0)}
        for p in sorted(products, key=lambda x: x.get("profit_margin", 0), reverse=True)
    ]


@router.get("/api/pharmacy/forecast-chart")
async def get_forecast_chart():
    from models.database import database
    inventory = []
    try:
        conn = database._get_conn()
        cursor = conn.execute("SELECT * FROM pharmacy_inventory ORDER BY quantity ASC LIMIT 10")
        columns = [desc[0] for desc in cursor.description]
        inventory = [dict(zip(columns, row)) for row in cursor.fetchall()]
    except Exception:
        pass
    return [
        {"name": (i.get("product_name", "") or "")[:12], "当前库存": i.get("quantity", 0), "补货点": i.get("reorder_point", 0)}
        for i in inventory
    ]


@router.get("/api/dashboard/metrics")
async def get_dashboard_metrics():
    from models.database import database
    from datetime import date

    interactions = vector_store.get_interactions(limit=50)
    total_comments = len(interactions)
    replied = sum(1 for c in interactions if c.get("replied", False))
    sentiment_dist = {}
    negative = 0
    for c in interactions:
        s = c.get("sentiment", "neutral")
        sentiment_dist[s] = sentiment_dist.get(s, 0) + 1
        if s == "negative":
            negative += 1

    # 从数据库聚合真实指标
    conn = database._get_conn()
    today = date.today().isoformat()

    # 活跃会话数
    active_sessions = 0
    try:
        cursor = conn.execute("SELECT COUNT(*) FROM patient_sessions WHERE status = 'active'")
        row = cursor.fetchone()
        active_sessions = row[0] if row else 0
    except Exception:
        pass

    # 今日销售额 — 从 content_metrics 的 revenue 聚合
    today_sales = 0.0
    try:
        cursor = conn.execute(
            "SELECT COALESCE(SUM(revenue), 0) FROM content_metrics WHERE date = ?",
            (today,),
        )
        row = cursor.fetchone()
        today_sales = float(row[0]) if row else 0.0
    except Exception:
        pass

    # 广告花费 — 从 content_metrics 的 spend 聚合
    ad_spend = 0.0
    try:
        cursor = conn.execute(
            "SELECT COALESCE(SUM(spend), 0) FROM content_metrics WHERE date = ?",
            (today,),
        )
        row = cursor.fetchone()
        ad_spend = float(row[0]) if row else 0.0
    except Exception:
        pass

    # ACOS 计算
    acos = round(ad_spend / today_sales * 100, 1) if today_sales > 0 else 0.0

    return {
        "pendingComments": total_comments - replied,
        "totalComments": total_comments,
        "autoReplyRate": round((replied / total_comments * 100) if total_comments > 0 else 0, 1),
        "activeSessions": active_sessions,
        "todaySales": round(today_sales, 2),
        "adSpend": round(ad_spend, 2),
        "acos": acos,
        "negativeRate": round((negative / total_comments * 100) if total_comments > 0 else 0, 1),
        "customerSatisfaction": round(100 - (negative / total_comments * 100) if total_comments > 0 else 0, 1),
        "sentimentDistribution": sentiment_dist,
    }
