#!/usr/bin/env bash
# check-adr-collision.sh — pre-merge guard against ADR-number collisions across branches.
#
# WHY: design-adr numbers new ADRs above the highest existing number it can see. Even with
# remote-aware numbering at design time (numbering above origin/<base> max), TWO branches
# open at once can each number above the SAME max and pick the same N — then whichever
# merges second collides. Caught late, this forces a multi-file renumber (the ADR file,
# the decisions ledger, the roadmap, feature docs, code/migration comments). This guard
# detects the collision at validate/pre-merge time so it can be fixed BEFORE the merge.
#
# WHAT: for each docs/adrs/<prefix>-<n>-*.md that exists on HEAD but was ADDED by this
# branch since the HEAD..origin/<base> merge-base, verify origin/<base> does not already
# carry a <prefix>-<n>-*.md with a DIFFERENT slug. If it does → COLLISION.
#
# Convention-agnostic: <prefix> is any leading letters (e.g. `ADR-003`, `D-148`), so it
# works for both the default `ADR-NNN` scheme and project-customized prefixes (e.g. `D-NN`).
#
# USAGE (as installed in a project):
#   bash "$CLAUDE_PROJECT_DIR/.claude/scripts/check-adr-collision.sh" [base-branch]
#   Default base is `main`, but callers (e.g. validate-merge) should pass the
#   PR's actual integration branch — checking the wrong branch misses collisions
#   that only exist on the real merge target.
# EXIT:   0 = no collision (or nothing to check); 1 = collision detected.
# bash-3.2-safe: no mapfile/readarray; no unquoted word-split loops.
set -euo pipefail

BASE_BRANCH="${1:-main}"
ADR_DIR="docs/adrs"

git fetch origin "$BASE_BRANCH" --quiet 2>/dev/null \
  || { echo "[adr-check] WARN: could not fetch origin/$BASE_BRANCH; check skipped"; exit 0; }

BASE=$(git merge-base HEAD "origin/$BASE_BRANCH" 2>/dev/null || echo "")
collision=0

# ADR files this branch ADDED since the merge-base. Match any <letters>-<digits>- prefix.
added=$(git diff --name-only --diff-filter=A "${BASE:-origin/$BASE_BRANCH}"..HEAD -- "$ADR_DIR/" 2>/dev/null \
        | grep -E "/[A-Za-z]+-[0-9]+-[^/]*\.md$" || true)
[ -z "$added" ] && { echo "[adr-check] no new ADRs on this branch — OK"; exit 0; }

# ADR basenames present on origin/<base>. Portable bash-3.2-safe collection
# (mapfile/readarray are bash-4+ only and are absent on macOS's shipped
# bash 3.2, where `set -e` turns the missing builtin into a silent exit 127).
base_adrs=()
while IFS= read -r line; do
  [ -z "$line" ] && continue
  base_adrs+=("$line")
done < <(git ls-tree -r --name-only "origin/$BASE_BRANCH" -- "$ADR_DIR/" 2>/dev/null \
          | grep -oE '[A-Za-z]+-[0-9]+-[^/]*\.md$' || true)

# Iterate the added-files list line-by-line (not `for f in $added`) so a
# filename is never word-split or glob-expanded.
while IFS= read -r f; do
  [ -z "$f" ] && continue
  base=$(basename "$f")
  # Leading <letters>-<digits> token (the ADR identity: prefix + number).
  id=$(echo "$base" | grep -oE '^[A-Za-z]+-[0-9]+' || true)
  [ -z "$id" ] && continue
  for m in "${base_adrs[@]:-}"; do
    mid=$(echo "$m" | grep -oE '^[A-Za-z]+-[0-9]+' || true)
    if [ "$id" = "$mid" ] && [ "$base" != "$m" ]; then
      echo "[adr-check] *** COLLISION ***: branch adds '$base' but origin/$BASE_BRANCH already has '$m' (same id $id, different ADR)."
      echo "            → renumber the branch's ADR to the next free number above origin/$BASE_BRANCH's max for this prefix,"
      echo "              then update the decisions ledger + roadmap + feature docs + code/migration refs, and re-run this guard."
      collision=1
    fi
  done
done <<< "$added"

if [ "$collision" -eq 0 ]; then
  echo "[adr-check] no ADR-number collisions vs origin/$BASE_BRANCH — OK"
fi
exit "$collision"
