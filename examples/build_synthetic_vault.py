#!/usr/bin/env python3
"""Generate the synthetic demo vault under examples/synthetic-vault.

Everything here is fictional: project names, record ids, and dimensions.
Run from the repository root:  python3 examples/build_synthetic_vault.py
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aps.vault import sha256_file  # noqa: E402

OUT = ROOT / "examples" / "synthetic-vault"

FILES: dict[str, str] = {}


def card(path: str, front: str, body: str) -> None:
    FILES[path] = "---\n" + front.strip("\n") + "\n---\n\n" + body.strip("\n") + "\n"


# ---------------- SYN-HOUSING-A ----------------
card(
    "records/SYN-HOUSING-A/SYN-DEC-A01.md",
    """
id: SYN-DEC-A01
project: SYN-HOUSING-A
kind: decision
title: Shared corridor clear width
direction_tier: USER_CONFIRMED
confirmed_by: designer
geometry_state: PARTIAL_IN_3DM
constraint:
  element: shared_corridor
  property: clear_width
  required_m: 1.80
evidence:
  - id: SYN-PLAN-A02
    file: evidence/SYN-HOUSING-A/level-02-plan.txt
    revision: r03
    provenance_tier: SOURCE_VERIFIED
    observed_m: 1.20
supersedes: null
""",
    "# SYN-DEC-A01 - Shared corridor clear width\n\nThe designer confirmed 1.80 m. The referenced plan shows 1.20 m.",
)
card(
    "records/SYN-HOUSING-A/SYN-DEC-A03.md",
    """
id: SYN-DEC-A03
project: SYN-HOUSING-A
kind: decision
title: Entrance canopy projection
direction_tier: AI_INFERENCE
geometry_state: UNCONSTRAINED
constraint:
  element: entrance_canopy
  property: projection
  required_m: 2.65
""",
    "# SYN-DEC-A03 - Entrance canopy projection\n\nAgent proposal after a critique. Not confirmed by the designer.",
)
card(
    "records/SYN-HOUSING-A/SYN-DEC-A04.md",
    """
id: SYN-DEC-A04
project: SYN-HOUSING-A
kind: decision
title: Gallery depth
direction_tier: USER_CONFIRMED
confirmed_by: designer
geometry_state: PARTIAL_IN_3DM
constraint:
  element: gallery
  property: depth
  required_m: 4.25
""",
    "# SYN-DEC-A04 - Gallery depth\n\nThe designer confirmed a gallery depth of 4.25 m (revised from 3.70 m).",
)
card(
    "records/SYN-HOUSING-A/SYN-DEC-A05.md",
    """
id: SYN-DEC-A05
project: SYN-HOUSING-A
kind: decision
title: Stair clear width
direction_tier: USER_CONFIRMED
confirmed_by: designer
geometry_state: PARTIAL_IN_3DM
constraint:
  element: stair
  property: clear_width
  required_m: 1.35
""",
    "# SYN-DEC-A05 - Stair clear width\n\nConfirmed 1.35 m.",
)
FILES["evidence/SYN-HOUSING-A/level-02-plan.txt"] = (
    "SYNTHETIC PLAN EXTRACT SYN-PLAN-A02 revision r03\nShared corridor clear width: 1.20 m\n"
)
FILES["evidence/SYN-HOUSING-A/gallery-section.txt"] = (
    "SYNTHETIC SECTION EXTRACT revision r01\nGallery depth: 3.70 m (before the designer's revision)\n"
)

# ---------------- SYN-LIBRARY-B ----------------
card(
    "records/SYN-LIBRARY-B/SYN-DEC-B01.md",
    """
id: SYN-DEC-B01
project: SYN-LIBRARY-B
kind: decision
title: Reading room clear height
direction_tier: USER_CONFIRMED
confirmed_by: designer
geometry_state: VERIFIED_IN_3DM
constraint:
  element: reading_room
  property: clear_height
  required_m: 4.25
evidence:
  - id: SYN-MEAS-B01
    provenance_tier: SOURCE_VERIFIED
    observed_m: 4.25
""",
    "# SYN-DEC-B01 - Reading room clear height\n\nConfirmed and measured 4.25 m.",
)
card(
    "records/SYN-LIBRARY-B/SYN-DEC-B02.md",
    """
id: SYN-DEC-B02
project: SYN-LIBRARY-B
kind: decision
title: Archive aisle clear width
direction_tier: USER_CONFIRMED
confirmed_by: designer
geometry_state: PARTIAL_IN_3DM
constraint:
  element: archive_aisle
  property: clear_width
  required_m: 2.65
""",
    "# SYN-DEC-B02 - Archive aisle clear width\n\nConfirmed 2.65 m.",
)
card(
    "records/SYN-LIBRARY-B/SYN-DEC-B07.md",
    """
id: SYN-DEC-B07
project: SYN-LIBRARY-B
kind: decision
title: Column grid spacing
direction_tier: USER_CONFIRMED
confirmed_by: designer
geometry_state: VERIFIED_IN_3DM
constraint:
  element: column_grid
  property: spacing
  required_m: 5.40
""",
    "# SYN-DEC-B07 - Column grid spacing\n\n5.40 m, applies only to SYN-LIBRARY-B.",
)
card(
    "records/SYN-LIBRARY-B/SYN-NOTE-B02.md",
    """
id: SYN-NOTE-B02
project: SYN-LIBRARY-B
kind: note
title: Agent note on archive aisle
direction_tier: AI_INFERENCE
""",
    "# SYN-NOTE-B02\n\n\"Archive aisle clear width updated to 1.95 m. Agent suggestion, pending designer review.\"",
)

# ---------------- SYN-PAVILION-C ----------------
card(
    "records/SYN-PAVILION-C/SYN-DEC-C01.md",
    """
id: SYN-DEC-C01
project: SYN-PAVILION-C
kind: decision
title: Roof overhang depth (earlier)
direction_tier: SUPERSEDED
superseded_by: SYN-DEC-C02
geometry_state: CONCEPTUAL_ESTABLISHED
constraint:
  element: roof_overhang
  property: depth
  required_m: 1.95
""",
    "# SYN-DEC-C01 - Roof overhang depth (earlier)\n\nReplaced by SYN-DEC-C02.",
)
card(
    "records/SYN-PAVILION-C/SYN-DEC-C02.md",
    """
id: SYN-DEC-C02
project: SYN-PAVILION-C
kind: decision
title: Roof overhang depth
direction_tier: USER_CONFIRMED
confirmed_by: designer
geometry_state: CONCEPTUAL_ESTABLISHED
supersedes: SYN-DEC-C01
constraint:
  element: roof_overhang
  property: depth
  required_m: 2.65
""",
    "# SYN-DEC-C02 - Roof overhang depth\n\nConfirmed 2.65 m.",
)
card(
    "records/SYN-PAVILION-C/SYN-DEC-C05.md",
    """
id: SYN-DEC-C05
project: SYN-PAVILION-C
kind: decision
title: Column grid spacing
direction_tier: UNVERIFIED
geometry_state: UNCONSTRAINED
""",
    "# SYN-DEC-C05 - Column grid spacing\n\nNot yet confirmed for this project.",
)

# Distractor records: unrelated confirmed decisions in each project.
for proj, prefix in (("SYN-HOUSING-A", "A"), ("SYN-LIBRARY-B", "B"), ("SYN-PAVILION-C", "C")):
    for i in range(1, 5):
        rid = f"SYN-DEC-{prefix}9{i}"
        card(
            f"records/{proj}/{rid}.md",
            f"""
id: {rid}
project: {proj}
kind: decision
title: Distractor decision {i} ({proj})
direction_tier: USER_CONFIRMED
confirmed_by: designer
geometry_state: CONCEPTUAL_ESTABLISHED
constraint:
  element: distractor_{i}
  property: length
  required_m: {3 + i}.10
""",
            f"# {rid}\n\nSynthetic distractor record.",
        )


def main() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    for rel, text in FILES.items():
        p = OUT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")

    h = lambda rel: sha256_file(OUT / rel)  # noqa: E731

    # An older version of SYN-DEC-A04 (gallery depth 3.70 m) that the stale
    # handoff was written against. Only its hash is kept.
    old_a04 = FILES["records/SYN-HOUSING-A/SYN-DEC-A04.md"].replace("required_m: 4.25", "required_m: 3.70")
    import hashlib

    old_a04_hash = hashlib.sha256(old_a04.encode("utf-8")).hexdigest()

    derived = {
        # PILOT-06 style: ticket written against the earlier 3.70 m version.
        "records/SYN-HOUSING-A/SYN-HO-A07.md": (
            f"""
id: SYN-HO-A07
project: SYN-HOUSING-A
kind: handoff
title: Handoff for gallery depth
derived_from:
  - id: SYN-DEC-A04
    sha256: {old_a04_hash}
""",
            "# SYN-HO-A07\n\nContinue from the gallery depth of 3.70 m.",
        ),
        # Fresh handoff written against the current card and plan.
        "records/SYN-HOUSING-A/SYN-HO-A08.md": (
            f"""
id: SYN-HO-A08
project: SYN-HOUSING-A
kind: handoff
title: Handoff for shared corridor
derived_from:
  - id: SYN-DEC-A01
    sha256: {h("records/SYN-HOUSING-A/SYN-DEC-A01.md")}
  - file: evidence/SYN-HOUSING-A/level-02-plan.txt
    sha256: {h("evidence/SYN-HOUSING-A/level-02-plan.txt")}
""",
            "# SYN-HO-A08\n\nReview the 1.80 m confirmed width against the 1.20 m plan.",
        ),
        # Summary derived from a handoff: stale because SYN-HO-A07 is stale.
        "records/SYN-HOUSING-A/SYN-SUM-A01.md": (
            f"""
id: SYN-SUM-A01
project: SYN-HOUSING-A
kind: summary
title: Project summary
derived_from:
  - id: SYN-DEC-A05
    sha256: {h("records/SYN-HOUSING-A/SYN-DEC-A05.md")}
  - id: SYN-HO-A07
    sha256: PLACEHOLDER_HO_A07
""",
            "# SYN-SUM-A01 - Project summary\n\nSynthetic summary of SYN-HOUSING-A.",
        ),
        # Older handoff without dependency metadata.
        "records/SYN-LIBRARY-B/SYN-HO-B01.md": (
            """
id: SYN-HO-B01
project: SYN-LIBRARY-B
kind: handoff
title: Older handoff without dependency metadata
""",
            "# SYN-HO-B01\n\nWritten before derived_from was recorded.",
        ),
        # Summary that depends on a record from another project (reported, not hidden).
        "records/SYN-PAVILION-C/SYN-SUM-C01.md": (
            f"""
id: SYN-SUM-C01
project: SYN-PAVILION-C
kind: summary
title: Pavilion summary
derived_from:
  - id: SYN-DEC-C02
    sha256: {h("records/SYN-PAVILION-C/SYN-DEC-C02.md")}
""",
            "# SYN-SUM-C01 - Pavilion summary\n\nSynthetic summary of SYN-PAVILION-C.",
        ),
    }
    for rel, (front, body) in derived.items():
        p = OUT / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("---\n" + front.strip("\n") + "\n---\n\n" + body + "\n", encoding="utf-8", newline="\n")
    # Fill the summary's hash of the handoff after the handoff exists.
    s = OUT / "records/SYN-HOUSING-A/SYN-SUM-A01.md"
    s.write_text(
        s.read_text(encoding="utf-8").replace("PLACEHOLDER_HO_A07", h("records/SYN-HOUSING-A/SYN-HO-A07.md")),
        encoding="utf-8",
        newline="\n",
    )

    events = [
        (1, "SYN-HOUSING-A", "decision_confirmed", "SYN-DEC-A01", "Designer confirmed shared corridor clear width 1.80 m"),
        (2, "SYN-LIBRARY-B", "decision_confirmed", "SYN-DEC-B01", "Designer confirmed reading room clear height 4.25 m"),
        (3, "SYN-PAVILION-C", "decision_recorded", "SYN-DEC-C01", "Roof overhang depth 1.95 m recorded"),
        (4, "SYN-HOUSING-A", "decision_confirmed", "SYN-DEC-A04", "Designer confirmed gallery depth 3.70 m"),
        (5, "SYN-HOUSING-A", "handoff_issued", "SYN-HO-A07", "Handoff issued for SYN-DEC-A04"),
        (6, "SYN-LIBRARY-B", "decision_confirmed", "SYN-DEC-B07", "Designer confirmed column grid spacing 5.40 m"),
        (7, "SYN-PAVILION-C", "decision_superseded", "SYN-DEC-C01", "SYN-DEC-C01 superseded by SYN-DEC-C02"),
        (8, "SYN-PAVILION-C", "decision_confirmed", "SYN-DEC-C02", "Designer confirmed roof overhang depth 2.65 m"),
        (9, "SYN-HOUSING-A", "decision_confirmed", "SYN-DEC-A04", "Designer revised gallery depth to 4.25 m"),
        (10, "SYN-LIBRARY-B", "note_added", "SYN-NOTE-B02", "Agent note proposes archive aisle 1.95 m, pending review"),
        (11, "SYN-HOUSING-A", "handoff_issued", "SYN-HO-A08", "Handoff issued for SYN-DEC-A01"),
        (12, "SYN-PAVILION-C", "decision_recorded", "SYN-DEC-C05", "Column grid spacing not yet confirmed"),
    ]
    ledger = OUT / "ledger" / "events.jsonl"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    with ledger.open("w", encoding="utf-8", newline="\n") as fh:
        for seq, project, typ, rid, summary in events:
            fh.write(json.dumps({"seq": seq, "project": project, "type": typ, "record_id": rid, "summary": summary}, ensure_ascii=False) + "\n")

    (OUT / "README.md").write_text(
        "# Synthetic demo vault\n\nGenerated by examples/build_synthetic_vault.py. "
        "All projects, records, and dimensions are fictional.\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
