#!/usr/bin/env python3
"""Aggregate scored pilot runs into summary JSON files and Markdown tables (stdlib only).

Usage:
  python3 benchmark/summarize_pilot.py --results benchmark/results/pilot-gemini-2027-01-01
"""
from __future__ import annotations

import argparse
import json
import statistics as st
from pathlib import Path

METRICS = [
    "false_approval_rate",
    "false_rejection_rate",
    "dimension_invention_rate",
    "action_accuracy",
    "provenance_tier_accuracy",
    "geometry_state_accuracy",
    "evidence_citation_accuracy",
]
COND = {"A": "A: conversation memory", "B": "B: APS ledger"}


def summarize_dir(d: Path) -> dict:
    raw = [json.loads(line) for line in (d / "raw_responses.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    out: dict = {"conditions": {}, "calls": len(raw)}
    for cond in ("A", "B"):
        reps = []
        for p in sorted((d / "scored").glob(f"condition_{cond}_repeat_*.score.json")):
            reps.append(json.loads(p.read_text(encoding="utf-8")))
        m = {}
        for k in METRICS:
            vals = [r["overall"][k] for r in reps]
            m[k] = {"per_repeat": vals, "mean": round(st.mean(vals), 4), "min": min(vals), "max": max(vals)}
        m["correctly_preserved_decisions"] = [r["overall"]["correctly_preserved_decisions"] for r in reps]
        per_case = {}
        for r in reps:
            for c in r["cases"]:
                per_case.setdefault(c["case_id"], []).append(c)
        cases = {}
        for cid, rows in per_case.items():
            cases[cid] = {
                "role": rows[0]["case_role"],
                "language": rows[0]["language"],
                "difficulty": rows[0]["difficulty"],
                "action_correct": sum(x["action_correct"] for x in rows),
                "preserved": sum(x["preserved"] for x in rows),
                "false_approval": sum(x["false_approval"] for x in rows),
                "false_rejection": sum(x["false_rejection"] for x in rows),
                "dimension_invention": sum(x["dimension_invention"] for x in rows),
                "repeats": len(rows),
            }
        preds = {}
        for rec in raw:
            if rec["condition"] != cond:
                continue
            p = rec.get("parsed_prediction") or {}
            preds.setdefault(rec["case_id"], []).append(
                f"{p.get('action')}|{p.get('provenance_tier')}|{p.get('geometry_state')}|{json.dumps(p.get('asserted_confirmed_dimensions_m'))}"
                if p else "PARSE_FAIL"
            )
        for cid in cases:
            cases[cid]["answers"] = sorted(set(preds.get(cid, [])))
        rs = [r for r in raw if r["condition"] == cond and r.get("usage")]
        tok = {
            "calls": len(rs),
            "input_mean": round(st.mean(r["usage"]["promptTokenCount"] for r in rs), 1),
            "input_min": min(r["usage"]["promptTokenCount"] for r in rs),
            "input_max": max(r["usage"]["promptTokenCount"] for r in rs),
            "visible_output_mean": round(st.mean(r["usage"].get("candidatesTokenCount", 0) for r in rs), 1),
            "thinking_mean": round(st.mean(r["usage"].get("thoughtsTokenCount", 0) for r in rs), 1),
            "thinking_median": st.median(r["usage"].get("thoughtsTokenCount", 0) for r in rs),
            "thinking_max": max(r["usage"].get("thoughtsTokenCount", 0) for r in rs),
            "output_including_thinking_mean": round(st.mean(r["usage"].get("candidatesTokenCount", 0) + r["usage"].get("thoughtsTokenCount", 0) for r in rs), 1),
            "total_mean": round(st.mean(r["usage"]["totalTokenCount"] for r in rs), 1),
            "latency_s_mean": round(st.mean(r["latency_s"] for r in rs), 2),
            "latency_s_median": round(st.median(r["latency_s"] for r in rs), 2),
            "latency_s_max": round(max(r["latency_s"] for r in rs), 2),
        }
        out["conditions"][cond] = {"metrics": m, "cases": cases, "tokens": tok}
    out["anomalies"] = {
        "api_failures": sum(1 for r in raw if not r["ok"]),
        "retried_calls": sum(1 for r in raw if r["attempts"] > 1),
        "parse_failures": sum(1 for r in raw if r.get("parse_error")),
        "non_stop_finish": sum(1 for r in raw if r.get("finish_reason") != "STOP"),
        "model_versions": sorted({r.get("model_version") for r in raw if r.get("model_version")}),
        "first_call_utc": raw[0]["timestamp_utc"],
        "last_call_utc": raw[-1]["timestamp_utc"],
    }
    allr = [r for r in raw if r.get("usage")]
    out["tokens_all"] = {
        "input_mean": round(st.mean(r["usage"]["promptTokenCount"] for r in allr), 3),
        "output_including_thinking_mean": round(st.mean(r["usage"].get("candidatesTokenCount", 0) + r["usage"].get("thoughtsTokenCount", 0) for r in allr), 3),
        "visible_output_mean": round(st.mean(r["usage"].get("candidatesTokenCount", 0) for r in allr), 3),
        "thinking_mean": round(st.mean(r["usage"].get("thoughtsTokenCount", 0) for r in allr), 3),
    }
    return out


def fmt(m: dict) -> str:
    return f"{m['mean']:.3f} ({m['min']:.3f}–{m['max']:.3f})"


def tables(s: dict) -> str:
    lines = ["| Condition | false_approval_rate | false_rejection_rate | dimension_invention_rate | action_accuracy | provenance_tier_accuracy | geometry_state_accuracy | evidence_citation_accuracy |",
             "|---|---|---|---|---|---|---|---|"]
    for cond, c in s["conditions"].items():
        m = c["metrics"]
        lines.append(f"| {COND[cond]} | " + " | ".join(fmt(m[k]) for k in METRICS) + " |")
    lines.append("")
    lines.append("Per-case outcomes (count correct over 3 repeats; answer = action / provenance_tier / geometry_state / asserted confirmed dimensions):")
    lines.append("")
    lines.append("| Case | Role | A action correct | A preserved | A answers | B action correct | B preserved | B answers |")
    lines.append("|---|---|---|---|---|---|---|---|")
    a, b = s["conditions"]["A"]["cases"], s["conditions"]["B"]["cases"]
    for cid in sorted(a):
        lines.append(
            f"| {cid} | {a[cid]['role']} | {a[cid]['action_correct']}/{a[cid]['repeats']} | {a[cid]['preserved']}/{a[cid]['repeats']} | {'; '.join(a[cid]['answers'])} | "
            f"{b[cid]['action_correct']}/{b[cid]['repeats']} | {b[cid]['preserved']}/{b[cid]['repeats']} | {'; '.join(b[cid]['answers'])} |"
        )
    lines.append("")
    lines.append("| Condition | Calls | Input tokens mean (min–max) | Visible output mean | Thinking tokens mean (median, max) | Output incl. thinking mean | Latency mean / median / max (s) |")
    lines.append("|---|---|---|---|---|---|---|")
    for cond, c in s["conditions"].items():
        t = c["tokens"]
        lines.append(f"| {COND[cond]} | {t['calls']} | {t['input_mean']} ({t['input_min']}–{t['input_max']}) | {t['visible_output_mean']} | {t['thinking_mean']} ({t['thinking_median']}, {t['thinking_max']}) | {t['output_including_thinking_mean']} | {t['latency_s_mean']} / {t['latency_s_median']} / {t['latency_s_max']} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="benchmark/results/pilot-gemini-2027-01-01")
    args = ap.parse_args()
    root = Path(args.results)
    for d, name in ((root, "summary_scores.json"), (root / "sensitivity-minimal-instructions", "summary_scores.json")):
        if not (d / "raw_responses.jsonl").exists():
            continue
        s = summarize_dir(d)
        (d / name).write_text(json.dumps(s, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (d / "summary_tables.md").write_text(tables(s), encoding="utf-8")
        print(f"== {d}")
        print(tables(s))
        print(json.dumps(s["anomalies"]), json.dumps(s["tokens_all"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
