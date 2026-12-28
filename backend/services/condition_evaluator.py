import operator
from typing import Any
from loguru import logger


class SafeConditionEvaluator:
    OPS = {
        "eq": operator.eq,
        "ne": operator.ne,
        "gt": operator.gt,
        "lt": operator.lt,
        "gte": operator.ge,
        "lte": operator.le,
    }

    def evaluate(self, condition: dict, context: dict) -> bool:
        field_path = condition.get("field", "")
        op = condition.get("op", "eq")
        value = condition.get("value")

        field_val = self._resolve_field(field_path, context)

        if op in ("in", "contains"):
            if op == "in":
                return field_val in value if value is not None else False
            else:
                return str(value) in str(field_val) if value is not None and field_val is not None else False

        op_func = self.OPS.get(op)
        if op_func is None:
            logger.warning(f"Unknown operator: {op}")
            return False

        try:
            return op_func(field_val, value)
        except (TypeError, ValueError) as e:
            logger.warning(f"Condition eval failed: {field_path} {op} {value} -> {e}")
            return False

    def evaluate_composite(self, conditions: dict, context: dict) -> bool:
        logic = conditions.get("logic", "and")
        items = conditions.get("conditions", [])

        if not items:
            return True

        results = []
        for c in items:
            if "logic" in c:
                results.append(self.evaluate_composite(c, context))
            else:
                results.append(self.evaluate(c, context))

        return all(results) if logic == "and" else any(results)

    def _resolve_field(self, field_path: str, context: dict) -> Any:
        parts = field_path.split(".")
        current = context
        for part in parts:
            if isinstance(current, dict):
                current = current.get(part)
            else:
                return None
        return current


condition_evaluator = SafeConditionEvaluator()