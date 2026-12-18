"""Runs the 50-question benchmark through the full LangGraph workflow against
the fixed-seed dataset, scores each question, and writes benchmark/results.json.

Scoring per question:
- sql_valid: did the SQL agent produce and execute a working query?
- key_values_correct: does the actual output contain every expected numeric
  value (within 1% tolerance, same as ValidationAgent) or expected string?
  Questions with no expected_key_values (open-ended "complex" ones) count as
  correct here by default - only SQL validity is meaningful for those.
- validation_passed: did ValidationAgent confirm the insight's own claims?

A question is "correct" only if sql_valid AND key_values_correct.
"""

import json
import time
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine

from benchmark.benchmark import BENCHMARK_QUESTIONS
from benchmark.seed_data import get_schema, seed_postgres
from core import workflow
from core.session import session_store

RESULTS_PATH = Path(__file__).parent / "results.json"
TOLERANCE = 0.01


def _flatten_values(obj: Any, acc: list) -> list:
    if isinstance(obj, dict):
        for v in obj.values():
            _flatten_values(v, acc)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _flatten_values(v, acc)
    elif obj is not None:
        acc.append(obj)
    return acc


def _find_closest(value: float, candidates: list[float], tolerance: float = TOLERANCE) -> float | None:
    for candidate in candidates:
        denom = abs(candidate) if candidate != 0 else 1.0
        if abs(value - candidate) / denom <= tolerance:
            return candidate
    return None


def check_expected_values(
    expected_key_values: dict[str, Any], sql_results: list, analysis_results: dict
) -> list[dict[str, Any]]:
    if not expected_key_values:
        return []

    flat = _flatten_values({"sql_results": sql_results, "analysis": analysis_results}, [])
    numeric_values = [float(v) for v in flat if isinstance(v, (int, float)) and not isinstance(v, bool)]
    string_values = [str(v) for v in flat if isinstance(v, str)]

    checks = []
    for key, expected in expected_key_values.items():
        if isinstance(expected, str):
            passed = expected in string_values
            actual = expected if passed else None
        else:
            actual = _find_closest(float(expected), numeric_values)
            passed = actual is not None
        checks.append({"key": key, "expected": expected, "actual": actual, "passed": passed})
    return checks


def run_benchmark() -> dict[str, Any]:
    engine = create_engine("postgresql+psycopg2://postgres:postgres@postgres:5432/agentic_bi")
    seed_postgres(engine)
    schema = get_schema()

    session_id = session_store.create()
    session_store.update(session_id, db_engine=engine, db_schema=schema)

    per_question = []
    for item in BENCHMARK_QUESTIONS:
        started = time.time()
        try:
            answer = workflow.run(item["question"], session_id)
        except Exception as exc:
            answer = {"success": False, "results": None, "sql": None, "errors": [str(exc)]}

        sql_valid = bool(answer.get("success"))
        checks = check_expected_values(
            item["expected_key_values"], answer.get("results") or [], answer.get("analysis") or {}
        )
        key_values_correct = all(c["passed"] for c in checks) if checks else True
        correct = sql_valid and key_values_correct

        per_question.append(
            {
                "question": item["question"],
                "category": item["category"],
                "sql": answer.get("sql"),
                "sql_valid": sql_valid,
                "key_value_checks": checks,
                "key_values_correct": key_values_correct,
                "validation_passed": answer.get("validation_passed", False),
                "correct": correct,
                "errors": answer.get("errors", []),
                "duration_seconds": round(time.time() - started, 2),
            }
        )

    categories = sorted({q["category"] for q in BENCHMARK_QUESTIONS})
    accuracy_by_category = {}
    for cat in categories:
        cat_results = [r for r in per_question if r["category"] == cat]
        accuracy_by_category[cat] = round(
            sum(r["correct"] for r in cat_results) / len(cat_results) * 100, 1
        )

    overall_accuracy = round(sum(r["correct"] for r in per_question) / len(per_question) * 100, 1)

    report = {
        "overall_accuracy": overall_accuracy,
        "accuracy_by_category": accuracy_by_category,
        "total_questions": len(per_question),
        "correct_count": sum(r["correct"] for r in per_question),
        "questions": per_question,
    }

    RESULTS_PATH.write_text(json.dumps(report, indent=2, default=str))
    return report


if __name__ == "__main__":
    result = run_benchmark()
    print(f"Overall accuracy: {result['overall_accuracy']}%")
    for cat, acc in result["accuracy_by_category"].items():
        print(f"  {cat}: {acc}%")
