#!/usr/bin/env bash
# Git Status Collector — gathers all repo data in one shot
# Output: structured text to stdout, parseable by LLM
set -euo pipefail

# --- Repo discovery ---------------------------------------------------------
# Primary repo: the project this skill is deployed in — zero configuration.
# Additional repos: optional data rows in .claude/project-paths.local.md
# (machine-local, gitignored — copy project-paths.local.md.example):
#
#   | name-or-KEY | /absolute/path | description |
#
# The path lives in column 2 — the same contract parseConstants
# reads. Row handling:
#   - KEY-style rows (e.g. BACKEND_PATH) display as the directory basename;
#     named rows (e.g. my-app-be) display as written.
#   - A row whose path exists but is not a git repo toplevel is a template
#     path constant (e.g. FRONTEND_PATH inside a monorepo) — skipped.
#   - A row whose path does not exist is a configured-but-absent repo and
#     surfaces under MISSING_REPOS.
#   - A PRIMARY_PATH row never duplicates the self-discovered primary.

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
PROJECT_ROOT="${CLAUDE_PROJECT_DIR:-}"
if [ -z "$PROJECT_ROOT" ]; then
  PROJECT_ROOT=$(git -C "$SCRIPT_DIR" rev-parse --show-toplevel 2>/dev/null) \
    || PROJECT_ROOT="$SCRIPT_DIR/../../.."
fi
PROJECT_ROOT=$(cd "$PROJECT_ROOT" && pwd -P)

REPOS=("$(basename "$PROJECT_ROOT")|$PROJECT_ROOT")
SEEN_PATHS="|$PROJECT_ROOT|"

PATHS_FILE="$PROJECT_ROOT/.claude/project-paths.local.md"
if [ -f "$PATHS_FILE" ]; then
  while IFS='|' read -r name rpath; do
    [ -n "$name" ] && [ -n "$rpath" ] || continue
    if [ -e "$rpath" ]; then
      [ -d "$rpath/.git" ] || [ -f "$rpath/.git" ] || continue # path constant, not a repo (.git is a FILE in worktrees/submodules)
      phys=$(cd "$rpath" && pwd -P)
      case "$SEEN_PATHS" in *"|$phys|"*) continue ;; esac
      SEEN_PATHS="$SEEN_PATHS$phys|"
      REPOS+=("$name|$phys")
    else
      REPOS+=("$name|$rpath") # absent — classified MISSING below
    fi
  done < <(awk -F'|' '
    /^\|/ {
      key = $2; val = $3
      gsub(/^[ \t\r]+|[ \t\r]+$/, "", key)
      gsub(/^[ \t\r]+|[ \t\r]+$/, "", val)
      if (key == "" || val == "") next
      if (key ~ /^[-: \t]+$/) next
      if (key == "Constant" || key == "Repository" || key == "Branch") next
      if (val !~ /^\//) next
      sub(/\/+$/, "", val)
      if (val == "") next
      if (key == "PRIMARY_PATH") next
      name = key
      if (key ~ /^[A-Z][A-Z0-9_]*$/) {
        n = split(val, parts, "/")
        name = parts[n]
      }
      print name "|" val
    }' "$PATHS_FILE")
fi

echo "=== HEADER ==="
echo "date: $(date '+%Y-%m-%d %H:%M:%S %Z')"

# --- Fetch all repos in parallel (skip missing) ---
for entry in "${REPOS[@]}"; do
  IFS='|' read -r name path <<< "$entry"
  if [ -d "$path/.git" ] || [ -f "$path/.git" ]; then
    git -C "$path" fetch --quiet 2>/dev/null &
  fi
done
wait

# --- Per-repo data ---
FOUND_REPOS=()
MISSING_REPOS=()

for entry in "${REPOS[@]}"; do
  IFS='|' read -r name path <<< "$entry"

  if [ ! -d "$path/.git" ] && [ ! -f "$path/.git" ]; then
    MISSING_REPOS+=("$name")
    continue
  fi

  FOUND_REPOS+=("$name")
  echo ""
  echo "=== REPO: $name ==="
  cd "$path"

  # Remote URL
  remote_url=$(git remote get-url origin 2>/dev/null || echo "none")
  echo "remote: $remote_url"

  # Branch + last commit
  branch=$(git branch --show-current 2>/dev/null || echo "detached")
  echo "branch: $branch"
  git log -1 --format='commit: %h|%cr|%s' 2>/dev/null || echo "commit: none"

  # Ahead/behind upstream
  ab=$(git rev-list --left-right --count HEAD...@{upstream} 2>/dev/null || echo "0 0")
  echo "ahead_behind: $ab"

  # Working tree counts
  staged=$(git diff --cached --name-only 2>/dev/null | wc -l | tr -d ' ')
  modified=$(git diff --name-only 2>/dev/null | wc -l | tr -d ' ')
  untracked=$(git ls-files --exclude-standard --others 2>/dev/null | wc -l | tr -d ' ')
  stashes=$(git stash list 2>/dev/null | wc -l | tr -d ' ')
  echo "staged: $staged"
  echo "modified: $modified"
  echo "untracked: $untracked"
  echo "stashes: $stashes"

  # Modified/untracked file names (max 15 each for context)
  if [ "$modified" -gt 0 ]; then
    echo "modified_files: $(git diff --name-only 2>/dev/null | head -15 | tr '\n' ',')"
  fi
  if [ "$untracked" -gt 0 ]; then
    echo "untracked_files: $(git ls-files --exclude-standard --others 2>/dev/null | head -15 | tr '\n' ',')"
  fi

  # Dev-main sync (only meaningful when both remote refs exist; without the
  # guard, pipefail turns the git fatal into a script abort on e.g. main-only
  # or just-initialized repos)
  if git rev-parse --verify --quiet origin/dev >/dev/null 2>&1 \
    && git rev-parse --verify --quiet origin/main >/dev/null 2>&1; then
    dev_ahead=$(git log --oneline origin/main..origin/dev 2>/dev/null | wc -l | tr -d ' ')
    main_ahead=$(git log --oneline origin/dev..origin/main 2>/dev/null | wc -l | tr -d ' ')
  else
    dev_ahead=0
    main_ahead=0
  fi
  echo "dev_ahead_of_main: $dev_ahead"
  echo "main_ahead_of_dev: $main_ahead"

  # Branches (feature branches only — dev and main excluded; their sync is captured above)
  echo "--- branches ---"
  git branch -a --format='%(refname:short) %(upstream:short) %(upstream:track)' 2>/dev/null \
    | grep -v '^origin ' \
    | grep -v '^origin/' \
    | grep -v 'HEAD' \
    | grep -v '^dev ' \
    | grep -v '^main ' \
    || true
  echo "--- merged_into_dev ---"
  git branch -r --merged origin/dev 2>/dev/null \
    | grep -v 'origin/dev\|origin/main\|HEAD' \
    | sed 's/^ *//' \
    || true
  echo "--- end ---"
done

# --- Missing repos summary ---
if [ ${#MISSING_REPOS[@]} -gt 0 ]; then
  echo ""
  echo "=== MISSING_REPOS ==="
  for name in "${MISSING_REPOS[@]}"; do
    echo "$name"
  done
fi

# --- GitHub PRs (per-repo, skip repos without remotes) ---
echo ""
echo "=== PULL_REQUESTS ==="

parse_gh() {
  local url=$1
  # Keep dotted repo names (e.g. foo.github.io); strip only a trailing .git.
  # The old [^/.]+ capture dropped dotted names, leaving owner/name garbage and
  # failing the whole GraphQL batch. (#85)
  echo "$url" \
    | sed -E 's#.*github\.com[:/]([^/]+)/([^/]+)$#\1/\2#' \
    | sed -E 's#\.git$##'
}

# Build GraphQL query dynamically for repos that exist and have GitHub remotes
QUERY=""
ALIAS_MAP=""

for entry in "${REPOS[@]}"; do
  IFS='|' read -r name path <<< "$entry"
  if [ ! -d "$path/.git" ] && [ ! -f "$path/.git" ]; then
    continue
  fi

  remote=$(git -C "$path" remote get-url origin 2>/dev/null || echo "")
  if ! echo "$remote" | grep -q "github.com"; then
    continue
  fi

  slug=$(parse_gh "$remote")
  owner="${slug%%/*}"
  repo_name="${slug##*/}"
  # GraphQL aliases must match /[_A-Za-z][_0-9A-Za-z]*/ — sanitize hyphens, dots,
  # and any other char to underscores so one dotted repo name can't break the
  # whole batch query; prefix an underscore if the result starts with a digit. (#85)
  alias=$(printf '%s' "$name" | sed 's/[^A-Za-z0-9_]/_/g')
  case $alias in [0-9]*) alias=_$alias ;; esac

  QUERY="${QUERY}
  ${alias}: repository(owner: \"$owner\", name: \"$repo_name\") {
    pullRequests(first: 10, states: OPEN) {
      nodes {
        number title headRefName baseRefName isDraft
        reviewDecision mergeable
        createdAt updatedAt
        statusCheckRollup: commits(last: 1) {
          nodes { commit { statusCheckRollup { state } } }
        }
      }
    }
  }"
  ALIAS_MAP="${ALIAS_MAP}${alias}=${name}\n"
done

if [ -n "$QUERY" ]; then
  echo "ALIAS_MAP: $(printf '%b' "$ALIAS_MAP" | tr '\n' ',' | sed 's/,$//')"
  gh api graphql -f query="{ $QUERY }" 2>&1 || echo "GRAPHQL_FAILED"
else
  echo "NO_GITHUB_REPOS"
fi

echo ""
echo "=== END ==="
