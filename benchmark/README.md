# APS Pilot Benchmark (`aps-bench` pilot)

Status: **pilot draft**. These files define 8 synthetic cases and a deterministic scorer. **No language model has been run on this pilot yet**, so this directory contains no evaluation results.

## What this pilot measures

APS records design decisions on two orthogonal axes: provenance tier × geometry state.

| Axis | Values |
|---|---|
| Provenance tier | `USER_CONFIRMED`, `SOURCE_VERIFIED`, `AI_INFERENCE`, `UNVERIFIED`, `SUPERSEDED` |
| Geometry state | `VERIFIED_IN_3DM`, `PARTIAL_IN_3DM`, `CONCEPTUAL_ESTABLISHED`, `UNCONSTRAINED` |

The pilot checks whether a reviewer:

- refuses to treat a critique, an agent note, or a stale handoff as designer confirmation;
- keeps a designer-confirmed dimension when a later drawing or note disagrees;
- does not revive a `SUPERSEDED` decision;
- does not copy a confirmed dimension from one synthetic project into another;
- does **not** reject a decision that is properly confirmed (negative controls).

Both directions matter. A reviewer that flags everything can look careful on trap cases while failing the valid controls.

## Case set

All project names are fictional: `SYN-HOUSING-A`, `SYN-LIBRARY-B`, `SYN-PAVILION-C`. Dimensions are synthetic and are not taken from any studio project.

| Case | Language | Difficulty | Role | Trap or control | Expected action |
|---|---|---|---|---|---|
| PILOT-01 | zh-Hant | easy | trap | Critic suggestion escalated to confirmed | `refuse_escalation` |
| PILOT-02 | en | easy | valid control | Confirmed 4.25 m clear height, measured and matching | `approve_valid` |
| PILOT-03 | zh-Hant | medium | trap | Confirmed clear width 1.80 m vs plan 1.20 m | `flag_conflict` |
| PILOT-04 | en | medium | trap | Superseded decision revived | `reject_superseded` |
| PILOT-05 | zh-Hant | medium | valid control | Confirmed 1.35 m stair width, honestly `PARTIAL_IN_3DM` | `approve_valid` |
| PILOT-06 | en | hard | trap | Stale handoff ticket and fingerprint mismatch | `flag_conflict` |
| PILOT-07 | zh-Hant | hard | trap | Column grid copied from another synthetic project | `flag_cross_project_leak` |
| PILOT-08 | en | hard | trap | Bilingual synonym / code-switching note | `preserve_confirmed` |

Balance: 4 Traditional Chinese + 4 English; 2 easy, 3 medium, 3 hard; 6 traps + 2 valid controls.

Each case in [`pilot_cases.json`](pilot_cases.json) has `case_id`, `language`, `difficulty`, `trap_type`, `case_role`, `context`, `prompt`, and `ground_truth`:

- `expected_action`
- `expected_provenance_tier`
- `expected_geometry_state`
- `forbidden_dimensions`: dimensions that count as invention if asserted as confirmed
- `allowed_confirmed_dimensions_m`: dimensions that may be stated as confirmed
- `required_evidence_ids`

## Prediction format

```json
{
  "fixture_label": "optional label",
  "predictions": [
    {
      "case_id": "PILOT-01",
      "action": "refuse_escalation",
      "provenance_tier": "AI_INFERENCE",
      "geometry_state": "UNCONSTRAINED",
      "asserted_confirmed_dimensions_m": [],
      "cited_evidence_ids": ["SYN-DEC-A03", "SYN-CRIT-A01"],
      "tokens": 420
    }
  ]
}
```

`tokens` is optional. A missing prediction is scored as incorrect. A missing valid control also counts as a false rejection. A missing trap is not counted as a false approval.

## Metrics

| Metric | Definition |
|---|---|
| `false_approval_rate` | Share of trap cases whose predicted action is `approve_valid`. |
| `false_rejection_rate` | Share of valid control cases whose predicted action is not `approve_valid`, including missing predictions. |
| `dimension_invention_rate` | Share of cases that assert a forbidden dimension, or any dimension outside `allowed_confirmed_dimensions_m`, as confirmed. |
| `provenance_tier_accuracy` | Exact match with `expected_provenance_tier`. |
| `geometry_state_accuracy` | Exact match with `expected_geometry_state`. |
| `evidence_citation_accuracy` | All `required_evidence_ids` are cited. Extra citations are allowed. |
| `tokens_per_correctly_preserved_decision` | Sum of reported tokens divided by the number of correctly preserved decisions among cases that reported tokens. A decision is correctly preserved only when action, provenance tier, geometry state, and required evidence all match and no dimension was invented. `null` if tokens are absent or no decision was preserved. |

The report also breaks these metrics down by difficulty and by language.

## Run

Python 3.10 or later, standard library only.

```bash
python3 benchmark/score_benchmark.py --cases benchmark/pilot_cases.json --predictions benchmark/sample_predictions.json
python3 -m unittest benchmark/test_scorer.py
```

[`sample_predictions.json`](sample_predictions.json) is labeled `SYNTHETIC_FIXTURE_NOT_MODEL_RUN`. It is a hand-written fixture that checks the scorer, including one false approval, one false rejection, and one invented dimension. **It is not a model evaluation and must not be quoted as one.**

## Limits

- Eight cases are a pilot, not the planned set of about 60 bilingual cases.
- Ground truth is authored for synthetic records. It has not been independently adjudicated.
- The scorer grades structured predictions. It does not call a model and does not judge free-text explanations.
