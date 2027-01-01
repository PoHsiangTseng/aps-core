"""Derived-content freshness checks and reverse dependency lookup.

A derived record (handoff ticket, project summary, ...) lists what it was
written from::

    derived_from:
      - id: SYN-DEC-A04
        sha256: <hash of that record's file when the derived record was written>
      - file: evidence/SYN-HOUSING-A/gallery-plan.txt
        sha256: <hash of that file>

On every read the recorded hashes are compared with the current files:

- fresh: every dependency exists and its hash matches.
- stale: at least one dependency changed, disappeared, or a derived record
  that this one depends on is itself stale or unverifiable.
- unverifiable: freshness cannot be established (no derived_from, a missing
  or malformed hash, an unsafe path, or a dependency cycle).

Checks never modify files. A stale record is reported, not rewritten.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

from .vault import Vault, normalize_hash

FRESH = "fresh"
STALE = "stale"
UNVERIFIABLE = "unverifiable"


@dataclass
class Dependency:
    kind: str  # "id" or "file"
    ref: str  # record id or vault-relative POSIX path
    recorded: str | None
    current: str | None
    status: str
    reason: str | None = None
    project: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "ref": self.ref,
            "status": self.status,
            "reason": self.reason,
            "recorded_sha256": self.recorded,
            "current_sha256": self.current,
            "project": self.project,
        }


@dataclass
class Freshness:
    id: str
    kind: str
    project: str | None
    path: str
    status: str
    reasons: list[str] = field(default_factory=list)
    dependencies: list[Dependency] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "project": self.project,
            "path": self.path,
            "status": self.status,
            "reasons": self.reasons,
            "dependencies": [d.to_dict() for d in self.dependencies],
        }


def safe_relpath(value: Any) -> str | None:
    """Return a normalized vault-relative POSIX path, or None if unsafe."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip().replace("\\", "/")
    p = PurePosixPath(text)
    if p.is_absolute() or (len(text) >= 2 and text[1] == ":"):
        return None
    parts = [part for part in p.parts if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        return None
    return "/".join(parts)


def dependency_refs(meta: dict[str, Any]) -> list[tuple[str, str, Any]]:
    """List (kind, ref, recorded_hash) declared in derived_from."""
    raw = meta.get("derived_from")
    if raw is None:
        return []
    if not isinstance(raw, list):
        return [("invalid", "derived_from", None)]
    refs: list[tuple[str, str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            refs.append(("invalid", str(item), None))
        elif item.get("id") is not None:
            refs.append(("id", str(item["id"]), item.get("sha256")))
        elif item.get("file") is not None:
            refs.append(("file", str(item["file"]), item.get("sha256")))
        else:
            refs.append(("invalid", str(item), item.get("sha256")))
    return refs


class DependencyIndex:
    """Freshness of every derived record, plus reverse lookup."""

    def __init__(self, vault: Vault) -> None:
        self.vault = vault
        self._cache: dict[str, Freshness] = {}
        self._reverse: dict[tuple[str, str], set[str]] = {}
        for rec in vault.records.values():
            if not rec.is_derived:
                continue
            for kind, ref, _ in dependency_refs(rec.meta):
                if kind == "file":
                    ref = safe_relpath(ref) or ref
                self._reverse.setdefault((kind, ref), set()).add(rec.id)

    # -- freshness ---------------------------------------------------------

    def freshness(self, rid: str) -> Freshness | None:
        rec = self.vault.records.get(rid)
        if rec is None or not rec.is_derived:
            return None
        return self._evaluate(rid, [])

    def _evaluate(self, rid: str, stack: list[str]) -> Freshness:
        if rid in self._cache:
            return self._cache[rid]
        rec = self.vault.records[rid]
        result = Freshness(id=rid, kind=rec.kind, project=rec.project, path=rec.relpath, status=FRESH)
        if "derived_from" not in rec.meta:
            result.status = UNVERIFIABLE
            result.reasons.append("no_derived_from")
            self._cache[rid] = result
            return result
        refs = dependency_refs(rec.meta)
        if not refs:
            result.status = UNVERIFIABLE
            result.reasons.append("empty_derived_from")
            self._cache[rid] = result
            return result

        for kind, ref, recorded_raw in refs:
            result.dependencies.append(self._check_one(kind, ref, recorded_raw, stack + [rid]))

        statuses = {d.status for d in result.dependencies}
        if STALE in statuses:
            result.status = STALE
        elif UNVERIFIABLE in statuses:
            result.status = UNVERIFIABLE
        for d in result.dependencies:
            if d.reason and d.status != FRESH:
                label = f"{d.reason}:{d.ref}"
                if label not in result.reasons:
                    result.reasons.append(label)
        # Do not cache results that depend on the traversal stack (cycles).
        if not any(d.reason == "dependency_cycle" for d in result.dependencies):
            self._cache[rid] = result
        return result

    def _check_one(self, kind: str, ref: str, recorded_raw: Any, stack: list[str]) -> Dependency:
        recorded = normalize_hash(recorded_raw)
        if kind == "invalid":
            return Dependency(kind, ref, recorded, None, UNVERIFIABLE, "invalid_dependency_entry")

        if kind == "file":
            safe = safe_relpath(ref)
            if safe is None:
                return Dependency(kind, ref, recorded, None, UNVERIFIABLE, "unsafe_path")
            current = self.vault.files.get(safe)
            if current is None:
                return Dependency(kind, safe, recorded, None, STALE, "file_missing")
            if recorded is None:
                return Dependency(kind, safe, None, current, UNVERIFIABLE, "missing_or_invalid_hash")
            if recorded != current:
                return Dependency(kind, safe, recorded, current, STALE, "hash_mismatch")
            return Dependency(kind, safe, recorded, current, FRESH)

        target = self.vault.records.get(ref)
        if target is None:
            return Dependency(kind, ref, recorded, None, STALE, "record_missing")
        dep = Dependency(kind, ref, recorded, target.sha256, FRESH, None, target.project)
        if recorded is None:
            dep.status, dep.reason = UNVERIFIABLE, "missing_or_invalid_hash"
            return dep
        if recorded != target.sha256:
            dep.status, dep.reason = STALE, "hash_mismatch"
            return dep
        # The dependency is unchanged; if it is itself derived, its own inputs matter.
        if target.is_derived:
            if ref in stack:
                dep.status, dep.reason = UNVERIFIABLE, "dependency_cycle"
                return dep
            sub = self._evaluate(ref, stack)
            if sub.status == STALE:
                dep.status, dep.reason = STALE, "dependency_stale"
            elif sub.status == UNVERIFIABLE:
                dep.status, dep.reason = UNVERIFIABLE, "dependency_unverifiable"
        return dep

    def check_all(self, project: str | None = None) -> list[Freshness]:
        out = []
        for rid in sorted(self.vault.records):
            rec = self.vault.records[rid]
            if not rec.is_derived:
                continue
            if project is not None and rec.project != project:
                continue
            f = self.freshness(rid)
            if f is not None:
                out.append(f)
        return out

    # -- reverse lookup ----------------------------------------------------

    def impact(self, target: str) -> dict[str, Any]:
        """Derived records that depend on target (a record id or a vault path)."""
        vault = self.vault
        keys: list[tuple[str, str]] = []
        resolved: dict[str, Any] = {"query": target}
        if target in vault.records:
            rec = vault.records[target]
            keys.append(("id", target))
            keys.append(("file", rec.relpath))
            resolved.update({"type": "record", "id": target, "path": rec.relpath, "project": rec.project})
        else:
            safe = safe_relpath(target)
            if safe is not None and safe in vault.files:
                keys.append(("file", safe))
                resolved.update({"type": "file", "path": safe})
                for rec in vault.records.values():
                    if rec.relpath == safe:
                        keys.append(("id", rec.id))
                        resolved.update({"type": "record", "id": rec.id, "project": rec.project})
            else:
                resolved.update({"type": "unknown"})

        direct: set[str] = set()
        for key in keys:
            direct |= self._reverse.get(key, set())

        results: list[dict[str, Any]] = []
        seen: set[str] = set()
        queue: list[tuple[str, int, str | None]] = [(rid, 1, None) for rid in sorted(direct)]
        while queue:
            rid, depth, via = queue.pop(0)
            if rid in seen:
                continue
            seen.add(rid)
            rec = vault.records[rid]
            f = self.freshness(rid)
            results.append(
                {
                    "id": rid,
                    "kind": rec.kind,
                    "project": rec.project,
                    "path": rec.relpath,
                    "depth": depth,
                    "via": via,
                    "status": f.status if f else UNVERIFIABLE,
                }
            )
            for key in (("id", rid), ("file", rec.relpath)):
                for child in sorted(self._reverse.get(key, set())):
                    if child not in seen:
                        queue.append((child, depth + 1, rid))
        results.sort(key=lambda r: (r["depth"], r["id"]))
        resolved["affected"] = results
        resolved["affected_count"] = len(results)
        return resolved
