import json
from typing import Optional
from loguru import logger


def search_knowledge_base(query: str, top_k: int = 3) -> str:
    from services.knowledge_base import KnowledgeBase
    kb = KnowledgeBase()
    results = kb.search(query, top_k=top_k)
    if not results:
        return "知识库中未找到相关信息。"
    formatted = "\n\n".join([
        f"[{r['title']}]\n{r['content']}" for r in results
    ])
    return formatted


def analyze_interactions(platform: str = "all", sentiment: str = "all") -> str:
    from models.database import vector_store
    interactions = vector_store.get_interactions(platform=platform, sentiment=sentiment, limit=100)
    total = len(interactions)
    positive = sum(1 for c in interactions if c.get("sentiment") == "positive")
    negative = sum(1 for c in interactions if c.get("sentiment") == "negative")
    neutral = sum(1 for c in interactions if c.get("sentiment") == "neutral")
    pending = sum(1 for c in interactions if not c.get("replied", False))
    return json.dumps({
        "total": total,
        "positive": positive,
        "negative": negative,
        "neutral": neutral,
        "pending": pending,
        "platforms": list(set(c.get("platform", "unknown") for c in interactions)),
    })


def check_content_performance() -> str:
    from models.database import database
    campaigns = []
    try:
        conn = database._get_conn()
        cursor = conn.execute("SELECT * FROM content_campaigns")
        columns = [desc[0] for desc in cursor.description]
        campaigns = [dict(zip(columns, row)) for row in cursor.fetchall()]
    except Exception as e:
        logger.warning(f"Failed to get campaigns: {e}")
    low_engagement = [c for c in campaigns if c.get("engagement_rate", 1.0) < 0.02]
    return json.dumps({
        "total_campaigns": len(campaigns),
        "active": sum(1 for c in campaigns if c.get("status") == "active"),
        "low_engagement_count": len(low_engagement),
        "details": campaigns[:10],
    })


def check_pharmacy_inventory() -> str:
    from models.database import database
    inventory = []
    low_stock = []
    try:
        conn = database._get_conn()
        cursor = conn.execute("SELECT * FROM pharmacy_inventory")
        columns = [desc[0] for desc in cursor.description]
        inventory = [dict(zip(columns, row)) for row in cursor.fetchall()]
        low_stock = [i for i in inventory if i.get("quantity", 0) <= i.get("reorder_point", 10)]
    except Exception as e:
        logger.warning(f"Failed to get inventory: {e}")
    return json.dumps({
        "total_skus": len(inventory),
        "low_stock_count": len(low_stock),
        "low_stock_items": [
            {"product": i.get("product_name", ""), "quantity": i.get("quantity", 0), "reorder_point": i.get("reorder_point", 0)}
            for i in low_stock[:5]
        ],
    })


def analyze_competitors(category: str = "all") -> str:
    from models.database import database
    competitors = []
    try:
        conn = database._get_conn()
        cursor = conn.execute("SELECT * FROM competitor_analysis ORDER BY analysis_date DESC LIMIT 50")
        columns = [desc[0] for desc in cursor.description]
        competitors = [dict(zip(columns, row)) for row in cursor.fetchall()]
    except Exception as e:
        logger.warning(f"Failed to get competitor data: {e}")
    competitor_names = set(c.get("competitor_name", "") for c in competitors if c.get("competitor_name"))
    return json.dumps({
        "total_competitors": len(competitor_names),
        "competitors": list(competitor_names),
        "details": competitors[:10],
    })


def check_compliance(content_text: str = "") -> str:
    from services.guardrails import guardrails
    result = guardrails.check_content(content_text)
    return json.dumps({
        "passed": result.passed,
        "severity": result.severity,
        "violations": result.violations,
        "suggestions": result.suggestions,
    })


def match_kol(specialty: str = "", region: str = "") -> str:
    from models.database import database
    kols = []
    try:
        conn = database._get_conn()
        cursor = conn.execute("SELECT * FROM kol_profiles WHERE status = 'active' ORDER BY fans_count DESC LIMIT 20")
        columns = [desc[0] for desc in cursor.description]
        kols = [dict(zip(columns, row)) for row in cursor.fetchall()]
    except Exception as e:
        logger.warning(f"Failed to get KOL data: {e}")
    return json.dumps({
        "total_kols": len(kols),
        "kols": kols[:10],
    })


def get_dashboard_summary(days: int = 7) -> str:
    from models.database import vector_store, database
    interactions = vector_store.get_interactions(limit=50)
    negative = sum(1 for c in interactions if c.get("sentiment") == "negative")
    pending = sum(1 for c in interactions if not c.get("replied", False))
    low_stock_count = 0
    campaign_count = 0
    try:
        conn = database._get_conn()
        cursor = conn.execute("SELECT COUNT(*) FROM pharmacy_inventory WHERE quantity <= reorder_point")
        low_stock_count = cursor.fetchone()[0]
        cursor = conn.execute("SELECT COUNT(*) FROM content_campaigns WHERE status = 'active'")
        campaign_count = cursor.fetchone()[0]
    except Exception:
        pass
    return json.dumps({
        "interactions": {"total": len(interactions), "negative": negative, "pending": pending},
        "content": {"active_campaigns": campaign_count},
        "pharmacy": {"low_stock_count": low_stock_count},
        "period_days": days,
    })


def monitor_competitor_price(product_name: str = "", platform: str = "") -> str:
    """监控竞品价格数据"""
    from models.database import database
    conn = database._get_conn()
    query = "SELECT * FROM competitor_analysis"
    params = []
    if product_name:
        query += " WHERE competitor_name LIKE ?"
        params.append(f"%{product_name}%")
    query += " ORDER BY analysis_date DESC LIMIT 20"
    cursor = conn.execute(query, params)
    columns = [desc[0] for desc in cursor.description]
    competitors = [dict(zip(columns, row)) for row in cursor.fetchall()]

    if not competitors:
        return json.dumps({"product_name": product_name, "competitor_count": 0, "market_avg_price": 0, "competitors": []})

    prices = [c["competitor_price"] for c in competitors if c.get("competitor_price")]
    avg_price = sum(prices) / len(prices) if prices else 0
    min_price = min(prices) if prices else 0
    max_price = max(prices) if prices else 0

    return json.dumps({
        "product_name": product_name,
        "platform": platform or "all",
        "competitor_count": len(competitors),
        "market_avg_price": round(avg_price, 2),
        "price_range": {"min": min_price, "max": max_price},
        "competitors": competitors[:10],
    })


def analyze_competitor_reviews(product_name: str = "", platform: str = "") -> str:
    """分析竞品评论/舆情模式"""
    from models.database import database
    conn = database._get_conn()
    query = "SELECT * FROM competitor_metrics WHERE metric_type = 'review'"
    params = []
    if product_name:
        query += " AND competitor_name LIKE ?"
        params.append(f"%{product_name}%")
    query += " ORDER BY record_date DESC LIMIT 50"
    cursor = conn.execute(query, params)
    columns = [desc[0] for desc in cursor.description]
    reviews = [dict(zip(columns, row)) for row in cursor.fetchall()]

    positive = sum(1 for r in reviews if "正面" in (r.get("metric_note") or "") or "positive" in (r.get("metric_note") or ""))
    negative = sum(1 for r in reviews if "负面" in (r.get("metric_note") or "") or "negative" in (r.get("metric_note") or ""))
    neutral = len(reviews) - positive - negative

    return json.dumps({
        "product_name": product_name,
        "platform": platform or "all",
        "total_reviews": len(reviews),
        "sentiment_distribution": {"positive": positive, "neutral": neutral, "negative": negative},
        "reviews": reviews[:10],
    })


def compare_competitor_content(product_name: str = "", platform: str = "") -> str:
    """对比自身与竞品内容策略"""
    from models.database import database
    conn = database._get_conn()

    # 获取自身内容活动
    cursor = conn.execute("SELECT * FROM content_campaigns WHERE status = 'active' LIMIT 10")
    columns = [desc[0] for desc in cursor.description]
    our_campaigns = [dict(zip(columns, row)) for row in cursor.fetchall()]

    # 获取竞品数据
    cursor = conn.execute("SELECT * FROM competitor_analysis ORDER BY analysis_date DESC LIMIT 10")
    columns = [desc[0] for desc in cursor.description]
    competitors = [dict(zip(columns, row)) for row in cursor.fetchall()]

    return json.dumps({
        "product_name": product_name,
        "platform": platform or "all",
        "our_content": {"active_campaigns": len(our_campaigns), "campaigns": our_campaigns[:5]},
        "competitor_count": len(competitors),
        "competitors": competitors[:5],
    })


def suggest_competitor_strategy(product_name: str = "") -> str:
    """基于竞品数据给出策略建议"""
    from models.database import database
    conn = database._get_conn()

    cursor = conn.execute("SELECT * FROM competitor_analysis ORDER BY analysis_date DESC LIMIT 20")
    columns = [desc[0] for desc in cursor.description]
    competitors = [dict(zip(columns, row)) for row in cursor.fetchall()]

    cursor = conn.execute("SELECT * FROM competitor_metrics ORDER BY record_date DESC LIMIT 20")
    columns = [desc[0] for desc in cursor.description]
    metrics = [dict(zip(columns, row)) for row in cursor.fetchall()]

    return json.dumps({
        "product_name": product_name,
        "competitor_count": len(set(c.get("competitor_name") for c in competitors if c.get("competitor_name"))),
        "competitors": competitors[:5],
        "metrics": metrics[:5],
        "suggestion": "基于竞品数据分析，建议关注竞品的内容策略差异和市场份额变化趋势。",
    })


AVAILABLE_TOOLS = [
    {"type": "function", "function": {"name": "search_knowledge_base", "description": "搜索医药知识库，查询法规、药品信息、临床指南等", "parameters": {"type": "object", "properties": {"query": {"type": "string", "description": "搜索关键词"}, "top_k": {"type": "integer", "description": "返回结果数量(默认3)"}}, "required": ["query"]}}},
    {"type": "function", "function": {"name": "analyze_interactions", "description": "分析患者互动数据（平台、情感分布、待处理数量）", "parameters": {"type": "object", "properties": {"platform": {"type": "string", "description": "平台筛选(抖音、小红书等或all)"}, "sentiment": {"type": "string", "description": "情感筛选(positive、negative、neutral或all)"}}, "required": []}}},
    {"type": "function", "function": {"name": "check_content_performance", "description": "查询内容活动表现（互动率、转化率、预算）", "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {"name": "check_pharmacy_inventory", "description": "查询药房库存状态（低库存预警、补货建议）", "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {"name": "analyze_competitors", "description": "分析竞品动态和趋势", "parameters": {"type": "object", "properties": {"category": {"type": "string", "description": "品类筛选"}}, "required": []}}},
    {"type": "function", "function": {"name": "check_compliance", "description": "检查内容合规性（广告法、处方药限制等）", "parameters": {"type": "object", "properties": {"content_text": {"type": "string", "description": "待检查内容"}}, "required": []}}},
    {"type": "function", "function": {"name": "match_kol", "description": "匹配KOL合作（按专业领域、地区筛选）", "parameters": {"type": "object", "properties": {"specialty": {"type": "string", "description": "专业领域"}, "region": {"type": "string", "description": "地区"}}, "required": []}}},
    {"type": "function", "function": {"name": "get_dashboard_summary", "description": "获取跨域数据汇总（患者互动、内容活动、药房库存）", "parameters": {"type": "object", "properties": {"days": {"type": "integer", "description": "汇总天数(默认7)"}}, "required": []}}},
    {"type": "function", "function": {"name": "monitor_competitor_price", "description": "监控竞品价格数据（市场均价、价格区间、竞品列表）", "parameters": {"type": "object", "properties": {"product_name": {"type": "string", "description": "产品名称关键词"}, "platform": {"type": "string", "description": "平台筛选(douyin/xiaohongshu/weibo或空)"}}, "required": []}}},
    {"type": "function", "function": {"name": "analyze_competitor_reviews", "description": "分析竞品评论和舆情模式（情感分布、评论数）", "parameters": {"type": "object", "properties": {"product_name": {"type": "string", "description": "产品名称关键词"}, "platform": {"type": "string", "description": "平台筛选"}}, "required": []}}},
    {"type": "function", "function": {"name": "compare_competitor_content", "description": "对比自身与竞品内容策略（活动数、投放差异）", "parameters": {"type": "object", "properties": {"product_name": {"type": "string", "description": "产品名称关键词"}, "platform": {"type": "string", "description": "平台筛选"}}, "required": []}}},
    {"type": "function", "function": {"name": "suggest_competitor_strategy", "description": "基于竞品数据给出策略建议", "parameters": {"type": "object", "properties": {"product_name": {"type": "string", "description": "产品名称关键词"}}, "required": []}}},
]

TOOL_FUNCTIONS = {
    "search_knowledge_base": search_knowledge_base,
    "analyze_interactions": analyze_interactions,
    "check_content_performance": check_content_performance,
    "check_pharmacy_inventory": check_pharmacy_inventory,
    "analyze_competitors": analyze_competitors,
    "check_compliance": check_compliance,
    "match_kol": match_kol,
    "get_dashboard_summary": get_dashboard_summary,
}
