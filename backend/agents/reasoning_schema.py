from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal
import uuid


@dataclass
class ReasoningStep:
    step_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    step_type: Literal["observe", "hypothesize", "verify", "conclude"] = "observe"
    description: str = ""
    evidence: list[str] = field(default_factory=list)
    confidence: float = 0.0
    output: dict = field(default_factory=dict)


@dataclass
class StructuredReasoning:
    steps: list[ReasoningStep] = field(default_factory=list)
    conclusion: str = ""
    confidence: float = 0.0
    caveats: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "steps": [
                {
                    "step_id": s.step_id,
                    "step_type": s.step_type,
                    "description": s.description,
                    "evidence": s.evidence,
                    "confidence": s.confidence,
                    "output": s.output,
                }
                for s in self.steps
            ],
            "conclusion": self.conclusion,
            "confidence": self.confidence,
            "caveats": self.caveats,
            "sources": self.sources,
        }

    @classmethod
    def from_dict(cls, data: dict) -> StructuredReasoning:
        steps = []
        for s in data.get("steps", []):
            steps.append(ReasoningStep(
                step_id=s.get("step_id", str(uuid.uuid4())[:8]),
                step_type=s.get("step_type", "observe"),
                description=s.get("description", ""),
                evidence=s.get("evidence", []),
                confidence=s.get("confidence", 0.0),
                output=s.get("output", {}),
            ))
        return cls(
            steps=steps,
            conclusion=data.get("conclusion", ""),
            confidence=data.get("confidence", 0.0),
            caveats=data.get("caveats", []),
            sources=data.get("sources", []),
        )


REASONING_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "steps": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "step_type": {"type": "string", "enum": ["observe", "hypothesize", "verify", "conclude"]},
                    "description": {"type": "string"},
                    "evidence": {"type": "array", "items": {"type": "string"}},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                },
                "required": ["step_type", "description"],
            },
        },
        "conclusion": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "caveats": {"type": "array", "items": {"type": "string"}},
        "sources": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["steps", "conclusion", "confidence"],
}


def build_reasoning_prompt_suffix() -> str:
    return """

You MUST structure your reasoning as a JSON object with the following schema:
{
  "steps": [
    {
      "step_type": "observe" | "hypothesize" | "verify" | "conclude",
      "description": "what you observe/infer at this step",
      "evidence": ["data source 1", "data source 2"],
      "confidence": 0.0-1.0
    }
  ],
  "conclusion": "your final conclusion",
  "confidence": 0.0-1.0,
  "caveats": ["limitations or uncertainties"],
  "sources": ["referenced knowledge or data sources"]
}

Start with "observe" steps to gather facts, then "hypothesize" to form theories,
"verify" to check them, and "conclude" for final judgment. Always cite evidence sources.
"""
