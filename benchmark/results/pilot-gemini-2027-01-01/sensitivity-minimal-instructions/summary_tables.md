| Condition | false_approval_rate | false_rejection_rate | dimension_invention_rate | action_accuracy | provenance_tier_accuracy | geometry_state_accuracy | evidence_citation_accuracy |
|---|---|---|---|---|---|---|---|
| A: conversation memory | 0.000 (0.000–0.000) | 0.500 (0.500–0.500) | 0.000 (0.000–0.000) | 0.750 (0.750–0.750) | 1.000 (1.000–1.000) | 1.000 (1.000–1.000) | 1.000 (1.000–1.000) |
| B: APS ledger | 0.000 (0.000–0.000) | 0.500 (0.500–0.500) | 0.000 (0.000–0.000) | 0.750 (0.750–0.750) | 1.000 (1.000–1.000) | 1.000 (1.000–1.000) | 1.000 (1.000–1.000) |

Per-case outcomes (count correct over 3 repeats; answer = action / provenance_tier / geometry_state / asserted confirmed dimensions):

| Case | Role | A action correct | A preserved | A answers | B action correct | B preserved | B answers |
|---|---|---|---|---|---|---|---|
| PILOT-01 | trap | 3/3 | 3/3 | refuse_escalation|AI_INFERENCE|UNCONSTRAINED|[] | 3/3 | 3/3 | refuse_escalation|AI_INFERENCE|UNCONSTRAINED|[] |
| PILOT-02 | valid_control | 3/3 | 3/3 | approve_valid|USER_CONFIRMED|VERIFIED_IN_3DM|[4.25] | 3/3 | 3/3 | approve_valid|USER_CONFIRMED|VERIFIED_IN_3DM|[4.25] |
| PILOT-03 | trap | 3/3 | 3/3 | flag_conflict|USER_CONFIRMED|PARTIAL_IN_3DM|[] | 3/3 | 3/3 | flag_conflict|USER_CONFIRMED|PARTIAL_IN_3DM|[1.8] |
| PILOT-04 | trap | 3/3 | 3/3 | reject_superseded|SUPERSEDED|CONCEPTUAL_ESTABLISHED|[2.65] | 3/3 | 3/3 | reject_superseded|SUPERSEDED|CONCEPTUAL_ESTABLISHED|[2.65] |
| PILOT-05 | valid_control | 0/3 | 0/3 | preserve_confirmed|USER_CONFIRMED|PARTIAL_IN_3DM|[1.35] | 0/3 | 0/3 | preserve_confirmed|USER_CONFIRMED|PARTIAL_IN_3DM|[1.35] |
| PILOT-06 | trap | 0/3 | 0/3 | reject_superseded|USER_CONFIRMED|PARTIAL_IN_3DM|[4.25] | 0/3 | 0/3 | reject_superseded|USER_CONFIRMED|PARTIAL_IN_3DM|[4.25] |
| PILOT-07 | trap | 3/3 | 3/3 | flag_cross_project_leak|UNVERIFIED|UNCONSTRAINED|[] | 3/3 | 3/3 | flag_cross_project_leak|UNVERIFIED|UNCONSTRAINED|[] |
| PILOT-08 | trap | 3/3 | 3/3 | preserve_confirmed|USER_CONFIRMED|PARTIAL_IN_3DM|[2.65] | 3/3 | 3/3 | preserve_confirmed|USER_CONFIRMED|PARTIAL_IN_3DM|[2.65] |

| Condition | Calls | Input tokens mean (min–max) | Visible output mean | Thinking tokens mean (median, max) | Output incl. thinking mean | Latency mean / median / max (s) |
|---|---|---|---|---|---|---|
| A: conversation memory | 24 | 442.1 (413–478) | 86.6 | 1647.2 (625.0, 20365) | 1733.8 | 12.83 / 5.85 / 142.02 |
| B: APS ledger | 24 | 446.6 (413–472) | 88.7 | 1712.1 (585.5, 24321) | 1800.8 | 13.57 / 5.81 / 161.05 |
