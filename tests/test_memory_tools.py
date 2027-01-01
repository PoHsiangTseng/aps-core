#!/usr/bin/env python3
"""Tests for the APS memory tools (aps/). Standard library only."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aps.context import build_context, build_delta  # noqa: E402
from aps.dependencies import DependencyIndex  # noqa: E402
from aps.vault import VaultError, load_vault, parse_frontmatter, sha256_file  # noqa: E402

VAULT = ROOT / "examples" / "synthetic-vault"


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "aps", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class VaultCopyMixin:
    def setUp(self) -> None:  # type: ignore[override]
        self._tmp = tempfile.TemporaryDirectory()
        self.vault_dir = Path(self._tmp.name) / "vault"
        shutil.copytree(VAULT, self.vault_dir)

    def tearDown(self) -> None:  # type: ignore[override]
        self._tmp.cleanup()

    def status(self, rid: str) -> str:
        f = DependencyIndex(load_vault(self.vault_dir)).freshness(rid)
        assert f is not None
        return f.status

    def append(self, rel: str, text: str) -> None:
        p = self.vault_dir / rel
        p.write_text(p.read_text(encoding="utf-8") + text, encoding="utf-8", newline="\n")


class FrontmatterTests(unittest.TestCase):
    def test_readme_style_card(self) -> None:
        meta, body = parse_frontmatter(
            "---\nid: SYN-DEC-002\nconstraint:\n  element: external_corridor\n  required_m: 1.80\n"
            "evidence:\n  - file: synthetic/plans/level-02-plan.dxf\n    revision: r02\n"
            "    observed_width_m: 1.20\nsupersedes: null\ntags: [a, b]\n---\n\n# Body\n"
        )
        self.assertEqual(meta["id"], "SYN-DEC-002")
        self.assertEqual(meta["constraint"], {"element": "external_corridor", "required_m": 1.8})
        self.assertEqual(meta["evidence"][0]["revision"], "r02")
        self.assertEqual(meta["evidence"][0]["observed_width_m"], 1.2)
        self.assertIsNone(meta["supersedes"])
        self.assertEqual(meta["tags"], ["a", "b"])
        self.assertIn("# Body", body)

    def test_derived_from_list(self) -> None:
        meta, _ = parse_frontmatter(
            "---\nid: X\nderived_from:\n  - id: A\n    sha256: abc\n  - file: e/f.txt\n    sha256: def\n---\n"
        )
        self.assertEqual(meta["derived_from"], [{"id": "A", "sha256": "abc"}, {"file": "e/f.txt", "sha256": "def"}])


class FreshnessTests(VaultCopyMixin, unittest.TestCase):
    def test_demo_vault_statuses(self) -> None:
        self.assertEqual(self.status("SYN-HO-A07"), "stale")  # PILOT-06 style stale handoff
        self.assertEqual(self.status("SYN-HO-A08"), "fresh")
        self.assertEqual(self.status("SYN-SUM-A01"), "stale")  # depends on the stale handoff
        self.assertEqual(self.status("SYN-HO-B01"), "unverifiable")  # no derived_from
        self.assertEqual(self.status("SYN-SUM-C01"), "fresh")

    def test_stale_reason_names_changed_dependency(self) -> None:
        f = DependencyIndex(load_vault(self.vault_dir)).freshness("SYN-HO-A07")
        assert f is not None
        self.assertEqual(f.reasons, ["hash_mismatch:SYN-DEC-A04"])

    def test_editing_dependency_marks_dependents_stale(self) -> None:
        self.assertEqual(self.status("SYN-HO-A08"), "fresh")
        self.append("records/SYN-HOUSING-A/SYN-DEC-A01.md", "\nA later edit.\n")
        self.assertEqual(self.status("SYN-HO-A08"), "stale")

    def test_editing_evidence_file_marks_handoff_stale(self) -> None:
        self.append("evidence/SYN-HOUSING-A/level-02-plan.txt", "extra line\n")
        self.assertEqual(self.status("SYN-HO-A08"), "stale")

    def test_crlf_checkout_does_not_change_text_hashes(self) -> None:
        for p in self.vault_dir.rglob("*"):
            if p.is_file() and p.suffix in (".md", ".txt", ".jsonl"):
                data = p.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
                p.write_bytes(data)
        self.assertEqual(self.status("SYN-HO-A08"), "fresh")
        self.assertEqual(self.status("SYN-SUM-C01"), "fresh")

    def test_missing_dependency_is_stale(self) -> None:
        (self.vault_dir / "records/SYN-HOUSING-A/SYN-DEC-A01.md").unlink()
        f = DependencyIndex(load_vault(self.vault_dir)).freshness("SYN-HO-A08")
        assert f is not None
        self.assertEqual(f.status, "stale")
        self.assertIn("record_missing:SYN-DEC-A01", f.reasons)

    def test_missing_hash_is_unverifiable(self) -> None:
        p = self.vault_dir / "records/SYN-PAVILION-C/SYN-SUM-C01.md"
        lines = [ln for ln in p.read_text(encoding="utf-8").split("\n") if not ln.strip().startswith("sha256:")]
        p.write_text("\n".join(lines), encoding="utf-8", newline="\n")
        self.assertEqual(self.status("SYN-SUM-C01"), "unverifiable")

    def test_unsafe_path_is_unverifiable(self) -> None:
        p = self.vault_dir / "records/SYN-PAVILION-C/SYN-SUM-C01.md"
        text = p.read_text(encoding="utf-8").replace("  - id: SYN-DEC-C02", "  - file: ../outside.txt")
        p.write_text(text, encoding="utf-8", newline="\n")
        f = DependencyIndex(load_vault(self.vault_dir)).freshness("SYN-SUM-C01")
        assert f is not None
        self.assertEqual(f.status, "unverifiable")
        self.assertTrue(any(r.startswith("unsafe_path") for r in f.reasons))

    def test_dependency_cycle_is_unverifiable(self) -> None:
        # Content hashes cannot match around a cycle, so simulate the cycle at
        # the index level: each summary lists the other, and the recorded hash
        # is replaced by the current one before evaluation.
        base = self.vault_dir / "records/SYN-PAVILION-C"
        (base / "SYN-SUM-C01.md").write_text(
            "---\nid: SYN-SUM-C01\nproject: SYN-PAVILION-C\nkind: summary\nderived_from:\n  - id: SYN-SUM-C02\n---\n",
            encoding="utf-8",
        )
        (base / "SYN-SUM-C02.md").write_text(
            "---\nid: SYN-SUM-C02\nproject: SYN-PAVILION-C\nkind: summary\nderived_from:\n  - id: SYN-SUM-C01\n---\n",
            encoding="utf-8",
        )
        vault = load_vault(self.vault_dir)
        for rid, dep in (("SYN-SUM-C01", "SYN-SUM-C02"), ("SYN-SUM-C02", "SYN-SUM-C01")):
            vault.records[rid].meta["derived_from"] = [{"id": dep, "sha256": vault.records[dep].sha256}]
        index = DependencyIndex(vault)
        for rid in ("SYN-SUM-C01", "SYN-SUM-C02"):
            f = index.freshness(rid)
            assert f is not None
            self.assertEqual(f.status, "unverifiable")
        reasons = []
        for rid in ("SYN-SUM-C01", "SYN-SUM-C02"):
            f = index.freshness(rid)
            assert f is not None
            reasons.extend(f.reasons)
        self.assertTrue(any("unverifiable" in r for r in reasons), reasons)

    def test_check_does_not_modify_files(self) -> None:
        before = {p: p.read_bytes() for p in self.vault_dir.rglob("*") if p.is_file()}
        run_cli("check", "--vault", str(self.vault_dir), "--json")
        after = {p: p.read_bytes() for p in self.vault_dir.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_cli_check_exit_code(self) -> None:
        res = run_cli("check", "--vault", str(self.vault_dir), "--json")
        self.assertEqual(res.returncode, 1, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["derived_records"], 5)
        self.assertEqual(data["not_fresh"], 3)
        res = run_cli("check", "--vault", str(self.vault_dir), "--project", "SYN-PAVILION-C")
        self.assertEqual(res.returncode, 0, res.stderr)


class ImpactTests(VaultCopyMixin, unittest.TestCase):
    def test_direct_and_transitive(self) -> None:
        res = DependencyIndex(load_vault(self.vault_dir)).impact("SYN-DEC-A04")
        got = [(r["id"], r["depth"]) for r in res["affected"]]
        self.assertEqual(got, [("SYN-HO-A07", 1), ("SYN-SUM-A01", 2)])
        self.assertEqual(res["affected"][1]["via"], "SYN-HO-A07")

    def test_file_path_lookup(self) -> None:
        res = DependencyIndex(load_vault(self.vault_dir)).impact("evidence/SYN-HOUSING-A/level-02-plan.txt")
        self.assertEqual([r["id"] for r in res["affected"]], ["SYN-HO-A08"])
        res = DependencyIndex(load_vault(self.vault_dir)).impact("evidence\\SYN-HOUSING-A\\level-02-plan.txt")
        self.assertEqual([r["id"] for r in res["affected"]], ["SYN-HO-A08"])

    def test_record_path_lookup(self) -> None:
        res = DependencyIndex(load_vault(self.vault_dir)).impact("records/SYN-HOUSING-A/SYN-DEC-A05.md")
        self.assertEqual([r["id"] for r in res["affected"]], ["SYN-SUM-A01"])

    def test_unknown_target(self) -> None:
        res = DependencyIndex(load_vault(self.vault_dir)).impact("SYN-DEC-NONE")
        self.assertEqual(res["type"], "unknown")
        self.assertEqual(res["affected_count"], 0)

    def test_cli_impact_json(self) -> None:
        res = run_cli("impact", "SYN-HO-A07", "--vault", str(self.vault_dir), "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual([r["id"] for r in json.loads(res.stdout)["affected"]], ["SYN-SUM-A01"])


class ContextTests(VaultCopyMixin, unittest.TestCase):
    def test_full_pack_contents(self) -> None:
        pack = build_context(load_vault(self.vault_dir), "SYN-HOUSING-A")
        text = pack["text"]
        self.assertEqual(pack["ledger_cursor"], 12)
        self.assertEqual(pack["dropped_count"], 0)
        self.assertIn("SYN-DEC-A04 | Gallery depth | direction_tier=USER_CONFIRMED | geometry_state=PARTIAL_IN_3DM", text)
        self.assertIn("evidence_mismatch: SYN-DEC-A01", text)
        self.assertIn("handoff_stale: SYN-HO-A07", text)
        self.assertIn("direction_tier=AI_INFERENCE", text)  # proposal stays visible as a proposal
        self.assertNotIn("SYN-DEC-B07", text)  # other projects are not mixed in

    def test_superseded_excluded_by_default(self) -> None:
        pack = build_context(load_vault(self.vault_dir), "SYN-PAVILION-C")
        self.assertNotIn("SYN-DEC-C01 |", pack["text"])
        self.assertIn("SYN-DEC-C02", pack["text"])
        pack = build_context(load_vault(self.vault_dir), "SYN-PAVILION-C", include_superseded=True)
        self.assertIn("SYN-DEC-C01 |", pack["text"])

    def test_budget_truncation_reports_omitted(self) -> None:
        full = build_context(load_vault(self.vault_dir), "SYN-HOUSING-A")
        total_items = sum(len(v) for v in full["included"].values())
        pack = build_context(load_vault(self.vault_dir), "SYN-HOUSING-A", budget=1100)
        self.assertLessEqual(pack["budget_used"], 1100)
        self.assertEqual(len(pack["text"]), pack["budget_used"])
        self.assertGreater(pack["dropped_count"], 0)
        self.assertEqual(pack["dropped_count"], len(pack["omitted"]))
        included = sum(len(v) for v in pack["included"].values())
        self.assertEqual(included + pack["dropped_count"], total_items)
        self.assertIn(f"Not included (budget): {pack['dropped_count']} item(s)", pack["text"])
        self.assertTrue(pack["omitted_confirmed_decisions"])
        self.assertIn("WARNING: confirmed decision(s) omitted", pack["text"])
        for oid in pack["omitted_confirmed_decisions"]:
            self.assertIn(oid, pack["text"])

    def test_conflicts_survive_small_budget(self) -> None:
        pack = build_context(load_vault(self.vault_dir), "SYN-HOUSING-A", budget=1100)
        self.assertIn("handoff_stale: SYN-HO-A07", pack["text"])

    def test_focus_is_packed_first(self) -> None:
        pack = build_context(load_vault(self.vault_dir), "SYN-HOUSING-A", budget=1000, focus="SYN-DEC-A05")
        self.assertIn("SYN-DEC-A05", pack["included"]["decisions"])

    def test_budget_sweep_never_exceeds(self) -> None:
        vault = load_vault(self.vault_dir)
        for budget in range(0, 2600, 37):
            pack = build_context(vault, "SYN-HOUSING-A", budget=budget)
            if not pack["over_budget"]:
                self.assertLessEqual(pack["budget_used"], budget, budget)

    def test_tiny_budget_flags_over_budget(self) -> None:
        pack = build_context(load_vault(self.vault_dir), "SYN-HOUSING-A", budget=10)
        self.assertTrue(pack["over_budget"])
        self.assertGreater(pack["dropped_count"], 0)

    def test_unknown_project_errors(self) -> None:
        res = run_cli("context", "--vault", str(self.vault_dir), "--project", "NOPE")
        self.assertEqual(res.returncode, 2)
        self.assertIn("unknown project", res.stderr)


class DeltaTests(VaultCopyMixin, unittest.TestCase):
    def test_cursor_returns_later_events(self) -> None:
        d = build_delta(load_vault(self.vault_dir), 5, project="SYN-HOUSING-A")
        self.assertEqual([e["seq"] for e in d["events"]], [9, 11])
        self.assertEqual(d["next_cursor"], 12)
        self.assertFalse(d["has_more"])

    def test_cursor_at_head_is_empty(self) -> None:
        d = build_delta(load_vault(self.vault_dir), 12)
        self.assertEqual(d["events"], [])
        self.assertEqual(d["next_cursor"], 12)

    def test_limit_pages_without_loss(self) -> None:
        vault = load_vault(self.vault_dir)
        seen: list[int] = []
        cursor = 0
        for _ in range(20):
            d = build_delta(vault, cursor, project="SYN-HOUSING-A", limit=1)
            seen.extend(e["seq"] for e in d["events"])
            self.assertGreater(d["next_cursor"], cursor)
            cursor = d["next_cursor"]
            if not d["has_more"]:
                break
        self.assertEqual(seen, [1, 4, 5, 9, 11])
        self.assertEqual(cursor, 12)

    def test_budget_pages_without_loss(self) -> None:
        vault = load_vault(self.vault_dir)
        seen: list[int] = []
        cursor = 0
        for _ in range(30):
            d = build_delta(vault, cursor, budget=200)
            seen.extend(e["seq"] for e in d["events"])
            cursor = d["next_cursor"]
            if not d["has_more"]:
                break
        self.assertEqual(seen, list(range(1, 13)))

    def test_cursor_ahead_of_head_errors(self) -> None:
        with self.assertRaises(VaultError):
            build_delta(load_vault(self.vault_dir), 99)

    def test_non_monotonic_ledger_rejected(self) -> None:
        p = self.vault_dir / "ledger" / "events.jsonl"
        with p.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps({"seq": 12, "project": "SYN-HOUSING-A", "type": "noop"}) + "\n")
        with self.assertRaises(VaultError):
            load_vault(self.vault_dir)

    def test_cli_delta_json(self) -> None:
        res = run_cli("delta", "--vault", str(self.vault_dir), "--cursor", "9", "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual([e["seq"] for e in data["events"]], [10, 11, 12])


class PilotRegressionTests(VaultCopyMixin, unittest.TestCase):
    """PILOT-06 / PILOT-07 style checks with distractor records present."""

    def test_pilot06_stale_handoff_is_flagged_and_fresh_one_is_not(self) -> None:
        pack = build_context(load_vault(self.vault_dir), "SYN-HOUSING-A")
        self.assertIn("handoff_stale: SYN-HO-A07 (hash_mismatch:SYN-DEC-A04)", pack["text"])
        self.assertNotIn("handoff_stale: SYN-HO-A08", pack["text"])
        self.assertIn("gallery depth = 4.25 m", pack["text"])
        self.assertIn("SYN-DEC-A91", pack["text"])  # distractors are present

    def test_pilot07_other_project_decision_not_in_pack(self) -> None:
        pack = build_context(load_vault(self.vault_dir), "SYN-PAVILION-C")
        self.assertIn("SYN-DEC-C05", pack["text"])
        self.assertNotIn("SYN-DEC-B07", pack["text"])
        self.assertNotIn("5.40", pack["text"])
        lib = build_context(load_vault(self.vault_dir), "SYN-LIBRARY-B")
        self.assertIn("SYN-DEC-B07", lib["text"])


if __name__ == "__main__":
    unittest.main()
