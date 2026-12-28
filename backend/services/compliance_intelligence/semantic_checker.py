"""
深度语义合规检查引擎
- LLM 语义理解 + 规则引擎双重验证
- 覆盖：广告法违规、药品广告违规、适应症超范围、疗效承诺、价格诱导
"""

import re
import time
import json
from datetime import datetime
from typing import Optional
from loguru import logger
from models.database import database
from utils.llm_client import get_llm_no_stream


COMPLIANCE_CHECK_PROMPT = """你是一个资深的医药合规审核专家。请对以下内容进行全面的合规性检查。

## 审核标准

### 广告法违规
- 绝对化用语：最、第一、唯一、绝对、100%、国家级、世界级等
- 虚假或引人误解的内容
- 贬低其他生产经营者的商品

### 药品广告违规
- 含有表示功效、安全性的断言或者保证
- 说明治愈率或者有效率
- 与其他药品、医疗器械的功效和安全性比较
- 利用广告代言人作推荐、证明
- 含有"安全"、"无毒副作用"、"无效退款"等内容

### 适应症超范围
- 超出药品说明书批准的适应症范围
- 暗示未获批的适应症

### 疗效承诺
- 使用"根治"、"彻底治愈"、"永不复发"等承诺性用语
- 暗示或明示保证疗效

### 价格诱导
- 使用"最低价"、"限时特价"等诱导性价格表述
- 虚构原价或虚假优惠

## 内容信息
- 标题：{title}
- 平台：{platform}
- 内容类型：{content_type}

## 待审核内容
{content}

请按照以下 JSON 格式返回审核结果：
{{
    "overall_status": "pass|warning|fail",  # pass:通过, warning:警告需修改, fail:严重违规需修改
    "total_issues": 0,  # 问题总数
    "issues": [
        {{
            "category": "违规类别（广告法/药品广告/适应症/疗效承诺/价格诱导）",
            "severity": "high|medium|low",
            "location": "问题位置描述",
            "original_text": "违规原文",
            "issue_description": "问题描述",
            "suggestion": "修改建议",
            "suggested_replacement": "建议替换文本"
        }}
    ],
    "summary": "审核总结"
}}

注意：
1. 必须严格审核，宁可多报问题也不要遗漏
2. 每个问题必须给出具体的修改建议
3. suggested_replacement 应该保留原文意图但去除违规部分

只返回 JSON，不要有其他内容。
"""


class ComplianceChecker:
    """深度语义合规检查引擎"""

    def __init__(self):
        self._check_history: list[dict] = []

    def _rule_based_check(self, content: str) -> list[dict]:
        """基于规则的快速检查"""
        issues = []

        # 绝对化用语
        absolute_patterns = [
            (r"最[^\s]{0,10}", "绝对化用语"),
            (r"第一[^\s]{0,5}", "绝对化用语"),
            (r"唯一[^\s]{0,5}", "绝对化用语"),
            (r"绝对[^\s]{0,5}", "绝对化用语"),
            (r"100%", "绝对化用语"),
            (r"国家级", "绝对化用语"),
            (r"世界级", "绝对化用语"),
        ]
        for pattern, category in absolute_patterns:
            matches = re.finditer(pattern, content)
            for match in matches:
                issues.append({
                    "category": "广告法违规",
                    "severity": "high",
                    "location": f"第 {content[:match.start()].count(chr(10))+1} 行",
                    "original_text": match.group(),
                    "issue_description": f"发现{category}：'{match.group()}'",
                    "suggestion": "使用相对表述替代绝对化用语",
                    "suggested_replacement": "广受好评/效果显著/值得信赖",
                })

        # 疗效承诺
        promise_patterns = [
            (r"根治", "疗效承诺"),
            (r"彻底治愈", "疗效承诺"),
            (r"永不复发", "疗效承诺"),
            (r"包治", "疗效承诺"),
            (r"保证[^\s]{0,10}好", "疗效承诺"),
            (r"无效退款", "疗效承诺"),
        ]
        for pattern, category in promise_patterns:
            matches = re.finditer(pattern, content)
            for match in matches:
                issues.append({
                    "category": "疗效承诺",
                    "severity": "high",
                    "location": f"第 {content[:match.start()].count(chr(10))+1} 行",
                    "original_text": match.group(),
                    "issue_description": f"发现{category}：'{match.group()}'",
                    "suggestion": "删除承诺性表述，改为建议性语言",
                    "suggested_replacement": "建议咨询医生/药师",
                })

        # 安全性断言
        safety_patterns = [
            (r"无副作用", "安全性断言"),
            (r"无毒", "安全性断言"),
            (r"安全无虞", "安全性断言"),
        ]
        for pattern, category in safety_patterns:
            matches = re.finditer(pattern, content)
            for match in matches:
                issues.append({
                    "category": "药品广告违规",
                    "severity": "high",
                    "location": f"第 {content[:match.start()].count(chr(10))+1} 行",
                    "original_text": match.group(),
                    "issue_description": f"发现{category}：'{match.group()}'",
                    "suggestion": "添加使用注意事项",
                    "suggested_replacement": "请遵医嘱使用",
                })

        return issues

    async def check_content(
        self,
        title: str,
        content: str,
        platform: str = "",
        content_type: str = "",
    ) -> dict:
        """审核内容
        
        Args:
            title: 标题
            content: 正文
            platform: 平台
            content_type: 内容类型
        """
        # Step 1: 规则引擎快速检查
        rule_issues = self._rule_based_check(content)

        # Step 2: LLM 语义深度检查
        prompt = COMPLIANCE_CHECK_PROMPT.format(
            title=title,
            platform=platform,
            content_type=content_type,
            content=content[:3000],
        )

        logger.info(f"[ComplianceChecker] Checking content: {title}")

        llm_issues = []
        try:
            llm = get_llm_no_stream()
            response = await llm.ainvoke(prompt)
            text = response.content.strip()

            if text.startswith("```"):
                text = text.split("\n", 1)[-1]
            if text.endswith("```"):
                text = text.rsplit("\n", 1)[0]

            llm_result = json.loads(text)
            llm_issues = llm_result.get("issues", [])
            overall_status = llm_result.get("overall_status", "warning")
            llm_summary = llm_result.get("summary", "")

        except Exception as e:
            logger.error(f"[ComplianceChecker] LLM check failed: {e}")
            overall_status = "warning" if rule_issues else "pass"
            llm_summary = "LLM 审核失败，仅使用规则引擎结果"

        # 合并结果
        all_issues = rule_issues + llm_issues

        result = {
            "overall_status": overall_status,
            "total_issues": len(all_issues),
            "issues": all_issues,
            "rule_based_count": len(rule_issues),
            "llm_based_count": len(llm_issues),
            "summary": llm_summary,
            "checked_at": datetime.now().isoformat(),
        }

        self._check_history.append({
            "title": title,
            "platform": platform,
            "result": result,
        })

        logger.info(f"[ComplianceChecker] Content check completed: {overall_status} ({len(all_issues)} issues)")
        return result

    def get_check_history(self, limit: int = 20) -> list[dict]:
        """获取审核历史"""
        return self._check_history[-limit:]

    def get_stats(self) -> dict:
        """获取统计信息"""
        total = len(self._check_history)
        by_status = {"pass": 0, "warning": 0, "fail": 0}
        total_issues = 0

        for item in self._check_history:
            result = item.get("result", {})
            status = result.get("overall_status", "warning")
            by_status[status] = by_status.get(status, 0) + 1
            total_issues += result.get("total_issues", 0)

        return {
            "total_checks": total,
            "by_status": by_status,
            "total_issues_found": total_issues,
            "pass_rate": round(by_status.get("pass", 0) / total * 100, 1) if total > 0 else 0,
        }


compliance_checker = ComplianceChecker()
