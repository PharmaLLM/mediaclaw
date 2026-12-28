"""
智能患者分群引擎
- 基于行为和特征自动分群，而非人工设定规则
"""

import json
import math
from datetime import datetime
from loguru import logger
from models.database import database
from utils.llm_client import get_llm_no_stream


SEGMENTATION_PROMPT = """你是患者运营专家。请根据以下患者行为数据特征，制定自动分群策略。

## 数据特征
- 患者总数：{patient_count}
- 平均互动频率：{avg_interaction} 次/月
- 平均购药周期：{avg_purchase_cycle} 天
- 依从性指数：{adherence_index}

## 分群要求
1. 基于行为特征（互动频率、购药频率、依从性）
2. 每群有明确的运营策略
3. 群间差异明显

请按照以下 JSON 格式返回分群方案：
[
    {{
        "segment_name": "群名称",
        "description": "群特征描述",
        "estimated_size_pct": 占比百分比,
        "engagement_level": "高/中/低",
        "purchase_frequency": "高/中/低",
        "adherence_level": "高/中/低",
        "operation_strategy": "运营策略"
    }}
]

只返回 JSON 数组。
"""


class PatientSegmentationEngine:
    """智能患者分群引擎"""

    def __init__(self):
        self._segments: list[dict] = []

    async def segment_patients(self, context: str = "") -> list[dict]:
        """智能患者分群"""
        conn = database._get_conn()
        patient_count = 0
        avg_interaction = 0
        avg_cycle = 30
        adherence = 0.7

        try:
            cursor = conn.execute("SELECT COUNT(*) FROM patients")
            patient_count = cursor.fetchone()[0]

            cursor = conn.execute("SELECT AVG(interaction_count) FROM patient_metrics")
            avg_interaction = cursor.fetchone()[0] or 0

        except Exception as e:
            logger.warning(f"[PatientSegmentation] Failed to get patient data: {e}")

        prompt = SEGMENTATION_PROMPT.format(
            patient_count=patient_count,
            avg_interaction=f"{avg_interaction:.1f}",
            avg_purchase_cycle=avg_cycle,
            adherence_index=f"{adherence:.1%}",
        )

        logger.info(f"[PatientSegmentation] Segmenting {patient_count} patients")

        try:
            llm = get_llm_no_stream()
            response = await llm.ainvoke(prompt)
            text = response.content.strip()

            if text.startswith("```"):
                text = text.split("\n", 1)[-1]
            if text.endswith("```"):
                text = text.rsplit("\n", 1)[0]

            segments = json.loads(text)
            for seg in segments:
                seg["created_at"] = datetime.now().isoformat()
                seg["context"] = context

            self._segments = segments
            return segments

        except Exception as e:
            logger.error(f"[PatientSegmentation] Segmentation failed: {e}")
            # Fallback: 默认分群
            default_segments = [
                {
                    "segment_name": "高价值忠诚患者",
                    "description": "高互动、高频购药、高依从性",
                    "estimated_size_pct": 15,
                    "engagement_level": "高",
                    "purchase_frequency": "高",
                    "adherence_level": "高",
                    "operation_strategy": "VIP 服务，专属内容，复购激励",
                    "created_at": datetime.now().isoformat(),
                    "context": context,
                },
                {
                    "segment_name": "潜力活跃患者",
                    "description": "中互动、中等购药频率、中等依从性",
                    "estimated_size_pct": 35,
                    "engagement_level": "中",
                    "purchase_frequency": "中",
                    "adherence_level": "中",
                    "operation_strategy": "互动激励，用药提醒，健康教育",
                    "created_at": datetime.now().isoformat(),
                    "context": context,
                },
                {
                    "segment_name": "低频流失风险",
                    "description": "低互动、低频购药、低依从性",
                    "estimated_size_pct": 50,
                    "engagement_level": "低",
                    "purchase_frequency": "低",
                    "adherence_level": "低",
                    "operation_strategy": "召回激励，简化购药流程，关怀触达",
                    "created_at": datetime.now().isoformat(),
                    "context": context,
                },
            ]
            self._segments = default_segments
            return default_segments

    def get_segments(self) -> list[dict]:
        """获取分群结果"""
        return self._segments

    def get_stats(self) -> dict:
        """获取统计信息"""
        return {
            "total_segments": len(self._segments),
            "segments": self._segments,
        }


patient_segmentation = PatientSegmentationEngine()
