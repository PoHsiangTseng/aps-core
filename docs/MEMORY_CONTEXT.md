# Memory context: derived-record freshness, context packs, and ledger deltas

This document describes the small command-line package in `aps/`. It adds two
things to the APS decision ledger:

1. **Derived-record freshness.** Handoff tickets and project summaries record
   what they were written from. On every read, those inputs are checked, and a
   record whose inputs changed is reported as `stale`.
2. **Session context pack and ledger delta.** A new agent session can ask for
   one project's current decisions, open conflicts, and derived-record status
   within a character budget, then ask later what changed.

The design borrows the idea of tracking derivation inputs and checking them at
read time, and the idea of a budgeted session context pack plus a change
cursor, from [gbrain](https://github.com/garrytan/gbrain). No gbrain code is
used; everything here is a separate Python implementation.

The package uses only the Python standard library (Python 3.10 or later) and
runs from the repository root with `python -m aps`. Paths are handled with
`pathlib`, and stored paths use `/`, so the same vault works on Windows,
macOS, and Linux. The examples use synthetic projects only.

## Vault layout

```text
<vault>/
  records/<project>/*.md      decision cards, notes, handoffs, summaries
  evidence/<project>/*        evidence files referenced by records
  ledger/events.jsonl         append-only event ledger
```

Every Markdown record that takes part needs an `id` in its frontmatter.
`project` and `kind` are read from the frontmatter. If `kind` is missing, an
id containing `-DEC-` is treated as a decision. Records with
`kind: handoff` or `kind: summary`, or with a `derived_from` field, are
treated as derived records.

The frontmatter reader supports the subset used by the README example:
`key: value` scalars, inline lists, block lists, lists of mappings, and nested
mappings. It is not a full YAML parser.

A demo vault is included at `examples/synthetic-vault/`. Regenerate it with:

```bash
python3 examples/build_synthetic_vault.py
```

## 1. Derived-record freshness

A derived record lists its inputs and the SHA-256 of each input at the time
the derived record was written:

```yaml
---
id: SYN-HO-A08
project: SYN-HOUSING-A
kind: handoff
derived_from:
  - id: SYN-DEC-A01
    sha256: <hash of the SYN-DEC-A01 file>
  - file: evidence/SYN-HOUSING-A/level-02-plan.txt
    sha256: <hash of the plan extract>
---
```

Compute a hash with:

```bash
python -m aps hash examples/synthetic-vault/records/SYN-HOUSING-A/SYN-DEC-A01.md
```

Text files (`.md`, `.txt`, `.json`, `.jsonl`, `.csv`, `.svg`, `.dxf`) are
hashed after removing a UTF-8 BOM and converting CRLF or CR line endings to LF,
so a Windows checkout and a Unix checkout give the same hash. Other files are
hashed byte for byte. A recorded hash may be written as `<hex>` or
`sha256:<hex>`.

### Status values

| Status | Meaning |
|---|---|
| `fresh` | Every input exists and its current hash equals the recorded hash. |
| `stale` | An input changed, an input no longer exists, or a derived input is itself `stale` or `unverifiable`. |
| `unverifiable` | Freshness cannot be established: no `derived_from`, an empty list, a missing or malformed hash, a path outside the vault, or a dependency cycle. |

Reasons are reported as `<reason>:<input>`, for example
`hash_mismatch:SYN-DEC-A04`.

```bash
python -m aps check --vault examples/synthetic-vault
python -m aps check --vault examples/synthetic-vault --project SYN-HOUSING-A --json
```

`check` exits with 0 when every derived record is `fresh`, 1 when any is
`stale` or `unverifiable` (or a vault problem such as a duplicate id was
found), and 2 on a usage or vault error. It never writes to the vault. A stale
record is reported, not rewritten; the designer decides what to do with it.

### Impact lookup

```bash
python -m aps impact SYN-DEC-A04 --vault examples/synthetic-vault
python -m aps impact evidence/SYN-HOUSING-A/level-02-plan.txt --vault examples/synthetic-vault --json
```

`impact` accepts a record id or a vault-relative file path and lists the
derived records that depend on it, directly (`depth=1`) or through other
derived records (`depth=2` and deeper, with `via` naming the intermediate
record).

## 2. Session context pack

```bash
python -m aps context --vault examples/synthetic-vault --project SYN-HOUSING-A
python -m aps context --vault examples/synthetic-vault --project SYN-HOUSING-A --budget 1500 --json
python -m aps context --vault examples/synthetic-vault --project SYN-HOUSING-A --focus SYN-DEC-A04
```

The pack contains:

- `ledger_cursor`: the latest ledger `seq`, to pass to `delta` later;
- open conflicts, detected deterministically within the project:
  - evidence whose observed value differs from a designer-confirmed constraint
    (keys `required_m` / `observed_m`, or `observed_<property>_m`);
  - two current `USER_CONFIRMED` decisions on the same element and property
    with different values;
  - handoffs or summaries that are `stale` or `unverifiable`;
- current decisions (not `SUPERSEDED`), each with `direction_tier` and
  `geometry_state` on the same line, plus constraints and evidence;
- derived records with their freshness status;
- superseded decisions only with `--include-superseded`.

The pack reports what the records say. It does not confirm, change, or
downgrade any decision.

### Budget

`--budget N` limits the rendered text to N Unicode characters. This is a
simple limit that does not depend on a tokenizer; it is not an exact token
count.

Items are packed in this priority order: the `--focus` decision, open
conflicts, current decisions (confirmed first), derived-record status, and
superseded history if requested. Items that do not fit are left out and:

- `dropped_count` gives how many were left out;
- `omitted` lists each omitted item's section and id;
- `omitted_confirmed_decisions` lists omitted `USER_CONFIRMED` decisions, and
  the text ends with a warning naming them.

If the budget is too small even for the header and the omission list,
`over_budget` is `true`.

## 3. Ledger delta

Each line of `ledger/events.jsonl` is a JSON object with a positive integer
`seq`. `seq` must strictly increase from line to line; gaps are allowed. The
loader rejects a ledger that breaks this rule. Typical fields are `project`,
`type`, `record_id`, and `summary`.

```bash
python -m aps delta --vault examples/synthetic-vault --cursor 0
python -m aps delta --vault examples/synthetic-vault --cursor 5 --project SYN-HOUSING-A --json
python -m aps delta --vault examples/synthetic-vault --cursor 0 --limit 3
```

`delta` returns events with `seq` greater than `--cursor`, and
`next_cursor` for the next call. With `--project`, events of other projects
are skipped, but the cursor still moves past them. Events without a
`project` field are always included.

With `--limit` or `--budget`, delivery can stop early. Then `has_more` is
`true` and `next_cursor` is the `seq` of the last event delivered or
skipped, so the next call continues without losing events. A cursor ahead of
the ledger head is an error (exit 2).

## Suggested session flow

1. At session start, run `context` for the project and keep its
   `ledger_cursor`.
2. Before writing a handoff or relying on a summary, run `check`, or read the
   derived-record status in the pack.
3. Before delivery or at the end of a session, run `delta --cursor <saved>`
   to see what changed since the session started.

## Limitations

- The package reads records; it does not write ledger events or update
  `derived_from` hashes. Those steps are manual for now.
- Freshness depends on `derived_from` being recorded correctly when a derived
  record is written. A record without it is `unverifiable`, not `fresh`.
- Conflict detection is limited to the deterministic checks listed above. It
  does not compare units other than the suffix of the key, and it does not
  judge free text.
- Project filtering relies on the `project` field of each record and event.
- The private studio vault was not used to test this package; only the
  synthetic demo vault and temporary copies of it were used.
