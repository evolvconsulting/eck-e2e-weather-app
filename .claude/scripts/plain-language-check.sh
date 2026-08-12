#!/usr/bin/env bash
# Plain-language checker for docs/guides/writing-style.md.
#
# Finds academic jargon in PROSE. Deliberately ignores:
#   - fenced code blocks and inline `code`
#   - ALL_CAPS identifiers (MAX_PLANE_COUNT keeps its PLANE)
#   - markdown link targets and URLs
#
# Warns. Never blocks. It only knows the word list -- a clean run is not proof
# the writing is clear.
#
# Usage:
#   plain-language-check.sh <file>...     check specific files
#   plain-language-check.sh --staged      check staged files
#   plain-language-check.sh --report      whole-repo counts, worst files first
#   plain-language-check.sh --report --scope=living   skip docs/features/**
set -uo pipefail

# term<TAB>replacement
read -r -d '' TERMS <<'EOF' || true
arm	branch/path, or name it ("the PERSON path")
arms	branches/paths, or name them
plane	layer/stage, or name the schema or table
planes	layers/stages
hermetic	offline, self-contained, no network
hermetically	offline, with no network
provenance	where it came from, source
idempotent	safe to run twice
idempotency	safe to run twice
load-bearing	required, cannot be removed
substrate	the table, storage, where it's written
discriminates	tells apart, identifies, picks
discriminate	tell apart, identify, pick
discriminating	that tells apart
discriminator	what tells them apart
vacuous	empty, always true, proves nothing
vacuously	trivially, in a way that proves nothing
monotonic	only goes one way, never decreases
monotonically	only ever one direction
orthogonal	unrelated, independent
correct-by-construction	cannot go wrong by design
tautological	always true, proves nothing
tautology	something always true, proving nothing
silent-dark	nothing ran and nobody noticed
ratchet	only tightens, never loosens
adversarial	try to disprove it
adversarially	by trying to disprove it
non-trivial	hard -- or say how hard
leverage	use
leveraging	using
utilize	use
utilizing	using
facilitate	help, let, allow
instantiate	create
instantiated	created
subsume	absorb, replace
subsumed	absorbed, replaced
obviate	remove the need for
obviates	removes the need for
elide	skip, leave out
elided	skipped, left out
nomenclature	naming
aforementioned	this, that, or repeat the name
heretofore	until now
thereof	of it
wherein	where
EOF

strip_noise() {
  # fenced code -> gone; inline code -> gone; ALL_CAPS ids -> gone; urls/links -> gone
  #
  # Fence detection is the same 3-rule CommonMark state machine ported into
  # bin/lib/md-fence-scanner.js (evolv-coder-kit#414) and
  # compile-standards.py / plain-language-sweep.py (#415/#418): unbounded
  # indent (a fence nested in a list item can be indented 4+ spaces and is
  # still a fence), an open guard that refuses a backtick fence whose
  # remainder itself contains a backtick, and a close guard that only
  # closes a same-char, same-or-longer-length candidate when its trailing
  # remainder is whitespace-only. The prior
  # `/^[[:space:]]*```/{f=!f; next} !f` toggle had none of that and never
  # recognized `~~~` fences at all (#419) -- reimplemented here in awk
  # rather than shelling out to python3/node, since this script is invoked
  # live on every Write/Edit inside a *consumer* project where only
  # scaffold/project/scripts/* ships (not this repo's bin/lib/), and awk is
  # already a hard dependency of this exact function.
  #
  # evolv-coder-kit#424: one of 5 copies kept in lockstep (by test, not a
  # shared module -- see #424) with bin/lib/md-fence-scanner.js (the
  # canonical reference), compile-standards.py, plain-language-sweep.py, and
  # doc-bloat-report.py. See tests/fence-tracker-differential.test.cjs.
  #
  # KNOWN GAP (#424 AC-3, deferred): unlike md-fence-scanner.js and
  # plain-language-sweep.py, this tracker has no frontmatter awareness -- a
  # fence-like marker inside a YAML frontmatter block is (wrongly) treated
  # as a real fence opener. Verified 0 real-world impact across the tracked
  # corpus at authoring time; see the "frontmatter-awareness gap" describe
  # block in tests/fence-tracker-differential.test.cjs for the full
  # reasoning and the pinned regression test.
  awk '
    {
      line = $0
      rest = line
      sub(/^[[:space:]]*/, "", rest)
      ch = substr(rest, 1, 1)
      is_marker = 0
      if (ch == "`" || ch == "~") {
        n = length(rest); i = 1
        while (i <= n && substr(rest, i, 1) == ch) i++
        run_len = i - 1
        if (run_len >= 3) { is_marker = 1; remainder = substr(rest, i) }
      }
      if (is_marker) {
        if (!in_fence) {
          # Open guard: refuse to open a backtick fence whose remainder
          # itself contains a backtick -- ordinary prose, not a real opener.
          if (ch != "`" || index(remainder, "`") == 0) {
            in_fence = 1; fence_ch = ch; fence_len = run_len
            print ""; next
          }
          # else: guard fails -- falls through, printed as ordinary prose
          # below (in_fence is still 0).
        } else if (ch == fence_ch && run_len >= fence_len) {
          # Close guard: only close when the trailing remainder is
          # whitespace-only.
          trimmed = remainder
          gsub(/[[:space:]]/, "", trimmed)
          if (trimmed == "") {
            in_fence = 0; fence_ch = ""; fence_len = 0
            print ""; next
          }
          # else: guard fails -- fence stays open; this line is still
          # fence content (dropped by the generic check below).
        }
      }
      # Emit a blank placeholder in place of every dropped marker/content
      # line rather than omitting it, so line numbers in this output stay
      # 1:1 with the source file. scan_file() reports grep -n line numbers
      # against this stripped stream -- deleting lines here (the prior
      # behavior) shifted every line after a fence by however many lines
      # the fence contained, which #419 made worse merely by recognizing
      # more fence content correctly (evolv-coder-kit wave-2 integration
      # review; refs #419).
      if (in_fence) print ""; else print line
    }
  ' "$1" \
    | sed -E 's/`[^`]*`//g' \
    | sed -E 's/\b[A-Z][A-Z0-9_]{2,}\b//g' \
    | sed -E 's#https?://[^ )]*##g' \
    | sed -E 's/\]\([^)]*\)/]/g'
}

# The style guide lists the banned words in order to ban them, so scanning it
# reports every entry in its own table. Skip it -- same reason the sweep does.
is_self() {
  case "${1//\\//}" in
    *docs/guides/writing-style.md) return 0 ;;
    *) return 1 ;;
  esac
}

scan_file() {
  local f="$1" tmp hits=0
  [ -f "$f" ] || return 0
  is_self "$f" && return 0
  tmp=$(mktemp); strip_noise "$f" > "$tmp"
  while IFS=$'\t' read -r term repl; do
    [ -z "${term:-}" ] && continue
    while IFS=: read -r ln _; do
      [ -z "${ln:-}" ] && continue
      printf '%s:%s: %s -> %s\n' "$f" "$ln" "$term" "$repl"
      hits=$((hits+1))
    done < <(grep -noniE "\b${term}\b" "$tmp" 2>/dev/null | cut -d: -f1 | sed 's/$/:/')
  done <<< "$TERMS"
  rm -f "$tmp"
  return 0
}

# One alternation regex over all terms -- 50x fewer greps than per-term scanning.
ALT=$(printf '%s\n' "$TERMS" | cut -f1 | grep -v '^$' | paste -sd'|' -)

count_file() {
  local f="$1"
  [ -f "$f" ] || { echo 0; return; }
  is_self "$f" && { echo 0; return; }
  strip_noise "$f" | grep -oniE "\b(${ALT})\b" 2>/dev/null | wc -l
}

MODE="files"; SCOPE="all"; FILES=()
for a in "$@"; do
  case "$a" in
    --staged) MODE="staged" ;;
    --report) MODE="report" ;;
    --scope=living) SCOPE="living" ;;
    -h|--help) sed -n '1,20p' "$0"; exit 0 ;;
    *) FILES+=("$a") ;;
  esac
done

# bash-3.2-compatible stand-in for `mapfile -t FILES < <(cmd)` (macOS ships
# bash 3.2 as /bin/bash; mapfile/readarray is bash-4+-only -- see
# evolv-coder-kit#423). None of the three call sites below use `-d ''`
# (NUL-delimited mode), so the only semantics mapfile provides here are (1)
# split stdout on newlines and (2) capture every line, in order, as an array
# element -- including a final line with no trailing newline. Reproduced
# with the standard read-into-array idiom; the `|| [ -n "$line" ]` clause is
# required so a final unterminated line isn't silently dropped, since read's
# exit status alone would otherwise fail the while condition before the
# body runs.

case "$MODE" in
  staged)
    FILES=()
    while IFS= read -r f || [ -n "$f" ]; do
      FILES+=("$f")
    done < <(git diff --cached --name-only --diff-filter=ACM | grep -E '\.(md|sql|ya?ml)$' || true)
    [ ${#FILES[@]} -eq 0 ] && { echo "plain-language: no staged prose files."; exit 0; }
    ;;
  report)
    echo "Plain-language report (scope=$SCOPE)"
    echo "Guide: docs/guides/writing-style.md"
    echo
    FILES=()
    if [ "$SCOPE" = "living" ]; then
      while IFS= read -r f || [ -n "$f" ]; do
        FILES+=("$f")
      done < <(git ls-files '*.md' | grep -v '^docs/features/' | grep -v '^archive/' | grep -v '^docs/archive/')
    else
      while IFS= read -r f || [ -n "$f" ]; do
        FILES+=("$f")
      done < <(git ls-files '*.md')
    fi
    total=0
    # Guard, not just style: under bash 3.2's `set -u`, list-expanding an
    # array with zero elements (`"${FILES[@]}"`) errors as an unbound
    # variable even though the array itself was assigned (fixed upstream in
    # bash 4.4) -- so skip the loop entirely rather than expand an empty
    # FILES[@] when git ls-files legitimately finds nothing.
    if [ ${#FILES[@]} -gt 0 ]; then
      for f in "${FILES[@]}"; do
        n=$(count_file "$f")
        [ "$n" -gt 0 ] && { printf '%6d  %s\n' "$n" "$f"; total=$((total+n)); }
      done | sort -rn | head -60
    fi
    echo
    echo "Scanned ${#FILES[@]} files."
    exit 0
    ;;
esac

[ ${#FILES[@]} -eq 0 ] && { echo "usage: plain-language-check.sh <file>... | --staged | --report"; exit 0; }

found=0
for f in "${FILES[@]}"; do
  out=$(scan_file "$f")
  if [ -n "$out" ]; then echo "$out"; found=$((found+$(echo "$out" | wc -l))); fi
done

if [ "$found" -gt 0 ]; then
  echo
  echo "plain-language: $found jargon hit(s). Guide: docs/guides/writing-style.md"
  echo "Advisory only -- nothing is blocked. Identifiers and code are already ignored."
fi
exit 0
