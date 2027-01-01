"""Load an APS vault: Markdown records with frontmatter and a JSON event ledger.

Vault layout (paths are always handled with pathlib)::

    <vault>/
      records/**/*.md      decision cards, evidence, notes, handoffs, summaries
      ledger/events.jsonl  append-only event ledger with a monotonic `seq`

Only a small, documented subset of YAML frontmatter is parsed (see
parse_frontmatter), so no third-party YAML library is needed.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

TEXT_SUFFIXES = {".md", ".markdown", ".txt", ".json", ".jsonl", ".csv", ".svg", ".dxf"}
DERIVED_KINDS = {"handoff", "summary"}
LEDGER_RELPATH = Path("ledger") / "events.jsonl"


class VaultError(Exception):
    """Raised when the vault or one of its files cannot be read as expected."""


# --------------------------------------------------------------------------
# Frontmatter
# --------------------------------------------------------------------------

_INT_RE = re.compile(r"^-?\d+$")
_FLOAT_RE = re.compile(r"^-?\d+\.\d+$")


def _strip_comment(value: str) -> str:
    """Remove a trailing ' # comment' outside quotes."""
    quote = None
    for i, ch in enumerate(value):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#" and (i == 0 or value[i - 1] in " \t"):
            return value[:i].rstrip()
    return value.rstrip()


def _scalar(raw: str) -> Any:
    value = _strip_comment(raw).strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        if not inner:
            return []
        return [_scalar(part) for part in inner.split(",")]
    low = value.lower()
    if low in ("null", "~", ""):
        return None
    if low == "true":
        return True
    if low == "false":
        return False
    if _INT_RE.match(value):
        return int(value)
    if _FLOAT_RE.match(value):
        return float(value)
    return value


def _split_kv(text: str) -> tuple[str, str | None]:
    """Split 'key: value'; the value is None when the key opens a block."""
    quote = None
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == ":" and (i + 1 == len(text) or text[i + 1] in " \t"):
            key = text[:i].strip()
            rest = text[i + 1 :].strip()
            return key, (rest if rest else None)
    return text.strip(), None


def _is_item(content: str) -> bool:
    return content == "-" or content.startswith("- ")


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """Parse leading '---' frontmatter.

    Supported: 'key: value' scalars, inline lists '[a, b]', block lists of
    scalars, block lists of mappings ('- id: X' followed by indented
    'key: value' lines), and nested mappings. Returns the mapping and the
    body. A file without frontmatter returns {}.
    """
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, text
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() in ("---", "..."):
            end = i
            break
    if end is None:
        raise VaultError("frontmatter starts with '---' but is never closed")
    body = "\n".join(lines[end + 1 :])
    raw: list[tuple[int, str, int]] = []
    for n, line in enumerate(lines[1:end], start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if "\t" in line[: len(line) - len(line.lstrip())]:
            raise VaultError(f"frontmatter line {n}: tabs are not allowed for indentation")
        raw.append((len(line) - len(line.lstrip(" ")), line.strip(), n))

    def parse_block(pos: int, indent: int) -> tuple[Any, int]:
        if _is_item(raw[pos][1]):
            return parse_list(pos, indent)
        return parse_map(pos, indent)

    def parse_list(pos: int, indent: int) -> tuple[list[Any], int]:
        items: list[Any] = []
        while pos < len(raw) and raw[pos][0] == indent and _is_item(raw[pos][1]):
            _, content, n = raw[pos]
            rest = content[1:].strip()
            pos += 1
            if not rest:
                raise VaultError(f"frontmatter line {n}: empty list item")
            key, value = _split_kv(rest)
            mapping_item = (
                not rest.startswith(("\"", "'", "["))
                and ":" in rest
                and bool(key)
                and " " not in key
            )
            if not mapping_item:
                items.append(_scalar(rest))
                continue
            item: dict[str, Any] = {}
            if value is not None:
                item[key] = _scalar(value)
            elif pos < len(raw) and raw[pos][0] > indent and not _is_item(raw[pos][1]):
                item[key], pos = parse_block(pos, raw[pos][0])
            else:
                item[key] = None
            # Continuation lines of this mapping item are indented deeper than the dash.
            while pos < len(raw) and raw[pos][0] > indent and not _is_item(raw[pos][1]):
                k2, v2 = _split_kv(raw[pos][1])
                if v2 is None and pos + 1 < len(raw) and raw[pos + 1][0] > raw[pos][0]:
                    item[k2], pos = parse_block(pos + 1, raw[pos + 1][0])
                else:
                    item[k2] = _scalar(v2) if v2 is not None else None
                    pos += 1
            items.append(item)
        return items, pos

    def parse_map(pos: int, indent: int) -> tuple[dict[str, Any], int]:
        out: dict[str, Any] = {}
        while pos < len(raw) and raw[pos][0] == indent and not _is_item(raw[pos][1]):
            _, content, n = raw[pos]
            key, value = _split_kv(content)
            if not key:
                raise VaultError(f"frontmatter line {n}: missing key")
            pos += 1
            if value is not None:
                out[key] = _scalar(value)
            elif pos < len(raw) and (raw[pos][0] > indent or (raw[pos][0] == indent and _is_item(raw[pos][1]))):
                out[key], pos = parse_block(pos, raw[pos][0])
            else:
                out[key] = None
        return out, pos

    if not raw:
        return {}, body
    data, pos = parse_map(0, raw[0][0])
    if pos != len(raw):
        raise VaultError(f"frontmatter line {raw[pos][2]}: unexpected indentation")
    return data, body


# --------------------------------------------------------------------------
# Hashing
# --------------------------------------------------------------------------

def sha256_bytes(data: bytes, text: bool) -> str:
    """SHA-256 hex digest. Text is normalized (UTF-8 BOM removed, CRLF/CR -> LF)
    so a Windows checkout hashes the same as a Unix checkout."""
    if text:
        if data.startswith(b"\xef\xbb\xbf"):
            data = data[3:]
        data = data.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes(), path.suffix.lower() in TEXT_SUFFIXES)


def normalize_hash(value: Any) -> str | None:
    """Accept '<hex>' or 'sha256:<hex>'; return lowercase hex or None."""
    if not isinstance(value, str):
        return None
    v = value.strip().lower()
    if v.startswith("sha256:"):
        v = v[len("sha256:") :]
    if len(v) == 64 and all(c in "0123456789abcdef" for c in v):
        return v
    return None


# --------------------------------------------------------------------------
# Records and ledger
# --------------------------------------------------------------------------

@dataclass
class Record:
    id: str
    path: Path  # absolute
    relpath: str  # POSIX path relative to the vault root
    meta: dict[str, Any]
    body: str
    sha256: str

    @property
    def project(self) -> str | None:
        p = self.meta.get("project")
        return str(p) if p is not None else None

    @property
    def kind(self) -> str:
        k = self.meta.get("kind")
        if k:
            return str(k)
        if "-DEC-" in self.id:
            return "decision"
        return "record"

    @property
    def is_derived(self) -> bool:
        return "derived_from" in self.meta or self.kind in DERIVED_KINDS


@dataclass
class Ledger:
    path: Path
    events: list[dict[str, Any]] = field(default_factory=list)
    sha256: str | None = None

    @property
    def head(self) -> int:
        return int(self.events[-1]["seq"]) if self.events else 0


@dataclass
class Vault:
    root: Path
    records: dict[str, Record]
    files: dict[str, str]  # POSIX relpath -> sha256
    ledger: Ledger
    problems: list[str] = field(default_factory=list)

    def projects(self) -> list[str]:
        return sorted({r.project for r in self.records.values() if r.project})


def _rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def load_ledger(root: Path) -> Ledger:
    path = root / LEDGER_RELPATH
    if not path.exists():
        return Ledger(path=path)
    data = path.read_bytes()
    ledger = Ledger(path=path, sha256=sha256_bytes(data, text=True))
    text = data.decode("utf-8-sig").replace("\r\n", "\n")
    last = 0
    for n, line in enumerate(text.split("\n"), start=1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError as exc:
            raise VaultError(f"{LEDGER_RELPATH.as_posix()} line {n}: invalid JSON ({exc.msg})") from exc
        if not isinstance(event, dict):
            raise VaultError(f"{LEDGER_RELPATH.as_posix()} line {n}: event must be a JSON object")
        seq = event.get("seq")
        if not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
            raise VaultError(f"{LEDGER_RELPATH.as_posix()} line {n}: 'seq' must be a positive integer")
        if seq <= last:
            raise VaultError(
                f"{LEDGER_RELPATH.as_posix()} line {n}: 'seq' {seq} is not greater than the previous seq {last}"
            )
        last = seq
        ledger.events.append(event)
    return ledger


def load_vault(root: str | Path) -> Vault:
    root = Path(root).resolve()
    if not root.is_dir():
        raise VaultError(f"vault not found: {root}")
    records: dict[str, Record] = {}
    files: dict[str, str] = {}
    problems: list[str] = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        rel = _rel(root, path)
        if rel.startswith(".git/") or "/__pycache__/" in f"/{rel}":
            continue
        files[rel] = sha256_file(path)
        if path.suffix.lower() != ".md" or rel == "README.md":
            continue
        text = path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        try:
            meta, body = parse_frontmatter(text)
        except VaultError as exc:
            problems.append(f"{rel}: {exc}")
            continue
        rid = meta.get("id")
        if not rid:
            continue
        rid = str(rid)
        if rid in records:
            problems.append(f"{rel}: duplicate id {rid} (also in {records[rid].relpath})")
            continue
        records[rid] = Record(id=rid, path=path, relpath=rel, meta=meta, body=body, sha256=files[rel])
    return Vault(root=root, records=records, files=files, ledger=load_ledger(root), problems=problems)
