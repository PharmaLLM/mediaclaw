"""
批量内容生产流水线
- 1个选题 → AI生成N个平台适配版本 → 合规预审 → 排期发布
- 目标：5分钟完成1个选题的全平台内容生产
"""

import asyncio
import time
from datetime import datetime
from typing import Optional
from loguru import logger
from services.content_intelligence.content_generator import content_generator
from services.content_intelligence.effect_predictor import effect_predictor


class BatchPipeline:
    """批量内容生产流水线"""

    def __init__(self):
        self._pipelines: list[dict] = []

    async def run_pipeline(
        self,
        topic: str,
        style: str = "patient_education",
        platforms: list[str] = None,
        run_compliance_check: bool = True,
        run_effect_prediction: bool = True,
    ) -> dict:
        """运行批量生产流水线
        
        Args:
            topic: 选题/主题
            style: 内容风格
            platforms: 目标平台列表
            run_compliance_check: 是否运行合规预审
            run_effect_prediction: 是否运行效果预测
        """
        platforms = platforms or ["抖音", "小红书", "视频号"]
        pipeline_id = f"pipeline_{int(time.time())}"

        logger.info(f"[BatchPipeline] Starting pipeline: {pipeline_id} for topic: {topic}")

        result = {
            "pipeline_id": pipeline_id,
            "topic": topic,
            "style": style,
            "platforms": platforms,
            "status": "running",
            "steps": {},
            "contents": [],
            "started_at": datetime.now().isoformat(),
        }

        # Step 1: 内容生成
        result["steps"]["content_generation"] = {"status": "running"}
        try:
            contents = await content_generator.generate_multi_platform(
                topic=topic,
                style=style,
                platforms=platforms,
            )
            result["contents"] = contents
            result["steps"]["content_generation"] = {
                "status": "completed",
                "generated_count": len(contents),
            }
        except Exception as e:
            result["steps"]["content_generation"] = {
                "status": "failed",
                "error": str(e),
            }
            result["status"] = "failed"
            return result

        # Step 2: 合规预审（并行）
        if run_compliance_check:
            result["steps"]["compliance_check"] = {"status": "running"}
            # 简化版合规检查：检查关键词
            compliance_results = []
            for content in contents:
                text = content.get("content", "")
                issues = self._quick_compliance_check(text)
                compliance_results.append({
                    "platform": content.get("platform", ""),
                    "passed": len(issues) == 0,
                    "issues": issues,
                })
            result["steps"]["compliance_check"] = {
                "status": "completed",
                "results": compliance_results,
            }

        # Step 3: 效果预测
        if run_effect_prediction:
            result["steps"]["effect_prediction"] = {"status": "running"}
            predictions = []
            for content in contents:
                pred = await effect_predictor.predict_effect(
                    title=topic,
                    content=content.get("content", ""),
                    platform=content.get("platform", "抖音"),
                    content_type=style,
                )
                predictions.append({
                    "platform": content.get("platform", ""),
                    "prediction": pred,
                })
            result["steps"]["effect_prediction"] = {
                "status": "completed",
                "predictions": predictions,
            }

        # 完成
        result["status"] = "completed"
        result["completed_at"] = datetime.now().isoformat()

        duration = (
            datetime.fromisoformat(result["completed_at"]) - datetime.fromisoformat(result["started_at"])
        ).total_seconds()
        result["duration_seconds"] = duration

        self._pipelines.append(result)

        logger.info(f"[BatchPipeline] Pipeline completed in {duration:.2f}s")
        return result

    def _quick_compliance_check(self, content: str) -> list[str]:
        """快速合规检查（基于关键词）"""
        issues = []

        # 绝对化用语
        absolute_words = ["最", "第一", "唯一", "绝对", "100%", "根治", "永不复发", "无副作用"]
        for word in absolute_words:
            if word in content:
                issues.append(f"发现绝对化用语：'{word}'，建议修改为相对表述")

        # 疗效承诺
        promise_words = ["包治", "保证", "肯定能", "一定会", "彻底"]
        for word in promise_words:
            if word in content:
                issues.append(f"疑似疗效承诺：'{word}'，请确认合规性")

        # OTC 提示
        if any(keyword in content for keyword in ["药", "服用", "用药"]):
            if "在药师指导下" not in content and "按药品说明书" not in content:
                issues.append("缺少药品使用提示，建议添加'请按药品说明书或在药师指导下购买和使用'")

        return issues

    def get_pipeline_history(self, limit: int = 10) -> list[dict]:
        """获取流水线历史"""
        return self._pipelines[-limit:]

    def get_stats(self) -> dict:
        """获取统计信息"""
        total = len(self._pipelines)
        completed = sum(1 for p in self._pipelines if p.get("status") == "completed")
        failed = sum(1 for p in self._pipelines if p.get("status") == "failed")
        avg_duration = 0
        if completed > 0:
            durations = [
                p.get("duration_seconds", 0)
                for p in self._pipelines
                if p.get("status") == "completed"
            ]
            avg_duration = sum(durations) / len(durations)

        return {
            "total_pipelines": total,
            "completed": completed,
            "failed": failed,
            "avg_duration_seconds": round(avg_duration, 2),
        }


batch_pipeline = BatchPipeline()
