#!/bin/bash
# _common.sh — shared prelude sourced by all ECK hooks that use jq.
# Not a hook itself; not registered in settings.json.
#
# Provides:
#   - jq presence check that exits 2 if missing (loud fail, not silent approve)
#   - _sha256: portable SHA-256 hex (sha256sum on Linux/Git Bash, shasum on macOS)
#   - _normalize_path: convert backslashes to forward slashes for cross-platform
#     pattern matching on Claude Code's tool_input.file_path
#   - _read_project_type: column-anchored, range-validated PROJECT_TYPE reader
#     shared by hitl-approval.sh, security-gate.sh, detect-secrets.sh
#
# See issues: #36 (jq silent failure), #37 (shasum portability), #38 (path bypass),
# #430 (PROJECT_TYPE substring-match + unconditional-exit + no-range-check bugs),
# #441 (_sha256 truncated to 8 hex chars, giving Tier-2 session ids — derived
# by hashing transcript_path when session_id is absent — a ~1-in-4-billion
# collision surface across a project's archive history; 16 hex chars quarters
# that surface again. Cosmetic either way: this only matters if session
# grouping ever becomes load-bearing, which it is not today).

if ! command -v jq >/dev/null 2>&1; then
  echo "ECK hook error: jq not found on PATH." >&2
  echo "All ECK hooks require jq to parse Claude Code input." >&2
  echo "Install: 'winget install jqlang.jq' on Windows, 'brew install jq' on macOS, or https://jqlang.github.io/jq/" >&2
  exit 2
fi

_sha256() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum | head -c 16
  else
    shasum -a 256 | head -c 16
  fi
}

_normalize_path() {
  printf '%s' "$1" | tr '\\' '/'
}

# _read_project_type: extract and validate PROJECT_TYPE (1-5) from a
# project-constants.md file. Replaces the awk one-liner formerly inlined
# in each of the three callers below (ECK #430), which had three bugs:
#
#   1. /PROJECT_TYPE/ was an unanchored substring match — it matched any
#      line merely containing the string, including a PROJECT_TYPE_LABEL
#      row, prose that mentions PROJECT_TYPE, or a fenced-code mention.
#   2. `exit` sat outside the `if`, so the FIRST matching line ended the
#      scan whether or not it produced a value — a false-positive match
#      ahead of the real data row silently zeroed out the result.
#   3. No range validation — `| PROJECT_TYPE | 99 |` yielded `99` and
#      strict-tier logic ran unconditionally.
#
# Fix: column-anchor on trimmed $2 == "PROJECT_TYPE" (fixes 1), nest `exit`
# inside that match so a false-positive row is skipped rather than ending
# the scan (fixes 2), and validate the extracted value is a single digit
# 1-5 -- lexically, via `v ~ /^[1-5]$/` in the AWK PROGRAM itself, not an
# arithmetic `-ge`/`-le` comparison in the bash wrapper -- before trusting
# it (fixes 3). Lexical anchoring matters: bash's `test` is decimal, so an
# arithmetic check treats `04` as 4 and lets it through as a string despite
# not being "a single digit 1-5"; the AWK regex rejects it outright, per the
# INVALID_LEVEL contract in primitives/core/mode/read-dev-rigor.md
# ("outside 1-5 -> standard default and warn").
#
# The AWK PROGRAM below (not this bash wrapper) is also duplicated,
# byte-for-byte, at two sites in scaffold/project/skills/start-project/
# SKILL.md, because that file is agent-read Markdown and cannot source
# this script. tests/hooks/common-project-type.test.sh asserts all three
# copies stay identical (a repo-wide sweep, not just within the two known
# files) — keep them in lockstep on any future edit. Putting the lexical
# range check inside this shared string (rather than as separate,
# independently-written validation at each of the three call sites) is
# deliberate: it means the lockstep guard alone is sufficient to catch a
# future validation divergence too, not just an extraction divergence.
#
# Usage: LEVEL=$(_read_project_type "$file")
# Always prints a valid integer 1-5 to stdout (default 3 on any missing,
# malformed, or out-of-range input). Emits a warning to stderr whenever a
# PROJECT_TYPE row was found but its value did not pass the AWK PROGRAM's
# validation above -- out-of-range (99, 0), lexically malformed (04, -1,
# 3.5), non-numeric (N/A), or an empty value cell -- per read-dev-rigor.md's
# INVALID_LEVEL contract. Does NOT warn when the row (or the file) is
# absent entirely -- that is read-dev-rigor.md's separate MISSING_CONSTANTS
# contract, which defaults silently by design. Distinguishing those two
# cases needs a second, presence-only lookup (below) that is deliberately
# NOT part of the shared canonical string above: the two Markdown sites
# never warn, so they have no need for it, and it carries no value
# validation of its own to keep in lockstep.
_read_project_type() {
  local file="${1:-}"
  local raw found

  raw=$(awk -F'|' '{ f=$2; gsub(/[[:space:]]/,"",f); if (f=="PROJECT_TYPE") { v=$3; gsub(/[[:space:]]/,"",v); if (v ~ /^[1-5]$/) print v; exit } }' "$file" 2>/dev/null)

  if [ -n "$raw" ]; then
    printf '%s\n' "$raw"
    return 0
  fi

  found=$(awk -F'|' '{ f=$2; gsub(/[[:space:]]/,"",f); if (f=="PROJECT_TYPE") { v=$3; gsub(/[[:space:]]/,"",v); print "FOUND:" v; exit } }' "$file" 2>/dev/null)
  if [ -n "$found" ]; then
    echo "ECK hook warning: PROJECT_TYPE '${found#FOUND:}' in $file is missing, malformed, or outside 1-5 -- using standard default (3)" >&2
  fi
  printf '%s\n' 3
}
