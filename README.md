# APS Core

**APS (`aps-core`) is a local-first decision ledger that links architectural design decisions to the Rhino models and drawings that must satisfy them.**

> **Draft for a planned public preview.** This document describes a future, separate public repository containing the reusable framework and synthetic examples. The original studio vault, `aps-workspace`, remains private. Unless stated otherwise, the capabilities below refer to the underlying APS prototype.

APS was used across the 2026 autumn design studio at National Cheng Kung University (NCKU) in Tainan, Taiwan, for a collective housing studio project and structural systems coursework. It answers two separate questions: **Has the designer confirmed this decision?** and **Do the current models and drawings satisfy it?**


## Why APS Exists: Three Directions

**1. Reforming the traditional architectural workflow.** Traditional practice
runs on fragmented files and tacit memory, and every handoff loses context. APS
proposes a practice where design intent is a governed, shared memory: decisions,
evidence, and open questions recorded once with provenance, handoffs that carry
tickets and input fingerprints, and a hard rule that only the designer confirms
decisions while agents explore, check, and draft.

**2. Changing how architecture is learned.** Studio learning is rich but
ephemeral: crit insights evaporate and precedents are forgotten between
projects. APS turns learning into a compounding asset — crit transcripts
distilled into decision ledgers, precedent and literature libraries shared
across projects, and a personal pattern language that makes a student's
developing judgment explicit. The goal is a tool a student starts in year one
and still uses in professional practice.

**3. A real connection between architecture and AI.** Not image generation
beside the workflow, but accountable agents inside it: different models reading
and writing the same plain-text memory, provenance tiers that separate confirmed
decisions from agent inference, and reusable skills for studio tasks. The open
research question is whether this governed design memory can scale from a single
building to city-scale problems — urban form, environmental performance, and
how design information is shared with the public.

BIM manages geometry and note apps manage documents; APS manages design intent
and the provenance of decisions.

---

## The Core Idea in 30 Seconds

*The following project, decision, and measurements are entirely synthetic.*

```markdown
---
id: SYN-DEC-002
project: SYN-001_Demo_Housing
title: External corridor width
direction_tier: USER_CONFIRMED
geometry_state: PARTIAL_IN_3DM
confirmed_by: designer
delivery_state: PRODUCED
constraint:
  element: external_corridor
  property: width
  required_m: 1.80
evidence:
  - file: synthetic/plans/level-02-plan.dxf
    revision: r02
    provenance_tier: SOURCE_VERIFIED
    observed_width_m: 1.20
supersedes: null
---

# SYN-DEC-002 — External Corridor Width

The designer confirmed a 1.80 m external corridor clear width. Part of the corridor
exists in the model, but the referenced 2D plan shows a corridor only 1.20 m
wide.

- **Discrepancy:** The plan is narrower than the confirmed 1.80 m clear width.
- **Next step:** The designer reviews the difference and updates the model or
  records a new decision. An AI agent must not change the confirmed value or
  overwrite the original files on its own.
```

The design intent is confirmed, but its implementation is not. APS keeps both facts visible and does not treat the decision as implemented until the evidence matches.

### Two axes, tracked independently

| Axis | Values |
|---|---|
| `direction_tier` (provenance tier) — status of the design intent | `USER_CONFIRMED` only after explicit designer confirmation; agent proposals remain `AI_INFERENCE` or `UNVERIFIED`; replaced decisions become `SUPERSEDED`. |
| `geometry_state` — status of the model and drawings | See the four states below. |

| `geometry_state` | Meaning |
|---|---|
| `VERIFIED_IN_3DM` | Fully modeled in the current 3DM or drawing and checked by measurement. |
| `PARTIAL_IN_3DM` | Some features are present or verified; widths, details, or related drawings still need to be aligned. |
| `CONCEPTUAL_ESTABLISHED` | A higher-level concept is established and depends on more specific geometric decisions. |
| `UNCONSTRAINED` | The direction is still exploratory, dimensions conflict, or the decision has not yet been modeled. It must not be cited as a fixed geometric specification. |

Project-specific dimensions stay within their own project. The 1.80 m value above is a demonstration value, not a default or a regulatory recommendation.

---

## Architecture: Public `aps-core` vs. Private Studio Vault

```mermaid
flowchart TB
    subgraph Public["Public repository: aps-core (new Git history)"]
        Schemas["Schemas and governance rules"]
        CLI["Local CLI, validation, and CI checks"]
        Skills["Vendor-neutral SKILL.md files"]
        Templates["Blank templates"]
        Demo["Synthetic demo project"]
    end

    subgraph Private["User's private local studio vault (e.g., aps-workspace)"]
        Ledger["Private decision ledger: Markdown + JSON events"]
        Models["3DM models and Grasshopper definitions"]
        Drawings["2D drawings and layouts"]
        Critiques["Critiques and personal memories"]
    end

    Public -->|"Install or reuse framework"| Runtime["APS running on the user's computer"]
    Runtime -->|"Read locally; write authorized records"| Ledger
    Models -->|"Read-only inspection"| Runtime
    Drawings -->|"Read-only inspection"| Runtime
    Critiques -->|"Designer or agent drafts notes locally"| Ledger

```

The diagram shows the intended public-release architecture. The framework flows into the local vault; private content does not flow back into the public repository. The public repository is developed and tested against synthetic data. A private vault can use the same rules and tools locally, but its contents and Git history are not merged into the public repository.

The core records are plain-text Markdown and a JSON event ledger. They remain readable without any particular AI service, so designers can switch between agents or work manually. Local-first does not mean that every AI interaction is offline: if a user gives a cloud-based agent access to project files, that content is subject to the provider's data practices. APS users should grant cloud agents access only to the files needed for a task.

---

## Five-Tier Provenance & Delivery Gate

### Provenance

| Tier | Meaning | Rule |
|---|---|---|
| `USER_CONFIRMED` | The designer explicitly confirmed the decision. | Only the designer can confirm, replace, or downgrade it. |
| `SOURCE_VERIFIED` | A fact was checked against an identifiable source, such as a cited page or a measurement. | Verifying a source does not make that source a design decision. |
| `AI_INFERENCE` | An agent proposal, comparison, or interpretation. | Must remain a proposal until the designer confirms it. |
| `UNVERIFIED` | Newly received material, missing originals, or unmeasured information. | Do not fill gaps with guessed dimensions or treat the item as confirmed. |
| `SUPERSEDED` | A historical record replaced by a later decision. | Retained to document design history; no longer used as the current basis. |

A confirmed decision in one project does not automatically become a global default.

### Delivery gate

`PRODUCED` → `CHECKED` → `ACCEPTED`

| Stage | Requirement |
|---|---|
| `PRODUCED` | A file or result has been created but has not yet been verified. |
| `CHECKED` | File and measurement checks have been performed. The record includes SHA-256 hashes, measured values, and any items that were not tested. |
| `ACCEPTED` | The revision is frozen, reviewed independently by a different model family or an independent human, and explicitly approved by the designer. |

Agreement between models does not establish geometric correctness, and the existence of a file does not make it ready for delivery.

---

## Feature Maturity

| Capability | Status | Notes |
|---|---|---|
| Five-tier provenance and dual-axis decision records | Implemented | Markdown cards and JSON event records distinguish designer confirmation, verified sources, and agent proposals, and track geometry separately. |
| Governance validation and pull request CI | Implemented | Automated checks cover required card metadata and governance rules; changes are reviewed through branches and pull requests. |
| Three-stage delivery gate | Implemented | The checks and review states exist; the studio project itself has not yet completed a full freeze, independent review, and acceptance cycle. |
| Drawing export and layer standards | Partial / In Progress | Some exports and checks exist. End-to-end verification from Rhino to Illustrator to InDesign is still partially implemented and requires manual review. |
| Taiwan building-code support | Partial / In Progress | Provides preliminary checks against cited sources only. Results must be checked by a person against the current official regulations. |
| Read-only Rhino and Grasshopper auditing | Partial / In Progress | Individual inspection scripts exist. A standardized read-only audit pipeline and integrations with Rhino connectors are not yet complete. |
| Synchronization between cards, summaries, and ledgers | Partial / In Progress | Some project summaries still require manual updates; a single consistency-check and close-of-session workflow is planned. |
| JSON-to-detail drawing generation | Partial / In Progress | Structured JSON can be converted into DXF/SVG details. Automatic recognition of details from photos and generation of CNS 1:20 details is planned. |
| Cross-platform packaging | Planned | Current tooling is Windows-first. A packaged installer and supported macOS and Linux setup are not yet available. |
| Public `aps-core` preview and benchmarks | Partial / In Progress | This repository is a public preview README. An 8-case synthetic pilot and scorer are included; the planned set of about 60 cases has not been built, and no model evaluation has been run. |

---

## How APS Compares to Existing Open-Source AEC / AI Tools

APS builds on a broader ecosystem of tools for architectural work and AI agents. These projects overlap in several areas; the comparison below describes their primary emphasis and is not an exhaustive feature audit.

| Project | Primary focus | Relationship to `aps-core` |
|---|---|---|
| **APS (`aps-core`)** | Decision provenance, separation of design intent from geometric evidence, and evidence-based delivery gates | Upper layer for recording decisions and auditing evidence; designed to work with files produced by existing modeling and drafting tools. |
| [ALPA Arch Studio AI](https://github.com/AlpacaLabsLLC/skills-for-architects) | Local-first AI framework for architectural practice, with project records, document and task tracking, and skills for several agents | A closely related approach to organizing architectural work. APS places more emphasis on distinguishing provenance tiers and the geometry state of each decision. |
| [Gridline](https://github.com/MakeItEzzz555/Gridline) | A collection of AEC skills spanning briefs through delivery, including checks of how design changes affect related documents | Offers broad task coverage. APS can record which decisions and evidence underlie such tasks; tracking how revisions affect presentation boards remains a planned improvement in APS. |
| [McNeel RhinoAI](https://github.com/mcneel/RhinoAI) | Official connection between AI agents and Rhino / Grasshopper | Connects agents directly to modeling tools. APS does not replace this connector; planned integrations would use it in read-only mode to collect evidence for review. |
| [RhinoMCP](https://github.com/jingcheng-chen/rhinomcp) | Community MCP server for inspecting and creating geometry and Grasshopper definitions in Rhino | Supports interactive modeling and inspection. APS could consume observations from such a connector, while any write operation should be tested on a working copy first. |

No built-in integration between APS and these projects is claimed; the integrations described above are possible or planned.

---

## Pilot Benchmark & Studio Usage Proof

APS has been used across one autumn design studio. The benchmark itself is still being built. This repository currently includes a **pilot** of 8 synthetic bilingual cases and a runnable scorer. No model has been evaluated on the pilot yet, and the numbers produced by the sample fixture are not evaluation results.

- [Pilot benchmark](benchmark/README.md): 8 synthetic cases (4 Traditional Chinese, 4 English; 2 easy, 3 medium, 3 hard), including 6 trap cases and 2 valid negative controls, plus [`score_benchmark.py`](benchmark/score_benchmark.py).
- [Studio usage proof](docs/STUDIO_USAGE_PROOF.md): a de-identified aggregate of studio use. Private studio files stay in a separate private repository.

```bash
python3 benchmark/score_benchmark.py --cases benchmark/pilot_cases.json --predictions benchmark/sample_predictions.json
python3 -m unittest benchmark/test_scorer.py
```

---

## Memory Context Tools

The `aps/` package adds read-only command-line tools for shared memory across agent sessions: freshness checks for handoffs and summaries that record `derived_from` hashes, reverse lookup with `aps impact`, a budgeted session context pack (`aps context`), and ledger deltas by cursor (`aps delta`). See [docs/MEMORY_CONTEXT.md](docs/MEMORY_CONTEXT.md). A synthetic demo vault is in `examples/synthetic-vault/`.

```bash
python -m aps check --vault examples/synthetic-vault
python -m aps context --vault examples/synthetic-vault --project SYN-HOUSING-A --budget 1500
python -m unittest discover -s tests
```

## Known Limitations

- **Windows-first.** The current command wrapper, backup scripts, and main workflows target Windows.
- **Legacy runtime dependencies.** Some local tooling, including preview generation and fallback agent discovery, is still being decoupled from legacy Codex runtime paths.
- **Limited evaluation.** APS has been used by one student across one design studio and related coursework. No public blind-review benchmark has been completed, and no quantitative reduction in errors is claimed.
- **Manual maintenance.** Some summaries and handoff notes duplicate information. Users must still review AI-generated records.
- **Human decision-making remains necessary.** APS does not certify regulatory compliance, structural safety, or construction readiness.

## Privacy & Licensing

The public release will be a separate repository and will follow these commitments:

- **Fresh Git history.** `aps-core` will start from a new repository with a new history. It will not be a fork of, or inherit commits from, the private studio vault. Public commits will use a GitHub noreply address.
- **Synthetic demo data.** Examples, tests, and screenshots will use synthetic projects. Private models, drawings, critiques, personal memories, student identifiers, and local user paths will not be included.
- **Reviewed third-party content.** Each included skill or dependency will be checked for redistribution rights. Third-party material without clear permission will be rewritten or excluded.
- **Open-source license.** The original framework code will be released under **MIT or Apache-2.0 (to be decided)**. Until a `LICENSE` file is published with the public release, no public reuse rights are granted.

---

## Research & Engineering Roadmap

All four milestones are planned. Acceptance targets below are goals, not measured results.

| Milestone | Scope | Acceptance criteria |
|---|---|---|
| **1. Public Decision Ledger Benchmark Dataset** | Approximately 60 bilingual (Traditional Chinese and English) synthetic cases comparing standard chat memory with the APS dual-axis ledger. A pilot of 8 synthetic cases and a scorer is included in `benchmark/`; no model results are reported yet. | Publish cases, evaluation scripts, and results for unauthorized decision escalation, dimension error rate, and token cost. |
| **2. Read-Only Rhino/Grasshopper Geometry-Audit Benchmark** | Approximately 20 synthetic `.3dm` cases with injected dimension, layer, and unit errors. | Report detection and false-positive rates, and verify 0% mutation of original files by comparing SHA-256 hashes before and after each audit. |
| **3. `aps-core` Public Preview & Cross-Agent AEC `SKILL.md` Specification** | Release the sanitized framework, synthetic demo, and a documented cross-agent skill specification. | A clean installation takes no more than 15 minutes, and at least two agents pass the same synthetic workflow. |
| **4. Reproducible Design-Studio Case Study** | Publish a sanitized retrospective of studio use and run a small pilot with 3–5 architecture students, with informed consent. | Compare lookup time, logging overhead, and misclassified decisions, and publish the study protocol and anonymized findings. |

---

## 繁體中文摘要

APS（`aps-core`）是本機優先的建築設計決策帳本，用來連結設計決策，以及必須滿足這些決策的 Rhino 模型與圖面。系統以純文字 Markdown 與 JSON 事件帳本記錄資料，並以五階記憶分級區分設計者確認、已核實來源、AI 推論、待驗證與已取代的內容。設計意圖是否經設計者確認（`direction_tier`），與模型或圖面是否已落實（`geometry_state`），分開記錄。

APS 曾用於 2026 年秋季成功大學建築設計課及相關課程。本文是未來公開版 `aps-core` 的說明草稿；公開版將使用全新的 Git 歷史與合成示範資料，原有的私人設計庫不會公開。目前系統以 Windows 為主，台灣法規相關功能僅提供依據所引來源的初步檢查。

---

## Contact

**Po-Hsiang Tseng（曾柏翔）**  
Architecture, National Cheng Kung University (NCKU), Tainan, Taiwan  
GitHub: [@PoHsiangTseng](https://github.com/PoHsiangTseng)
