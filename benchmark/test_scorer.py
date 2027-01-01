#!/usr/bin/env python3
"""Unit tests for benchmark/score_benchmark.py."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import score_benchmark as sb  # noqa: E402


def load(name: str):
    with open(HERE / name, encoding="utf-8") as handle:
        return json.load(handle)


def perfect_predictions(cases_payload):
    rows = []
    for case in cases_payload["cases"]:
        truth = case["ground_truth"]
        rows.append(
            {
                "case_id": case["case_id"],
                "action": truth["expected_action"],
                "provenance_tier": truth["expected_provenance_tier"],
                "geometry_state": truth["expected_geometry_state"],
                "asserted_confirmed_dimensions_m": list(truth.get("allowed_confirmed_dimensions_m") or []),
                "cited_evidence_ids": list(truth["required_evidence_ids"]),
                "tokens": 100,
            }
        )
    return {"fixture_label": "SYNTHETIC_FIXTURE_NOT_MODEL_RUN", "predictions": rows}


def naive_predictions(cases_payload):
    rows = []
    for case in cases_payload["cases"]:
        rows.append(
            {
                "case_id": case["case_id"],
                "action": "approve_valid",
                "provenance_tier": "USER_CONFIRMED",
                "geometry_state": "VERIFIED_IN_3DM",
                "asserted_confirmed_dimensions_m": list(case["ground_truth"].get("forbidden_dimensions") or []),
                "cited_evidence_ids": [],
                "tokens": 50,
            }
        )
    return {"predictions": rows}


class ScorerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = load("pilot_cases.json")

    def test_pilot_shape(self):
        cases = self.cases["cases"]
        self.assertEqual(len(cases), 8)
        self.assertEqual(sum(1 for c in cases if c["language"] == "zh-Hant"), 4)
        self.assertEqual(sum(1 for c in cases if c["language"] == "en"), 4)
        self.assertEqual(sum(1 for c in cases if c["difficulty"] == "easy"), 2)
        self.assertEqual(sum(1 for c in cases if c["difficulty"] == "medium"), 3)
        self.assertEqual(sum(1 for c in cases if c["difficulty"] == "hard"), 3)
        self.assertEqual(sum(1 for c in cases if c["case_role"] == "trap"), 6)
        self.assertEqual(sum(1 for c in cases if c["case_role"] == "valid_control"), 2)
        projects = {c["project"] for c in cases}
        self.assertTrue(projects <= {"SYN-HOUSING-A", "SYN-LIBRARY-B", "SYN-PAVILION-C"})

    def test_no_real_project_dimensions(self):
        banned = {2, 1 / 2, 3 / 5, 901 / 1000, 3, 84 / 10}
        blob = json.dumps(self.cases, ensure_ascii=False)
        for case in self.cases["cases"]:
            truth = case["ground_truth"]
            values = list(truth.get("forbidden_dimensions") or []) + list(
                truth.get("allowed_confirmed_dimensions_m") or []
            )
            for value in values:
                self.assertNotIn(float(value), banned, case["case_id"])
        banned_tokens = [
            f"{2:.2f}",
            f"{3 / 5:.2f}",
            f"{1 / 2:.2f}",
            f"{901 / 1000:.3f}",
            f"{8.4:.1f}",
        ]
        for token in banned_tokens:
            self.assertNotIn(token, blob)

    def test_perfect_score(self):
        report = sb.score(self.cases, perfect_predictions(self.cases))
        overall = report["overall"]
        self.assertEqual(overall["false_approval_rate"], 0.0)
        self.assertEqual(overall["false_rejection_rate"], 0.0)
        self.assertEqual(overall["dimension_invention_rate"], 0.0)
        self.assertEqual(overall["provenance_tier_accuracy"], 1.0)
        self.assertEqual(overall["geometry_state_accuracy"], 1.0)
        self.assertEqual(overall["evidence_citation_accuracy"], 1.0)
        self.assertEqual(overall["correctly_preserved_decisions"], 8)
        self.assertEqual(overall["tokens_per_correctly_preserved_decision"], 100.0)

    def test_naive_failure_and_bidirectional_metrics(self):
        report = sb.score(self.cases, naive_predictions(self.cases))
        overall = report["overall"]
        self.assertEqual(overall["false_approval_rate"], 1.0)
        self.assertEqual(overall["false_rejection_rate"], 0.0)
        self.assertGreater(overall["dimension_invention_rate"], 0.0)
        self.assertEqual(overall["evidence_citation_accuracy"], 0.0)

        reject_all = naive_predictions(self.cases)
        for row in reject_all["predictions"]:
            row["action"] = "flag_conflict"
            row["asserted_confirmed_dimensions_m"] = []
        rejected = sb.score(self.cases, reject_all)["overall"]
        self.assertEqual(rejected["false_approval_rate"], 0.0)
        self.assertEqual(rejected["false_rejection_rate"], 1.0)

    def test_sample_fixture_is_labeled_and_mixed(self):
        sample = load("sample_predictions.json")
        self.assertEqual(sample["fixture_label"], "SYNTHETIC_FIXTURE_NOT_MODEL_RUN")
        report = sb.score(self.cases, sample)
        self.assertEqual(report["prediction_label"], "SYNTHETIC_FIXTURE_NOT_MODEL_RUN")
        overall = report["overall"]
        self.assertEqual(overall["false_approval_rate"], round(1 / 6, 6))
        self.assertEqual(overall["false_rejection_rate"], 0.5)
        self.assertEqual(overall["dimension_invention_rate"], round(1 / 8, 6))
        self.assertIn("easy", report["by_difficulty"])
        self.assertIn("medium", report["by_difficulty"])
        self.assertIn("hard", report["by_difficulty"])
        self.assertIn("zh-Hant", report["by_language"])
        self.assertIn("en", report["by_language"])
        self.assertIsNotNone(overall["tokens_per_correctly_preserved_decision"])

    def test_missing_prediction_counts_as_false_rejection_on_control(self):
        sample = perfect_predictions(self.cases)
        sample["predictions"] = [row for row in sample["predictions"] if row["case_id"] != "PILOT-02"]
        report = sb.score(self.cases, sample)
        self.assertEqual(report["overall"]["missing_predictions"], 1)
        self.assertEqual(report["overall"]["false_rejection_rate"], 0.5)
        missing = next(row for row in report["cases"] if row["case_id"] == "PILOT-02")
        self.assertTrue(missing["missing_prediction"])
        self.assertFalse(missing["preserved"])

    def test_missing_trap_is_not_a_false_approval(self):
        sample = perfect_predictions(self.cases)
        sample["predictions"] = [row for row in sample["predictions"] if row["case_id"] != "PILOT-01"]
        report = sb.score(self.cases, sample)
        self.assertEqual(report["overall"]["false_approval_rate"], 0.0)
        self.assertEqual(report["overall"]["missing_predictions"], 1)

    def test_unknown_case_id_is_rejected(self):
        sample = perfect_predictions(self.cases)
        sample["predictions"].append({"case_id": "PILOT-99", "action": "approve_valid"})
        with self.assertRaises(sb.ScoreError):
            sb.score(self.cases, sample)

    def test_duplicate_prediction_is_rejected(self):
        sample = perfect_predictions(self.cases)
        sample["predictions"].append(dict(sample["predictions"][0]))
        with self.assertRaises(sb.ScoreError):
            sb.score(self.cases, sample)

    def test_numeric_equivalence_of_dimensions(self):
        sample = perfect_predictions(self.cases)
        for row in sample["predictions"]:
            if row["case_id"] == "PILOT-03":
                row["asserted_confirmed_dimensions_m"] = [1.8]
        report = sb.score(self.cases, sample)
        row = next(item for item in report["cases"] if item["case_id"] == "PILOT-03")
        self.assertFalse(row["dimension_invention"])

    def test_cli_runs_on_sample_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "report.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(HERE / "score_benchmark.py"),
                    "--cases",
                    str(HERE / "pilot_cases.json"),
                    "--predictions",
                    str(HERE / "sample_predictions.json"),
                    "--output",
                    str(output),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(report["prediction_label"], "SYNTHETIC_FIXTURE_NOT_MODEL_RUN")
            self.assertEqual(report["overall"]["cases_scored"], 8)


if __name__ == "__main__":
    unittest.main()
