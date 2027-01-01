# Studio Usage Proof (de-identified aggregate)

Status: aggregate description of APS use. This note does not publish studio files.

## Scope

APS was used across the 2026 autumn architectural design studio at National Cheng Kung University (NCKU) in Tainan, Taiwan, by one undergraduate student in Taiwan, together with related structural-systems coursework.

This is a usage record, not a benchmark result. It does not claim a measured reduction in errors.

## Aggregate record

| Item | Aggregate |
|---|---|
| Structured desk-critique cycles | 5 cycles, November–December 2026 |
| Dual-axis decision cards | 8 cards |
| Geometry-state breakdown of those cards | 4 `PARTIAL_IN_3DM`, 3 `UNCONSTRAINED`, 1 `CONCEPTUAL_ESTABLISHED`, 0 `VERIFIED_IN_3DM` |
| Cross-agent `SKILL.md` workflows | 6 |
| Evidence and handoff checks | SHA-256 hashes used to check evidence files and handoff inputs |
| Repository governance | GitHub Actions CI governance suite with 13 checks |

The geometry-state counts are intentionally modest. No decision card in this aggregate is recorded as `VERIFIED_IN_3DM`. Designer confirmation and geometric verification remain separate.

## What this does and does not show

It shows that the ledger, critique cycles, handoff checks, skills, and CI checks were used in a real studio term.

It does not show that a public benchmark has been completed. The pilot in [`benchmark/`](../benchmark/README.md) is a set of 8 synthetic cases plus a scorer. No model has been evaluated on that pilot yet.

## Privacy and honesty

- Private studio files, models, drawings, and critique records stay in a separate private repository.
- This note does not include a student ID, university email, critic names, local file paths, private repository links, or real project dimensions.
- Synthetic examples elsewhere in this repository use fictional project names and synthetic dimensions.
- This pilot is a draft. It is not described as finished, reliable in production, or independently checked.
