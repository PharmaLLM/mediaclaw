from fastapi import APIRouter, Query

router = APIRouter(prefix="/api/evaluation", tags=["evaluation"])


@router.post("/run")
async def run_evaluation(
    agent_name: str = Query("", description="Agent name to evaluate, empty for all"),
):
    from services.evaluation import evaluator
    results = await evaluator.run_suite(agent_name=agent_name)
    return {
        "success": True,
        "data": {
            "results": [
                {
                    "test_id": r.test_id,
                    "agent_name": r.agent_name,
                    "passed": r.passed,
                    "intent_match": r.intent_match,
                    "keyword_coverage": r.keyword_coverage,
                    "has_forbidden": r.has_forbidden,
                    "latency_ms": r.latency_ms,
                    "error": r.error,
                }
                for r in results
            ],
            "report": evaluator.get_report(agent_name=agent_name),
        },
    }


@router.get("/report")
async def get_evaluation_report(
    agent_name: str = Query("", description="Agent name, empty for all"),
):
    from services.evaluation import evaluator
    return {"success": True, "data": evaluator.get_report(agent_name=agent_name)}


@router.get("/test-suites")
async def list_test_suites():
    from services.evaluation.agent_evaluator import DEFAULT_TEST_SUITES
    suites = {}
    for agent_name, cases in DEFAULT_TEST_SUITES.items():
        suites[agent_name] = [
            {
                "test_id": c.test_id,
                "input_text": c.input_text,
                "expected_intent": c.expected_intent,
                "category": c.category,
            }
            for c in cases
        ]
    return {"success": True, "data": suites}
