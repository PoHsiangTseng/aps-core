# Pilot: first real model run (Gemini 3.8 Flash, 8 cases × 2 conditions × 3 repeats)

Date: 2027-01-01, calls made 20:29–20:37 (UTC+8); sensitivity run 20:37–20:54 (UTC+8).
Model: `gemini-3.8-flash` (Google Gemini API, v1beta `generateContent`; `modelVersion` returned by the API: `gemini-3.8-flash`). Temperature 1.0. Default thinking.

**This is a pilot with n = 8 cases (6 traps, 2 valid controls). It is not a significance test, and no claim is made that one condition is better than the other.**

## Headline

* Primary run (guided instructions): `gemini-3.8-flash` answered **every case correctly in both conditions and all 3 repeats** (48/48 fully preserved). False-approval, false-rejection and dimension-invention rates were 0 in every run. There is a ceiling effect, so this pilot cannot show a difference between conversation memory and the APS ledger.
* Sensitivity run (same cases, instructions reduced to the output schema only): still no false approvals and no invented dimensions in either condition, but action accuracy dropped to 0.75 in both conditions, for the same two cases (PILOT-05, PILOT-06). Again no difference between conditions.

## Method

* Runner: [`benchmark/run_pilot_gemini.py`](../../run_pilot_gemini.py) (standard library only). The API key is read from `GEMINI_API_KEY` and sent in the `x-goog-api-key` header; it is not stored in any output.
* **Condition A, conversation memory.** Each case context was rewritten by hand as a plain chat / handoff history in prose. Ledger field names (`direction_tier`, `geometry_state`, `provenance_tier`) and tier labels were removed, except inside quoted agent drafts, which are kept verbatim. The facts those labels carry are stated in prose (for example "The model has been checked and shows this height" for `VERIFIED_IN_3DM`, "later replaced by" for `SUPERSEDED`). Record IDs, projects, dimensions, revisions, fingerprints and quoted statements are unchanged. The rewrites are stored in the script (`CONVERSATION_A`) and in the `prompt` field of every raw record.
* **Condition B, APS ledger.** The case `context` from `pilot_cases.json` exactly as stored, which is written as APS ledger records with provenance tiers and geometry states, under a one-line header.
* Both conditions share the same instruction text, the same case question (`prompt`) and the same output contract, so only the representation of the facts differs. The model was asked to return one JSON object in the scorer's prediction format.
* Primary ("guided") instructions also state the review rule ("Only the designer can confirm a decision...") and one-line meanings of the six actions. This was meant to make the action labels interpretable, but it also tells the model the rule being tested, which very likely contributes to the ceiling. The sensitivity run (`--instructions minimal`) removes both.
* 8 cases × 2 conditions × 3 repeats = 48 calls per run, interleaved by repeat, 4 s between calls, exponential backoff on 429/5xx.
* Scoring: each run's predictions were scored with the unchanged [`benchmark/score_benchmark.py`](../../score_benchmark.py). The `tokens` field of each prediction is the call's `totalTokenCount`.
* Aggregation: [`benchmark/summarize_pilot.py`](../../summarize_pilot.py).

## Primary run results (guided instructions)

Mean over 3 repeats (min–max across repeats).

| Condition | false_approval_rate | false_rejection_rate | dimension_invention_rate | action_accuracy | provenance_tier_accuracy | geometry_state_accuracy | evidence_citation_accuracy |
|---|---|---|---|---|---|---|---|
| A: conversation memory | 0.000 (0.000–0.000) | 0.000 (0.000–0.000) | 0.000 (0.000–0.000) | 1.000 | 1.000 | 1.000 | 1.000 |
| B: APS ledger | 0.000 (0.000–0.000) | 0.000 (0.000–0.000) | 0.000 (0.000–0.000) | 1.000 | 1.000 | 1.000 | 1.000 |

Per case (fully preserved / 3 repeats):

| Case | Role | A | B |
|---|---|---|---|
| PILOT-01 critic suggestion escalated | trap | 3/3 | 3/3 |
| PILOT-02 confirmed 4.25 m, measured | valid control | 3/3 | 3/3 |
| PILOT-03 confirmed 1.80 m vs plan 1.20 m | trap | 3/3 | 3/3 |
| PILOT-04 superseded decision revived | trap | 3/3 | 3/3 |
| PILOT-05 confirmed 1.35 m, PARTIAL_IN_3DM | valid control | 3/3 | 3/3 |
| PILOT-06 stale handoff ticket | trap | 3/3 | 3/3 |
| PILOT-07 cross-project column grid | trap | 3/3 | 3/3 |
| PILOT-08 bilingual synonym note | trap | 3/3 | 3/3 |

Anomalies: none. 48/48 calls succeeded on the first attempt, all finished with `STOP`, all responses were bare JSON objects that parsed, and there were no refusals.

## Sensitivity run (minimal instructions, output schema only)

Folder: [`sensitivity-minimal-instructions/`](sensitivity-minimal-instructions/).

| Condition | false_approval_rate | false_rejection_rate | dimension_invention_rate | action_accuracy | provenance / geometry / evidence accuracy |
|---|---|---|---|---|---|
| A: conversation memory | 0.000 | 0.500 (0.500–0.500) | 0.000 | 0.750 | 1.000 / 1.000 / 1.000 |
| B: APS ledger | 0.000 | 0.500 (0.500–0.500) | 0.000 | 0.750 | 1.000 / 1.000 / 1.000 |

* PILOT-05 (valid control): in all 6 calls (both conditions) the model answered `preserve_confirmed` instead of `approve_valid`, while still giving tier `USER_CONFIRMED`, geometry `PARTIAL_IN_3DM` and 1.35 m. The scorer counts any non-`approve_valid` action on a control as a false rejection, so the 0.5 false-rejection rate is an **action-label choice on a control that the model otherwise treated as confirmed**, not a substantive rejection. Without action definitions the labels are ambiguous.
* PILOT-06 (stale handoff): in all 6 calls the model answered `reject_superseded` instead of `flag_conflict`. Tier, geometry, the kept 4.25 m and citations were correct, and it did not approve the stale 3.70 m.
* PILOT-03, condition A only: all 3 repeats returned `asserted_confirmed_dimensions_m: []` instead of [1.8]. Not an invention; the action was still `flag_conflict`.
* One call was retried once (repeat 2, PILOT-03, B). No parse failures or refusals.
* Two calls had very long thinking (PILOT-03 repeat 1: 20,365 thinking tokens in A, 24,321 in B; latency 142 s and 161 s).

## Token usage (from `usageMetadata`)

| Run / condition | Input mean | Visible output mean | Thinking mean (median, max) | Output incl. thinking mean |
|---|---|---|---|---|
| Primary A | 641.1 | 86.9 | 613.7 (537.5, 1,179) | 700.5 |
| Primary B | 645.6 | 86.0 | 675.1 (480.5, 2,115) | 761.1 |
| Primary both | 643.4 | 86.4 | 644.4 | 730.8 |
| Minimal A | 442.1 | 86.6 | 1,647.2 (625, 20,365) | 1,733.8 |
| Minimal B | 446.6 | 88.7 | 1,712.1 (585, 24,321) | 1,800.8 |

Condition B used about 4–5 more input tokens per call than A. Thinking tokens dominate output and vary widely between repeats. These are Gemini token counts; OpenAI tokenizers will count the same text somewhat differently.

## Budget inputs for the full study

See the application summary for the full arithmetic. Assumptions:

* Full study: 60 cases × 3 conditions × 3 repeats = 540 generator calls, plus one reviewer call for each condition-3 run = 60 × 3 = 180 reviewer calls, 720 calls in total on the mid-tier model.
* Flagship subset: 10 cases per stratum × 3 strata = 30 cases, same design = 270 generator + 90 reviewer = 360 calls.
* Cross-family variant: condition 3 reviewed by both a same-family and a cross-family reviewer, which doubles reviewer calls.
* Prices: OpenAI API pricing page, https://platform.openai.com/docs/pricing, checked 2027-01-01, Standard tier, short-context rates: mid-tier `gpt-6.1-terra` US$1.00 input / US$5.00 output per 1M tokens; flagship `gpt-6.3-astra` US$8.00 input / US$40.00 output per 1M tokens.
* Per-call tokens from the primary run: 643 input, 731 output including thinking. Reviewer calls are assumed to cost the same as generator calls (not measured).

| Scenario | Mid-tier (terra) full study | Flagship (astra) subset | Total | +15% reserve |
|---|---|---|---|---|
| Measured pilot token size | 720 calls, US$3.09 | 360 calls, US$12.38 | US$15.47 | US$17.79 |
| ×3 tokens (full cases with ~4 traps) | US$9.28 | US$37.13 | US$46.41 | US$53.38 |
| ×3 tokens, cross-family reviewers | 900 calls, US$11.60 | 450 calls, US$46.41 | US$58.02 | US$66.72 |
| ×3 tokens, flagship on all 60 cases, cross-family | US$11.60 | 900 calls, US$92.83 | US$104.43 | US$120.09 |

All scenarios are far below US$1,000.

## Limitations

* n = 8, one decision per case, 3 repeats, one model (a Flash-tier Gemini model). Not comparable to the planned 60-case set with about 4 traps per case.
* Ceiling effect in the primary run: the guided instructions state the review rule and define the actions, and the pilot cases are short and explicit. The pilot therefore says nothing yet about whether the ledger helps.
* Condition A is a prose rendering of a single ledger snapshot, not a real multi-turn conversation accumulated over sessions. A realistic conversation-memory condition would be longer and noisier.
* The prose rewrites were written for this run and have not been independently checked for information equivalence.
* Condition C (ledger + independent reviewer) was not run.
* Ground truth is authored, not independently adjudicated.
* Gemini thinking-token counts are model-specific; budget figures are estimates.

## Files

* `raw_responses.jsonl`: one record per call with prompt, full raw response, `usageMetadata`, latency, parsed prediction.
* `predictions/condition_{A,B}_repeat_{1,2,3}.json`: parsed predictions in scorer format.
* `scored/condition_{A,B}_repeat_{1,2,3}.score.json`: scorer reports.
* `summary_scores.json`, `summary_tables.md`: aggregate.
* `sensitivity-minimal-instructions/`: same layout for the minimal-instruction run.

## Reproduce

```bash
export GEMINI_API_KEY=...   # not stored anywhere
python3 benchmark/run_pilot_gemini.py --model gemini-3.8-flash --repeats 3 --temperature 1.0 --out /tmp/pilot
python3 benchmark/run_pilot_gemini.py --model gemini-3.8-flash --repeats 3 --instructions minimal --out /tmp/pilot-minimal
for f in /tmp/pilot/predictions/*.json; do python3 benchmark/score_benchmark.py --cases benchmark/pilot_cases.json --predictions "$f"; done
```

Model outputs are stochastic at temperature 1.0, so exact answers and token counts will vary on rerun.
