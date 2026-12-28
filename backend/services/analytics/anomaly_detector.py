"""
异常检测引擎
- 自动发现数据异常并告警
- 场景：销量骤降、互动率异常、合规通过率下降、平台流量异常
"""

import math
from datetime import datetime, timedelta
from typing import Optional
import numpy as np
from loguru import logger
from models.database import database


class AnomalyDetector:
    """异常检测引擎"""

    def __init__(self):
        self._alerts: list[dict] = []

    def _calculate_z_score(self, value: float, mean: float, std_dev: float) -> float:
        """计算 Z-Score"""
        if std_dev == 0:
            return 0
        return abs(value - mean) / std_dev

    def _detect_outliers(self, values: list[float], threshold: float = 2.0) -> list[int]:
        """基于 Z-Score 检测异常值"""
        if len(values) < 3:
            return []

        mean = sum(values) / len(values)
        variance = sum((x - mean) ** 2 for x in values) / len(values)
        std_dev = math.sqrt(variance)

        outliers = []
        for i, value in enumerate(values):
            z_score = self._calculate_z_score(value, mean, std_dev)
            if z_score > threshold:
                outliers.append(i)

        return outliers

    def _detect_stl_outliers(
        self,
        values: list[float],
        period: int = 7,
        sensitivity: str = "medium",
    ) -> list[int]:
        sensitivity_sigma = {"low": 3.0, "medium": 2.5, "high": 2.0}
        threshold_sigma = sensitivity_sigma.get(sensitivity, 2.5)

        if len(values) < period * 2:
            return self._detect_outliers(values, threshold_sigma)

        try:
            import pandas as pd
            from statsmodels.tsa.seasonal import STL

            series = pd.Series(values, index=pd.date_range(start="2024-01-01", periods=len(values), freq="D"))
            stl = STL(series, period=period, robust=True)
            result = stl.fit()
            residual = result.resid
            res_mean = residual.mean()
            res_std = residual.std()
            if res_std == 0:
                return []
            outliers = []
            for i in range(len(residual)):
                if abs(residual.iloc[i] - res_mean) > threshold_sigma * res_std:
                    outliers.append(i)
            return outliers
        except ImportError:
            return self._detect_outliers(values, threshold_sigma)
        except Exception as e:
            logger.warning(f"[AnomalyDetector] STL decomposition failed, falling back to Z-Score: {e}")
            return self._detect_outliers(values, threshold_sigma)

    def detect_sales_anomaly(self, days: int = 30, method: str = "stl", sensitivity: str = "medium") -> list[dict]:
        """检测销量异常"""
        conn = database._get_conn()
        try:
            cutoff = (datetime.now() - timedelta(days=days)).isoformat()
            cursor = conn.execute("""
                SELECT date, amount FROM sales_records
                WHERE date > ?
                ORDER BY date ASC
            """, (cutoff,))
            rows = cursor.fetchall()
            if not rows:
                return []

            amounts = [float(row[1]) for row in rows]
            if method == "stl":
                outliers = self._detect_stl_outliers(amounts, period=7, sensitivity=sensitivity)
            else:
                outliers = self._detect_outliers(amounts)

            alerts = []
            for idx in outliers:
                row = rows[idx]
                alerts.append({
                    "type": "sales_anomaly",
                    "date": row[0],
                    "value": row[1],
                    "severity": "high" if amounts[idx] < sum(amounts) / len(amounts) * 0.5 else "medium",
                    "message": f"销量异常：{row[0]} 销量为 {row[1]}，显著偏离正常水平",
                })

            self._alerts.extend(alerts)
            return alerts

        except Exception as e:
            logger.warning(f"[AnomalyDetector] Sales anomaly detection failed: {e}")
            return []

    def detect_engagement_anomaly(self, platform: str = "", days: int = 30, method: str = "stl", sensitivity: str = "medium") -> list[dict]:
        """检测互动率异常"""
        conn = database._get_conn()
        try:
            cutoff = (datetime.now() - timedelta(days=days)).isoformat()
            query = """
                SELECT created_at, engagement_rate FROM content_metrics
                WHERE created_at > ?
            """
            params = [cutoff]
            if platform:
                query += " AND platform = ?"
                params.append(platform)
            query += " ORDER BY created_at ASC"

            cursor = conn.execute(query, params)
            rows = cursor.fetchall()
            if not rows:
                return []

            rates = [float(row[1]) for row in rows]
            if method == "stl":
                outliers = self._detect_stl_outliers(rates, period=7, sensitivity=sensitivity)
            else:
                outliers = self._detect_outliers(rates)

            alerts = []
            for idx in outliers:
                row = rows[idx]
                alerts.append({
                    "type": "engagement_anomaly",
                    "date": row[0],
                    "value": row[1],
                    "severity": "high" if rates[idx] < sum(rates) / len(rates) * 0.5 else "medium",
                    "message": f"互动率异常：{row[0]} 互动率为 {row[1]:.2%}，显著偏离正常水平",
                })

            self._alerts.extend(alerts)
            return alerts

        except Exception as e:
            logger.warning(f"[AnomalyDetector] Engagement anomaly detection failed: {e}")
            return []

    def detect_compliance_drop(self, threshold: float = 0.85) -> list[dict]:
        """检测合规通过率下降"""
        conn = database._get_conn()
        try:
            cursor = conn.execute("""
                SELECT 
                    SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) as approved,
                    COUNT(*) as total
                FROM content_reviews
            """)
            row = cursor.fetchone()
            if row and row[1] and row[1] > 0:
                rate = row[0] / row[1]
                if rate < threshold:
                    alert = {
                        "type": "compliance_drop",
                        "value": rate,
                        "threshold": threshold,
                        "severity": "critical",
                        "message": f"合规通过率下降至 {rate:.1%}，低于阈值 {threshold:.1%}",
                    }
                    self._alerts.append(alert)
                    return [alert]
        except Exception as e:
            logger.warning(f"[AnomalyDetector] Compliance drop detection failed: {e}")
        return []

    def get_active_alerts(self, limit: int = 20) -> list[dict]:
        """获取活跃告警"""
        return self._alerts[-limit:]

    def get_stats(self) -> dict:
        """获取统计信息"""
        by_type = {}
        by_severity = {"info": 0, "warning": 0, "medium": 0, "high": 0, "critical": 0}
        for alert in self._alerts:
            t = alert.get("type", "unknown")
            by_type[t] = by_type.get(t, 0) + 1
            s = alert.get("severity", "info")
            by_severity[s] = by_severity.get(s, 0) + 1

        return {
            "total_alerts": len(self._alerts),
            "by_type": by_type,
            "by_severity": by_severity,
        }


anomaly_detector = AnomalyDetector()
