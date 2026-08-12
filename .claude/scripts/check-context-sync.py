#!/usr/bin/env python3
"""Frontmatter type lint + compiled-context freshness check for /sync-context.

Closes the silent-drop class found in a 2026-06-04 context-mgmt review: a doc
with `status: accepted` but a missing or misplaced `type:` (e.g. living in
`tags:` instead) is skipped by /sync-context with no warning — proven in
production when `type: adr` lived in `tags:` and the doc was absent from the
compiled ADR context for days (ADR-099/112 class). Adapted from the reference
implementation in evolvconsulting-prod/evolv-ultra PR #68 (ULTRADEV-2035);
de-projectified for the kit (see ECK-DEV#59 for the port write-up).

Two modes:

  lint (always)   every doc under docs/ (excluding docs/tasks/ — SKILL.md's
                  own carve-out for human-only operator docs) that resolves
                  to a synced status (anything other than
                  `draft`/`superseded`/`deprecated` — see is_synced_status())
                  must resolve a recognized `type:`, either via YAML
                  frontmatter or the SKILL's path-inference table. A
                  resolvable-but-wrong YAML `type:`, or a recognized
                  type token sitting in `tags:` instead of `type:`, is an
                  ERROR. A doc with no type signal anywhere is a WARN only —
                  SKILL.md documents that case as an intentional, non-error
                  skip (e.g. a plain README), so this makes it visible
                  without turning it into a hard failure.

  --check         additionally verifies each compiled file in
                  .claude/context/project/ against the current accepted-doc
                  set: its `## Index` entries must equal the accepted docs
                  for that file's source types (catches adds/removals/
                  retypes), AND each indexed doc's recorded `sha256:<hex>`
                  must match a fresh hash of the source file (catches a doc
                  edited after the last /sync-context — mtime/git-date based
                  staleness detection is a dead end in CI: shallow clones
                  have no git history and checkouts reset mtimes), AND any
                  index entry marked `deployed — index only` (the SKILL's
                  Stage 2 deployed-feature prune rule, ECK-DEV#64) is backed
                  by real gate files under the resolved FEATURE_DOCS_ROOT
                  (default `docs/features`, overridable via
                  project-constants.md — see _resolve_feature_docs_root()),
                  never appears in the project-wide core/adr context files,
                  AND never still carries a compiled `## Source:` body
                  section (the marker's entire point is that the index line
                  becomes the doc's complete compiled representation — a
                  surviving body means this feature's whole token-saving
                  benefit never happened). Conversely, any index entry that
                  does NOT carry the marker must still carry that `## Source:`
                  body section (#268) — an unmarked entry with no compiled
                  body is the same silent-drop class one level down: the
                  index advertises a doc whose content never made it into the
                  file. A malformed/near-miss marker (wrong
                  punctuation or case — Stage 3 hand-appends the marker text
                  since --emit-index never emits it) is reported as an
                  unrecognized trailing suffix, distinct from "doc missing
                  from index". The prune marker's OTHER half — a
                  doc must never be pruned while it is the ACTIVE feature —
                  is enforced when the doc is authored (Stage 2), not here:
                  resolving "active" requires the same lifecycle state
                  `update-lifecycle.js` reads, which this script otherwise
                  has zero dependency on. See freshness()'s docstring.

The type taxonomy — accepted `type:` values, their path-inference rules, and
the Output Files -> source-types mapping — is NOT hardcoded here; it is
parsed at runtime from sync-context/SKILL.md (the `- **Types**:` /
`- **Recognized, never synced**:` bullets, the path-inference table, and the
`## Output Files` table), so this script cannot drift from that taxonomy.
FEATURE_DOCS_ROOT (the root that `${FEATURE_DOCS_ROOT}/{folder}/` gate-file
checks resolve against) is likewise resolved at runtime, from
project-constants.md's `FEATURE_DOCS_ROOT` row — not hardcoded to
`docs/features` — via the same grep+awk idiom dev-plan/SKILL.md and other
consuming skills use; see _resolve_feature_docs_root(). Everything ELSE this
script checks — the status keywords, the `docs/tasks/` carve-out, the
`.claude/context/project/` output directory, the `## Index` entry format,
and the `DEPLOY-RECORD.md`/`RELEASE.md` deployed-feature gate-file pair
(ECK-DEV#64) — is a fixed convention mirrored by hand, not parsed; if the
SKILL changes one of those, this script's copy must be updated too.

Usage:
    python3 .claude/scripts/check-context-sync.py             # lint only
    python3 .claude/scripts/check-context-sync.py --check     # lint + freshness (CI gate)
    python3 .claude/scripts/check-context-sync.py --hash FILE # print sha256:<12hex> for FILE
    python3 .claude/scripts/check-context-sync.py --emit-index FILE
                                                                # print the ready-to-paste
                                                                # `## Index` block (every current
                                                                # accepted doc for output FILE,
                                                                # e.g. adr-context.md, plus its
                                                                # hash) — used by /sync-context
                                                                # Stage 3 instead of hashing docs
                                                                # one at a time
    python3 .claude/scripts/check-context-sync.py --repo PATH

Exit codes (contract — mirrors check-doc-facts.py):
    0  Clean (lint passed / lint+freshness passed in --check mode)
    1  Drift or lint failure found — fix the DOCS
    2  Setup/contract problem (missing docs/, bad --hash target, a
       malformed path-inference table row, an incomplete SKILL.md
       taxonomy, or an unrecognized --emit-index target) — fix the
       CHECKER; missing SKILL.md is exit 2 too, but the remedy is
       deploying the sync-context skill to this project, not fixing
       the checker

Diagnostic message prefixes are ALSO a consumed contract, not just the exit
codes above: every emitted error line begins with `CHECK ` (a freshness()
finding) or `LINT ` (a lint() finding), and develop/SKILL.md Stage 1 step 9
greps `--check`'s combined stdout for a line-anchored `^::error::CHECK `
match to tell genuine compiled-context staleness apart from a same-run
frontmatter lint failure — reword either prefix without updating that grep
and the distinction silently breaks.

A stricter sub-contract nests inside that CHECK prefix (#342): the exact
template freshness() emits for a missing compiled file --
`CHECK {fname}: missing — run /sync-context`, the only CHECK finding with
no backtick-quoted rel -- is matched FULLY, line-anchored (not just the
`CHECK ` prefix) by develop/SKILL.md Stage 1 step 9's CTX_NEVER_COMPILED
discriminator (added by #317) to tell a project that has never run
/sync-context even once apart from genuine compiled-context drift. This
exact wording must never change, including by appending a trailing
suffix -- tests/check-context-sync.test.cjs asserts it fully anchored,
matching develop's own grep, for exactly this reason -- or every never-
compiled project silently reverts to develop's strict-mode STOP. Every
OTHER `run`/`re-run` remediation hint in this file resolves this
project's actual command name instead of this historical bare literal
(see _resolve_sync_command(), #335); this one template deliberately does
not, and must not.
"""

from __future__ import annotations

import argparse
import difflib
import functools
import hashlib
import posixpath
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn

# ---------------------------------------------------------------------------
# Contract machinery
# ---------------------------------------------------------------------------


def _die_contract(msg: str, remedy: str = "fix the CHECKER") -> NoReturn:
    """Exit 2: the checker's setup/contract is broken (default remedy), or a
    required dependency is missing from this project (remedy override).

    MSG is sanitized the same way as every other diagnostic line (see
    _sanitize_for_line(), #342/#321 fix-pass finding B) before printing --
    a weaker vector than LINT's/`--emit-index`'s rglob-sourced `rel` (every
    current caller's MSG is either a fixed literal or built from an
    argv-sourced path: `--hash`'s target, or a repo-relative path derived
    from `--repo`), but the same class, and free to close for consistency
    rather than leaving one `::error::` print site as the sole exception.
    """
    print(f"::error::{_sanitize_for_line(msg)} Exit 2: {remedy}.", file=sys.stderr)
    sys.exit(2)


# ---------------------------------------------------------------------------
# Hashing — CRLF-normalized SHA-256, truncated to 12 hex chars. Shares the
# CRLF->LF normalization and 12-hex truncation with
# scripts/build-catalog-checksums.js's computeChecksum(), but NOT full
# parity: computeChecksum() also rewrites `generated_at: "..."` to
# `generated_at: "DATE"` before hashing so catalog checksums are
# rebuild-date-stable, and compute_hash() here does not do that rewrite.
# This is intentional, not an oversight — the two hash disjoint file sets
# (project-catalog.yaml-style catalog files vs. docs/ source files, neither
# of which carries a `generated_at:` line), so the divergence is harmless
# today. Do NOT cross-compare a project-catalog checksum against a
# sync-context index hash expecting them to agree on a file that does carry
# `generated_at:` — they will silently disagree (proven: identical input
# lacking `generated_at:` hashes the same on both sides; the same input plus
# one `generated_at:` line hashes differently). Do not change compute_hash()
# to add the rewrite — every already-written `## Index` sha256 in a deployed
# project's compiled context would invalidate.
# ---------------------------------------------------------------------------


def compute_hash(path: Path) -> str:
    raw = path.read_bytes()
    normalized = raw.replace(b"\r\n", b"\n")
    return hashlib.sha256(normalized).hexdigest()[:12]


# ---------------------------------------------------------------------------
# Taxonomy — parsed from sync-context/SKILL.md, not hardcoded.
# ---------------------------------------------------------------------------


@dataclass
class Taxonomy:
    all_types: set[str]
    never_synced: set[str]
    path_rules: list[tuple[list[str], str]]
    output_files: dict[str, set[str]]

    @property
    def recognized(self) -> set[str]:
        return self.all_types | self.never_synced


_SECTION_HEADING_RE = re.compile(r"(?m)^## .+$")


def _section(text: str, heading: str) -> str:
    """Return the text between '## {heading}' and the next '## ' heading."""
    m = re.search(rf"(?m)^## {re.escape(heading)}\s*$", text)
    if not m:
        return ""
    start = m.end()
    nxt = _SECTION_HEADING_RE.search(text, start)
    return text[start : nxt.start() if nxt else len(text)]


def _backticks_before_dash(line: str) -> list[str]:
    """Backticked tokens up to (not past) a trailing ' — explanation' clause.

    Also drops any captured token that isn't a bare type-slug shape
    (`[\\w-]+`) as a second line of defense: if a trailing clause is ever
    punctuated with something other than an em dash, splitting on "—" alone
    would fail to cut it off, and backticked fragments from the explanation
    (a path like `docs/tasks/` or a command like `/tracker`) would otherwise
    leak into the recognized-types set.
    """
    head = line.split("—", 1)[0]
    tokens = re.findall(r"`([^`]+)`", head)
    return [t for t in tokens if re.fullmatch(r"[\w-]+", t)]


def parse_skill_taxonomy(skill_path: Path) -> Taxonomy:
    text = skill_path.read_text(encoding="utf-8")

    taxo_section = _section(text, "Label / Frontmatter Taxonomy")
    if not taxo_section:
        _die_contract(
            f"{skill_path}: no '## Label / Frontmatter Taxonomy' section found."
        )

    types_m = re.search(r"(?m)^-\s*\*\*Types\*\*:\s*(.+)$", taxo_section)
    if not types_m:
        _die_contract(f"{skill_path}: no '- **Types**:' line found in the taxonomy.")
    all_types = set(_backticks_before_dash(types_m.group(1)))

    never_m = re.search(
        r"(?m)^-\s*\*\*Recognized, never synced\*\*:\s*(.+)$", taxo_section
    )
    never_synced = set(_backticks_before_dash(never_m.group(1))) if never_m else set()

    path_rules: list[tuple[list[str], str]] = []
    # Every genuine data row in the path-inference table opens with a
    # backticked `docs/...` pattern (the header and separator rows do not),
    # so this count is a reliable "how many rows SHOULD parse" oracle that
    # is independent of whatever the row regex below actually matches. A
    # mismatch means a row was silently dropped (e.g. more than one
    # backticked token in the "Inferred type" cell — an alias pair) rather
    # than parsed.
    candidate_rows = [
        ln for ln in taxo_section.splitlines() if re.match(r"^\s*\|\s*`docs/", ln)
    ]
    for row in re.finditer(
        r"(?m)^\s*\|\s*(`docs/.+?)\s*\|\s*`([\w-]+)`\s*\|", taxo_section
    ):
        patterns = re.findall(r"`([^`]+)`", row.group(1))
        path_rules.append((patterns, row.group(2)))
    if candidate_rows and len(path_rules) != len(candidate_rows):
        _die_contract(
            f"{skill_path}: the path-inference table has {len(candidate_rows)} "
            f"row(s) but only {len(path_rules)} parsed successfully — a "
            "malformed row was silently dropped. Every row must match "
            "`| `pattern`[, `pattern` ...] | `type` |` (exactly one backticked "
            "token in the 'Inferred type' cell)."
        )
    # A path-inference table that is entirely absent (0 candidate rows) is
    # NOT fatal: YAML `type:` frontmatter alone is a complete, valid
    # taxonomy -- the path table is only a fallback for docs authored
    # without it, and resolve_type() degrades gracefully to YAML-only when
    # path_rules is empty. A project on a deployed SKILL.md that predates
    # this table (or that intentionally omits it) should not hard-fail.

    out_section = _section(text, "Output Files")
    if not out_section:
        _die_contract(f"{skill_path}: no '## Output Files' section found.")
    output_files: dict[str, set[str]] = {}
    for row in re.finditer(
        r"(?m)^\s*\|\s*([\w.-]+\.md)\s*\|\s*([^|]+?)\s*\|", out_section
    ):
        types = {t.strip() for t in re.split(r"[,/]", row.group(2)) if t.strip()}
        output_files[row.group(1)] = types
    if not output_files:
        _die_contract(f"{skill_path}: no rows parsed from the Output Files table.")

    return Taxonomy(all_types, never_synced, path_rules, output_files)


# ---------------------------------------------------------------------------
# Path-inference glob matching — hand-rolled globstar (`**`) semantics.
# `fnmatch` has no concept of `**`: its `*` crosses `/` unconditionally, so
# `docs/adrs/*.md` would wrongly match `docs/adrs/2026/ADR-500.md`, and it
# cannot express "zero or more path segments", so `docs/**/PRD.md` would
# wrongly NOT match `docs/PRD.md` (the kit's own prescribed layout — see
# naming-conventions.md). Each pattern is translated to a regex instead.
# ---------------------------------------------------------------------------


def _segment_to_regex(segment: str) -> str:
    """Translate one path SEGMENT (no `/`) to a regex fragment.

    `*` matches zero or more non-`/` characters, `?` matches exactly one
    non-`/` character, everything else is a literal.
    """
    out: list[str] = []
    for ch in segment:
        if ch == "*":
            out.append("[^/]*")
        elif ch == "?":
            out.append("[^/]")
        else:
            out.append(re.escape(ch))
    return "".join(out)


@functools.lru_cache(maxsize=None)
def _compile_glob(pattern: str) -> re.Pattern[str]:
    """Compile a glob PATTERN to a regex with real `**` semantics.

    `**` matches "zero or more whole path segments", so
    `docs/**/PRD.md` matches both `docs/PRD.md` (zero segments) and
    `docs/a/b/PRD.md` (two segments) — while a single `*` still never
    crosses `/`, so `docs/adrs/*.md` does NOT match
    `docs/adrs/2026/ADR-500.md`.
    """
    segments = pattern.split("/")
    pieces: list[str] = []
    for seg in segments:
        if seg == "**":
            if pieces and pieces[-1] == "**":
                continue  # collapse consecutive globstars into one
            pieces.append("**")
        else:
            pieces.append(_segment_to_regex(seg))

    last = len(pieces) - 1
    parts: list[str] = []
    for i, piece in enumerate(pieces):
        if piece == "**":
            if i == 0 and i == last:
                parts.append(".*")
            elif i == 0:
                parts.append("(?:.*/)?")
            elif i == last:
                parts.append("(?:/.*)?")
            else:
                parts.append("/(?:.*/)?")
        else:
            if i > 0 and pieces[i - 1] != "**":
                parts.append("/")
            parts.append(piece)
    return re.compile(f"^{''.join(parts)}$")


def _glob_match(rel: str, pattern: str) -> bool:
    return _compile_glob(pattern).match(rel) is not None


# ---------------------------------------------------------------------------
# Doc resolution — mirrors sync-context SKILL.md Stage 2 (status/type
# resolution with YAML-first, human-header/path fallback).
# ---------------------------------------------------------------------------


_FRONT_FENCE_RE = re.compile(r"\A---\n(.*?)\n---\n?", re.S)
_KV_RE = re.compile(r"^([a-zA-Z_-]+):\s*(.*)$")
_LIST_ITEM_RE = re.compile(r"^\s*-\s*(.+)$")
_STATUS_HEADER_RE = re.compile(r"\*\*Status:?\*\*:?\s*([A-Za-z][\w -]*)")
_STATUS_KEYWORDS = ("draft", "superseded", "deprecated", "accepted")

# sync-context/SKILL.md's own status contract is a DENYLIST, not an allowlist
# for the exact literal "accepted" (see the "Status — default when YAML
# `status:` is absent" bullet in the Label / Frontmatter Taxonomy section):
# "If it resolves to draft / superseded / deprecated, do not sync. Otherwise
# — an accepted header, or no status marker at all — treat the doc as
# accepted." Every "is this doc in scope for lint/compile" decision in this
# script must test against this denylist, not `status == "accepted"` — the
# latter silently drops `status: released` / `approved` / `final` / any
# other non-denylisted value, exactly the silent-drop class #59 exists to
# eliminate, surviving inside #59's own implementation (#269).
_DENYLIST_STATUSES = frozenset({"draft", "superseded", "deprecated"})


def is_synced_status(status: str) -> bool:
    """True unless STATUS is in the SKILL's denylist (see _DENYLIST_STATUSES
    above) -- i.e. true for `accepted`, `released`, `approved`, `final`, or
    any other value the SKILL does not explicitly exclude (#269).
    """
    return status not in _DENYLIST_STATUSES


def parse_frontmatter(text: str) -> tuple[dict[str, str], list[str]]:
    """Return (scalar key -> value, tags list) from the leading --- block.

    Handles `tags:` as an inline list (`[a, b]`), a comma string (`a, b`), or
    a YAML block list (`tags:\\n  - a\\n  - b`). All other keys are treated
    as scalars.
    """
    m = _FRONT_FENCE_RE.match(text)
    if not m:
        return {}, []
    lines = m.group(1).split("\n")
    scalars: dict[str, str] = {}
    tags: list[str] = []
    i = 0
    while i < len(lines):
        kv = _KV_RE.match(lines[i])
        if not kv:
            i += 1
            continue
        key, val = kv.group(1), kv.group(2).strip()
        if key == "tags":
            if val in ("", "[]"):
                i += 1
                while i < len(lines):
                    item = _LIST_ITEM_RE.match(lines[i])
                    if not item:
                        break
                    tags.append(item.group(1).strip().strip("\"'"))
                    i += 1
                continue
            if val.startswith("[") and val.endswith("]"):
                inner = val[1:-1]
                tags = [t.strip().strip("\"'") for t in inner.split(",") if t.strip()]
            else:
                tags = [t.strip().strip("\"'") for t in val.split(",") if t.strip()]
        else:
            scalars[key] = val.strip("\"'")
        i += 1
    return scalars, tags


def resolve_status(text: str, scalars: dict[str, str]) -> str:
    if "status" in scalars:
        return scalars["status"].strip().lower()
    m = _STATUS_HEADER_RE.search(text[:4000])
    if m:
        val = m.group(1).strip().lower()
        for kw in _STATUS_KEYWORDS:
            if kw in val:
                return kw
        return "accepted"  # unrecognized header text -> SKILL default: accepted
    return "accepted"  # no status marker at all -> SKILL default: accepted


def resolve_type(
    rel: str, scalars: dict[str, str], taxonomy: Taxonomy
) -> tuple[str | None, str | None]:
    yaml_type = scalars.get("type")
    if yaml_type:
        return yaml_type, "yaml"
    for patterns, inferred in taxonomy.path_rules:
        if any(_glob_match(rel, pat) for pat in patterns):
            return inferred, "path"
    return None, None


@dataclass
class DocInfo:
    rel: str
    status: str
    type: str | None
    type_source: str | None  # "yaml" | "path" | None
    tags: list[str]


def collect_docs(repo: Path, taxonomy: Taxonomy) -> list[DocInfo]:
    docs_root = repo / "docs"
    out: list[DocInfo] = []
    for p in sorted(docs_root.rglob("*.md")):
        rel = p.relative_to(repo).as_posix()
        if rel.startswith("docs/tasks/"):
            continue  # human-only operator docs — SKILL.md's own carve-out
        text = p.read_text(encoding="utf-8", errors="replace")
        scalars, tags = parse_frontmatter(text)
        status = resolve_status(text, scalars)
        typ, source = (None, None)
        if is_synced_status(status):
            typ, source = resolve_type(rel, scalars, taxonomy)
        out.append(DocInfo(rel, status, typ, source, tags))
    return out


# ---------------------------------------------------------------------------
# Lint
# ---------------------------------------------------------------------------


def _suggest(value: str, recognized: set[str]) -> str:
    match = difflib.get_close_matches(value, sorted(recognized), n=1, cutoff=0.6)
    return f" (did you mean `{match[0]}`?)" if match else ""


def lint(docs: list[DocInfo], taxonomy: Taxonomy) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    for d in docs:
        if not is_synced_status(d.status):
            continue
        if d.type is not None:
            if d.type_source == "yaml" and d.type not in taxonomy.recognized:
                errors.append(
                    f"LINT {d.rel}: frontmatter `type: {d.type}` is not a recognized "
                    f"type{_suggest(d.type, taxonomy.recognized)} — see the Types "
                    "taxonomy in skills/sync-context/SKILL.md"
                )
            continue
        # Scoped to taxonomy.all_types (the SYNCED set), not
        # taxonomy.recognized (all_types | never_synced): a tag matching a
        # never-synced token (e.g. a generic English word like `overview`
        # or `standard` that also happens to be a recognized-but-never-
        # synced type) has zero consequence -- adding `type: <token>` would
        # not make the doc sync, since never-synced types are never-synced
        # by construction. Flagging it as an ERROR was the opposite bug
        # from the one this heuristic exists to catch (evolv-coder-kit-dev#59
        # review finding D3): a real type hiding in `tags:` (the ADR-099/112
        # class) only matters when that type WOULD sync if promoted to
        # `type:`, which is exactly what taxonomy.all_types means.
        tag_hit = next((t for t in d.tags if t in taxonomy.all_types), None)
        if tag_hit:
            errors.append(
                f"LINT {d.rel}: status {d.status} but frontmatter `type:` is MISSING "
                f"while `tags:` contains `{tag_hit}` — did you mean `type: {tag_hit}`? "
                "(a type living in tags never syncs — the ADR-099/112 regression class)"
            )
        else:
            warnings.append(
                f"WARN {d.rel}: status {d.status}, no `type:` and no path-inferred type "
                "— this doc will not be compiled into any context file (SKILL-"
                "documented behavior for untyped docs; add `type:` if it should sync)"
            )
    return errors, warnings


# ---------------------------------------------------------------------------
# --check freshness
# ---------------------------------------------------------------------------

# Trailing suffix is captured BROADLY (any non-empty text after the hash
# paren), not just the exact recognized marker -- a near-miss marker (wrong
# punctuation, wrong case) must still match this regex and reach the
# malformed-marker check below, rather than falling out of the regex
# entirely and being misreported as "doc missing from index" (ECK-DEV#64
# review finding 4). group(3) is validated against _PRUNE_MARKER_SUFFIX
# below. The separator before group(3) uses `[^\S\n]+`, NOT `\s+` -- `\s`
# matches `\n`, which would let the trailing capture bleed across index
# lines and swallow the NEXT line's entry entirely (caught by the existing
# removal-drift tests during this fix pass). The trailer after group(3)
# uses the same `[^\S\n]` class (see below, #271) for the same reason --
# both positions must exclude `\n` while accepting every OTHER whitespace
# character, not just ASCII space/tab.
#
# The capture group requires its FIRST character to be non-whitespace
# (`\S.*?`, not `.+?`) -- otherwise, on a line with two or more trailing
# whitespace characters, `[ \t]+` (greedy) backtracks down to consuming
# just one of them so `(.+?)` can capture the SECOND as a one-character
# "suffix", producing a truthy raw_suffix whose `.strip()` is `''` -- which
# is neither None nor the marker, so a perfectly clean, unmarked entry was
# misreported as a malformed marker (ECK-DEV#64 fix-pass-2 review finding
# NEW-1; two trailing spaces is the markdown hard-line-break idiom, and
# these compiled files are LLM-authored markdown). With `\S` required,
# an all-whitespace tail simply fails the optional group (it stays
# unmatched, not captured), and the trailer absorbs the trailing whitespace
# on its own, yielding group(3) = None exactly as it did on `dev`/adb8e20's
# `\s*$`.
#
# The trailer is `[^\S\n]*$`, NOT `[ \t]*$` (#271): a line ending in a
# lone U+00A0 NON-BREAKING SPACE -- plausible in LLM-authored markdown, or
# from a copy-paste through a rich-text surface -- has no ASCII space/tab
# for `[ \t]+` to even start matching, so the optional suffix group
# correctly skips, but an ASCII-only trailer could not absorb the lone
# NBSP either, so the whole regex failed to match the line and the entry
# dropped out of `_INDEX_ENTRY_RE` entirely -- reported as "not in index"
# for a doc that IS in the index. `[^\S\n]` is "any character that is
# whitespace (`\s`) and not a newline"; Python's `\s` treats U+00A0 as
# whitespace (confirmed: `re.match(r"\s", "\xa0")` matches), so this
# trailer absorbs it while still excluding `\n` -- preserving the exact
# multi-line-anchoring safety `[ \t]` was chosen for (see the first
# paragraph above): a real `\s*$` would let the trailing capture bleed
# across index lines the same way it did before ECK-DEV#64 fix-pass-2
# NEW-1.
#
# The SEPARATOR before group(3) needed the identical widening (#271
# fix-pass-2 MEDIUM-2): the trailer fix above only covers a lone NBSP
# with no real marker text after it. An NBSP used AS the separator
# itself -- immediately after the hash paren and before real marker text
# (`)NBSP— deployed — index only`), or preceded by a single ASCII
# space (`) NBSP— deployed — index only`) -- was still unmatched by
# the OLD `[ \t]+` separator: it can absorb at most the one ASCII
# character present, `\S.*?` cannot start on the NBSP that follows
# (rejected by `\S` the same way it counts as whitespace to `\s`), and
# the remaining marker text is not whitespace-only, so the WHOLE line
# failed to match and the entry dropped out of `_INDEX_ENTRY_RE`
# entirely -- the same "not in index" misdiagnosis as above, but this
# time for an entry that DOES carry a real, non-empty marker. Widening
# the separator to `[^\S\n]+` (matching the trailer's own class) closes
# this: it absorbs any run of NBSP/ASCII space/tab before group(3),
# while group(3) still requires its first REAL character to be `\S` per
# the paragraph above -- that fix stays intact -- and `\n` stays
# excluded from both positions for the same multi-line-anchoring reason.
_INDEX_ENTRY_RE = re.compile(
    r"(?m)^- `(docs/[^`]+)`\s*\(sha256:([0-9a-f]{12})\)(?:[^\S\n]+(\S.*?))?[^\S\n]*$"
)

# Deployed-feature prune marker (ECK-DEV#64) — mirrors SKILL.md Stage 2 step 3
# by hand, not parsed from it (see module docstring).
_PRUNE_MARKER_TEXT = "deployed — index only"
# The exact trailing suffix Stage 3 hand-appends to a pruned entry's index
# line (--emit-index never emits it -- SKILL.md Stage 3 activity 3). Only
# this exact text is recognized as a well-formed marker.
_PRUNE_MARKER_SUFFIX = f"— {_PRUNE_MARKER_TEXT}"
_PRUNE_GATE_FILES = ("DEPLOY-RECORD.md", "RELEASE.md")
# core-context.md/adr-context.md carry project-wide types (architecture, prd,
# brd, glossary, datamodel, adr) that Stage 2 step 3 never prunes, regardless
# of where the source file physically lives.
_NEVER_PRUNED_OUTPUT_FILES = {"core-context.md", "adr-context.md"}

_CONST_ROW_RE = re.compile(r"^\|\s*FEATURE_DOCS_ROOT\s*\|")
_DEFAULT_FEATURE_DOCS_ROOT = "docs/features"


def _dir_exists_case_sensitive(base: Path, candidate: str) -> bool:
    """True when `base / candidate` is a real directory, matched segment-by-
    segment against the EXACT on-disk entry names -- deliberately not
    `Path.is_dir()`, whose case-sensitivity is inherited from the host
    filesystem rather than being a property of this check (#391). macOS and
    Windows default filesystems are case-INsensitive, so
    `(repo / "Docs/features").is_dir()` was `True` there whenever a real
    `docs/features` directory existed, silently accepting a capitalization
    slip as a match; the same call on a case-sensitive Linux filesystem
    (e.g. ext4, the GitHub Actions `ubuntu-latest` runner) is `False` for
    the identical input, because there is no literal `Docs` entry on disk.
    One `FEATURE_DOCS_ROOT` config value therefore resolved two different
    ways depending on which OS happened to run the check -- exactly the
    divergence that let `tests/check-context-sync.test.cjs`'s
    "a case-insensitive capitalization slip (Docs/features)" case pass on
    macOS and fail on Linux CI (evolvconsulting/evolv-coder-kit#391).

    Walking each path segment and testing membership in the real directory
    listing with `==` (ordinary Python string comparison, never the OS's
    own path-comparison semantics) makes the result identical on every
    platform: a capitalization slip is "not a directory" everywhere, and a
    correctly-cased path is a real directory everywhere. `..` segments are
    still honored as plain parent-directory navigation (not subject to a
    case check -- there is nothing to case-compare), matching what
    `Path.is_dir()` already did for relative escapes like `docs/../elsewhere`
    pre-#391.
    """
    current = base
    for part in Path(candidate).parts:
        if part in ("", "."):
            continue
        if part == "..":
            current = current.parent
            continue
        if not current.is_dir():
            return False
        try:
            names = {entry.name for entry in current.iterdir()}
        except OSError:
            return False
        if part not in names:
            return False
        current = current / part
    return current.is_dir()


def _resolve_feature_docs_root(repo: Path) -> tuple[str, str | None]:
    """Resolve FEATURE_DOCS_ROOT from project-constants.md, defaulting to
    `docs/features` when the file or row is absent, blank, or unusable
    (ECK-DEV#64 review finding 1, and fix-pass-2 review finding NEW-2).
    Mirrors the grep+awk idiom every SDD lifecycle skill already uses at
    runtime (see dev-plan/SKILL.md):

        grep -E '^\\|\\s*FEATURE_DOCS_ROOT\\s*\\|' project-constants.md \\
          | awk -F'|' '{gsub(/ /,"",$3); print $3}'

    i.e. the constants-table row's Value column (the second `|`-delimited
    cell after the constant name), not a hardcoded literal -- an overridden
    root (e.g. `docs`) now applies to the deployed-feature gate-file check
    the same way it already applies to the other 69 scaffold files that
    honor this constant.

    The Value cell is also stripped of surrounding backticks/quotes (the
    single most likely authoring variant -- an author backticking the value
    to match neighbouring prose) and, after that, sanity-checked against the
    filesystem: `repo / candidate` must exist as a directory, or the
    candidate is discarded in favor of the default. Without this check, an
    unusable value (an unresolved FEATURE_DOCS_ROOT install token -- the row's
    value still literally unsubstituted, left over from an un-run install
    substitution --, a backtick-wrapped value the strip above
    couldn't fully recover, a sentinel like `(none)`/`-` used for "unset",
    or a path outside the repo) was silently handed to `re.escape()` and
    used as a root nothing lives under -- every deployed-feature marker then
    failed the gate-file check with a message claiming the gate files are
    missing, which is false; they simply live under a different (probably
    the real, default) root than the unusable value pointed at. A checker
    that hard-fails on a config it cannot parse is exactly how review
    finding 1 happened; this mirrors that fix one level up by falling back
    instead of erroring. Note the pre-existing bound that `_INDEX_ENTRY_RE`
    only ever captures `docs/`-prefixed index-line paths, so a root outside
    `docs/` can never match a real entry anyway -- the sanity check here is
    strictly about not letting an unusable value masquerade as "missing gate
    files" for a root that DOES legitimately have them.

    Returns `(root, warning)`. `warning` is `None` except in the one case
    that actually indicates operator error: the Value cell is non-empty (an
    override was genuinely attempted) but the candidate it resolves to is
    not a directory under the repo, so it is discarded in favor of the
    default (#270). A BLANK Value cell, or no row/file at all, is "no
    override attempted" -- not a mistake -- so those paths stay silent, as
    do the constant's other 69 consumers. Without this warning, a project
    that mistypes an override (e.g. `docs/product-featurs`) gets a
    factually-false, actively-misdirecting error at every marked entry --
    "does not currently have both DEPLOY-RECORD.md and RELEASE.md" -- which
    points at missing gate files when the real defect is a single typo in
    project-constants.md. The fallback behavior itself is unchanged (still a
    deliberate degrade, not a hard-fail -- see the paragraph above); this
    only makes the degrade self-explaining instead of silent.

    ECK#294 items 1 and 2 (found by the Opus 5 review gate while reviewing
    #268-#271, accepted at merge as out-of-scope for #270's warn-only fix):

      1. This function used to WARN on the *normalized* out-of-`docs/`
         candidate (see the `normpath` paragraph two above) but RETURN the
         raw `candidate` regardless. That asymmetry closed one silent-
         misdirection class (#270 fix-pass-3 finding 2) and opened its
         mirror: `./docs/features`, `docs/./features`, and
         `foo/../docs/features` all resolve, on disk, to a real
         `docs/features/` directory -- `normpath` correctly reports them as
         `docs/features` (inside `docs/`, no warning needed) -- but
         `_is_deployed_folder()` builds its `re.match` prefix from the
         *returned* root, and none of those raw strings are literally
         `docs/`-prefixed the way `_INDEX_ENTRY_RE`'s captured index-line
         rels always are. The result: every marked entry failed the
         gate-file check with the same misleading "does not currently have
         both DEPLOY-RECORD.md and RELEASE.md" message, silently, because
         the by-then-silent warning gave the operator no clue anything was
         wrong. Returning `normalized` instead of `candidate` in both the
         warn and no-warn branches below makes these three shapes actually
         *work* rather than merely warn -- the fix #270 deliberately scoped
         out because #270 was warn-only.
      2. `repo / candidate` evaluates to `candidate` itself when `candidate`
         is an absolute path (`pathlib` join semantics: joining an absolute
         path replaces the left operand entirely), so an absolute override
         resolves outside the repository, not under it, even though this
         docstring has always claimed the value must exist as a directory
         *under the repo*. In practice every absolute candidate already
         failed the `docs/`-prefix test above (an absolute POSIX path can
         never lexically start with `docs/`), so this never let a doc
         silently escape -- but that safety was incidental, not intentional,
         and it produces a real, avoidable misdirection: an absolute
         candidate that DOES exist as a directory (e.g. `/tmp`, or any
         other unrelated absolute path) was still *used* as the resolved
         root (just with the #270 MEDIUM-1 "outside docs/" warning
         attached), so every marked entry with real, correctly-placed gate
         files under the true default root still hard-failed the gate-file
         check -- exactly the misleading-error class #270 exists to prevent
         for a typo, reproduced here for an absolute path instead. An
         absolute candidate is now rejected outright (its own dedicated
         warning, falling back to the default) before the directory check
         even runs, so an ABSOLUTE override can no longer resolve outside
         the repo -- making the "under the repo" claim in this docstring
         hold for that specific escape route.

    MINOR-1 (fix-pass-1 on #294, Opus 5 review gate): the "under the repo"
    claim two paragraphs up is scoped to absolute overrides only, and does
    NOT hold for a RELATIVE escape -- `FEATURE_DOCS_ROOT | ../outside-dir`
    (a real directory that exists as a sibling of the repo, not inside it)
    is returned as-is with only the "outside docs/" warning attached, not
    rejected. Measured behaviorally inert: `_INDEX_ENTRY_RE` only ever
    captures `docs/`-prefixed index-line rels (see the paragraph two above),
    so `re.match(rf"{re.escape(feature_docs_root)}/...")` in
    `_is_deployed_folder()` never fires for a non-`docs/`-prefixed root and
    nothing outside the repo is ever stat'd or read as a result -- but the
    docstring wording itself overstated the guarantee. Left un-enforced
    deliberately rather than adding a second rejection path alongside the
    absolute-path one above: unlike an absolute override (which silently
    discards `repo` under pathlib join semantics -- a real correctness
    hazard fixed above), a relative escape still resolves genuinely UNDER
    the returned string's lexical path and is caught by the same
    already-warned "outside docs/" diagnostic, so the operator is told
    something is wrong either way.
    """
    const_path = repo / ".claude" / "project-constants.md"
    if const_path.is_file():
        text = const_path.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if _CONST_ROW_RE.match(line):
                cols = line.split("|")
                if len(cols) >= 3:
                    value = cols[2].strip().strip("`\"'").strip()
                    if value:
                        candidate = value.rstrip("/")
                        # MINOR-2a (fix-pass-1 on #294, Opus 5 review gate):
                        # test `posixpath.isabs(value)`, the PRE-rstrip Value
                        # cell, not `isabs(candidate)`. For every ordinary
                        # absolute path (`/tmp`, `/tmp/`, ...) the two agree
                        # -- `candidate` still starts with `/` either way --
                        # but a Value cell of exactly `/` (or `///`, etc.) is
                        # itself a real absolute-path override
                        # (`posixpath.isabs("/")` is True) that `rstrip("/")`
                        # empties to `""`, and `posixpath.isabs("")` is
                        # False, so this guard never fired for that one
                        # input: it fell through to the generic "not a
                        # directory under the repo" branch below with the
                        # empty string silently mis-displayed as the
                        # candidate ('`` `` is outside docs/`), and — because
                        # `repo / ""` is `repo` itself, which IS a directory
                        # — actually resolved to `.` (the repo root) rather
                        # than the intended absolute-path rejection.
                        if posixpath.isabs(value):
                            # ECK#294 item 2: `repo / candidate` silently
                            # discards `repo` when `candidate` is absolute
                            # (pathlib join semantics), so an absolute
                            # override can never actually resolve UNDER the
                            # repo the way this function's own docstring
                            # promises. Reject it outright, before the
                            # directory check below even runs, rather than
                            # relying on the (incidental) outside-`docs/`
                            # warning further down to catch it -- an
                            # absolute candidate that happens to exist as a
                            # directory (e.g. `/tmp`) would otherwise still
                            # be RETURNED and used, hard-failing the
                            # gate-file check for every marked entry even
                            # when the real gate files are correctly in
                            # place under the true default root.
                            display = candidate or value
                            return (
                                _DEFAULT_FEATURE_DOCS_ROOT,
                                f"WARN .claude/project-constants.md: "
                                f"FEATURE_DOCS_ROOT '{display}' is an "
                                "absolute path — an override must resolve "
                                "to a directory under the repo, never "
                                f"outside it — falling back to "
                                f"{_DEFAULT_FEATURE_DOCS_ROOT}",
                            )
                        if _dir_exists_case_sensitive(repo, candidate):
                            # #270 fix-pass-3 review finding 2 (LOW): test the
                            # NORMALIZED candidate, not the raw string --
                            # `candidate` can be lexically `docs/`-prefixed
                            # (`.startswith("docs/")` true) while still
                            # resolving outside `docs/` on disk, e.g.
                            # `docs/../elsewhere` with a real `elsewhere/`
                            # directory. `_dir_exists_case_sensitive()` above
                            # already resolves `..` correctly (see its own
                            # docstring), so the directory check itself was
                            # never wrong -- only this string-prefix test was,
                            # and it silently skipped the warning below for
                            # exactly the case it exists to catch.
                            normalized = posixpath.normpath(candidate)
                            if normalized != "docs" and not normalized.startswith(
                                "docs/"
                            ):
                                # #270 MEDIUM-1: `candidate` IS a real directory, so
                                # the "unusable value" fallback above does not
                                # apply and resolution is unchanged (still
                                # `candidate`, not the default) -- but
                                # `_INDEX_ENTRY_RE` only ever captures
                                # `docs/`-prefixed index-line paths (see its
                                # docstring above), so a root outside `docs/` can
                                # NEVER match a real compiled entry. Without this
                                # warning, a real (correctly-cased) directory
                                # outside `docs/` (e.g. `notdocs`, or a relative
                                # escape like `..`) silently produced the same
                                # misleading "does not currently have both
                                # DEPLOY-RECORD.md and RELEASE.md" error #270
                                # already fixed one level up, with zero
                                # explanation this time.
                                #
                                # A *capitalization* slip (e.g. `Docs/features`)
                                # does NOT reach this branch as of #391:
                                # `_dir_exists_case_sensitive()` above never
                                # treats a mismatched-case candidate as an
                                # existing directory (on any platform), so it
                                # falls into the "not a directory under the
                                # repo" branch below instead, which already
                                # explains the typo and falls back to the
                                # default root -- no misleading gate-files
                                # error at all, rather than this branch's
                                # "still fails, but now explained" trade-off.
                                return (
                                    # ECK#294 item 1: return the NORMALIZED
                                    # root here too, not the raw `candidate`
                                    # -- see the docstring paragraph above.
                                    # This branch's root can never match a
                                    # real compiled entry either way (it is
                                    # outside `docs/` by construction), so
                                    # this only makes the returned value
                                    # consistent with the no-warning branch
                                    # below; it does not change this
                                    # branch's observable behavior.
                                    normalized,
                                    f"WARN .claude/project-constants.md: "
                                    f"FEATURE_DOCS_ROOT '{candidate}' is outside "
                                    "docs/ — compiled index entries are always "
                                    "docs/-prefixed, so no deployed-feature marker "
                                    "can ever match this root",
                                )
                            # ECK#294 item 1: return the NORMALIZED
                            # candidate, not the raw string -- see the
                            # docstring paragraph above. `./docs/features`,
                            # `docs/./features`, and `foo/../docs/features`
                            # all resolve to a real `docs/features/`
                            # directory on disk and pass the `docs/`-prefix
                            # test above, but `_is_deployed_folder()`
                            # matches against this RETURNED string, not the
                            # filesystem -- returning the raw candidate made
                            # those three shapes warn (pre-#293) or resolve
                            # silently wrong (post-#293) instead of actually
                            # working.
                            return normalized, None
                        return (
                            _DEFAULT_FEATURE_DOCS_ROOT,
                            f"WARN .claude/project-constants.md: FEATURE_DOCS_ROOT "
                            f"resolves to '{candidate}', which is not a directory "
                            f"under the repo — falling back to "
                            f"{_DEFAULT_FEATURE_DOCS_ROOT}",
                        )
                break  # only one FEATURE_DOCS_ROOT row is expected
    return _DEFAULT_FEATURE_DOCS_ROOT, None


def _is_deployed_folder(repo: Path, rel: str, feature_docs_root: str) -> bool:
    """True when REL's `<feature_docs_root>/{folder}/` currently carries BOTH
    prune gate files. A doc not under `<feature_docs_root>/{folder}/` at all
    (no match) is never considered deployed -- a marker on such a doc always
    fails the freshness check below, which is the desired behavior: there
    is no gate-file pair to point at. FEATURE_DOCS_ROOT is resolved once per
    run by the caller (see _resolve_feature_docs_root()), not hardcoded to
    `docs/features`.
    """
    m = re.match(rf"{re.escape(feature_docs_root)}/([^/]+)/", rel)
    if not m:
        return False
    fdir = repo / feature_docs_root / m.group(1)
    return all((fdir / gate).is_file() for gate in _PRUNE_GATE_FILES)


# Fenced code blocks (#297, found by the Opus 5 review gate while reviewing
# #268-#271, during the adversarial check on that same PR's removal of
# `_has_source_body()`'s end anchor): a compiled context file that quotes an
# EXAMPLE `## Source:` heading inside a fenced block -- e.g. a doc that
# documents the sync-context compiled-body format itself -- must not have
# that example line read as a real structural heading, whether it is used to
# split the index/body regions (#295, below) or to answer "does REL have a
# compiled body" (`_has_source_body()`).
#
# Fix-pass-1 on #297 (BLOCKING-1, Opus 5 review gate on this same fix): the
# original implementation matched fence delimiters with a single regex,
# `re.compile(r"(?ms)^```[^\n]*\n.*?^```[^\n]*\n?")`, which treats *every*
# line starting with three backticks as an interchangeable delimiter and
# pairs them 1-2, 3-4, ... in document order, with no notion of fence
# LENGTH or CHARACTER. A CommonMark 4+-backtick fence wrapping a 3-backtick
# example -- a real, already-shipped case:
# scaffold/project/skills/README.md's own "Creating a New Skill" section,
# lines ~122-222, a ```` ```markdown ```` block wrapping a nested ```bash
# example -- reads its interior 3-backtick lines as delimiters too,
# desynchronizing the pairing for the rest of the text: everything between
# the resulting "stray" opener and the next unrelated marker, including
# real prose and real `## Source:` headings, was silently deleted. See
# `_strip_fenced_code()` below for the line-wise state machine that
# replaces the single regex, and the CommonMark fenced-code-block rules
# (https://spec.commonmark.org/0.31.2/#fenced-code-blocks) it implements.
#
# `_FENCE_MARKER_RE` matches a candidate fence-marker line: a run of 3+ of
# the SAME character (backtick or tilde -- CommonMark forbids mixing the
# two within one fence) starting at column 0. Group 1 is the run itself
# (so the state machine below can measure its exact character and length);
# group 2 is whatever trails it on the line -- an info string for an
# opener, or, for a line to qualify as this candidate's CLOSE, nothing but
# spaces/tabs (see `_strip_fenced_code()`).
#
# Zero leading whitespace is required, not CommonMark's permitted
# up-to-3-space indentation -- a deliberate deviation, not an oversight.
# Stage 3 / the kit's own generator never indents a fence (matching every
# fixture in this file's test suite, and the pre-existing `^```` anchor
# this replaces already assumed exactly this). Honoring indentation here
# would start treating fences nested inside a blockquote or list item --
# real, unrelated Markdown structure that may legitimately appear in a
# doc's compiled body -- as top-level compiled-body fences, silently
# swallowing whatever real content follows them: a new false-positive
# class parallel to the one this rewrite exists to fix, for no
# compensating benefit against this checker's actual input (compiled
# context files, not arbitrary indented Markdown).
#
# This deviation carries its OWN, symmetric risk, stated here for balance
# (#323 item 4): a column-0 opener whose spec-valid CommonMark closer
# happens to be indented is never recognized as closed by that line
# either, so the candidate keeps scanning past it -- an under-strip that
# can, in principle, run the "fence" long and over-strip real content
# further down before it finds (or fails to find) a column-0 closer.
# Reproduced synthetically; a real-corpus sweep across 1,590 files found
# zero production manifestations -- the 180 files that differ from a
# strict-CommonMark reference are 178 column-0-closer under-strips (the
# false-positive class this deviation exists to prevent, described above)
# and exactly 2 instances of this symmetric risk, both copies of the same
# file (`context/standards/devops-standards.md`), where every affected
# line sits inside the author's own example block -- a file outside this
# checker's actual input domain (compiled context files under
# `.claude/context/project/`), not a real compiled body.
#
# evolv-coder-kit#415 evaluation (requested alongside porting the same
# 3-rule tracker into compile-standards.py's rewrite_bundle_links() and
# plain-language-sweep.py's fence mask): this candidate-opener match, unlike
# those two, has no "open guard" -- it does not refuse to treat a backtick
# run as an opener when its own remainder contains a backtick. Left
# deliberately unchanged, for two reasons distinct from (additional to) the
# indent deviation reasoned about above:
#   1. This checker's close guard (the `run_length`/`fence_char` matching
#      plus whitespace-only-remainder check in `_strip_fenced_code()` below)
#      already rejects the specific failure mode the open guard exists to
#      prevent in the other two files -- a false opener pairing with the
#      WRONG closer. Here, a false opener still has to find a real,
#      length/char-matching, cleanly-closed candidate to pair with; failing
#      that, `close_idx is None` and the opener line is left untouched (see
#      the docstring above). A false opener that DOES find a matching
#      closer, though, is not harmless: the pair still strips everything
#      between them, which CAN destroy real content -- observed in
#      principle, though this exact shape occurs 0 times across all
#      tracked markdown in evolv-coder-kit, evolv-coder-kit-dev, and
#      evolv-coder-standards as of this check.
#   2. Adding it changes what a "candidate opener" is on this checker's
#      compiled-body input without an equivalent real-corpus verification
#      pass to the one the indent deviation above already has -- doing that
#      properly is exactly the kind of change this function's own history
#      (BLOCKING-1, #297, #323) says should not be made casually. Absent a
#      demonstrated failure on real compiled context files (none found; no
#      populated `.claude/context/project/` corpus was available to test
#      against during this evaluation), the narrower, already-verified
#      property stands.
#
# evolv-coder-kit#424: this file is intentionally NOT in the 5-copy
# fence-tracker lockstep group (bin/lib/md-fence-scanner.js,
# compile-standards.py, plain-language-sweep.py, doc-bloat-report.py,
# plain-language-check.sh) covered by tests/fence-tracker-differential.test.cjs
# -- the column-0-anchored, no-indent-tolerance deviation is deliberate, per
# the comment block above (~lines 981-995). See also
# evolv-coder-standards/scripts/check-brace-tokens.py's own third variant,
# r"^\s{0,3}(`{3,}|~{3,})" -- a different repo, out of scope here.
_FENCE_MARKER_RE = re.compile(r"^(`{3,}|~{3,})(.*)$")

# The region-split boundary (#295, found by the same review pass): anchored
# to a line start, exactly like `_INDEX_ENTRY_RE` and the reference
# implementation's own `SECTION_RE` (`r"(?m)^## Source: `([^`]+)`"`) already
# are. The OLD unanchored `str.find("## Source:")` cut the index region at
# the FIRST occurrence of that literal substring anywhere in the text --
# including inside an index-entry title/path, or plain prose in the `##
# Index` section that happens to mention it -- silently truncating every
# entry after that point out of `index_region` and into `body_region`,
# reported as "not in index" for docs that plainly are. Matching only a real
# line-start heading closes that hole without requiring the heading text
# itself to be a compiled body's `## Source: \`<rel>\`` (any line-start `##
# Source:` is a legitimate region boundary; which specific doc it names, if
# any, is `_has_source_body()`'s job, not this regex's).
_SOURCE_HEADING_START_RE = re.compile(r"(?m)^## Source:")


def _strip_fenced_code(text: str) -> str:
    """Remove every real fenced code block from TEXT (#297; rewritten
    fix-pass-1 for BLOCKING-1 -- see `_FENCE_MARKER_RE` above for why a
    single regex over the whole text could not do this).

    Line-wise state machine, not a whole-text regex: TEXT is scanned one
    line at a time. A line matching `_FENCE_MARKER_RE` at column 0 opens a
    CANDIDATE fenced region, recording `(char, run_length)` from its
    marker run. The candidate's close is the FIRST subsequent line whose
    own leading marker run is the SAME character and has length
    `>= run_length`, with nothing but spaces/tabs trailing that run
    (CommonMark 4.5: a closing fence "may be followed only by spaces or
    tabs, which are ignored" -- a line that merely starts with enough of
    the right character but has an info string or other text after it,
    e.g. a fence-content line that happens to look like an opener, does
    NOT close the candidate; it is scanned like every other interior line
    and never itself treated as a nested opener, matching CommonMark: fence
    *content* is literal, not reparsed for nested fence structure).

    "First" matters as much as "matching": the scan for a candidate's
    close stops at the very first qualifying line, never a later one --
    pairing one opener with a LATER, unrelated closer instead of its own
    nearest one (skipping past real content in between) is BLOCKING-1's
    failure mode restated in miniature, and is exactly what a
    lazy-vs-greedy regression in this state machine would reintroduce.

    If a close is found, the opener line, every interior line, and the
    closer line are all dropped from the output. If NO line anywhere in
    the rest of the text qualifies as this candidate's close, it is a
    genuinely unclosed/malformed fence. CommonMark itself says an unclosed
    opening fence consumes the rest of the containing block -- there is no
    "unterminated fence" error state in the spec -- but this checker only
    needs to avoid CORRUPTING real content it cannot positively identify
    as fenced, not to faithfully render the rest of the document as one
    giant code block, so only the unmatched opener LINE ITSELF is left
    untouched, and scanning resumes normally on the line after it (a later,
    independent, well-formed fence further down is still recognized and
    stripped on its own terms, rather than being swallowed as literal
    content of the abandoned opener). This is a deliberate, narrower
    safety property than full CommonMark fidelity -- never delete real
    content around a fence marker this function cannot conclusively pair,
    while still stripping every fence it CAN conclusively pair -- and it
    is the property the predecessor implementation's docstring claimed and
    did not actually have (BLOCKING-1): that claim only held when the
    unmatched opener happened to be the LAST fence marker in the document;
    it now holds for a stray opener anywhere in the text.

    Fence characters are backtick and tilde (```` ``` ```` and `~~~`,
    CommonMark 4.5). Honoring `~~~` was a gap the original backtick-only
    regex left open (a `~~~`-fenced fake `## Source:` heading was never
    stripped -- a lenient-direction false negative); this rewrite closes it
    as a natural consequence of implementing real fence-character
    semantics, not as a separate decision.

    Applied ONCE, upstream, to the whole post-`## Index` text in
    freshness() below -- BEFORE the index/body region split, not after.
    Order matters and the two are not equivalent: splitting first and then
    stripping each region separately would still let a fenced `## Source:`
    line sitting ahead of the real index entries decide the split point (the
    exact #295 class this same review pass also fixed), because the
    line-anchored split regex cannot tell a fenced line from a real one on
    its own. Stripping fences from the combined text first, then splitting
    the RESULT, closes both holes with one pass instead of bolting two
    separate fence-aware code paths together. `_has_source_body()` below
    also applies this same helper to its own `body_region` argument, purely
    as defense in depth for any future caller that passes it region text
    that was not already routed through freshness()'s upstream strip --
    stripping already-fenced-free text is an idempotent no-op, so doing it
    twice on the normal path costs a cheap extra scan and changes nothing.
    """
    lines = text.splitlines(keepends=True)
    out: list[str] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        body = line[:-1] if line.endswith("\n") else line
        opener = _FENCE_MARKER_RE.match(body)
        if not opener:
            out.append(line)
            i += 1
            continue
        fence_char = opener.group(1)[0]
        run_length = len(opener.group(1))
        close_idx = None
        for j in range(i + 1, n):
            candidate_body = lines[j]
            if candidate_body.endswith("\n"):
                candidate_body = candidate_body[:-1]
            closer = _FENCE_MARKER_RE.match(candidate_body)
            if not closer:
                continue
            if closer.group(1)[0] != fence_char or len(closer.group(1)) < run_length:
                continue
            if closer.group(2).strip(" \t\r"):
                # Trailing non-whitespace (an info string, or any other
                # text) -- not a valid close, just fence-content that
                # happens to start with a qualifying run. `\r` is in the
                # strip set alongside space/tab (#323 item 3): `body`
                # above only ever drops a trailing `\n`, so a raw CRLF
                # line here still carries a trailing `\r` on `group(2)`
                # -- without this, EVERY candidate closer on CRLF input
                # reads as "has trailing content" and none ever
                # qualifies, making this whole function a silent no-op
                # for CRLF text. Unreachable in production today (see
                # this function's own docstring: Path.read_text()
                # universal-newlines-normalizes before the call), but
                # free to fix and changes nothing on the LF path this
                # checker actually receives.
                continue
            close_idx = j
            break
        if close_idx is None:
            # Genuinely unclosed anywhere in the remaining text: leave the
            # opener line untouched and resume normal scanning -- see the
            # docstring above.
            out.append(line)
            i += 1
            continue
        i = close_idx + 1  # drop the opener, every interior line, and the closer
    return "".join(out)


def _has_source_body(body_region: str, rel: str) -> bool:
    """True when BODY_REGION (the compiled file's content after its first
    `## Source:` heading) still contains a `` ## Source: `REL` `` heading --
    the full compiled body Stage 3 writes for every non-pruned doc. Used in
    both directions by freshness(): a marked (`deployed — index only`) entry
    must never have one (ECK-DEV#64 review finding 2) -- a marker riding
    alongside a surviving body means the issue's entire measured token
    saving silently never materializes even though --check is green -- and,
    inverted, a genuinely UNMARKED entry must always have one (#268) -- its
    absence means /sync-context wrote the index line but dropped the body.

    Deliberately NOT end-anchored (#268 fix-pass-3 review finding 1, HIGH):
    an earlier version required the heading line to end immediately after
    the closing backtick (only trailing whitespace tolerated), which reads
    any trailing annotation on the heading -- e.g. Stage 3's own prescribed
    `` (summarized — headings/requirements/decisions) `` suffix for a
    domain over 50KB (SKILL.md Stage 3 step 1), or a `` (3.2 KB) `` size
    note -- as "the body section is missing". That is a live false
    *positive* for #268's unmarked-entry check (a real, present body gets
    flagged as absent) and a live false *negative* for #266's marked-entry
    check (an annotated body riding alongside a prune marker goes
    undetected). Dropping the end anchor fixes both directions at once and
    matches the reference implementation this port is adapted from
    (evolv-ultra's `SECTION_RE`, which has no end anchor either). The
    closing backtick plus `re.escape(rel)` alone is what guarantees no
    prefix collision (`docs/adrs/ADR-1.md` cannot match a
    `` ## Source: `docs/adrs/ADR-11.md` `` heading) -- callers still only
    need to know a real, complete `REL` heading exists somewhere in the
    region, not what (if anything) trails it on that line.

    BODY_REGION is stripped of ```-fenced code blocks (see
    `_strip_fenced_code()` above, #297) before scanning -- a heading quoted
    inside a fenced example (e.g. a doc that documents this very compiled-
    body format) must not satisfy this check for a doc whose real body was
    never compiled. freshness() below already passes in pre-stripped text,
    so this is defense in depth, not the primary strip point -- see
    `_strip_fenced_code()`'s own docstring for why the primary strip has to
    happen upstream of the index/body split instead.
    """
    pattern = re.compile(rf"(?m)^## Source: `{re.escape(rel)}`")
    return bool(pattern.search(_strip_fenced_code(body_region)))


_CONST_PROJECT_KEY_RE = re.compile(r"^\|\s*PROJECT_KEY\s*\|")


def _resolve_sync_command(repo: Path) -> str:
    """Resolve this project's actual /sync-context command name for
    operator-facing remediation hints (#335): a project-scoped
    /<key>:sync-context form when PROJECT_KEY is resolvable from
    project-constants.md, falling back to the historical bare
    /sync-context otherwise (no file, no row, a blank Value cell, or a
    Value cell that is itself an unresolved PROJECT_KEY install token --
    the row's value still literally unsubstituted) -- the same "no
    override attempted, stay with the default" posture
    _resolve_feature_docs_root() takes above, not an error. Mirrors
    sync-context/SKILL.md's own compatibility story (#291): step 2 now
    writes the project-scoped form and step 5 clause (b) still recognizes
    the historical bare form for files it already stamped before that
    change. Deliberately written without a bracketed literal form of
    PROJECT_KEY anywhere in this docstring (#283/#321 precedent) -- it has no
    universal default the way FEATURE_DOCS_ROOT does, so a literal
    bracketed mention here would itself install as a leaked, resolved, or
    self-refuting token in the same way this issue exists to fix elsewhere
    in this file.

    NOT used for the `CHECK {fname}: missing` template freshness() emits
    below -- that exact literal is a develop/SKILL.md Stage 1 step 9
    consumed contract and must stay the historical bare form (see this
    module's docstring and tests/check-context-sync.test.cjs's test
    "PROJECT_KEY=ACME: a wired remediation hint resolves
    /acme:sync-context, while the missing-file template stays the
    historical bare literal (#342 finding A)").
    Every OTHER `run`/`re-run` remediation hint in this file calls this
    resolver instead (#335).
    """
    const_path = repo / ".claude" / "project-constants.md"
    if const_path.is_file():
        text = const_path.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            if _CONST_PROJECT_KEY_RE.match(line):
                cols = line.split("|")
                if len(cols) >= 3:
                    value = cols[2].strip().strip("`\"'").strip()
                    if value and not value.startswith(("{", "<")):
                        return f"/{value.lower()}:sync-context"
                break  # only one PROJECT_KEY row is expected
    return "/sync-context"


def freshness(
    repo: Path, taxonomy: Taxonomy, docs: list[DocInfo]
) -> tuple[list[str], list[str]]:
    """--check's freshness pass. Returns `(errors, warnings)`.

    Deployed-feature prune marker validation (ECK-DEV#64) checks exactly the
    THREE invariants that are mechanically verifiable from repo content
    alone (an earlier draft of this docstring claimed two -- invariant 3
    below was missing entirely, see ECK-DEV#64 review finding 2):

      1. marker => gate files present: a `deployed — index only` entry's
         `docs/features/{folder}/` (FEATURE_DOCS_ROOT resolved at
         runtime from project-constants.md, default `docs/features` -- see
         _resolve_feature_docs_root()) must currently carry BOTH
         DEPLOY-RECORD.md and RELEASE.md (catches a folder with only one
         gate file, gate files deleted after the compile, or a marker on a
         doc that was never under FEATURE_DOCS_ROOT to begin with).
      2. core/adr context files are never marked: project-wide types must
         never carry the marker, independent of gate-file state.
      3. marker => no body: a marked entry must never still carry a
         `` ## Source: `<rel>` `` compiled body section. The marker's whole
         point is that the index line becomes the doc's entire compiled
         representation -- a marker riding alongside a surviving body means
         /sync-context appended the marker (Stage 3) without deleting the
         body it had just compiled (Stage 2), and the issue's entire
         measured benefit (compiled context file size reduction) silently
         never happens even though this gate is green.

    A malformed/near-miss marker (wrong punctuation, wrong case -- Stage 3
    hand-appends the marker text since --emit-index never emits it, see
    SKILL.md Stage 3 activity 3) is reported as an unrecognized trailing
    suffix, distinct from "doc missing from index", so a broken marker
    points the operator at the right problem instead of the wrong one. A
    malformed marker is deliberately NOT required to have a body (below) --
    it already gets its own distinct diagnostic here, and piling a second
    error about the same underlying "the marker text is wrong" defect would
    not point the operator at anything new.

    Mirror invariant (#268): a genuinely UNMARKED index entry (no trailing
    suffix at all, not even a malformed one) must still carry its
    `` ## Source: `<rel>` `` compiled body section. This is invariant 3
    above turned inside out -- there, a marker riding alongside a surviving
    body means the token-saving benefit never happened; here, a body
    silently missing from an entry that was never marked for pruning means
    /sync-context wrote the index line for an accepted doc but dropped its
    body (a compile error on one doc, a truncated write, a hand-edit).
    --check was previously green for this case: the entry is in the index,
    its hash matches, it carries no prune marker, so nothing looked at
    whether the body existed. Agents then read a context file whose index
    advertises a doc whose content is absent -- the same silent-drop class
    #59 exists to close, one level down.

    Deliberately NOT checked here: the marker's active-feature carve-out
    (SKILL.md Stage 2 step 3 — never prune the feature `update-lifecycle.js
    read`'s `.active_feature` resolves to, even if it already has both gate
    files from an earlier deploy). Verifying that would require this script
    to resolve the same lifecycle state `update-lifecycle.js` does
    (`.claude/features.json` plus its v6+ split-file/legacy-`lifecycle.json`
    fallback) -- state this checker has zero other dependency on. That half
    of the rule is enforced at authoring time instead. One consequence this
    accepts: a doc mis-pruned while it is the active feature will pass
    --check cleanly whenever its folder happens to carry gate files from an
    earlier deploy (e.g. a shipped feature reopened for a hotfix) -- the
    marker IS backed by real gate files, which is all this function checks.
    The inverse is enforced, though: this function never requires a
    gate-file-complete doc to be pruned, so an agent that correctly leaves
    the active feature un-pruned is never flagged for it.
    """
    errors: list[str] = []
    warnings: list[str] = []
    ctx_dir = repo / ".claude" / "context" / "project"
    accepted_typed = {
        d.rel: d.type for d in docs if is_synced_status(d.status) and d.type
    }
    feature_docs_root, root_warning = _resolve_feature_docs_root(repo)
    if root_warning:
        warnings.append(root_warning)
    # #335: every remediation hint below except the "missing" template two
    # lines down (a develop/SKILL.md Stage 1 step 9 consumed contract, #342
    # -- see _resolve_sync_command()'s own docstring) names this project's
    # actual command instead of the historical bare /sync-context form.
    sync_cmd = _resolve_sync_command(repo)

    for fname, types in taxonomy.output_files.items():
        f = ctx_dir / fname
        if not f.exists():
            errors.append(f"CHECK {fname}: missing — run /sync-context")
            continue
        text = f.read_text(encoding="utf-8")
        if "## Index" not in text:
            errors.append(
                f"CHECK {fname}: no `## Index` section — stale format, re-run {sync_cmd}"
            )
            continue
        # #295/#297: strip ```-fenced code blocks BEFORE splitting (see
        # `_strip_fenced_code()`'s docstring for why that order, not the
        # reverse, is required), then split on a line-anchored `## Source:`
        # match (`_SOURCE_HEADING_START_RE`) rather than the old unanchored
        # `str.find` -- see that regex's own comment above for the failure
        # mode each half closes.
        after_index = _strip_fenced_code(text.split("## Index", 1)[1])
        m = _SOURCE_HEADING_START_RE.search(after_index)
        if m:
            index_region = after_index[: m.start()]
            body_region = after_index[m.start() :]
        else:
            index_region = after_index
            body_region = ""
        entries: dict[str, str] = {}
        pruned: dict[str, bool] = {}
        malformed: dict[str, str] = {}
        # Rels with NO trailing suffix at all -- not even a malformed one
        # (see `malformed` above, which is a distinct, already-diagnosed
        # case). Populated alongside `pruned`/`malformed` below so the
        # mirror-invariant check (#268) can tell "cleanly unmarked" apart
        # from "marker present but broken" without re-deriving it from
        # `pruned` (which is `False` for both).
        unmarked: set[str] = set()
        for m in _INDEX_ENTRY_RE.finditer(index_region):
            rel, want_hash, raw_suffix = m.group(1), m.group(2), m.group(3)
            entries[rel] = want_hash
            # Belt-and-braces alongside the `\S` requirement in
            # _INDEX_ENTRY_RE above (ECK-DEV#64 fix-pass-2 review finding
            # NEW-1): an empty stripped suffix collapses to None rather than
            # falling into the malformed-marker branch below.
            suffix = (raw_suffix.strip() or None) if raw_suffix else None
            if suffix is None:
                pruned[rel] = False
                unmarked.add(rel)
            elif suffix == _PRUNE_MARKER_SUFFIX:
                pruned[rel] = True
            else:
                pruned[rel] = False
                malformed[rel] = suffix
        expected = {rel for rel, typ in accepted_typed.items() if typ in types}

        for rel in sorted(expected - set(entries)):
            errors.append(
                f"CHECK {fname}: accepted `{rel}` not in index — re-run {sync_cmd}"
            )
        for rel in sorted(set(entries) - expected):
            errors.append(
                f"CHECK {fname}: index lists `{rel}` but it is no longer an accepted "
                f"doc for this file — re-run {sync_cmd}"
            )
        for rel, suffix in sorted(malformed.items()):
            errors.append(
                f"CHECK {fname}: `{rel}` has an unrecognized trailing marker "
                f"`{suffix}` — expected exactly `{_PRUNE_MARKER_SUFFIX}` (a "
                "malformed/near-miss 'deployed — index only' prune marker, "
                "not a doc missing from the index)"
            )
        for rel, is_pruned in sorted(pruned.items()):
            if not is_pruned:
                continue
            if fname in _NEVER_PRUNED_OUTPUT_FILES:
                errors.append(
                    f"CHECK {fname}: `{rel}` is marked '{_PRUNE_MARKER_TEXT}' but "
                    f"{fname} holds project-wide types — core/adr entries must "
                    "never be pruned"
                )
            if not _is_deployed_folder(repo, rel, feature_docs_root):
                errors.append(
                    f"CHECK {fname}: `{rel}` is marked '{_PRUNE_MARKER_TEXT}' but its "
                    f"feature folder does not currently have both "
                    f"{' and '.join(_PRUNE_GATE_FILES)} — re-run {sync_cmd}"
                )
            if _has_source_body(body_region, rel):
                errors.append(
                    f"CHECK {fname}: `{rel}` marked '{_PRUNE_MARKER_TEXT}' but a "
                    "body section exists"
                )
        # Scoped to `unmarked & expected` (#268 LOW-1), NOT every unmarked
        # entry: an entry already flagged above as "no longer an accepted
        # doc" (rel in `entries` but not `expected`) or "no longer exists on
        # disk" (checked below) is not in `expected` either, so intersecting
        # excludes it here -- the same rationale that already excludes
        # malformed markers from this loop (see freshness()'s docstring)
        # applies verbatim: a doc that is not currently expected to be in
        # this index at all does not need a SECOND, redundant diagnostic
        # about its missing body on top of the one it already got.
        for rel in sorted(unmarked & expected):
            if not _has_source_body(body_region, rel):
                errors.append(
                    f"CHECK {fname}: `{rel}` is in the index but its `## Source:` "
                    f"body section is missing — re-run {sync_cmd}"
                )
        for rel, want_hash in sorted(entries.items()):
            src = repo / rel
            if not src.is_file():
                errors.append(
                    f"CHECK {fname}: indexed `{rel}` no longer exists on disk — "
                    f"re-run {sync_cmd}"
                )
                continue
            got_hash = compute_hash(src)
            if got_hash != want_hash:
                errors.append(
                    f"CHECK {fname}: `{rel}` changed since last compile (index "
                    f"sha256:{want_hash}, current sha256:{got_hash}) — re-run {sync_cmd}"
                )
    return errors, warnings


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _sanitize_for_line(msg: str) -> str:
    """Collapse embedded CR/LF in MSG to a single space before it is printed
    (#342 item 2). Every diagnostic this checker emits is meant to be
    exactly ONE physical stderr line -- the `::error::` prefix, the
    `CHECK `/`LINT ` split, and every external consumer's line-anchored
    grep (e.g. develop/SKILL.md Stage 1 step 9's `^::error::CHECK ... $`,
    #317) all assume that invariant. LINT messages place `d.rel` -- a real
    filesystem path, and POSIX filenames may legally contain '\n' -- at
    the very front of the message, ahead of any backtick, so a
    maliciously-named doc could otherwise smuggle in a second, well-
    formed-looking `::error::CHECK ...: missing — run /sync-context` line
    disguised as an independent, genuine finding. The CHECK side of this
    same class was closed for develop's specific consumption by #317
    instead (a SKILL.md-side grep that rejects any backtick between
    `CHECK ` and the fixed tail, since every rel-bearing CHECK template
    always backtick-quotes its rel) -- sanitizing at the diagnostic print
    site closes the underlying class at the source instead, rather than
    requiring every consumer to defend against it separately.

    CORRECTED SCOPE (fix-pass on #342, Opus 5 review gate, finding B): an
    earlier version of this docstring claimed "sanitizing at this single
    print site ... covering LINT's un-backticked leading rel and any
    future caller alike." Measured, that overstated it -- of the four
    `d.rel`-adjacent print sites in this file at the time, only two
    (main()'s warnings loop and its `::error::` errors loop, both below)
    called this function; `--emit-index`'s own index-line print
    (`- \\`{rel}\\` (sha256:...)`) did not, despite reading the identical
    rglob-sourced `rel` and being the existing caller whose raw, unsanitized
    output sync-context/SKILL.md Stage 3 pastes verbatim into the compiled
    context file this same checker later parses via --check -- not a
    hypothetical future caller, an already-shipped one. Now applied at all
    four sites that print filesystem- or argv-sourced text: the warnings
    loop, the errors loop, the `--emit-index` index-line loop, and
    `_die_contract()`'s own `::error::` line (a weaker, argv-sourced-only
    vector, closed for consistency rather than left as the one remaining
    gap). The claim holds for those four, measured; it is not a guarantee
    for a genuinely new call site added later without also routing its
    output through this function.

    Trade-off worth stating explicitly (#365): closing this forgery path
    for `--emit-index` has a permanent, intentional side effect on a doc
    whose real filename contains a literal '\n' -- its compiled `## Index`
    line collapses that '\n' to a space, but `collect_docs()`'s own
    `rel` for that same doc (via `Path.relative_to().as_posix()`, never
    routed through this function) still carries the real newline, so
    freshness()'s `expected` vs. `entries` comparison can never byte-match
    the two again; such a doc is reported "not in index" by `--check`
    forever, even immediately after a correct `--emit-index` paste. This is
    the intended trade -- forgeability, not compilability, is what this
    function exists to guarantee -- but it is a real, observable behavior
    change worth knowing about rather than discovering via a permanently
    red gate.

    The mismatch is symmetric, and both halves fire together on the exact
    same doc (verified empirically, not just reasoned about): `freshness()`'s
    `expected - entries` loop reports the raw, newline-carrying `rel` as
    "not in index" (above), while its `entries - expected` loop
    simultaneously reports the sanitized, space-collapsed `rel` actually
    present in the compiled index as `` CHECK {fname}: index lists `{rel}`
    but it is no longer an accepted doc for this file `` -- because the two
    strings never equal each other, each is missing from the other's set,
    so `--check` emits BOTH diagnostics for what is really one doc, not two.
    A third, distinct diagnostic piles on top of those two: the same
    sanitized `rel` is also used as the `entries` dict key in the final
    per-entry loop (`src = repo / rel`), and no real file exists at that
    space-collapsed path (the real file on disk still has the newline), so
    `` indexed `{rel}` no longer exists on disk `` fires as well -- three
    errors for what is really one doc. There is no remediation for any of
    them beyond renaming the doc; the "no longer
    accepted" wording is misleading in this specific case (the doc IS
    accepted -- only its compiled index key differs from its real `rel`).
    """
    return msg.replace("\r\n", " ").replace("\n", " ").replace("\r", " ")


def main() -> int:
    # #335: resolve the project-scoped command name for the --emit-index
    # help text below too (the ninth of the nine bare-/sync-context sites
    # this issue found). argparse's help strings are static -- built once
    # at add_argument() time, before --repo is even parsed -- so this one
    # site necessarily uses the DEFAULT two-parents-up repo path rather
    # than any --repo override; a real --repo pointed at a different
    # project's PROJECT_KEY only ever affects this static help text's
    # cosmetic wording, never --check/lint/--hash's actual behavior below.
    #
    # NIT F fix-pass (Opus 5 review gate on #335/#342): this line runs
    # unconditionally at the top of main(), including on the --hash
    # early-exit path a few lines below, which never touched
    # `Path(__file__).resolve().parents[2]` before #335 added this line --
    # a filesystem depth <= 2 (this script living at or near the root, e.g.
    # a container/test layout with no real repo above it) raises
    # IndexError there and would now crash even a plain --hash invocation
    # that has nothing to do with PROJECT_KEY or the --emit-index help
    # text. Guarded the same way _resolve_feature_docs_root()'s own
    # unusable-value branches degrade instead of erroring: fall back to
    # the bare literal (this static help text's own eventual fallback
    # anyway) rather than propagate.
    try:
        _help_sync_cmd = _resolve_sync_command(Path(__file__).resolve().parents[2])
    except IndexError:
        _help_sync_cmd = "/sync-context"
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--check",
        action="store_true",
        help="also verify compiled context files against the accepted-doc set (CI gate)",
    )
    ap.add_argument(
        "--hash",
        metavar="FILE",
        help="print sha256:<12-hex> for FILE and exit (used for ad hoc/manual checks)",
    )
    ap.add_argument(
        "--emit-index",
        metavar="CONTEXT_FILE",
        help=(
            "print the ready-to-paste `## Index` block for CONTEXT_FILE (e.g. "
            "adr-context.md) built from the current accepted-doc set, and exit "
            f"(used by {_help_sync_cmd} Stage 3 — never hash docs by hand)"
        ),
    )
    ap.add_argument(
        "--repo",
        default=None,
        help="repo root (default: two parents up from .claude/scripts/)",
    )
    args = ap.parse_args()

    if args.hash:
        p = Path(args.hash)
        if not p.is_file():
            _die_contract(f"--hash target {p} is not a file.")
        print(f"sha256:{compute_hash(p)}")
        return 0

    repo = (
        Path(args.repo).resolve() if args.repo else Path(__file__).resolve().parents[2]
    )
    if not (repo / "docs").is_dir():
        _die_contract(f"{repo / 'docs'} not found — nothing to lint.")
    skill_path = repo / ".claude" / "skills" / "sync-context" / "SKILL.md"
    if not skill_path.exists():
        _die_contract(
            f"{skill_path} not found — cannot load the type taxonomy.",
            remedy="deploy the sync-context skill to this project",
        )

    taxonomy = parse_skill_taxonomy(skill_path)
    docs = collect_docs(repo, taxonomy)

    if args.emit_index:
        if args.emit_index not in taxonomy.output_files:
            _die_contract(
                f"--emit-index {args.emit_index} is not a recognized output file "
                "— see the Output Files table in sync-context/SKILL.md."
            )
        types = taxonomy.output_files[args.emit_index]
        matches = sorted(
            d.rel for d in docs if is_synced_status(d.status) and d.type in types
        )
        if not matches:
            print("(no accepted docs of this type)")
        else:
            for rel in matches:
                # #342 fix-pass, finding B (Opus 5 review gate): `rel` is the
                # same rglob-sourced filesystem path as LINT's un-backticked
                # `d.rel` (see _sanitize_for_line()'s own docstring) -- here
                # it sits AHEAD of its own closing backtick instead
                # (`- \`{rel}\` (sha256:...)`), which is exactly as forgeable:
                # an embedded '\n' in a real POSIX filename lets one accepted
                # doc's index line masquerade as two, the second one a
                # forged, well-formed-looking standalone entry for a
                # completely different (attacker-chosen) path and hash. This
                # is the existing --emit-index caller the #342 fix-pass-1
                # docstring claimed was covered but was not (measured) --
                # and its output is what sync-context/SKILL.md Stage 3
                # pastes verbatim into the compiled context file this same
                # checker later parses, so an unsanitized forge here is not
                # theoretical: it reaches this checker's own --check input.
                print(
                    f"- `{_sanitize_for_line(rel)}` (sha256:{compute_hash(repo / rel)})"
                )
        return 0

    errors, warnings = lint(docs, taxonomy)
    if args.check:
        fresh_errors, fresh_warnings = freshness(repo, taxonomy, docs)
        errors += fresh_errors
        warnings += fresh_warnings

    for w in warnings:
        print(_sanitize_for_line(w), file=sys.stderr)

    if errors:
        for e in errors:
            print(f"::error::{_sanitize_for_line(e)}", file=sys.stderr)
        print(
            f"\n{len(errors)} error(s), {len(warnings)} warning(s). Exit 1: fix the DOCS.",
            file=sys.stderr,
        )
        return 1

    scope = "lint + freshness" if args.check else "lint"
    scanned = sum(1 for d in docs if is_synced_status(d.status))
    print(
        f"context-sync {scope}: OK ({scanned} accepted doc(s) scanned, "
        f"{len(warnings)} warning(s))."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
