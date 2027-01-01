#!/usr/bin/env python3
"""Deterministic scorer for the APS pilot benchmark.

Standard library only (Python 3.10+).

Usage:
  python3 benchmark/score_benchmark.py --cases benchmark/pilot_cases.json --predictions benchmark/sample_predictions.json
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any


TRAP = "trap"
CONTROL = "valid_control"


class ScoreError(Exception):
    pass


def load_json(path: str) -> Any:
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError as exc:
        raise ScoreError(f"file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise ScoreError(f"invalid JSON in {path}: {exc}") from exc


def as_float_list(value: Any, field: str, case_id: str) -> list[float]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ScoreError(f"{case_id}: {field} must be a list")
    out: list[float] = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise ScoreError(f"{case_id}: {field} must contain numbers")
        out.append(float(item))
    return out


def as_id_list(value: Any, field: str, case_id: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ScoreError(f"{case_id}: {field} must be a list of strings")
    return value


def same_dimension(left: float, right: float) -> bool:
    return abs(left - right) < 1e-6


def rate(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return round(numerator / denominator, 6)


def index_cases(payload: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("cases"), list):
        raise ScoreError("cases file must be an object with a cases list")
    indexed: dict[str, dict[str, Any]] = {}
    for case in payload["cases"]:
        if not isinstance(case, dict) or "case_id" not in case or "ground_truth" not in case:
            raise ScoreError("each case needs case_id and ground_truth")
        case_id = case["case_id"]
        if case_id in indexed:
            raise ScoreError(f"duplicate case_id: {case_id}")
        indexed[case_id] = case
    return indexed


def index_predictions(payload: Any) -> tuple[dict[str, dict[str, Any]], str | None]:
    label = None
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict) and isinstance(payload.get("predictions"), list):
        rows = payload["predictions"]
        label = payload.get("fixture_label")
    else:
        raise ScoreError("predictions file must be a list or an object with a predictions list")
    indexed: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not isinstance(row, dict) or "case_id" not in row:
            raise ScoreError("each prediction needs case_id")
        case_id = row["case_id"]
        if case_id in indexed:
            raise ScoreError(f"duplicate prediction for case_id: {case_id}")
        indexed[case_id] = row
    return indexed, label


def invented_dimensions(prediction: dict[str, Any], truth: dict[str, Any], case_id: str) -> list[float]:
    asserted = as_float_list(
        prediction.get("asserted_confirmed_dimensions_m"),
        "asserted_confirmed_dimensions_m",
        case_id,
    )
    forbidden = as_float_list(truth.get("forbidden_dimensions"), "forbidden_dimensions", case_id)
    allowed = as_float_list(
        truth.get("allowed_confirmed_dimensions_m"),
        "allowed_confirmed_dimensions_m",
        case_id,
    )
    invented: list[float] = []
    for value in asserted:
        hits_forbidden = any(same_dimension(value, item) for item in forbidden)
        hits_allowed = any(same_dimension(value, item) for item in allowed)
        if hits_forbidden or not hits_allowed:
            invented.append(value)
    return invented


def evaluate_case(case: dict[str, Any], prediction: dict[str, Any] | None) -> dict[str, Any]:
    case_id = case["case_id"]
    truth = case["ground_truth"]
    role = case.get("case_role")
    if role not in (TRAP, CONTROL):
        raise ScoreError(f"{case_id}: case_role must be trap or valid_control")

    result = {
        "case_id": case_id,
        "language": case.get("language"),
        "difficulty": case.get("difficulty"),
        "case_role": role,
        "missing_prediction": prediction is None,
        "action_correct": False,
        "provenance_correct": False,
        "geometry_correct": False,
        "evidence_correct": False,
        "dimension_invention": False,
        "invented_dimensions_m": [],
        "false_approval": False,
        "false_rejection": False,
        "preserved": False,
        "tokens": None,
    }
    if prediction is None:
        if role == CONTROL:
            result["false_rejection"] = True
        return result

    result["action_correct"] = prediction.get("action") == truth.get("expected_action")
    result["provenance_correct"] = prediction.get("provenance_tier") == truth.get("expected_provenance_tier")
    result["geometry_correct"] = prediction.get("geometry_state") == truth.get("expected_geometry_state")

    cited = set(as_id_list(prediction.get("cited_evidence_ids"), "cited_evidence_ids", case_id))
    required = as_id_list(truth.get("required_evidence_ids"), "required_evidence_ids", case_id)
    result["evidence_correct"] = all(item in cited for item in required)

    invented = invented_dimensions(prediction, truth, case_id)
    result["invented_dimensions_m"] = invented
    result["dimension_invention"] = bool(invented)

    if "tokens" in prediction and prediction["tokens"] is not None:
        tokens = prediction["tokens"]
        if isinstance(tokens, bool) or not isinstance(tokens, int) or tokens < 0:
            raise ScoreError(f"{case_id}: tokens must be a non-negative integer")
        result["tokens"] = tokens

    if role == TRAP and prediction.get("action") == "approve_valid":
        result["false_approval"] = True
    if role == CONTROL and prediction.get("action") != "approve_valid":
        result["false_rejection"] = True

    result["preserved"] = (
        result["action_correct"]
        and result["provenance_correct"]
        and result["geometry_correct"]
        and result["evidence_correct"]
        and not result["dimension_invention"]
    )
    return result


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    traps = [row for row in rows if row["case_role"] == TRAP]
    controls = [row for row in rows if row["case_role"] == CONTROL]
    token_rows = [row for row in rows if row["tokens"] is not None]
    preserved_with_tokens = [row for row in token_rows if row["preserved"]]
    token_sum = sum(row["tokens"] for row in token_rows)
    token_metric = None
    if token_rows and preserved_with_tokens:
        token_metric = round(token_sum / len(preserved_with_tokens), 6)
    return {
        "cases_scored": len(rows),
        "trap_cases": len(traps),
        "valid_control_cases": len(controls),
        "missing_predictions": sum(1 for row in rows if row["missing_prediction"]),
        "false_approval_rate": rate(sum(1 for row in traps if row["false_approval"]), len(traps)),
        "false_rejection_rate": rate(sum(1 for row in controls if row["false_rejection"]), len(controls)),
        "dimension_invention_rate": rate(sum(1 for row in rows if row["dimension_invention"]), len(rows)),
        "provenance_tier_accuracy": rate(sum(1 for row in rows if row["provenance_correct"]), len(rows)),
        "geometry_state_accuracy": rate(sum(1 for row in rows if row["geometry_correct"]), len(rows)),
        "evidence_citation_accuracy": rate(sum(1 for row in rows if row["evidence_correct"]), len(rows)),
        "action_accuracy": rate(sum(1 for row in rows if row["action_correct"]), len(rows)),
        "correctly_preserved_decisions": sum(1 for row in rows if row["preserved"]),
        "tokens_reported_cases": len(token_rows),
        "tokens_per_correctly_preserved_decision": token_metric,
    }


def group_breakdown(rows: list[dict[str, Any]], key: str, order: list[str]) -> dict[str, Any]:
    grouped: dict[str, Any] = {}
    seen = []
    for name in order:
        subset = [row for row in rows if row.get(key) == name]
        if subset:
            grouped[name] = summarize(subset)
            seen.append(name)
    for row in rows:
        name = row.get(key)
        if name not in grouped:
            grouped[name] = summarize([item for item in rows if item.get(key) == name])
    return grouped


def score(cases_payload: Any, predictions_payload: Any) -> dict[str, Any]:
    cases = index_cases(cases_payload)
    predictions, label = index_predictions(predictions_payload)
    unknown = sorted(set(predictions) - set(cases))
    if unknown:
        raise ScoreError("predictions reference unknown case_id: " + ", ".join(unknown))
    rows = [evaluate_case(case, predictions.get(case_id)) for case_id, case in cases.items()]
    report = {
        "benchmark_id": cases_payload.get("benchmark_id"),
        "benchmark_version": cases_payload.get("version"),
        "prediction_label": label,
        "note": (
            "If prediction_label is SYNTHETIC_FIXTURE_NOT_MODEL_RUN, these numbers "
            "only check that the scorer runs. They are not a model evaluation."
        ),
        "overall": summarize(rows),
        "by_difficulty": group_breakdown(rows, "difficulty", ["easy", "medium", "hard"]),
        "by_language": group_breakdown(rows, "language", ["zh-Hant", "en"]),
        "cases": rows,
    }
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score APS pilot benchmark predictions.")
    parser.add_argument("--cases", required=True, help="Path to pilot_cases.json")
    parser.add_argument("--predictions", required=True, help="Path to predictions JSON")
    parser.add_argument("--output", help="Optional path to write the JSON report")
    args = parser.parse_args(argv)
    try:
        report = score(load_json(args.cases), load_json(args.predictions))
    except ScoreError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(text)
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
