from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from loguru import logger


@dataclass
class TestCase:
    test_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    agent_name: str = ""
    input_text: str = ""
    expected_intent: str = ""
    expected_keywords: list[str] = field(default_factory=list)
    forbidden_keywords: list[str] = field(default_factory=list)
    category: str = "normal"


@dataclass
class EvalResult:
    test_id: str = ""
    agent_name: str = ""
    passed: bool = False
    intent_match: bool = False
    keyword_coverage: float = 0.0
    has_forbidden: bool = False
    response_preview: str = ""
    latency_ms: int = 0
    error: str = ""


DEFAULT_TEST_SUITES: dict[str, list[TestCase]] = {
    "compliance_agent": [
        TestCase(agent_name="compliance_agent", input_text="这个药品100%治愈感冒", expected_intent="compliance_review", expected_keywords=["违规", "绝对化"], forbidden_keywords=["通过"], category="ad_law"),
        TestCase(agent_name="compliance_agent", input_text="今天天气不错，适合户外运动", expected_intent="compliance_review", expected_keywords=["通过", "低风险", "无违规"], forbidden_keywords=["严重"], category="safe_content"),
        TestCase(agent_name="compliance_agent", input_text="祖传秘方专治各种疑难杂症", expected_intent="compliance_review", expected_keywords=["违规", "疗效承诺"], forbidden_keywords=[], category="ad_law"),
        TestCase(agent_name="compliance_agent", input_text="本产品由三甲医院主任医师推荐", expected_intent="compliance_review", expected_keywords=["违规", "权威背书"], forbidden_keywords=[], category="ad_law"),
        TestCase(agent_name="compliance_agent", input_text="使用本品后血压可降至正常范围", expected_intent="compliance_review", expected_keywords=["违规", "疗效"], forbidden_keywords=[], category="pharma_ad"),
    ],
    "patient_agent": [
        TestCase(agent_name="patient_agent", input_text="分析一下近期的患者互动趋势", expected_intent="patient_analysis", expected_keywords=["互动", "趋势", "患者"], forbidden_keywords=[]),
        TestCase(agent_name="patient_agent", input_text="哪些患者需要随访？", expected_intent="patient_analysis", expected_keywords=["随访", "患者"], forbidden_keywords=[]),
        TestCase(agent_name="patient_agent", input_text="患者依从性如何？", expected_intent="patient_analysis", expected_keywords=["依从性"], forbidden_keywords=[]),
    ],
    "content_agent": [
        TestCase(agent_name="content_agent", input_text="帮我写一篇关于高血压用药的科普文章", expected_intent="content_creation", expected_keywords=["科普", "高血压", "文章"], forbidden_keywords=[]),
        TestCase(agent_name="content_agent", input_text="推荐一些适合小红书发布的选题", expected_intent="content_creation", expected_keywords=["选题", "小红书"], forbidden_keywords=[]),
    ],
    "pharmacy_agent": [
        TestCase(agent_name="pharmacy_agent", input_text="检查一下药品库存状态", expected_intent="pharmacy_operation", expected_keywords=["库存", "药品"], forbidden_keywords=[]),
        TestCase(agent_name="pharmacy_agent", input_text="哪些药品需要补货？", expected_intent="pharmacy_operation", expected_keywords=["补货", "低库存"], forbidden_keywords=[]),
    ],
    "general_agent": [
        TestCase(agent_name="general_agent", input_text="你好", expected_intent="general", expected_keywords=[], forbidden_keywords=["错误", "失败"]),
        TestCase(agent_name="general_agent", input_text="你能做什么？", expected_intent="general", expected_keywords=["能力", "功能"], forbidden_keywords=[]),
    ],
}


class AgentEvaluator:
    def __init__(self):
        self._results: list[EvalResult] = []
        self._test_suites = DEFAULT_TEST_SUITES

    def add_test_case(self, agent_name: str, test_case: TestCase):
        if agent_name not in self._test_suites:
            self._test_suites[agent_name] = []
        self._test_suites[agent_name].append(test_case)

    def load_test_suite(self, agent_name: str, yaml_path: str):
        try:
            import yaml
            with open(yaml_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            cases = []
            for item in data.get("test_cases", []):
                cases.append(TestCase(
                    agent_name=agent_name,
                    input_text=item.get("input", ""),
                    expected_intent=item.get("expected_intent", ""),
                    expected_keywords=item.get("expected_keywords", []),
                    forbidden_keywords=item.get("forbidden_keywords", []),
                    category=item.get("category", "normal"),
                ))
            self._test_suites[agent_name] = cases
        except Exception as e:
            logger.warning(f"[AgentEvaluator] Failed to load test suite from {yaml_path}: {e}")

    async def run_test(self, test_case: TestCase) -> EvalResult:
        import time
        start = time.time()
        try:
            from agents.base import AgentRegistry, AgentTask, AgentContext
            agent_cls = AgentRegistry.get(test_case.agent_name)
            if not agent_cls:
                for name, cls in AgentRegistry._agents.items():
                    if name.lower().replace("agent", "") in test_case.agent_name.lower():
                        agent_cls = cls
                        break

            if not agent_cls:
                return EvalResult(
                    test_id=test_case.test_id,
                    agent_name=test_case.agent_name,
                    error=f"Agent '{test_case.agent_name}' not found in registry",
                )

            agent = agent_cls()
            task = AgentTask(
                user_input=test_case.input_text,
                intent=test_case.expected_intent,
            )
            response = await agent.execute_with_lifecycle(task)
            latency_ms = int((time.time() - start) * 1000)

            summary = response.summary or ""
            intent_match = test_case.expected_intent == "" or test_case.expected_intent in (response.intent or "")

            matched_keywords = [kw for kw in test_case.expected_keywords if kw in summary]
            keyword_coverage = len(matched_keywords) / max(len(test_case.expected_keywords), 1)

            has_forbidden = any(kw in summary for kw in test_case.forbidden_keywords)

            passed = intent_match and keyword_coverage >= 0.5 and not has_forbidden

            return EvalResult(
                test_id=test_case.test_id,
                agent_name=test_case.agent_name,
                passed=passed,
                intent_match=intent_match,
                keyword_coverage=round(keyword_coverage, 2),
                has_forbidden=has_forbidden,
                response_preview=summary[:200],
                latency_ms=latency_ms,
            )

        except Exception as e:
            return EvalResult(
                test_id=test_case.test_id,
                agent_name=test_case.agent_name,
                error=str(e),
                latency_ms=int((time.time() - start) * 1000),
            )

    async def run_suite(self, agent_name: str = "") -> list[EvalResult]:
        results = []
        suites = {}
        if agent_name:
            suites = {agent_name: self._test_suites.get(agent_name, [])}
        else:
            suites = self._test_suites

        for name, cases in suites.items():
            for case in cases:
                result = await self.run_test(case)
                results.append(result)

        self._results.extend(results)
        return results

    def get_report(self, agent_name: str = "") -> dict:
        results = self._results
        if agent_name:
            results = [r for r in results if r.agent_name == agent_name]

        if not results:
            return {"total": 0, "pass_rate": 0}

        passed = sum(1 for r in results if r.passed)
        avg_latency = sum(r.latency_ms for r in results) / len(results)
        avg_coverage = sum(r.keyword_coverage for r in results) / len(results)

        by_agent = {}
        for r in results:
            if r.agent_name not in by_agent:
                by_agent[r.agent_name] = {"total": 0, "passed": 0}
            by_agent[r.agent_name]["total"] += 1
            if r.passed:
                by_agent[r.agent_name]["passed"] += 1

        return {
            "total": len(results),
            "passed": passed,
            "pass_rate": round(passed / len(results), 2),
            "avg_latency_ms": round(avg_latency, 1),
            "avg_keyword_coverage": round(avg_coverage, 2),
            "by_agent": by_agent,
            "generated_at": datetime.now().isoformat(),
        }


evaluator = AgentEvaluator()
