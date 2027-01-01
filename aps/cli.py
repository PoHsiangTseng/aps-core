#!/usr/bin/env python3
"""APS memory CLI.

  python -m aps check   --vault VAULT [--project P] [--json]
  python -m aps impact  TARGET --vault VAULT [--json]
  python -m aps context --vault VAULT --project P [--budget N] [--focus ID] [--include-superseded] [--json]
  python -m aps delta   --vault VAULT --cursor N [--project P] [--budget N] [--limit N] [--json]
  python -m aps hash    PATH [PATH ...]

Exit codes: 0 ok; 1 'check' found stale or unverifiable derived records;
2 usage or vault error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .context import build_context, build_delta
from .dependencies import FRESH, DependencyIndex
from .vault import VaultError, load_vault, sha256_file


def _print_json(data: Any) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def cmd_check(args: argparse.Namespace) -> int:
    vault = load_vault(args.vault)
    index = DependencyIndex(vault)
    results = index.check_all(args.project)
    bad = [r for r in results if r.status != FRESH]
    if args.json:
        _print_json(
            {
                "vault": str(vault.root),
                "project": args.project,
                "derived_records": len(results),
                "not_fresh": len(bad),
                "results": [r.to_dict() for r in results],
                "vault_problems": vault.problems,
            }
        )
    else:
        for r in results:
            reasons = f" ({'; '.join(r.reasons)})" if r.reasons else ""
            print(f"{r.status:13} {r.id} [{r.kind}, {r.project}]{reasons}")
        print(f"{len(results)} derived record(s), {len(bad)} stale or unverifiable")
        for p in vault.problems:
            print(f"problem: {p}", file=sys.stderr)
    return 1 if bad or vault.problems else 0


def cmd_impact(args: argparse.Namespace) -> int:
    vault = load_vault(args.vault)
    result = DependencyIndex(vault).impact(args.target)
    if args.json:
        _print_json(result)
    else:
        if result["type"] == "unknown":
            print(f"{args.target}: not a record id or file in this vault")
        for r in result["affected"]:
            via = f" via {r['via']}" if r["via"] else ""
            print(f"{r['id']} [{r['kind']}, {r['project']}] depth={r['depth']}{via} status={r['status']}")
        print(f"{result['affected_count']} derived record(s) depend on {args.target}")
    return 0


def cmd_context(args: argparse.Namespace) -> int:
    vault = load_vault(args.vault)
    pack = build_context(
        vault,
        args.project,
        budget=args.budget,
        focus=args.focus,
        include_superseded=args.include_superseded,
    )
    if args.json:
        _print_json(pack)
    else:
        sys.stdout.write(pack["text"])
    return 0


def cmd_delta(args: argparse.Namespace) -> int:
    vault = load_vault(args.vault)
    result = build_delta(vault, args.cursor, project=args.project, budget=args.budget, limit=args.limit)
    if args.json:
        _print_json(result)
    else:
        sys.stdout.write(result["text"])
    return 0


def cmd_hash(args: argparse.Namespace) -> int:
    for p in args.paths:
        path = Path(p)
        if not path.is_file():
            print(f"not a file: {p}", file=sys.stderr)
            return 2
        print(f"{sha256_file(path)}  {path.as_posix()}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aps", description="APS memory tools (standard library only).")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_vault(p: argparse.ArgumentParser) -> None:
        p.add_argument("--vault", required=True, help="vault directory")
        p.add_argument("--json", action="store_true", help="print JSON instead of text")

    p = sub.add_parser("check", help="check freshness of derived records (handoffs, summaries)")
    add_vault(p)
    p.add_argument("--project", help="only derived records of this project")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("impact", help="list derived records that depend on a record id or file")
    p.add_argument("target", help="record id or vault-relative file path")
    add_vault(p)
    p.set_defaults(func=cmd_impact)

    p = sub.add_parser("context", help="build a session context pack for one project")
    add_vault(p)
    p.add_argument("--project", required=True)
    p.add_argument("--budget", type=int, help="maximum characters of rendered text")
    p.add_argument("--focus", help="record id to list first")
    p.add_argument("--include-superseded", action="store_true", help="also list superseded decisions")
    p.set_defaults(func=cmd_context)

    p = sub.add_parser("delta", help="list ledger events after a cursor")
    add_vault(p)
    p.add_argument("--cursor", type=int, required=True, help="last seen ledger seq (0 = from the start)")
    p.add_argument("--project", help="only events of this project (events without a project are kept)")
    p.add_argument("--budget", type=int, help="maximum characters of rendered text")
    p.add_argument("--limit", type=int, help="maximum number of events")
    p.set_defaults(func=cmd_delta)

    p = sub.add_parser("hash", help="print the SHA-256 used by derived_from (text files normalized)")
    p.add_argument("paths", nargs="+")
    p.set_defaults(func=cmd_hash)
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except VaultError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
