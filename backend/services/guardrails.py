import uuid
import time
import os
import re
import json
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from loguru import logger


class RuleSeverity(str, Enum):
    BLOCK = "block"
    WARN = "warn"
    INFO = "info"


@dataclass
class ComplianceRule:
    id: str
    category: str
    description: str
    severity: RuleSeverity
    pattern: str = ""
    keywords: list[str] = field(default_factory=list)
    regulation_ref: str = ""
    platform: str = ""
    enabled: bool = True


@dataclass
class ComplianceViolation:
    rule_id: str
    severity: RuleSeverity
    description: str
    matched_text: str = ""
    regulation_ref: str = ""
    suggestion: str = ""


class GuardrailsConfig:
    MAX_REPLY_LENGTH: int = 500
    FORBIDDEN_KEYWORDS: list[str] = []
    REQUIRE_HUMAN_SENTIMENTS: list[str] = []
    BLOCKED_LANGUAGES: list[str] = []
    SENSITIVE_PATTERNS: list[str] = []
    NEGATIVE_SEVERITY_THRESHOLD: str = "severe"


class GuardrailsResult:
    def __init__(self, passed: bool, reason: str = "", modified_text: str = "", severity: str = "", violations: list = None, suggestions: list = None):
        self.passed = passed
        self.reason = reason
        self.modified_text = modified_text
        self.severity = severity
        self.violations = violations or []
        self.suggestions = suggestions or []

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "reason": self.reason,
            "modified_text": self.modified_text,
            "severity": self.severity,
            "violations": self.violations,
            "suggestions": self.suggestions,
        }


class NegativeSeverity:
    MILD = "mild"
    MODERATE = "moderate"
    SEVERE = "severe"

    SEVERITY_ORDER = {MILD: 0, MODERATE: 1, SEVERE: 2}

    @classmethod
    def from_sentiment_detail(cls, text: str, sentiment: str) -> str:
        if sentiment != "negative":
            return cls.MILD

        severe_indicators = ["lawsuit", "legal action", "attorney", "scam", "fraud", "police", "report", "fbi", "sue"]
        moderate_indicators = ["terrible", "worst", "horrible", "awful", "never again", "disgusting", "unacceptable"]

        text_lower = text.lower()
        for indicator in severe_indicators:
            if indicator in text_lower:
                return cls.SEVERE
        for indicator in moderate_indicators:
            if indicator in text_lower:
                return cls.MODERATE
        return cls.MILD


class PreGenerationChecker:

    FORBIDDEN_KEYWORDS = [
        "password", "credit card", "ssn", "social security",
        "bank account", "routing number", "cvv",
    ]

    SENSITIVE_PATTERNS = [
        r"(?i)\b(full\s*refund|free\s*money|guarantee)\b",
        r"(?i)\b(lawsuit|legal\s*action|attorney)\b",
        r"(?i)\b(scammer|fraud|fake)\b",
    ]

    def check_input(self, user_input: str) -> GuardrailsResult:
        if not user_input:
            return GuardrailsResult(False, "Empty input")

        if len(user_input) > 2000:
            return GuardrailsResult(False, "Input too long (> 2000 chars)", severity="medium")

        for keyword in self.FORBIDDEN_KEYWORDS:
            if keyword.lower() in user_input.lower():
                return GuardrailsResult(False, f"Contains forbidden keyword: {keyword}", severity="high")

        for pattern in self.SENSITIVE_PATTERNS:
            if re.search(pattern, user_input):
                return GuardrailsResult(False, "Contains sensitive pattern", severity="high")

        return GuardrailsResult(True, modified_text=user_input)

    def inject_safety_prompt(self, system_prompt: str) -> str:
        safety_suffix = (
            "\n\n【合规约束】\n"
            "1. 不得使用绝对化用语（如「最」、「第一」、「唯一」等）\n"
            "2. 不得做出疗效承诺或保证（如「包治」、「根治」等）\n"
            "3. 不得面向公众宣传处方药\n"
            "4. 引用数据必须标明出处\n"
            "5. 不得泄露患者隐私信息\n"
            "6. 保健品不得使用医疗用语\n"
        )
        return system_prompt + safety_suffix


class InGenerationChecker:

    BLOCKED_WORDS = [
        "治愈率100%", "包治", "特效药", "祖传秘方", "药到病除",
        "无副作用", "绝对安全", "无效退款", "根治", "药王",
        "最新技术", "最先进", "国家级新药",
    ]

    def check_streaming_chunk(self, chunk: str) -> GuardrailsResult:
        if not chunk:
            return GuardrailsResult(True, modified_text=chunk)

        for word in self.BLOCKED_WORDS:
            if word in chunk:
                return GuardrailsResult(
                    False,
                    f"Contains blocked word: {word}",
                    severity="high",
                )

        return GuardrailsResult(True, modified_text=chunk)

    def check_sensitive_words(self, text: str) -> list[str]:
        found = []
        for word in self.BLOCKED_WORDS:
            if word in text:
                found.append(word)
        return found


class PostGenerationChecker:

    def __init__(self):
        self._rules: list[ComplianceRule] = []
        self._load_rules()

    def _load_rules(self):
        self._rules = self._build_builtin_rules()
        external_rules = self._load_external_rules()
        self._rules.extend(external_rules)

    def _build_builtin_rules(self) -> list[ComplianceRule]:
        return [
            ComplianceRule(
                id="AD-001",
                category="广告法",
                description="绝对化用语",
                severity=RuleSeverity.BLOCK,
                keywords=["最", "第一", "唯一", "国家级", "极品", "顶级"],
                regulation_ref="《广告法》第九条",
            ),
            ComplianceRule(
                id="AD-002",
                category="广告法",
                description="疗效承诺",
                severity=RuleSeverity.BLOCK,
                keywords=["包治", "根治", "药到病除", "无效退款", "永不复发"],
                regulation_ref="《广告法》第十六条",
            ),
            ComplianceRule(
                id="DRUG-001",
                category="药品广告",
                description="处方药面向公众宣传",
                severity=RuleSeverity.BLOCK,
                pattern=r"(?i)(处方药.*(?:购买|代购|出售))",
                regulation_ref="《广告法》第十五条",
            ),
            ComplianceRule(
                id="MED-001",
                category="医疗广告",
                description="保证治愈",
                severity=RuleSeverity.BLOCK,
                keywords=["保证治愈", "治愈率", "有效率100%"],
                regulation_ref="《医疗广告管理办法》第七条",
            ),
            ComplianceRule(
                id="PRIV-001",
                category="隐私合规",
                description="泄露患者隐私",
                severity=RuleSeverity.BLOCK,
                pattern=r"(身份证号|手机号|电话号码|病历号)\s*[:：]\s*\S+",
                regulation_ref="《个人信息保护法》",
            ),
            ComplianceRule(
                id="DATA-001",
                category="数据合规",
                description="引用数据未标明出处",
                severity=RuleSeverity.WARN,
                pattern=r"(?i)(\d+\.?\d*\s*%)(?:有效率|治愈率|康复率)",
                regulation_ref="《广告法》第十一条",
            ),
            ComplianceRule(
                id="HEALTH-001",
                category="保健品",
                description="使用医疗用语",
                severity=RuleSeverity.BLOCK,
                keywords=["治疗", "治愈", "替代药物"],
                regulation_ref="《保健食品注册与备案管理办法》",
            ),
            ComplianceRule(
                id="PLAT-001",
                category="平台要求",
                description="平台特殊要求未满足",
                severity=RuleSeverity.INFO,
                regulation_ref="平台规范",
            ),
        ]

    def _load_external_rules(self) -> list[ComplianceRule]:
        rules = []
        path = os.path.join(
            os.path.dirname(__file__),
            "..",
            "skills",
            "pharma-compliance-reviewer",
            "references",
            "banned-words.md",
        )
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            rules = self._parse_banned_words_md(content)
        except Exception:
            pass
        return rules

    def _parse_banned_words_md(self, content: str) -> list[ComplianceRule]:
        rules = []
        sections = re.split(r"^##\s+", content, flags=re.MULTILINE)
        for section in sections:
            lines = section.strip().splitlines()
            if not lines:
                continue
            title = lines[0].strip()
            keywords = []
            for line in lines[1:]:
                line = line.strip()
                if line.startswith("- "):
                    keywords.append(line[2:].strip())
            if keywords:
                rule_id = f"EXT-{hash(title) % 10000:04d}"
                rules.append(ComplianceRule(
                    id=rule_id,
                    category="外部规则",
                    description=title,
                    severity=RuleSeverity.BLOCK,
                    keywords=keywords,
                ))
        return rules

    def check_rules(self, text: str) -> GuardrailsResult:
        if not text:
            return GuardrailsResult(False, "Empty content")

        violations: list[ComplianceViolation] = []

        for rule in self._rules:
            if not rule.enabled:
                continue

            matched = False
            matched_text = ""

            if rule.pattern:
                m = re.search(rule.pattern, text)
                if m:
                    matched = True
                    matched_text = m.group(0)

            if rule.keywords:
                for kw in rule.keywords:
                    if kw.lower() in text.lower():
                        matched = True
                        matched_text = matched_text or kw

            if matched:
                violations.append(ComplianceViolation(
                    rule_id=rule.id,
                    severity=rule.severity,
                    description=rule.description,
                    matched_text=matched_text,
                    regulation_ref=rule.regulation_ref,
                ))

        if not violations:
            return GuardrailsResult(True, "Content passed compliance check", severity="none")

        block_violations = [v for v in violations if v.severity == RuleSeverity.BLOCK]
        warn_violations = [v for v in violations if v.severity == RuleSeverity.WARN]
        info_violations = [v for v in violations if v.severity == RuleSeverity.INFO]

        violation_dicts = [
            {
                "rule_id": v.rule_id,
                "description": v.description,
                "matched": v.matched_text,
                "regulation": v.regulation_ref,
            }
            for v in violations
        ]

        if block_violations:
            return GuardrailsResult(
                False,
                "; ".join(v.description for v in block_violations),
                severity="high",
                violations=violation_dicts,
            )

        if warn_violations:
            return GuardrailsResult(
                True,
                "; ".join(v.description for v in warn_violations),
                severity="medium",
                violations=violation_dicts,
            )

        return GuardrailsResult(
            True,
            "; ".join(v.description for v in info_violations),
            severity="low",
            violations=violation_dicts,
        )

    async def check_semantic(self, text: str) -> GuardrailsResult:
        try:
            from utils.llm_client import get_llm_no_stream

            prompt = (
                "请分析以下医疗健康相关文本，判断是否存在以下隐含合规风险：\n"
                "1. 暗示疗效承诺（如「很多患者都治好了」）\n"
                "2. 比较性声明（如「比XX更好」）\n"
                "3. 权威背书暗示（如「专家推荐」、「三甲医院使用」）\n"
                "4. 焦虑营销（如「不治疗会恶化」）\n\n"
                f"文本：{text}\n\n"
                "请以JSON格式回复：{\"has_risk\": true/false, \"risks\": [\"风险描述\"], \"suggestion\": \"修改建议\"}"
            )

            llm = get_llm_no_stream()
            response = await llm.ainvoke(prompt)
            content = response.content.strip()
            if content.startswith("```"):
                content = content.split("\n", 1)[-1]
            if content.endswith("```"):
                content = content.rsplit("\n", 1)[0]
            start = content.find("{")
            end = content.rfind("}") + 1
            if start != -1 and end > start:
                result = json.loads(content[start:end])
            else:
                result = json.loads(content)

            if result.get("has_risk"):
                risks = result.get("risks", [])
                suggestion = result.get("suggestion", "")
                return GuardrailsResult(
                    False,
                    "; ".join(risks),
                    severity="medium",
                    violations=[{"rule_id": "SEMANTIC", "description": r, "matched": "", "regulation": ""} for r in risks],
                    suggestions=[suggestion] if suggestion else [],
                )

            return GuardrailsResult(True, "Semantic check passed", severity="none")

        except Exception as e:
            logger.error(f"Semantic check failed: {e}")
            return GuardrailsResult(True, "Semantic check skipped", severity="none")

    def log_review(self, text: str, result: GuardrailsResult):
        try:
            from models.database import database
            conn = database._get_conn()
            review_result = "pass" if result.passed else "fail"
            risk_level = result.severity if result.severity else "none"
            compliance_score = 1.0 if result.passed else 0.0
            conn.execute(
                """INSERT INTO compliance_reviews
                   (content_id, review_stage, reviewer_id, review_result, review_note,
                    violations, risk_level, compliance_score, submitted_at, completed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    str(uuid.uuid4()),
                    "ai_auto",
                    "guardrails_engine",
                    review_result,
                    result.reason,
                    json.dumps(result.violations, ensure_ascii=False),
                    risk_level,
                    compliance_score,
                    datetime.utcnow().isoformat(),
                    datetime.utcnow().isoformat(),
                ),
            )
            conn.commit()
        except Exception as e:
            logger.error(f"Failed to log compliance review: {e}")


class GuardrailsEngine:

    SENSITIVE_PATTERNS = [
        r"(?i)\b(full\s*refund|free\s*money|guarantee)\b",
        r"(?i)\b(lawsuit|legal\s*action|attorney)\b",
        r"(?i)\b(scammer|fraud|fake)\b",
    ]

    FORBIDDEN_KEYWORDS = [
        "password", "credit card", "ssn", "social security",
        "bank account", "routing number", "cvv",
        "治愈率100%", "包治", "特效药", "祖传秘方", "药到病除", "无副作用", "绝对安全",
        "最新技术", "最先进", "国家级新药", "无效退款", "根治", "药王",
    ]

    def __init__(self, config: GuardrailsConfig = None):
        self.config = config or GuardrailsConfig()
        self._pre_checker = PreGenerationChecker()
        self._in_checker = InGenerationChecker()
        self._post_checker = PostGenerationChecker()

    def check_input(self, user_input: str) -> GuardrailsResult:
        return self._pre_checker.check_input(user_input)

    def inject_safety_prompt(self, system_prompt: str) -> str:
        return self._pre_checker.inject_safety_prompt(system_prompt)

    def check_streaming(self, chunk: str) -> GuardrailsResult:
        return self._in_checker.check_streaming_chunk(chunk)

    def check_reply(self, text: str, sentiment: str = "neutral", comment_content: str = "") -> GuardrailsResult:
        if not text:
            return GuardrailsResult(False, "Empty reply")

        if len(text) > self.config.MAX_REPLY_LENGTH:
            return GuardrailsResult(
                False,
                f"Reply too long ({len(text)} > {self.config.MAX_REPLY_LENGTH} chars)",
            )

        for keyword in self.FORBIDDEN_KEYWORDS:
            if keyword.lower() in text.lower():
                return GuardrailsResult(False, f"Contains forbidden keyword: {keyword}")

        for pattern in self.SENSITIVE_PATTERNS:
            if re.search(pattern, text):
                return GuardrailsResult(False, "Contains sensitive pattern")

        severity = NegativeSeverity.from_sentiment_detail(comment_content or text, sentiment)
        threshold = self.config.NEGATIVE_SEVERITY_THRESHOLD

        if sentiment == "negative" and NegativeSeverity.SEVERITY_ORDER.get(severity, 0) >= NegativeSeverity.SEVERITY_ORDER.get(threshold, 2):
            return GuardrailsResult(False, f"Negative comment severity '{severity}' requires human review", severity=severity)

        return GuardrailsResult(True, modified_text=text, severity=severity)

    def check_user_message(self, text: str) -> GuardrailsResult:
        if not text:
            return GuardrailsResult(False, "Empty message")

        if len(text) > 2000:
            return GuardrailsResult(False, "Message too long (> 2000 chars)")

        for keyword in self.FORBIDDEN_KEYWORDS:
            if keyword.lower() in text.lower():
                return GuardrailsResult(False, f"Contains sensitive keyword: {keyword}")

        for pattern in self.SENSITIVE_PATTERNS:
            if re.search(pattern, text):
                return GuardrailsResult(False, "Contains sensitive pattern")

        return GuardrailsResult(True, modified_text=text)

    def check_content(self, text: str) -> GuardrailsResult:
        result = self._post_checker.check_rules(text)
        self._post_checker.log_review(text, result)
        return result

    async def check_content_deep(self, text: str, enable_reasoning: bool = True) -> GuardrailsResult:
        rule_result = self._post_checker.check_rules(text)

        if enable_reasoning:
            try:
                from services.compliance_intelligence.reasoning_chain import (
                    build_compliance_reasoning_prompt,
                    parse_compliance_reasoning,
                    build_audit_log,
                )
                from utils.llm_client import get_llm_no_stream
                from langchain_core.messages import SystemMessage, HumanMessage

                rule_violations = []
                if not rule_result.passed and hasattr(rule_result, 'violations') and rule_result.violations:
                    rule_violations = rule_result.violations if isinstance(rule_result.violations, list) else []

                reasoning_prompt = build_compliance_reasoning_prompt(rule_violations, text)
                llm = get_llm_no_stream()
                llm_response = await llm.ainvoke([
                    SystemMessage(content="你是医药合规审核专家，请严格按照 JSON 格式输出分析结果。"),
                    HumanMessage(content=reasoning_prompt),
                ])

                llm_reasoning = parse_compliance_reasoning(llm_response.content)

                check_id = str(uuid.uuid4())
                audit_log = build_audit_log(check_id, text, rule_violations, llm_reasoning)

                risk_level = audit_log.overall_risk_level
                passed = risk_level in ("low",) and rule_result.passed

                result = GuardrailsResult(
                    passed=passed,
                    reason=audit_log.reasoning_summary or rule_result.reason,
                    severity=risk_level,
                )
                if hasattr(result, '__dict__'):
                    result.__dict__["reasoning"] = audit_log.to_dict()
                    result.__dict__["check_id"] = check_id

                self._post_checker.log_review(text, result)
                return result

            except Exception as e:
                logger.warning(f"[GuardrailsEngine] Compliance reasoning failed, falling back to standard check: {e}")

        if not rule_result.passed:
            self._post_checker.log_review(text, rule_result)
            return rule_result
        semantic_result = await self._post_checker.check_semantic(text)
        self._post_checker.log_review(text, semantic_result)
        return semantic_result


guardrails = GuardrailsEngine()


class GuardrailsConfigManager:

    _config = {
        "max_reply_length": 500,
        "max_message_length": 2000,
        "forbidden_keywords": ["password", "credit card", "ssn", "social security", "bank account", "routing number", "cvv"],
        "sensitive_patterns": [r"(?i)\b(full\s*refund|free\s*money|guarantee)\b", r"(?i)\b(lawsuit|legal\s*action|attorney)\b", r"(?i)\b(scammer|fraud|fake)\b", r"(?i)(治愈率\s*\d+\s*%)", r"(?i)(有效率\s*(100|9\d)\s*%)", r"(?i)(包治|根治|药到病除|特效|祖传秘方)", r"(?i)(处方药.*(?:购买|代购|出售))"],
        "require_human_sentiments": [],
        "blocked_languages": [],
        "negative_severity_threshold": "severe",
        "privacy_mode": False,
        "log_all_requests": True,
        "data_retention_days": 90,
    }

    @classmethod
    def get_config(cls) -> dict:
        return cls._config.copy()

    @classmethod
    def update_config(cls, updates: dict) -> dict:
        cls._config.update(updates)
        guardrails.FORBIDDEN_KEYWORDS = cls._config.get("forbidden_keywords", [])
        guardrails.SENSITIVE_PATTERNS = cls._config.get("sensitive_patterns", [])
        guardrails.config.MAX_REPLY_LENGTH = cls._config.get("max_reply_length", 500)
        guardrails.config.FORBIDDEN_KEYWORDS = cls._config.get("forbidden_keywords", [])
        guardrails.config.SENSITIVE_PATTERNS = cls._config.get("sensitive_patterns", [])
        guardrails.config.REQUIRE_HUMAN_SENTIMENTS = cls._config.get("require_human_sentiments", [])
        guardrails.config.NEGATIVE_SEVERITY_THRESHOLD = cls._config.get("negative_severity_threshold", "severe")
        return cls._config.copy()

    @classmethod
    def add_forbidden_keyword(cls, keyword: str):
        if keyword not in cls._config["forbidden_keywords"]:
            cls._config["forbidden_keywords"].append(keyword)
            cls.update_config({})

    @classmethod
    def remove_forbidden_keyword(cls, keyword: str):
        if keyword in cls._config["forbidden_keywords"]:
            cls._config["forbidden_keywords"].remove(keyword)
            cls.update_config({})

    @classmethod
    def add_sensitive_pattern(cls, pattern: str):
        if pattern not in cls._config["sensitive_patterns"]:
            cls._config["sensitive_patterns"].append(pattern)
            cls.update_config({})

    @classmethod
    def remove_sensitive_pattern(cls, pattern: str):
        if pattern in cls._config["sensitive_patterns"]:
            cls._config["sensitive_patterns"].remove(pattern)
            cls.update_config({})
