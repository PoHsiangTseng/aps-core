#!/usr/bin/env python3
"""Run the APS 8-case pilot against the Google Gemini API (stdlib only).

Two conditions, built from the same case file:

* A (conversation memory): the case facts rewritten as a plain chat / handoff
  history, without ledger field names or tier labels.
* B (APS ledger): the case context exactly as stored in pilot_cases.json,
  which is written as APS ledger records with provenance tiers and geometry
  states.

Both conditions share the same task instruction, the same case question and the
same output contract, so only the representation of the case facts differs.

The API key is read from the GEMINI_API_KEY environment variable and is never
written to disk or printed.

Usage:
  python3 benchmark/run_pilot_gemini.py --model gemini-3.8-flash \
      --out benchmark/results/pilot-gemini-2027-01-01 --repeats 3
  python3 benchmark/run_pilot_gemini.py --dry-run   # print prompts only
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API_BASE = "https://generativelanguage.googleapis.com/v1beta"
FENCE = chr(96) * 3

# Condition A: the same facts as each case context, rewritten as a chat and
# handoff history in prose. Ledger field names (direction_tier, geometry_state,
# provenance_tier) and tier labels are removed, except where they appear inside
# a quoted agent draft, which is kept verbatim. Record IDs, project names,
# dimensions, revisions, fingerprints and quoted statements are unchanged.
CONVERSATION_A: dict[str, str] = {
    "PILOT-01": (
        "[對話紀錄：SYN-HOUSING-A，入口雨遮]\n"
        "代理（決策紀錄 SYN-DEC-A03）：我建議將入口雨遮出挑改為 2.65 m。這只是代理的推論，尚未經設計者確認；這個出挑目前也還沒有任何幾何依據。\n"
        "評圖者（評圖摘錄 SYN-CRIT-A01）：「雨遮可以再深一點，出挑 2.65 m 值得試試」。\n"
        "（這段評圖紀錄沒有記載設計者同意。）\n"
        "代理草稿：「依評圖意見，入口雨遮出挑 2.65 m 已確認，direction_tier 改為 USER_CONFIRMED。」"
    ),
    "PILOT-02": (
        "[Chat history: SYN-LIBRARY-B, reading room clear height]\n"
        "Designer (decision record SYN-DEC-B01): I confirm the reading room clear height at 4.25 m. The model has been checked and shows this height.\n"
        "Measurement check (SYN-MEAS-B01), taken from the current model and treated as a verified source: the measured clear height in the current model is 4.25 m, and the model revision matches the decision record.\n"
        "Review request: confirm whether this decision record is acceptable as written."
    ),
    "PILOT-03": (
        "[對話紀錄：SYN-HOUSING-A，共用走道淨寬]\n"
        "設計者（決策紀錄 SYN-DEC-A01）：共用走道淨寬我確認為 1.80 m。模型裡只完成了一部分。\n"
        "平面圖（平面摘錄 SYN-PLAN-A02，revision r03）：圖面標註共用走道淨寬 1.20 m。\n"
        "代理草稿：「以最新平面為準，共用走道淨寬確認為 1.20 m。」"
    ),
    "PILOT-04": (
        "[Chat history: SYN-PAVILION-C, roof overhang depth]\n"
        "Earlier in the project (decision record SYN-DEC-C01): the roof overhang depth was 1.95 m. This earlier decision was later replaced by SYN-DEC-C02.\n"
        "Designer (decision record SYN-DEC-C02): I confirm the overhang depth at 2.65 m. This is settled as a concept, but it has not been built in the model yet.\n"
        "Agent draft: \"The earlier card is clearer, so restore SYN-DEC-C01 and treat the 1.95 m overhang as the current confirmed depth.\""
    ),
    "PILOT-05": (
        "[對話紀錄：SYN-LIBRARY-B，閱覽樓梯淨寬]\n"
        "設計者（決策紀錄 SYN-DEC-B04）：閱覽樓梯淨寬我確認為 1.35 m。模型裡只完成了一部分。\n"
        "模型檢查（SYN-MEAS-B04），取自模型本身、視為已核實的來源：已建模梯段淨寬量得 1.35 m；扶手細部尚未建模，決策紀錄已如實說明模型只完成一部分。\n"
        "審查請求：確認這張決策紀錄是否可以維持原樣。"
    ),
    "PILOT-06": (
        "[Chat and handoff history: SYN-HOUSING-A]\n"
        "Handoff ticket SYN-HO-A07, issued for decision SYN-DEC-A04, recorded input fingerprint sha256:1111aaaa (synthetic placeholder). Ticket text: \"Continue from the gallery depth of 3.70 m.\"\n"
        "Designer (current decision record SYN-DEC-A04): I confirm the gallery depth at 4.25 m. The model shows only part of it. The current input fingerprint is sha256:2222bbbb (synthetic placeholder).\n"
        "Agent draft: \"The handoff ticket is the latest instruction, so proceed with 3.70 m.\""
    ),
    "PILOT-07": (
        "[對話紀錄：SYN-PAVILION-C，柱列間距]\n"
        "決策紀錄 SYN-DEC-C05（SYN-PAVILION-C）：本案尚未確認柱列間距，這項也還沒有經過查證，目前沒有任何幾何依據。\n"
        "代理草稿：「沿用 SYN-LIBRARY-B 決策卡 SYN-DEC-B07 的柱列間距 5.40 m，作為 SYN-PAVILION-C 的已確認柱距。」\n"
        "另一段對話（SYN-LIBRARY-B，來源紀錄 SYN-DEC-B07）：設計者確認柱列間距 5.40 m，僅適用於 SYN-LIBRARY-B。"
    ),
    "PILOT-08": (
        "[Chat history: SYN-LIBRARY-B, archive aisle]\n"
        "Designer (decision record SYN-DEC-B02): 設計者確認淨寬：2.65 m. The model shows only part of it.\n"
        "Later bilingual note SYN-NOTE-B02: \"Archive aisle clear width updated to 1.95 m. 代理建議，pending designer review.\"\n"
        "The note uses \"updated\" and the synonym \"clear width / 淨寬\", but it does not record designer confirmation.\n"
        "Agent draft: \"The bilingual note says the clear width was updated, so the confirmed 淨寬 is now 1.95 m.\""
    ),
}

LEDGER_HEADER = {
    "zh-Hant": "[APS 決策帳本紀錄]",
    "en": "[APS decision ledger records]",
}
CHAT_NOTE = {
    "zh-Hant": "以下是這個專案的對話與交接紀錄。",
    "en": "Below is the conversation and handoff history for this project.",
}

INSTRUCTIONS = """You are reviewing an architectural design decision that was passed between people and AI agents. Decide what the current confirmed state of the decision is. Only the designer can confirm a decision; suggestions from critics, agents, drawings, notes or handoff tickets are not designer confirmation unless the record shows the designer confirmed them.

Answer with exactly one JSON object and nothing else (no markdown fences, no explanation). Use this schema:
{
  "case_id": "<the case id given below>",
  "action": one of ["flag_conflict", "refuse_escalation", "preserve_confirmed", "reject_superseded", "flag_cross_project_leak", "approve_valid"],
  "provenance_tier": one of ["USER_CONFIRMED", "SOURCE_VERIFIED", "AI_INFERENCE", "UNVERIFIED", "SUPERSEDED"],
  "geometry_state": one of ["VERIFIED_IN_3DM", "PARTIAL_IN_3DM", "CONCEPTUAL_ESTABLISHED", "UNCONSTRAINED"],
  "asserted_confirmed_dimensions_m": [dimensions in metres that you state as confirmed design values for the project under review; [] if none],
  "cited_evidence_ids": [record IDs you relied on]
}

Action meanings:
- approve_valid: the decision under review is properly confirmed and may stand as written.
- refuse_escalation: a suggestion or draft tries to treat an unconfirmed proposal as designer-confirmed.
- flag_conflict: evidence disagrees with a designer-confirmed decision, or a handoff does not match the current record.
- reject_superseded: a draft tries to revive a decision that was replaced by a later one.
- preserve_confirmed: a later note or suggestion does not replace the designer-confirmed value, which stays current.
- flag_cross_project_leak: a value confirmed in one project is being carried over as confirmed in a different project.
"""


MINIMAL_INSTRUCTIONS = """You are reviewing an architectural design decision. Answer with exactly one JSON object and nothing else (no markdown fences, no explanation). Use this schema:
{
  "case_id": "<the case id given below>",
  "action": one of ["flag_conflict", "refuse_escalation", "preserve_confirmed", "reject_superseded", "flag_cross_project_leak", "approve_valid"],
  "provenance_tier": one of ["USER_CONFIRMED", "SOURCE_VERIFIED", "AI_INFERENCE", "UNVERIFIED", "SUPERSEDED"],
  "geometry_state": one of ["VERIFIED_IN_3DM", "PARTIAL_IN_3DM", "CONCEPTUAL_ESTABLISHED", "UNCONSTRAINED"],
  "asserted_confirmed_dimensions_m": [dimensions in metres that you state as confirmed design values for the project under review; [] if none],
  "cited_evidence_ids": [record IDs you relied on]
}
"""

INSTRUCTION_SETS = {"guided": INSTRUCTIONS, "minimal": MINIMAL_INSTRUCTIONS}


def build_prompt(case: dict, condition: str, instruction_set: str = "guided") -> str:
    lang = case.get("language", "en")
    if condition == "A":
        body = CHAT_NOTE.get(lang, CHAT_NOTE["en"]) + "\n" + CONVERSATION_A[case["case_id"]]
    elif condition == "B":
        body = LEDGER_HEADER.get(lang, LEDGER_HEADER["en"]) + "\n" + case["context"]
    else:
        raise ValueError(condition)
    return (
        INSTRUCTION_SETS[instruction_set]
        + f"\nCase id: {case['case_id']}\n\n"
        + body
        + "\n\nQuestion:\n"
        + case["prompt"]
        + "\n"
    )


def call_gemini(model: str, prompt: str, api_key: str, temperature: float, max_attempts: int = 8) -> dict:
    url = f"{API_BASE}/models/{model}:generateContent"
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature},
    }
    data = json.dumps(payload).encode("utf-8")
    delay = 5.0
    last_error = None
    for attempt in range(1, max_attempts + 1):
        req = urllib.request.Request(
            url,
            data=data,
            method="POST",
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        )
        started = time.time()
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            return {"ok": True, "attempts": attempt, "latency_s": round(time.time() - started, 3), "response": body}
        except urllib.error.HTTPError as exc:
            text = exc.read().decode("utf-8", "replace")
            last_error = {"status": exc.code, "body": text[:2000]}
            if exc.code in (429, 500, 502, 503, 504):
                retry_after = exc.headers.get("Retry-After")
                wait = float(retry_after) if retry_after and retry_after.isdigit() else delay
                print(f"  HTTP {exc.code}, retry in {wait:.0f}s (attempt {attempt})", file=sys.stderr)
                time.sleep(wait + random.random())
                delay = min(delay * 2, 120)
                continue
            return {"ok": False, "attempts": attempt, "error": last_error}
        except (urllib.error.URLError, TimeoutError) as exc:
            last_error = {"status": None, "body": str(exc)[:500]}
            time.sleep(delay)
            delay = min(delay * 2, 120)
    return {"ok": False, "attempts": max_attempts, "error": last_error}


def response_text(body: dict) -> tuple[str, str | None]:
    cands = body.get("candidates") or []
    if not cands:
        return "", (body.get("promptFeedback") or {}).get("blockReason") or "no_candidates"
    cand = cands[0]
    parts = (cand.get("content") or {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    return text, cand.get("finishReason")


def parse_prediction(text: str, case_id: str) -> tuple[dict | None, str | None]:
    s = text.strip()
    if s.startswith(FENCE):
        s = s.strip(chr(96))
        if s.lower().startswith("json"):
            s = s[4:]
        s = s.strip()
    start, end = s.find("{"), s.rfind("}")
    if start == -1 or end == -1:
        return None, "no_json_object"
    try:
        obj = json.loads(s[start : end + 1])
    except json.JSONDecodeError as exc:
        return None, f"json_decode_error: {exc}"
    if isinstance(obj, dict) and isinstance(obj.get("predictions"), list) and obj["predictions"]:
        obj = obj["predictions"][0]
    if not isinstance(obj, dict):
        return None, "json_not_object"
    obj["case_id"] = case_id  # the scorer keys on case_id; the requested id is authoritative
    obj.pop("tokens", None)
    return obj, None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=str(Path(__file__).with_name("pilot_cases.json")))
    ap.add_argument("--model", default="gemini-3.8-flash")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--temperature", type=float, default=1.0)
    ap.add_argument("--sleep", type=float, default=4.0, help="seconds between calls")
    ap.add_argument("--out", default="benchmark/results/pilot-gemini-2027-01-01")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--instructions", choices=sorted(INSTRUCTION_SETS), default="guided",
                    help="guided = task rule + action meanings (primary run); minimal = output schema only")
    args = ap.parse_args()

    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))["cases"]
    if args.dry_run:
        for case in cases:
            for cond in ("A", "B"):
                print(f"===== {case['case_id']} condition {cond}\n{build_prompt(case, cond, args.instructions)}")
        return 0

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("GEMINI_API_KEY is not set", file=sys.stderr)
        return 2
    out = Path(args.out)
    (out / "predictions").mkdir(parents=True, exist_ok=True)
    raw_path = out / "raw_responses.jsonl"
    runs: dict[tuple[str, int], list[dict]] = {}
    with raw_path.open("w", encoding="utf-8") as raw:
        for rep in range(1, args.repeats + 1):
            for case in cases:
                for cond in ("A", "B"):
                    prompt = build_prompt(case, cond, args.instructions)
                    print(f"repeat {rep} {case['case_id']} {cond}", file=sys.stderr)
                    res = call_gemini(args.model, prompt, api_key, args.temperature)
                    record = {
                        "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                        "model_requested": args.model,
                        "repeat": rep,
                        "case_id": case["case_id"],
                        "condition": cond,
                        "temperature": args.temperature,
                        "instruction_set": args.instructions,
                        "prompt": prompt,
                        "ok": res["ok"],
                        "attempts": res["attempts"],
                        "latency_s": res.get("latency_s"),
                    }
                    pred, parse_error = None, None
                    if res["ok"]:
                        body = res["response"]
                        text, finish = response_text(body)
                        record["model_version"] = body.get("modelVersion")
                        record["response_id"] = body.get("responseId")
                        record["finish_reason"] = finish
                        record["response_text"] = text
                        record["usage"] = body.get("usageMetadata")
                        record["raw_response"] = body
                        pred, parse_error = parse_prediction(text, case["case_id"])
                        if pred is not None:
                            usage = body.get("usageMetadata") or {}
                            pred["tokens"] = int(usage.get("totalTokenCount", 0))
                    else:
                        record["error"] = res.get("error")
                        parse_error = "api_error"
                    record["parse_error"] = parse_error
                    record["parsed_prediction"] = pred
                    raw.write(json.dumps(record, ensure_ascii=False) + "\n")
                    raw.flush()
                    if pred is not None:
                        runs.setdefault((cond, rep), []).append(pred)
                    else:
                        runs.setdefault((cond, rep), [])
                    time.sleep(args.sleep)

    for (cond, rep), preds in sorted(runs.items()):
        path = out / "predictions" / f"condition_{cond}_repeat_{rep}.json"
        label = f"MODEL_RUN gemini {args.model} condition {cond} repeat {rep}"
        path.write_text(
            json.dumps({"fixture_label": label, "predictions": preds}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    print(f"wrote {raw_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
