"""价格监控服务 - 竞品价格趋势追踪与异常检测"""

import uuid
from datetime import datetime, timedelta
from loguru import logger
from models.database import database


class PriceMonitor:
    """竞品价格监控器：趋势分析、异常检测、价格对比"""

    def __init__(self):
        self.db = database

    def get_price_trend(self, product_id: str, days: int = 30) -> list[dict]:
        """获取产品价格趋势"""
        conn = self.db._get_conn()
        since = (datetime.utcnow() - timedelta(days=days)).isoformat()

        cursor = conn.execute(
            """SELECT product_id, platform, price, competitor_price, source, recorded_at
               FROM price_history
               WHERE product_id = ? AND recorded_at >= ?
               ORDER BY recorded_at ASC""",
            (product_id, since),
        )
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        if not rows:
            # 尝试从 competitor_analysis 获取最新价格
            cursor = conn.execute(
                """SELECT product_id, competitor_name, competitor_price, analysis_date
                   FROM competitor_analysis
                   WHERE product_id = ?
                   ORDER BY analysis_date DESC""",
                (product_id,),
            )
            columns = [desc[0] for desc in cursor.description]
            rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        return rows

    def detect_anomalies(self, threshold_percent: float = 15.0, days: int = 7) -> list[dict]:
        """检测价格异常（短期内大幅波动）"""
        conn = self.db._get_conn()
        since = (datetime.utcnow() - timedelta(days=days)).isoformat()
        anomalies = []

        # 获取近期价格记录
        cursor = conn.execute(
            """SELECT product_id, competitor_price, competitor_name, analysis_date
               FROM competitor_analysis
               WHERE analysis_date >= ?
               ORDER BY product_id, analysis_date ASC""",
            (since,),
        )
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        # 按产品分组检测异常
        from collections import defaultdict
        product_prices = defaultdict(list)
        for row in rows:
            product_prices[row["product_id"]].append(row)

        for product_id, price_records in product_prices.items():
            if len(price_records) < 2:
                continue

            for i in range(1, len(price_records)):
                prev_price = price_records[i - 1].get("competitor_price") or 0
                curr_price = price_records[i].get("competitor_price") or 0

                if prev_price > 0 and curr_price > 0:
                    change_percent = abs(curr_price - prev_price) / prev_price * 100
                    if change_percent >= threshold_percent:
                        anomalies.append({
                            "product_id": product_id,
                            "competitor_name": price_records[i].get("competitor_name", ""),
                            "old_price": prev_price,
                            "new_price": curr_price,
                            "change_percent": round(change_percent, 2),
                            "direction": "up" if curr_price > prev_price else "down",
                            "detected_at": price_records[i].get("analysis_date", ""),
                            "anomaly_type": "price_spike" if curr_price > prev_price else "price_drop",
                        })

        logger.info(f"检测到 {len(anomalies)} 个价格异常（阈值: {threshold_percent}%）")
        return anomalies

    def get_price_comparison(self, product_ids: list[str] = None, category: str = None) -> list[dict]:
        """获取价格对比数据"""
        conn = self.db._get_conn()
        results = []

        if product_ids:
            placeholders = ",".join("?" for _ in product_ids)
            cursor = conn.execute(
                f"""SELECT dp.product_id, dp.name, dp.platform, dp.price AS our_price,
                           ca.competitor_name, ca.competitor_price, ca.analysis_date
                    FROM drug_products dp
                    LEFT JOIN competitor_analysis ca ON dp.product_id = ca.product_id
                    WHERE dp.product_id IN ({placeholders})
                    ORDER BY dp.product_id, ca.competitor_price ASC""",
                product_ids,
            )
        elif category:
            cursor = conn.execute(
                """SELECT dp.product_id, dp.name, dp.platform, dp.price AS our_price,
                          ca.competitor_name, ca.competitor_price, ca.analysis_date
                   FROM drug_products dp
                   LEFT JOIN competitor_analysis ca ON dp.product_id = ca.product_id
                   WHERE dp.category = ?
                   ORDER BY dp.product_id, ca.competitor_price ASC""",
                (category,),
            )
        else:
            cursor = conn.execute(
                """SELECT dp.product_id, dp.name, dp.platform, dp.price AS our_price,
                          ca.competitor_name, ca.competitor_price, ca.analysis_date
                   FROM drug_products dp
                   LEFT JOIN competitor_analysis ca ON dp.product_id = ca.product_id
                   ORDER BY dp.product_id, ca.competitor_price ASC
                   LIMIT 100""",
            )

        columns = [desc[0] for desc in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]

        # 计算价格差异
        from collections import defaultdict
        grouped = defaultdict(list)
        for row in results:
            grouped[row["product_id"]].append(row)

        comparison = []
        for product_id, records in grouped.items():
            our_price = records[0].get("our_price") or 0
            competitors = []
            for r in records:
                if r.get("competitor_price") is not None:
                    diff = 0
                    diff_percent = 0
                    if our_price > 0:
                        diff = r["competitor_price"] - our_price
                        diff_percent = round(diff / our_price * 100, 2)
                    competitors.append({
                        "competitor_name": r.get("competitor_name", ""),
                        "competitor_price": r["competitor_price"],
                        "price_diff": round(diff, 2),
                        "price_diff_percent": diff_percent,
                    })

            comparison.append({
                "product_id": product_id,
                "product_name": records[0].get("name", ""),
                "platform": records[0].get("platform", ""),
                "our_price": our_price,
                "competitors": competitors,
                "min_competitor_price": min((c["competitor_price"] for c in competitors), default=None),
                "max_competitor_price": max((c["competitor_price"] for c in competitors), default=None),
            })

        return comparison

    def get_price_alerts(self, direction: str = "all", min_change_percent: float = 5.0, days: int = 7) -> list[dict]:
        """获取价格预警"""
        conn = self.db._get_conn()
        since = (datetime.utcnow() - timedelta(days=days)).isoformat()
        alerts = []

        # 从 price_history 检测近期价格变动
        cursor = conn.execute(
            """SELECT ph1.product_id, ph1.competitor_price AS new_price,
                      ph2.competitor_price AS old_price, ph1.platform, ph1.recorded_at
               FROM price_history ph1
               JOIN price_history ph2 ON ph1.product_id = ph2.product_id
               WHERE ph1.recorded_at >= ?
                 AND ph2.recorded_at < ph1.recorded_at
                 AND ph2.competitor_price IS NOT NULL
                 AND ph1.competitor_price IS NOT NULL
               ORDER BY ph1.recorded_at DESC""",
            (since,),
        )
        columns = [desc[0] for desc in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

        seen = set()
        for row in rows:
            old_price = row.get("old_price") or 0
            new_price = row.get("new_price") or 0
            if old_price <= 0:
                continue

            change_percent = abs(new_price - old_price) / old_price * 100
            if change_percent < min_change_percent:
                continue

            change_dir = "up" if new_price > old_price else "down"
            if direction != "all" and change_dir != direction:
                continue

            key = (row["product_id"], change_dir)
            if key in seen:
                continue
            seen.add(key)

            # 获取产品名称
            product_cursor = conn.execute(
                "SELECT name FROM drug_products WHERE product_id = ?",
                (row["product_id"],),
            )
            product_row = product_cursor.fetchone()
            product_name = product_row[0] if product_row else row["product_id"]

            alerts.append({
                "product_id": row["product_id"],
                "product_name": product_name,
                "platform": row.get("platform", ""),
                "old_price": old_price,
                "new_price": new_price,
                "change_percent": round(change_percent, 2),
                "direction": change_dir,
                "detected_at": row.get("recorded_at", ""),
            })

        logger.info(f"获取到 {len(alerts)} 条价格预警")
        return alerts

    def record_price(self, product_id: str, platform: str, our_price: float = None,
                     competitor_price: float = None, source: str = "manual") -> dict:
        """记录一条价格数据"""
        conn = self.db._get_conn()
        now = datetime.utcnow().isoformat()

        conn.execute(
            """INSERT INTO price_history (product_id, platform, price, competitor_price, source)
               VALUES (?, ?, ?, ?, ?)""",
            (product_id, platform, our_price, competitor_price, source),
        )

        # 如果有竞品价格，同步更新 competitor_analysis
        if competitor_price is not None:
            existing = conn.execute(
                "SELECT id FROM competitor_analysis WHERE product_id = ?",
                (product_id,),
            ).fetchone()

            if existing:
                conn.execute(
                    """UPDATE competitor_analysis SET competitor_price=?, analysis_date=?
                       WHERE product_id=?""",
                    (competitor_price, now, product_id),
                )
            else:
                conn.execute(
                    """INSERT INTO competitor_analysis
                       (product_id, competitor_name, competitor_price, analysis_date)
                       VALUES (?, ?, ?, ?)""",
                    (product_id, f"竞品_{product_id[:8]}", competitor_price, now),
                )

        conn.commit()
        logger.info(f"已记录价格数据: product_id={product_id}, our_price={our_price}, competitor_price={competitor_price}")

        return {
            "product_id": product_id,
            "platform": platform,
            "our_price": our_price,
            "competitor_price": competitor_price,
            "source": source,
            "recorded_at": now,
        }


price_monitor = PriceMonitor()
