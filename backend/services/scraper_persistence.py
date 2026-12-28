import uuid
from datetime import datetime
from loguru import logger

from models.database import database

_scraper_db = database


def save_scraped_products(platform: str, products: list[dict]) -> int:
    """保存爬取的竞品产品数据"""
    conn = _scraper_db._get_conn()
    count = 0
    for p in products:
        product_id = p.get("product_id") or p.get("url") or f"prod_{uuid.uuid4().hex[:12]}"
        name = p.get("title") or p.get("name") or ""
        price = p.get("price") or 0.0
        cost = p.get("cost") or 0.0
        category = p.get("category") or ""
        rating = p.get("rating")
        reviews_count = p.get("reviews_count")
        sales_trend = p.get("sales_trend") or ""
        profit_margin = p.get("profit_margin")
        company = p.get("company") or ""
        approval_status = p.get("approval_status") or ""
        market_share = p.get("market_share")

        # 保存到 drug_products 表
        conn.execute(
            """INSERT OR REPLACE INTO drug_products
               (product_id, name, platform, price, cost, category, rating, reviews_count, sales_trend, profit_margin)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (product_id, name, platform, price, cost, category, rating, reviews_count, sales_trend, profit_margin),
        )

        # 同步更新 competitor_analysis 表
        competitor_name = p.get("competitor_name") or company or name
        competitor_price = p.get("competitor_price") or price
        competitor_rating = rating
        competitor_reviews = reviews_count
        updated_at = datetime.utcnow().isoformat()

        existing = conn.execute(
            "SELECT id FROM competitor_analysis WHERE product_id = ? AND competitor_name = ?",
            (product_id, competitor_name),
        ).fetchone()

        if existing:
            conn.execute(
                """UPDATE competitor_analysis SET competitor_price=?, competitor_rating=?,
                   competitor_reviews=?, analysis_date=?
                   WHERE product_id=? AND competitor_name=?""",
                (competitor_price, competitor_rating, competitor_reviews, updated_at, product_id, competitor_name),
            )
        else:
            conn.execute(
                """INSERT INTO competitor_analysis
                   (product_id, competitor_name, competitor_price, competitor_rating, competitor_reviews, analysis_date)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (product_id, competitor_name, competitor_price, competitor_rating, competitor_reviews, updated_at),
            )

        # 更新 competitor_metrics 表（市场份额等指标）
        if market_share is not None:
            conn.execute(
                """INSERT INTO competitor_metrics (competitor_name, metric_type, metric_value, metric_note, record_date)
                   VALUES (?, ?, ?, ?, ?)""",
                (competitor_name, "market_share", market_share, f"平台: {platform}", updated_at),
            )

        count += 1

    conn.commit()
    logger.info(f"已保存 {count} 个竞品产品数据（平台: {platform}）")
    return count


def save_scraped_reviews(platform: str, reviews: list[dict]) -> int:
    """保存爬取的评论/互动数据"""
    count = 0
    for r in reviews:
        content = (r.get("content") or "").strip()
        if not content or len(content) < 3:
            continue

        product_id = r.get("product_id") or ""
        rating = r.get("rating") or 0
        sentiment = r.get("sentiment") or "neutral"
        author = r.get("author") or "anonymous"

        # 保存到 competitor_metrics 作为互动指标
        conn = _scraper_db._get_conn()
        conn.execute(
            """INSERT INTO competitor_metrics (competitor_name, metric_type, metric_value, metric_note, record_date)
               VALUES (?, ?, ?, ?, ?)""",
            (product_id, "review", rating, f"作者: {author}; 平台: {platform}; 情感: {sentiment}; 内容: {content[:200]}", datetime.utcnow().isoformat()),
        )
        count += 1

    _scraper_db._get_conn().commit()
    logger.info(f"已保存 {count} 条评论数据（平台: {platform}）")
    return count


def save_scraped_prices(platform: str, prices: list[dict]) -> list[dict]:
    """保存爬取的价格数据，自动检测价格变动"""
    conn = _scraper_db._get_conn()
    changes = []

    for p in prices:
        product_id = p.get("product_id") or p.get("url") or f"price_{uuid.uuid4().hex[:8]}"
        competitor_price = p.get("current_price") or p.get("competitor_price") or 0.0
        competitor_name = p.get("competitor_name") or p.get("title") or ""

        # 检测价格变动
        cursor = conn.execute(
            "SELECT competitor_price FROM competitor_analysis WHERE product_id = ?",
            (product_id,),
        )
        row = cursor.fetchone()

        if row and row[0] is not None:
            old_price = row[0]
            if abs(old_price - competitor_price) > 0.01:
                changes.append({
                    "product_id": product_id,
                    "old_price": old_price,
                    "new_price": competitor_price,
                    "change_percent": round((competitor_price - old_price) / old_price * 100, 2) if old_price else 0,
                    "direction": "up" if competitor_price > old_price else "down",
                })

        # 更新 competitor_analysis
        existing = conn.execute(
            "SELECT id FROM competitor_analysis WHERE product_id = ? AND competitor_name = ?",
            (product_id, competitor_name),
        ).fetchone()

        if existing:
            conn.execute(
                """UPDATE competitor_analysis SET competitor_price=?, analysis_date=?
                   WHERE product_id=? AND competitor_name=?""",
                (competitor_price, datetime.utcnow().isoformat(), product_id, competitor_name),
            )
        else:
            conn.execute(
                """INSERT INTO competitor_analysis
                   (product_id, competitor_name, competitor_price, competitor_rating, competitor_reviews, analysis_date)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (product_id, competitor_name, competitor_price, None, None, datetime.utcnow().isoformat()),
            )

        # 记录到 price_history
        conn.execute(
            """INSERT INTO price_history (product_id, platform, price, competitor_price, source)
               VALUES (?, ?, ?, ?, ?)""",
            (product_id, platform, p.get("our_price"), competitor_price, "scraper"),
        )

    conn.commit()
    logger.info(f"已保存 {len(prices)} 条价格数据（平台: {platform}），检测到 {len(changes)} 处变动")
    return changes


def detect_price_changes(platform: str, current_prices: list[dict]) -> list[dict]:
    """检测价格变动"""
    conn = _scraper_db._get_conn()
    changes = []

    for p in current_prices:
        product_id = p.get("product_id") or p.get("url") or ""
        new_price = p.get("current_price") or p.get("competitor_price") or 0.0

        if not product_id:
            continue

        cursor = conn.execute(
            "SELECT competitor_price FROM competitor_analysis WHERE product_id = ?",
            (product_id,),
        )
        row = cursor.fetchone()

        if row and row[0] is not None:
            old_price = row[0]
            if abs(old_price - new_price) > 0.01:
                changes.append({
                    "product_id": product_id,
                    "old_price": old_price,
                    "new_price": new_price,
                    "change_percent": round((new_price - old_price) / old_price * 100, 2) if old_price else 0,
                    "direction": "up" if new_price > old_price else "down",
                })

    return changes


def get_scrape_history(limit: int = 50) -> list[dict]:
    """获取爬取历史"""
    conn = _scraper_db._get_conn()
    cursor = conn.execute(
        "SELECT * FROM scrape_history ORDER BY created_at DESC LIMIT ?",
        (limit,),
    )
    columns = [desc[0] for desc in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def record_scrape_run(source: str, data_type: str, record_count: int, status: str, details: str = ""):
    """记录一次爬取运行"""
    conn = _scraper_db._get_conn()
    conn.execute(
        "INSERT INTO scrape_history (source, data_type, record_count, status, details) VALUES (?, ?, ?, ?, ?)",
        (source, data_type, record_count, status, details),
    )
    conn.commit()
