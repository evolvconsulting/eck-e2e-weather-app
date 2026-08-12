#!/usr/bin/env python3
"""Docs-governance facts checker — gated-doc frontmatter vs source-repo truth.

Kit-shipped SKELETON implementing the stable contract; each project registers
its own gated docs and derivations below. Stdlib only (no PyYAML, no pip);
parse source files with ast/re — NEVER import or execute source-repo code.

Usage:
    python .claude/scripts/check-doc-facts.py --source-root _src
    python .claude/scripts/check-doc-facts.py --source-root _src --seed
    python .claude/scripts/check-doc-facts.py --list-doc-paths

Exit codes (contract — CI depends on the 1-vs-2 distinction):
    0  All facts in sync (check mode) / facts printed (seed mode)
    1  Drift, missing key, duplicate key, or non-canonical value — fix the DOCS
    2  Derivation contract broken (bad file, zero results, ambiguity, bad
       --source-root, or any unexpected exception) — fix the CHECKER

Companion workflow templates: templates/ci/docs-facts-check.yml.template
(docs-repo gate) and notify-docs-governance.yml.template (source-repo trigger).
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Callable, NoReturn

# ---------------------------------------------------------------------------
# PROJECT REGISTRY — the only sections a project edits.
#
# GATED: (doc path relative to the docs repo root, frontmatter key).
# Adding a row requires a matching derivation in DERIVATIONS, and the
# docs-facts-check workflow's push-trigger paths stay in sync automatically
# via --list-doc-paths (the pull_request trigger gates in-job from this list).
# ---------------------------------------------------------------------------

GATED: list[tuple[str, str]] = [
    # ("docs/architecture/data/DB-SCHEMA.md", "migration-head"),
]

# key -> derivation(source_root) -> str|int. Derive from source files with
# re/ast only. Raise ContractError (or call _die_contract) for anything that
# means the DERIVATION is broken rather than the docs being stale.
DERIVATIONS: dict[str, Callable[[Path], object]] = {
    # "migration-head": derive_migration_head,
}

# ---------------------------------------------------------------------------
# Contract machinery — do not edit below when registering facts.
# ---------------------------------------------------------------------------

FRONTMATTER_KEY_RE = re.compile(r"^([a-z-]+):\s*(.+?)\s*$")


def _die_contract(msg: str) -> NoReturn:
    """Exit 2: the derivation contract is broken — fix the CHECKER, not docs."""
    print(f"::error::{msg} Exit 2: fix the CHECKER.")
    sys.exit(2)


def _confined(path: Path, root: Path) -> Path:
    """Resolve path and assert it is under root (realpath confinement)."""
    resolved = path.resolve()
    root_resolved = root.resolve()
    try:
        resolved.relative_to(root_resolved)
    except ValueError:
        _die_contract(
            f"Security: resolved path {resolved} is not under source-root {root_resolved}."
        )
    return resolved


def parse_frontmatter(text: str) -> tuple[dict[str, str], set[str]]:
    """Return (key->value, duplicated keys) from the leading --- block.

    The block must OPEN on the first line; a later --- thematic break is never
    treated as a frontmatter fence. Values have outer quotes stripped.
    """
    lines = text.splitlines()
    result: dict[str, str] = {}
    dups: set[str] = set()
    if not lines or lines[0].strip() != "---":
        return result, dups
    for line in lines[1:]:
        if line.strip() == "---":
            break
        m = FRONTMATTER_KEY_RE.match(line)
        if m:
            key = m.group(1)
            val = m.group(2).strip('"').strip("'")
            if key in result:
                dups.add(key)
            result[key] = val
    return result, dups


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-root", help="checkout of the source repo (ground truth)"
    )
    parser.add_argument(
        "--docs-root", default=".", help="docs repo root (default: cwd)"
    )
    parser.add_argument(
        "--seed", action="store_true", help="print derived facts instead of checking"
    )
    parser.add_argument(
        "--list-doc-paths",
        action="store_true",
        help="print gated doc paths (one per line) and exit",
    )
    args = parser.parse_args()

    if args.list_doc_paths:
        for doc, _key in GATED:
            print(doc)
        return 0

    if not GATED:
        print("No gated docs registered — nothing to check (register rows in GATED).")
        return 0

    if not args.source_root:
        _die_contract("--source-root is required for check/seed modes.")
    source_root = Path(args.source_root)
    if not source_root.is_dir():
        _die_contract(f"--source-root {source_root} is not a directory.")
    docs_root = Path(args.docs_root)

    # Derive each registered fact exactly once.
    derived: dict[str, object] = {}
    for _doc, key in GATED:
        if key in derived:
            continue
        derivation = DERIVATIONS.get(key)
        if derivation is None:
            _die_contract(f"No derivation registered for gated key '{key}'.")
        try:
            derived[key] = derivation(source_root)
        except SystemExit:
            raise
        except Exception as exc:  # noqa: BLE001 — any surprise is a contract break
            _die_contract(f"Derivation '{key}' raised {type(exc).__name__}: {exc}.")

    if args.seed:
        for key, value in derived.items():
            print(f"{key}: {value}")
        return 0

    failures: list[str] = []
    for doc, key in GATED:
        doc_path = docs_root / doc
        if not doc_path.is_file():
            failures.append(f"{doc}: gated doc missing from docs repo.")
            continue
        fm, dups = parse_frontmatter(doc_path.read_text(encoding="utf-8"))
        if key in dups:
            failures.append(f"{doc}: frontmatter key '{key}' appears more than once.")
            continue
        stated = fm.get(key)
        truth = str(derived[key])
        if stated is None:
            failures.append(
                f"{doc}: frontmatter is missing required key '{key}' (truth: {truth})."
            )
        elif stated != truth:
            failures.append(
                f"{doc}: '{key}' is {stated!r} but source truth is {truth!r}."
            )

    if failures:
        for f in failures:
            print(f"::error::{f}")
        print(
            "::error::Gated-doc facts drifted from source truth. Remediation: "
            "(1) run with --seed against a fresh source checkout, "
            "(2) update the frontmatter AND any prose stating the old value, "
            "(3) commit the docs fix."
        )
        return 1

    print(f"All {len(GATED)} gated fact(s) in sync.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
