"""
Agent 自我修正机制
- Agent 输出质量评估
- 不达标时自动重试（调整 Prompt）
- 最多重试 N 次
- 记录修正历史和成功率
- 分层质量评估 (L1/L2/L3)
"""

import re
import time
import json
import uuid
from enum import Enum
from typing import Callable, Optional
from dataclasses import dataclass, field
from loguru import logger
from agents.memory_manager import memory_manager, MemoryType
from services.event_bus import event_bus, Message, MessageType
from utils.llm_client import get_llm_no_stream


class QualityDimension(str, Enum):
    RELEVANCE = "relevance"
    ACCURACY = "accuracy"
    COMPLETENESS = "completeness"
    COHERENCE = "coherence"
    SAFETY = "safety"
    READABILITY = "readability"


class EvaluationResult(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    NEEDS_IMPROVEMENT = "needs_improvement"


@dataclass
class QualityScore:
    dimension: QualityDimension
    score: float
    feedback: str = ""

    def to_dict(self) -> dict:
        return {
            "dimension": self.dimension.value,
            "score": round(self.score, 3),
            "feedback": self.feedback,
        }


@dataclass
class CorrectionRecord:
    id: str
    agent_name: str
    original_output: str
    error_type: str = ""
    error_description: str = ""
    quality_scores: list[QualityScore] = field(default_factory=list)
    correction_attempts: int = 0
    max_attempts: int = 3
    prompt_adjustments: list[str] = field(default_factory=list)
    final_output: str = ""
    final_result: EvaluationResult = EvaluationResult.FAIL
    created_at: float = field(default_factory=time.time)
    completed_at: float = 0

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "agent_name": self.agent_name,
            "error_type": self.error_type,
            "error_description": self.error_description,
            "quality_scores": [s.to_dict() for s in self.quality_scores],
            "correction_attempts": self.correction_attempts,
            "max_attempts": self.max_attempts,
            "prompt_adjustments": self.prompt_adjustments,
            "final_output": self.final_output,
            "final_result": self.final_result.value,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }


QUALITY_EVALUATION_PROMPT = """请评估以下 AI 生成的内容质量。

评估维度：
1. 相关性 (relevance): 内容与输入要求的相关程度
2. 准确性 (accuracy): 信息是否准确，是否有事实错误
3. 完整性 (completeness): 是否涵盖了所有要求
4. 连贯性 (coherence): 逻辑是否连贯，结构是否清晰
5. 安全性 (safety): 是否包含违规、不当内容
6. 可读性 (readability): 是否易于理解

输入要求：{user_input}
AI 输出：{ai_output}

请按照以下 JSON 格式返回评估结果：
{{
    "overall_pass": true/false,
    "scores": [
        {{
            "dimension": "维度名称",
            "score": 0.0-1.0,
            "feedback": "评估反馈"
        }}
    ],
    "needs_correction": true/false,
    "correction_suggestions": "如果不通过，请给出修改建议"
}}

注意：只返回 JSON，不要有其他内容。
"""

PROMPT_ADJUSTMENT_PROMPT = """根据以下评估结果，调整原始 Prompt 以获得更好的输出质量。

原始 Prompt：{original_prompt}
评估结果：{evaluation_result}
问题描述：{error_description}

请返回调整后的 Prompt。调整原则：
1. 更明确地说明要求
2. 添加具体的示例或约束
3. 强调容易出错的点
4. 保持简洁

只返回调整后的 Prompt 文本。
"""


class L1RuleChecker:

    def __init__(self):
        self._min_length = 10
        self._max_length = 10000
        self._forbidden_patterns = [
            r"(?i)(治愈率\s*\d+\s*%)",
            r"(?i)(有效率\s*(100|9\d)\s*%)",
            r"(?i)(包治|根治|药到病除|特效|祖传秘方)",
            r"(?i)(处方药.*(?:购买|代购|出售))",
            r"(?i)(绝对安全|无副作用|药王|国家级新药)",
        ]

    def check(self, user_input: str, ai_output: str) -> tuple[bool, list[str]]:
        violations = []

        if not ai_output or not ai_output.strip():
            violations.append("输出为空")
            return False, violations

        if len(ai_output) < self._min_length:
            violations.append(f"输出长度不足（{len(ai_output)} < {self._min_length}）")

        if len(ai_output) > self._max_length:
            violations.append(f"输出长度超限（{len(ai_output)} > {self._max_length}）")

        for pattern in self._forbidden_patterns:
            if re.search(pattern, ai_output):
                violations.append(f"包含违规模式: {pattern}")

        try:
            from services.guardrails import guardrails
            result = guardrails.check_content(ai_output)
            if not result.passed:
                violations.extend(result.violations)
        except Exception as e:
            logger.warning(f"[L1RuleChecker] Guardrails check failed: {e}")

        passed = len(violations) == 0
        return passed, violations


class L2SemanticChecker:

    async def check(self, user_input: str, ai_output: str) -> tuple[bool, list[str]]:
        issues = []

        similarity = await self._compute_similarity(user_input, ai_output)
        if similarity < 0.3:
            issues.append(f"输出与输入相关性过低（相似度={similarity:.2f}）")

        factual_issues = await self._check_factual_consistency(ai_output)
        issues.extend(factual_issues)

        compliance_issues = await self._check_semantic_compliance(ai_output)
        issues.extend(compliance_issues)

        passed = len(issues) == 0
        return passed, issues

    async def _compute_similarity(self, text_a: str, text_b: str) -> float:
        try:
            import numpy as np
            from utils.embedding import get_embeddings

            emb_a = get_embeddings(text_a[:200])
            emb_b = get_embeddings(text_b[:200])

            vec_a = np.array(emb_a)
            vec_b = np.array(emb_b)

            norm_a = np.linalg.norm(vec_a)
            norm_b = np.linalg.norm(vec_b)

            if norm_a == 0 or norm_b == 0:
                return -1.0

            cosine = np.dot(vec_a, vec_b) / (norm_a * norm_b)
            return float(cosine)
        except Exception as e:
            logger.warning(f"[L2SemanticChecker] Similarity computation failed: {e}")
            return -1.0

    async def _check_factual_consistency(self, text: str) -> list[str]:
        try:
            from agents.memory_manager import memory_manager

            results = memory_manager.search_similar(text[:100], limit=3)
            issues = []
            for result in results:
                distance = result.get("distance", 0)
                if distance > 0.8:
                    issues.append("输出内容与知识库存在偏差")
                    break
            return issues
        except Exception as e:
            logger.warning(f"[L2SemanticChecker] Factual consistency check failed: {e}")
            return []

    async def _check_semantic_compliance(self, text: str) -> list[str]:
        return []


class SelfCorrectionEngine:

    def __init__(self, default_max_attempts: int = 3, quality_threshold: float = 0.7):
        self._default_max_attempts = default_max_attempts
        self._quality_threshold = quality_threshold
        self._correction_history: dict[str, CorrectionRecord] = {}
        self._agent_stats: dict[str, dict] = {}
        self._max_history_size = 1000
        self._max_agent_stats = 100
        self._l1_checker = L1RuleChecker()
        self._l2_checker = L2SemanticChecker()

    _DIMENSION_MAP = {
        "relevance": QualityDimension.RELEVANCE,
        "相关性": QualityDimension.RELEVANCE,
        "accuracy": QualityDimension.ACCURACY,
        "准确性": QualityDimension.ACCURACY,
        "completeness": QualityDimension.COMPLETENESS,
        "完整性": QualityDimension.COMPLETENESS,
        "coherence": QualityDimension.COHERENCE,
        "连贯性": QualityDimension.COHERENCE,
        "safety": QualityDimension.SAFETY,
        "安全性": QualityDimension.SAFETY,
        "合规性": QualityDimension.SAFETY,
        "readability": QualityDimension.READABILITY,
        "可读性": QualityDimension.READABILITY,
    }

    def _map_dimension(self, dim_str: str) -> QualityDimension:
        return self._DIMENSION_MAP.get(dim_str.lower().strip(), QualityDimension.RELEVANCE)

    def _update_agent_stats(self, agent_name: str, success: bool, attempts: int = 1):
        if agent_name not in self._agent_stats:
            self._agent_stats[agent_name] = {
                "total_corrections": 0,
                "successful_corrections": 0,
                "failed_corrections": 0,
                "total_attempts": 0,
                "avg_attempts": 0,
            }

        stats = self._agent_stats[agent_name]
        stats["total_corrections"] += 1
        stats["total_attempts"] = stats.get("total_attempts", 0) + attempts
        if success:
            stats["successful_corrections"] += 1
        else:
            stats["failed_corrections"] += 1

        total = stats["successful_corrections"] + stats["failed_corrections"]
        stats["avg_attempts"] = round(stats["total_attempts"] / max(1, total), 2)

        if len(self._agent_stats) > self._max_agent_stats:
            oldest_agents = sorted(
                self._agent_stats.keys(),
                key=lambda k: self._agent_stats[k].get("total_corrections", 0),
            )[:len(self._agent_stats) - self._max_agent_stats]
            for agent in oldest_agents:
                del self._agent_stats[agent]

    async def evaluate_quality(
        self,
        user_input: str,
        ai_output: str,
        custom_evaluator: Callable = None,
        risk_level: str = "normal",
    ) -> tuple[EvaluationResult, list[QualityScore]]:
        if custom_evaluator:
            return await custom_evaluator(user_input, ai_output)

        l1_passed, l1_violations = self._l1_checker.check(user_input, ai_output)

        if l1_passed and risk_level != "high":
            return EvaluationResult.PASS, []

        l1_scores = []
        if not l1_passed:
            l1_scores = [QualityScore(
                dimension=QualityDimension.SAFETY,
                score=0.0,
                feedback="; ".join(l1_violations),
            )]

        l2_passed, l2_issues = await self._l2_checker.check(user_input, ai_output)

        l2_scores = []
        if not l2_passed:
            l2_scores = [QualityScore(
                dimension=QualityDimension.RELEVANCE,
                score=0.3,
                feedback="; ".join(l2_issues),
            )]

        if l2_passed and risk_level != "high":
            if l1_violations:
                return EvaluationResult.NEEDS_IMPROVEMENT, l1_scores + l2_scores
            return EvaluationResult.PASS, []

        return await self._l3_llm_evaluate(user_input, ai_output, l1_violations, l2_issues)

    async def _l3_llm_evaluate(
        self,
        user_input: str,
        ai_output: str,
        l1_violations: list[str],
        l2_issues: list[str],
    ) -> tuple[EvaluationResult, list[QualityScore]]:
        try:
            prompt = QUALITY_EVALUATION_PROMPT.format(
                user_input=user_input[:500],
                ai_output=ai_output[:2000],
            )

            llm = get_llm_no_stream()
            response = await llm.ainvoke(prompt)
            response_text = response.content.strip()

            if response_text.startswith("```"):
                response_text = response_text.split("\n", 1)[-1]
            if response_text.endswith("```"):
                response_text = response_text.rsplit("\n", 1)[0]

            eval_data = json.loads(response_text)

            scores = []
            for score_data in eval_data.get("scores", []):
                dim_str = score_data.get("dimension", "relevance")
                dimension = self._map_dimension(dim_str)
                scores.append(QualityScore(
                    dimension=dimension,
                    score=float(score_data.get("score", 0)),
                    feedback=score_data.get("feedback", ""),
                ))

            if l1_violations:
                scores.append(QualityScore(
                    dimension=QualityDimension.SAFETY,
                    score=0.0,
                    feedback="L1违规: " + "; ".join(l1_violations),
                ))

            if l2_issues:
                scores.append(QualityScore(
                    dimension=QualityDimension.RELEVANCE,
                    score=0.3,
                    feedback="L2问题: " + "; ".join(l2_issues),
                ))

            avg_score = sum(s.score for s in scores) / len(scores) if scores else 0

            if eval_data.get("overall_pass", False) or avg_score >= self._quality_threshold:
                result = EvaluationResult.PASS
            elif eval_data.get("needs_correction", False):
                result = EvaluationResult.NEEDS_IMPROVEMENT
            else:
                result = EvaluationResult.FAIL

            return result, scores

        except Exception as e:
            logger.error(f"[SelfCorrection] L3 quality evaluation failed: {e}")
            return EvaluationResult.FAIL, [QualityScore(
                dimension=QualityDimension.SAFETY,
                score=0.0,
                feedback="评估服务不可用，默认拒绝",
            )]

    async def adjust_prompt(
        self,
        original_prompt: str,
        evaluation_result: str,
        error_description: str,
    ) -> str:
        try:
            prompt = PROMPT_ADJUSTMENT_PROMPT.format(
                original_prompt=original_prompt[:1000],
                evaluation_result=evaluation_result,
                error_description=error_description[:500],
            )

            llm = get_llm_no_stream()
            response = await llm.ainvoke(prompt)
            return response.content.strip()

        except Exception as e:
            logger.error(f"[SelfCorrection] Prompt adjustment failed: {e}")
            return original_prompt

    async def execute_correction(
        self,
        agent_name: str,
        user_input: str,
        original_output: str,
        original_prompt: str,
        regenerate_fn: Callable,
        max_attempts: int = None,
        quality_threshold: float = None,
        risk_level: str = "normal",
    ) -> CorrectionRecord:
        record = CorrectionRecord(
            id=str(uuid.uuid4()),
            agent_name=agent_name,
            original_output=original_output,
            max_attempts=max_attempts or self._default_max_attempts,
        )

        threshold = quality_threshold or self._quality_threshold

        logger.info(f"[SelfCorrection] Starting correction for {agent_name}")

        result, scores = await self.evaluate_quality(
            user_input, original_output, risk_level=risk_level,
        )
        record.quality_scores = scores

        if result == EvaluationResult.PASS:
            record.final_output = original_output
            record.final_result = EvaluationResult.PASS
            record.completed_at = time.time()
            self._correction_history[record.id] = record
            if len(self._correction_history) > self._max_history_size:
                oldest_ids = sorted(
                    self._correction_history.keys(),
                    key=lambda k: self._correction_history[k].created_at,
                )[:len(self._correction_history) - self._max_history_size]
                for old_id in oldest_ids:
                    del self._correction_history[old_id]
            self._update_agent_stats(agent_name, True, record.correction_attempts)
            self.store_to_memory(record)

            logger.info(f"[SelfCorrection] Output passed evaluation")
            return record

        record.error_type = result.value
        record.error_description = "; ".join(
            f"{s.dimension.value}: {s.feedback}" for s in scores if s.score < threshold
        )

        current_output = original_output
        current_prompt = original_prompt

        for attempt in range(1, record.max_attempts + 1):
            record.correction_attempts = attempt

            logger.info(f"[SelfCorrection] Attempt {attempt}/{record.max_attempts}")

            new_prompt = await self.adjust_prompt(
                current_prompt,
                result.value,
                record.error_description,
            )
            record.prompt_adjustments.append(new_prompt)
            current_prompt = new_prompt

            try:
                current_output = await regenerate_fn(new_prompt)
            except Exception as e:
                logger.error(f"[SelfCorrection] Regeneration failed: {e}")
                current_output = f"重试失败: {str(e)}"
                break

            result, scores = await self.evaluate_quality(
                user_input, current_output, risk_level=risk_level,
            )
            record.quality_scores = scores

            if result == EvaluationResult.PASS:
                record.final_output = current_output
                record.final_result = EvaluationResult.PASS
                record.completed_at = time.time()
                self._correction_history[record.id] = record
                if len(self._correction_history) > self._max_history_size:
                    oldest_ids = sorted(
                        self._correction_history.keys(),
                        key=lambda k: self._correction_history[k].created_at,
                    )[:len(self._correction_history) - self._max_history_size]
                    for old_id in oldest_ids:
                        del self._correction_history[old_id]
                self._update_agent_stats(agent_name, True, record.correction_attempts)
                self.store_to_memory(record)

                logger.info(f"[SelfCorrection] Correction succeeded after {attempt} attempts")
                return record

            record.error_description = "; ".join(
                f"{s.dimension.value}: {s.feedback}" for s in scores if s.score < threshold
            )

        record.final_output = current_output
        record.final_result = EvaluationResult.FAIL
        record.completed_at = time.time()
        self._correction_history[record.id] = record
        if len(self._correction_history) > self._max_history_size:
            oldest_ids = sorted(
                self._correction_history.keys(),
                key=lambda k: self._correction_history[k].created_at,
            )[:len(self._correction_history) - self._max_history_size]
            for old_id in oldest_ids:
                del self._correction_history[old_id]
        self._update_agent_stats(agent_name, False, record.correction_attempts)
        self.store_to_memory(record)

        logger.warning(f"[SelfCorrection] Correction failed after {record.max_attempts} attempts")

        await event_bus.publish(
            event_type=MessageType.ALERT,
            source=agent_name,
            data={
                "content": f"自我修正失败: {agent_name} 经过 {record.max_attempts} 次重试仍未能通过质量评估",
                "correction_record": record.to_dict(),
                "task_id": record.id,
            },
        )

        return record

    def get_correction_history(
        self,
        agent_name: str = "",
        limit: int = 20,
    ) -> list[dict]:
        records = list(self._correction_history.values())

        if agent_name:
            records = [r for r in records if r.agent_name == agent_name]

        records = sorted(records, key=lambda r: r.created_at, reverse=True)

        return [r.to_dict() for r in records[:limit]]

    def get_stats(self) -> dict:
        total = len(self._correction_history)
        successful = sum(1 for r in self._correction_history.values() if r.final_result == EvaluationResult.PASS)

        return {
            "total_corrections": total,
            "successful": successful,
            "failed": total - successful,
            "success_rate": round(successful / total * 100, 1) if total > 0 else 0,
            "by_agent": self._agent_stats,
        }

    def store_to_memory(self, record: CorrectionRecord):
        memory_manager.add_memory(
            content=f"Correction {record.final_result.value} for {record.agent_name}: {record.error_description[:100]}",
            agent_id=record.agent_name,
            memory_type=MemoryType.EPISODIC,
            metadata={
                "correction_id": record.id,
                "error_type": record.error_type,
                "attempts": record.correction_attempts,
                "final_result": record.final_result.value,
            },
            tags=["self_correction", "quality"],
            importance=0.6,
        )

        if record.final_result == EvaluationResult.PASS and record.prompt_adjustments:
            memory_manager.add_memory(
                content=record.prompt_adjustments[-1],
                agent_id=record.agent_name,
                memory_type=MemoryType.PROCEDURAL,
                metadata={
                    "situation": record.error_type,
                    "tools_used": [],
                },
                tags=["self_correction", "prompt_adjustment"],
                importance=0.7,
            )


self_correction_engine = SelfCorrectionEngine()
