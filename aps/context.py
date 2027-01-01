"""Deterministic session context pack and ledger delta. No model calls.

The pack is built for session start (or after a context reset): current
decisions of one project with both axes (direction_tier and geometry_state),
their evidence, open conflicts, derived records with freshness, and the
ledger cursor to pass to 'aps delta'.

Budget: the budget counts Unicode characters of the rendered text. This is a
simple, tokenizer-independent limit, not an exact token count. Items are
packed by priority. Anything left out is counted in dropped_count and listed
in omitted, and omitted confirmed decisions are listed separately so they
are never dropped silently.
"""

from __future__ import annotations

from typing import Any

from .dependencies import FRESH, STALE, UNVERIFIABLE, DependencyIndex
from .vault import Record, Vault, VaultError

CONFIRMED = "USER_CONFIRMED"
SUPERSEDED = "SUPERSEDED"


def estimate_size(text: str) -> int:
    """Budget units: number of Unicode characters."""
    return len(text)


def _fmt_value(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v)


def _constraints(meta: dict[str, Any]) -> list[dict[str, Any]]:
    c = meta.get("constraint")
    if isinstance(c, dict):
        return [c]
    if isinstance(c, list):
        return [x for x in c if isinstance(x, dict)]
    return []


def _evidence(meta: dict[str, Any]) -> list[dict[str, Any]]:
    e = meta.get("evidence")
    if isinstance(e, list):
        return [x for x in e if isinstance(x, dict)]
    return []


def _constraint_text(c: dict[str, Any]) -> str:
    value = ""
    for key, val in c.items():
        if key.startswith("required"):
            unit = key[len("required") :].strip("_")
            value = f" = {_fmt_value(val)}" + (f" {unit}" if unit else "")
    return f"{c.get('element', '?')} {c.get('property', '?')}{value}"


def _evidence_text(e: dict[str, Any]) -> str:
    bits = [str(e.get("id") or e.get("file") or "?")]
    if e.get("revision"):
        bits.append(f"rev {e['revision']}")
    if e.get("provenance_tier"):
        bits.append(str(e["provenance_tier"]))
    for key, val in e.items():
        if key.startswith("observed"):
            unit = key[len("observed") :].strip("_")
            bits.append(f"observed {_fmt_value(val)}" + (f" {unit}" if unit else ""))
    return ", ".join(bits)


def _decision_line(rec: Record) -> str:
    m = rec.meta
    tier = m.get("direction_tier", "UNVERIFIED")
    geo = m.get("geometry_state", "UNCONSTRAINED")
    head = f"- {rec.id}"
    if m.get("title"):
        head += f" | {m['title']}"
    parts = [head, f"direction_tier={tier}", f"geometry_state={geo}"]
    if m.get("confirmed_by"):
        parts.append(f"confirmed_by={m['confirmed_by']}")
    if m.get("supersedes"):
        parts.append(f"supersedes={m['supersedes']}")
    if m.get("superseded_by"):
        parts.append(f"superseded_by={m['superseded_by']}")
    line = " | ".join(parts)
    cons = _constraints(m)
    if cons:
        line += "\n    constraints: " + "; ".join(_constraint_text(c) for c in cons)
    ev = _evidence(m)
    if ev:
        line += "\n    evidence: " + "; ".join(_evidence_text(e) for e in ev)
    return line


def _num(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    return None


def _observed_for(e: dict[str, Any], c: dict[str, Any], suffix: str) -> Any:
    """Find the observed value matching a 'required<suffix>' key.

    Accepts observed<suffix> (observed_m), observed_<property><suffix>
    (observed_width_m), or a bare 'observed' when it is the only one.
    """
    if "observed" + suffix in e:
        return e["observed" + suffix]
    prop = c.get("property")
    if prop and f"observed_{prop}{suffix}" in e:
        return e[f"observed_{prop}{suffix}"]
    candidates = [k for k in e if k.startswith("observed") and k.endswith(suffix)]
    if len(candidates) == 1:
        return e[candidates[0]]
    return None


def find_conflicts(vault: Vault, index: DependencyIndex, project: str) -> list[dict[str, Any]]:
    """Deterministic open conflicts within one project."""
    conflicts: list[dict[str, Any]] = []
    records = sorted((r for r in vault.records.values() if r.project == project), key=lambda r: r.id)

    # 1. Evidence that disagrees with a designer-confirmed constraint.
    for rec in records:
        if rec.kind != "decision" or rec.meta.get("direction_tier") != CONFIRMED:
            continue
        for c in _constraints(rec.meta):
            for key, required in c.items():
                if not key.startswith("required") or _num(required) is None:
                    continue
                suffix = key[len("required") :]
                for e in _evidence(rec.meta):
                    observed = _observed_for(e, c, suffix)
                    if _num(observed) is None:
                        continue
                    if abs(float(observed) - float(required)) > 1e-9:
                        eid = str(e.get("id") or e.get("file") or "?")
                        conflicts.append(
                            {
                                "type": "evidence_mismatch",
                                "ids": [rec.id, eid],
                                "text": (
                                    f"evidence_mismatch: {rec.id} confirmed {_constraint_text(c)}; "
                                    f"{eid} observed {_fmt_value(observed)}{suffix.replace('_', ' ')}"
                                ),
                            }
                        )

    # 2. Two current confirmed decisions on the same element and property with different values.
    groups: dict[tuple[str, str], list[tuple[str, float]]] = {}
    for rec in records:
        if rec.kind != "decision" or rec.meta.get("direction_tier") != CONFIRMED:
            continue
        for c in _constraints(rec.meta):
            for key, required in c.items():
                if key.startswith("required") and _num(required) is not None:
                    k = (str(c.get("element")), str(c.get("property")) + key[len("required") :])
                    groups.setdefault(k, []).append((rec.id, float(required)))
    for (element, prop), entries in sorted(groups.items()):
        if len(entries) > 1 and len({v for _, v in entries}) > 1:
            ids = sorted({rid for rid, _ in entries})
            detail = ", ".join(f"{rid}={_fmt_value(v)}" for rid, v in entries)
            conflicts.append(
                {
                    "type": "confirmed_decisions_disagree",
                    "ids": ids,
                    "text": f"confirmed_decisions_disagree: {element} {prop}: {detail}",
                }
            )

    # 3. Derived records that are stale or unverifiable.
    for f in index.check_all(project):
        if f.status != FRESH:
            conflicts.append(
                {
                    "type": f"{f.kind}_{f.status}",
                    "ids": [f.id] + [d.ref for d in f.dependencies if d.status != FRESH],
                    "text": f"{f.kind}_{f.status}: {f.id} ({'; '.join(f.reasons)})",
                }
            )
    return conflicts


def build_context(
    vault: Vault,
    project: str,
    budget: int | None = None,
    focus: str | None = None,
    include_superseded: bool = False,
) -> dict[str, Any]:
    if project not in vault.projects():
        raise VaultError(
            f"unknown project {project!r}; known projects: {', '.join(vault.projects()) or '(none)'}"
        )
    if budget is not None and budget < 0:
        raise VaultError("--budget must be zero or greater")
    index = DependencyIndex(vault)
    records = sorted((r for r in vault.records.values() if r.project == project), key=lambda r: r.id)
    decisions = [r for r in records if r.kind == "decision"]

    if focus is not None:
        frec = vault.records.get(focus)
        if frec is None:
            raise VaultError(f"unknown focus record {focus!r}")
        if frec.project != project:
            raise VaultError(f"focus record {focus} belongs to project {frec.project}, not {project}")

    current = [r for r in decisions if r.meta.get("direction_tier") != SUPERSEDED]
    superseded = [r for r in decisions if r.meta.get("direction_tier") == SUPERSEDED]

    def tier_rank(r: Record) -> int:
        t = str(r.meta.get("direction_tier"))
        return {"USER_CONFIRMED": 0, "SOURCE_VERIFIED": 1, "AI_INFERENCE": 2, "UNVERIFIED": 3}.get(t, 4)

    current.sort(key=lambda r: (0 if r.id == focus else 1, tier_rank(r), r.id))

    conflicts = find_conflicts(vault, index, project)
    derived = index.check_all(project)
    cursor = vault.ledger.head

    header = [
        f"# APS context: {project}",
        f"ledger_cursor: {cursor}",
        "Each decision lists direction_tier (design intent) and geometry_state (model/drawings) separately.",
    ]

    # Priority order: focus decision, open conflicts, current decisions
    # (confirmed first), derived-record status, superseded history (optional).
    items: list[dict[str, Any]] = []
    focus_items: list[dict[str, Any]] = []
    for c in conflicts:
        items.append(
            {"section": "open_conflicts", "id": "+".join(c["ids"]), "text": "- " + c["text"], "confirmed": False}
        )
    for r in current:
        target = focus_items if r.id == focus else items
        target.append(
            {
                "section": "decisions",
                "id": r.id,
                "text": _decision_line(r),
                "confirmed": r.meta.get("direction_tier") == CONFIRMED,
            }
        )
    for f in derived:
        deps = ", ".join(f"{d.ref}={d.status}" for d in f.dependencies) or "-"
        items.append(
            {
                "section": "derived",
                "id": f.id,
                "text": f"- {f.id} ({f.kind}) status={f.status}; depends on: {deps}",
                "confirmed": False,
            }
        )
    items = focus_items + items
    if include_superseded:
        for r in superseded:
            items.append({"section": "superseded", "id": r.id, "text": _decision_line(r), "confirmed": False})

    section_titles = {
        "open_conflicts": "## Open conflicts",
        "decisions": "## Current decisions",
        "derived": "## Derived records (handoffs, summaries)",
        "superseded": "## Superseded decisions (history only)",
    }

    def render(inc: list[dict[str, Any]], omit: list[dict[str, Any]]) -> str:
        lines = list(header)
        for section, title in section_titles.items():
            rows = [it["text"] for it in inc if it["section"] == section]
            if rows:
                lines.append("")
                lines.append(title)
                lines.extend(rows)
        if omit:
            lines.append("")
            lines.append(f"## Not included (budget): {len(omit)} item(s)")
            by_section: dict[str, list[str]] = {}
            for it in omit:
                by_section.setdefault(it["section"], []).append(it["id"])
            for section, sec_ids in by_section.items():
                lines.append(f"- {section}: {', '.join(sec_ids)}")
            omitted_confirmed = [it["id"] for it in omit if it["confirmed"]]
            if omitted_confirmed:
                lines.append(
                    "- WARNING: confirmed decision(s) omitted: "
                    + ", ".join(omitted_confirmed)
                    + ". Read them before relying on this pack."
                )
        return "\n".join(lines) + "\n"

    included: list[dict[str, Any]] = []
    omitted: list[dict[str, Any]] = []
    if budget is None:
        included = list(items)
    else:
        for i, it in enumerate(items):
            # Worst case for the notice: this item and everything after it omitted.
            rest = items[i:]
            if estimate_size(render(included + [it], rest[1:])) <= budget or (
                estimate_size(render(included + [it], [])) <= budget and i == len(items) - 1
            ):
                included.append(it)
        omitted = [it for it in items if not any(it is x for x in included)]
        # The notice lists omitted ids, so adding an item can change the notice
        # length. Re-check and drop from the end until the final text fits.
        while included and estimate_size(render(included, [it for it in items if not any(it is x for x in included)])) > budget:
            included.pop()
        omitted = [it for it in items if not any(it is x for x in included)]

    text = render(included, omitted)
    over_budget = budget is not None and estimate_size(text) > budget

    def sec_ids(section: str) -> list[str]:
        return [it["id"] for it in included if it["section"] == section]

    return {
        "project": project,
        "focus": focus,
        "ledger_cursor": cursor,
        "budget": budget,
        "budget_unit": "characters",
        "budget_used": estimate_size(text),
        "over_budget": over_budget,
        "dropped_count": len(omitted),
        "omitted": [{"section": it["section"], "id": it["id"]} for it in omitted],
        "omitted_confirmed_decisions": [it["id"] for it in omitted if it["confirmed"]],
        "included": {
            "decisions": sec_ids("decisions"),
            "open_conflicts": sec_ids("open_conflicts"),
            "derived": sec_ids("derived"),
            "superseded": sec_ids("superseded"),
        },
        "counts": {
            "current_decisions": len(current),
            "confirmed_decisions": sum(1 for r in current if r.meta.get("direction_tier") == CONFIRMED),
            "open_conflicts": len(conflicts),
            "derived_records": len(derived),
            "derived_stale": sum(1 for f in derived if f.status == STALE),
            "derived_unverifiable": sum(1 for f in derived if f.status == UNVERIFIABLE),
            "superseded_decisions": len(superseded),
        },
        "vault_problems": list(vault.problems),
        "text": text,
    }


def build_delta(
    vault: Vault,
    cursor: int,
    project: str | None = None,
    budget: int | None = None,
    limit: int | None = None,
) -> dict[str, Any]:
    """Events after cursor.

    The cursor is a ledger seq. Events of other projects are skipped when a
    project filter is given, but the cursor still advances past them. When a
    budget or limit stops delivery, next_cursor is the seq of the last
    delivered (or skipped) event, so nothing is lost on the next call.
    """
    if cursor < 0:
        raise VaultError("--cursor must be zero or greater")
    if budget is not None and budget < 0:
        raise VaultError("--budget must be zero or greater")
    if limit is not None and limit < 1:
        raise VaultError("--limit must be at least 1")
    head = vault.ledger.head
    if cursor > head:
        raise VaultError(f"--cursor {cursor} is ahead of the ledger head {head}")

    index = DependencyIndex(vault)
    delivered: list[dict[str, Any]] = []
    lines: list[str] = []
    next_cursor = cursor
    has_more = False
    skipped_other_projects = 0

    def event_line(ev: dict[str, Any]) -> str:
        bits = [f"- seq {ev['seq']}", str(ev.get("type", "event"))]
        if ev.get("project"):
            bits.append(str(ev["project"]))
        if ev.get("record_id"):
            bits.append(str(ev["record_id"]))
        if ev.get("summary"):
            bits.append(str(ev["summary"]))
        line = " | ".join(bits)
        rid = ev.get("record_id")
        if rid and str(rid) in vault.records:
            f = index.freshness(str(rid))
            if f is not None:
                line += f" | current status={f.status}"
        return line

    header = f"# APS delta since seq {cursor}" + (f" ({project})" if project else "")

    def render(next_c: int, more: bool) -> str:
        out = [header + f" | next_cursor: {next_c}" + (" | has_more: true" if more else "")]
        out.extend(lines or ["(no new events)"])
        return "\n".join(out) + "\n"

    for ev in vault.ledger.events:
        seq = int(ev["seq"])
        if seq <= cursor:
            continue
        if project is not None and ev.get("project") not in (None, project):
            skipped_other_projects += 1
            next_cursor = seq
            continue
        if limit is not None and len(delivered) >= limit:
            has_more = True
            break
        line = event_line(ev)
        if budget is not None and lines:
            lines.append(line)
            too_big = estimate_size(render(seq, True)) > budget
            lines.pop()
            if too_big:
                has_more = True
                break
        delivered.append(ev)
        lines.append(line)
        next_cursor = seq

    if not has_more:
        next_cursor = head

    text = render(next_cursor, has_more)
    return {
        "cursor": cursor,
        "next_cursor": next_cursor,
        "ledger_head": head,
        "has_more": has_more,
        "project": project,
        "event_count": len(delivered),
        "skipped_other_projects": skipped_other_projects,
        "events": delivered,
        "budget": budget,
        "budget_unit": "characters",
        "budget_used": estimate_size(text),
        "over_budget": budget is not None and estimate_size(text) > budget,
        "text": text,
    }
