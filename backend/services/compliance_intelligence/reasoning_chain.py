from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
import json
from loguru import logger


@dataclass
class ComplianceReasoningStep:
    rule_id: str = ""
    rule_name: str = ""
    matched_text: str = ""
    analysis: str = ""
    severity: str = "low"
    suggestion: str = ""
    legal_basis: str = ""


@dataclass
class ComplianceAuditLog:
    check_id: str = ""
    content_preview: str = ""
    rule_violations: list[ComplianceReasoningStep] = field(default_factory=list)
    llm_findings: list[ComplianceReasoningStep] = field(default_factory=list)
    overall_risk_level: str = "low"
    overall_confidence: float = 0.0
    reasoning_summary: str = ""
    created_at: str = ""

    def to_dict(self) -> dict:
        return {
            "check_id": self.check_id,
            "content_preview": self.content_preview,
            "rule_violations": [
                {
                    "rule_id": v.rule_id,
                    "rule_name": v.rule_name,
                    "matched_text": v.matched_text,
                    "analysis": v.analysis,
                    "severity": v.severity,
                    "suggestion": v.suggestion,
                    "legal_basis": v.legal_basis,
                }
                for v in self.rule_violations
            ],
            "llm_findings": [
                {
                    "rule_id": f.rule_id,
                    "rule_name": f.rule_name,
                    "matched_text": f.matched_text,
                    "analysis": f.analysis,
                    "severity": f.severity,
                    "suggestion": f.suggestion,
                    "legal_basis": f.legal_basis,
                }
                for f in self.llm_findings
            ],
            "overall_risk_level": self.overall_risk_level,
            "overall_confidence": self.overall_confidence,
            "reasoning_summary": self.reasoning_summary,
            "created_at": self.created_at,
        }


RULE_LEGAL_BASIS = {
    "AD-001": "《中华人民共和国广告法》第九条 — 禁止使用绝对化用语",
    "AD-002": "《中华人民共和国广告法》第十六条 — 药品广告不得含有疗效承诺",
    "AD-003": "《中华人民共和国广告法》第十五条 — 处方药不得在大众媒介发布广告",
    "MED-001": "《中华人民共和国广告法》第十六条 — 医疗广告不得保证治愈",
    "PRIV-001": "《中华人民共和国个人信息保护法》— 禁止泄露个人隐私信息",
    "DATA-001": "《中华人民共和国广告法》第十一条 — 引用数据需标明出处",
    "HEALTH-001": "《保健食品广告审查暂行规定》— 保健品不得使用医疗用语",
    "PLAT-001": "平台内容发布规范 — 禁止违禁词",
}

SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}


def build_compliance_reasoning_prompt(rule_violations: list[dict], content: str) -> str:
    violations_text = ""
    for v in rule_violations:
        rule_id = v.get("rule_id", v.get("id", "unknown"))
        violations_text += f"""
- 规则 {rule_id}: {v.get('description', v.get('message', ''))}
  命中文本: "{v.get('matched_text', v.get('text', ''))}"
  法规依据: {RULE_LEGAL_BASIS.get(rule_id, '相关法规')}
"""

    return f"""你是医药行业合规审核专家。请对以下内容进行深度合规分析。

## 待审核内容
{content[:2000]}

## 规则引擎已命中的违规项
{violations_text if violations_text else "规则引擎未发现明显违规。"}

## 分析要求
1. 对每个已命中的违规项，分析其在上下文中的严重程度，给出修改建议
2. 检查是否存在规则引擎未覆盖的隐含合规风险（如暗示疗效、比较性声明、权威背书、焦虑营销等）
3. 所有判断必须引用具体法规依据

## 输出格式（严格 JSON）
{{
  "rule_analyses": [
    {{
      "rule_id": "规则ID",
      "analysis": "对该违规项的上下文分析",
      "severity": "low|medium|high|critical",
      "suggestion": "具体修改建议",
      "legal_basis": "法规依据"
    }}
  ],
  "additional_findings": [
    {{
      "rule_id": "LLM-001",
      "rule_name": "隐含风险类型",
      "matched_text": "相关原文片段",
      "analysis": "为什么这是一个合规风险",
      "severity": "low|medium|high|critical",
      "suggestion": "修改建议",
      "legal_basis": "法规依据"
    }}
  ],
  "overall_risk_level": "low|medium|high|critical",
  "overall_confidence": 0.0-1.0,
  "reasoning_summary": "整体合规评估总结"
}}"""


def parse_compliance_reasoning(llm_output: str) -> dict:
    try:
        if "```json" in llm_output:
            json_str = llm_output.split("```json")[1].split("```")[0]
        elif "```" in llm_output:
            json_str = llm_output.split("```")[1].split("```")[0]
        else:
            json_str = llm_output
        return json.loads(json_str.strip())
    except Exception as e:
        logger.warning(f"[ComplianceReasoning] Failed to parse LLM output: {e}")
        return {
            "rule_analyses": [],
            "additional_findings": [],
            "overall_risk_level": "medium",
            "overall_confidence": 0.5,
            "reasoning_summary": "LLM 输出解析失败，请人工审核",
        }


def build_audit_log(
    check_id: str,
    content: str,
    rule_violations: list[dict],
    llm_reasoning: dict,
) -> ComplianceAuditLog:
    rule_steps = []
    for v in rule_violations:
        rule_id = v.get("rule_id", v.get("id", "unknown"))
        rule_steps.append(ComplianceReasoningStep(
            rule_id=rule_id,
            rule_name=v.get("description", v.get("message", "")),
            matched_text=v.get("matched_text", v.get("text", "")),
            analysis=v.get("analysis", ""),
            severity=v.get("severity", "medium"),
            suggestion=v.get("suggestion", ""),
            legal_basis=RULE_LEGAL_BASIS.get(rule_id, ""),
        ))

    llm_steps = []
    for finding in llm_reasoning.get("additional_findings", []):
        llm_steps.append(ComplianceReasoningStep(
            rule_id=finding.get("rule_id", "LLM-001"),
            rule_name=finding.get("rule_name", ""),
            matched_text=finding.get("matched_text", ""),
            analysis=finding.get("analysis", ""),
            severity=finding.get("severity", "medium"),
            suggestion=finding.get("suggestion", ""),
            legal_basis=finding.get("legal_basis", ""),
        ))

    for analysis in llm_reasoning.get("rule_analyses", []):
        rule_id = analysis.get("rule_id", "")
        for step in rule_steps:
            if step.rule_id == rule_id:
                step.analysis = analysis.get("analysis", step.analysis)
                step.severity = analysis.get("severity", step.severity)
                step.suggestion = analysis.get("suggestion", step.suggestion)
                step.legal_basis = analysis.get("legal_basis", step.legal_basis or RULE_LEGAL_BASIS.get(rule_id, ""))
                break

    all_severities = [SEVERITY_ORDER.get(s.severity, 0) for s in rule_steps] + \
                     [SEVERITY_ORDER.get(s.severity, 0) for s in llm_steps]
    max_severity = max(all_severities) if all_severities else 0
    overall_risk = [k for k, v in SEVERITY_ORDER.items() if v == max_severity]
    overall_risk = overall_risk[0] if overall_risk else "low"

    from datetime import datetime
    return ComplianceAuditLog(
        check_id=check_id,
        content_preview=content[:200],
        rule_violations=rule_steps,
        llm_findings=llm_steps,
        overall_risk_level=llm_reasoning.get("overall_risk_level", overall_risk),
        overall_confidence=llm_reasoning.get("overall_confidence", 0.5),
        reasoning_summary=llm_reasoning.get("reasoning_summary", ""),
        created_at=datetime.now().isoformat(),
    )
