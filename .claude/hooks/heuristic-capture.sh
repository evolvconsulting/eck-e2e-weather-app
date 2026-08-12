#!/bin/bash
# Heuristic observation capture — behavioral pattern detection
# Used by PostToolUse hook (all tools)
# Appends JSONL to .claude/heuristics/observations.jsonl
# Archive-before-rotate at 500 lines (max 3 archives)
# Enrichment field: session_id (durable per real session)
# (`outcome` and `correction_signal` were removed — see #432; `session_tool_index`
# was removed — see #441: all three were constant/noise-or-unconsumed and
# either inflated /evolve's confidence scoring or had no reader at all)
# Exit 0 always (non-blocking, opt-in via Q6 Learning hooks)

. "$(dirname "$0")/_common.sh"

INPUT=$(cat)
TOOL_NAME=$(echo "$INPUT" | jq -r '.tool_name // "unknown"')
TOOL_INPUT=$(echo "$INPUT" | jq -r '.tool_input // {} | tostring' | head -c 200)

OBS_FILE="$CLAUDE_PROJECT_DIR/.claude/heuristics/observations.jsonl"

# Ensure directory exists
mkdir -p "$(dirname "$OBS_FILE")"

# Extract context based on tool type
case "$TOOL_NAME" in
  Edit|Write|Read)
    CONTEXT=$(echo "$INPUT" | jq -r '.tool_input.file_path // "unknown"')
    ;;
  Bash)
    CONTEXT=$(echo "$INPUT" | jq -r '.tool_input.command // "unknown"' | head -c 200)
    ;;
  Glob|Grep)
    CONTEXT=$(echo "$INPUT" | jq -r '.tool_input.pattern // "unknown"')
    ;;
  *)
    CONTEXT=$(echo "$TOOL_INPUT" | head -c 100)
    ;;
esac

# Build input summary
case "$TOOL_NAME" in
  Edit)
    INPUT_SUMMARY=$(echo "$INPUT" | jq -r '"old_string: " + (.tool_input.old_string // "" | .[0:80]) + " -> new_string: " + (.tool_input.new_string // "" | .[0:80])')
    ;;
  Write)
    INPUT_SUMMARY=$(echo "$INPUT" | jq -r '"file: " + (.tool_input.file_path // "") + " (" + (.tool_input.content // "" | length | tostring) + " chars)"')
    ;;
  Bash)
    INPUT_SUMMARY=$(echo "$INPUT" | jq -r '.tool_input.command // ""' | head -c 200)
    ;;
  *)
    INPUT_SUMMARY="$TOOL_INPUT"
    ;;
esac

# Session ID — durable across hook invocations within one real session.
#
# CLAUDE_SESSION_ID is never set in the hook subprocess's environment (an
# earlier version of this hook assumed it would be — see #432), so this used
# to always fall through to a PID+epoch hash, and since every hook
# invocation is a *new process*, every observation became its own "session".
#
# What Claude Code *does* provide is the hook's JSON stdin payload, which
# carries top-level "session_id" and "transcript_path" fields on every hook
# event (confirmed by inspecting the actual PostToolUse stdin schema, not
# assumed) — both are fixed for the lifetime of one real session, unlike
# PID+epoch. Prefer "session_id" directly since it already is the session
# identifier; fall back to hashing "transcript_path" (also session-scoped)
# in case a Claude Code build ever omits "session_id" but still sets
# "transcript_path".
SESSION_ID_RAW=$(echo "$INPUT" | jq -r '.session_id // empty')
if [ -n "$SESSION_ID_RAW" ]; then
  SESSION_ID="$SESSION_ID_RAW"
else
  TRANSCRIPT_PATH=$(echo "$INPUT" | jq -r '.transcript_path // empty')
  if [ -n "$TRANSCRIPT_PATH" ]; then
    SESSION_ID=$(echo "$TRANSCRIPT_PATH" | _sha256)
  else
    # Last resort: stdin carried neither field (e.g. hook invoked outside a
    # real Claude Code session, or a future schema change). PID+epoch means
    # every invocation is its own "session" again — this does NOT
    # approximate real session grouping, it only keeps the hook from
    # failing to produce a session_id at all.
    SESSION_ID=$(echo "$$-$(date +%s)" | _sha256)
  fi
fi

# Append JSONL entry
#
# (A "session_tool_index" enrichment field — 0-based tool-call count per
# session, backed by a ".claude/.session-tool-count" state file — used to
# be written here. Removed by #441: the counter file was single-slot (one
# session_id:count pair), so two concurrent sessions in the same project
# drove it permanently to 0, and parallel subagent tool calls raced on a
# non-atomic read-modify-write and lost updates. Neither defect mattered in
# practice because the field had no reader — it appeared once in
# evolve/SKILL.md ("default to 0 if missing") and nowhere in Stage 1's
# parsed-field list or Stage 2's clustering — so it was removed outright
# rather than given a real consumer, matching #432's precedent for the
# other no-signal fields.)
jq -nc \
  --arg ts "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --arg tool "$TOOL_NAME" \
  --arg context "$CONTEXT" \
  --arg input_summary "$INPUT_SUMMARY" \
  --arg session_id "$SESSION_ID" \
  '{ts: $ts, tool: $tool, context: $context, input_summary: $input_summary, session_id: $session_id}' \
  >> "$OBS_FILE"

# Archive-before-rotate: when >500 lines, archive oldest 250, keep newest
if [ -f "$OBS_FILE" ]; then
  LINE_COUNT=$(wc -l < "$OBS_FILE" | tr -d ' ')
  if [ "$LINE_COUNT" -gt 500 ]; then
    ARCHIVE_DIR="$(dirname "$OBS_FILE")"
    ARCHIVE_DATE=$(date +%Y%m%d)
    ARCHIVE_FILE="${ARCHIVE_DIR}/observations-archive-${ARCHIVE_DATE}.jsonl"
    # Archive oldest 250 lines (append mode for same-day archives)
    head -250 "$OBS_FILE" >> "$ARCHIVE_FILE"
    # Keep newest lines (remove archived lines)
    TEMP_FILE="${OBS_FILE}.tmp"
    tail -n +251 "$OBS_FILE" > "$TEMP_FILE" && mv "$TEMP_FILE" "$OBS_FILE"
    # Prune archives beyond the retention count of 3, oldest first — but
    # never delete a file that is tracked in git (#433), and never delete
    # anything when this directory's tracked/untracked answer can't be
    # trusted. Deletion is the exception, not the default: every branch
    # below either positively confirms "safe to delete" or explicitly
    # skips — there is no catch-all "anything else -> delete" branch
    # anywhere in this block.
    #
    # Exhaustive exit-path enumeration (#433 fix-cycle-2, corrected by the
    # fix-cycle-3 follow-up below — every prior cycle patched a *named
    # instance* of this same defect class; this comment exists so the NEXT
    # change to this block has to reckon with every path, not just add a
    # fifth instance):
    #
    #   1. `cd "$ARCHIVE_DIR"` fails
    #      -> skip entirely (the `if` below is never entered) — no delete.
    #
    #   2. cd succeeds; the on-disk walk finds no `.git` anywhere from here
    #      up to `/` (GIT_DIR_FOUND=0), AND git itself, asked directly, does
    #      NOT affirmatively confirm a work tree either (git not on PATH at
    #      all, or `git rev-parse --is-inside-work-tree` exits non-zero)
    #      -> genuinely not a git-managed directory (both signals agree)
    #      -> DELETE (pre-#433 unconditional fallback, unchanged).
    #
    #   3. cd succeeds; the on-disk walk DID find a `.git` (GIT_DIR_FOUND=1),
    #      but git still did not affirmatively confirm a work tree — EITHER
    #      git is not on PATH at all (`command -v git` fails) OR git IS on
    #      PATH but `git rev-parse --is-inside-work-tree` fails for any
    #      reason (dubious-ownership refusal, an unreadable .git, a hijacked
    #      GIT_DIR/GIT_WORK_TREE that denies rather than affirms, or any
    #      other cause not specifically enumerated here)
    #      -> GIT_STATE_UNKNOWN=1: on-disk evidence of a repo exists but git
    #         won't confirm it — tracked/untracked status is unknowable
    #      -> SKIP the prune entirely this run — no file touched, tracked
    #         or not — never fall back to unconditional delete.
    #
    #   4. cd succeeds; `git rev-parse --is-inside-work-tree` affirmatively
    #      CONFIRMS a work tree (IS_GIT_REPO=1) — checked unconditionally,
    #      regardless of what the on-disk walk found. This is the
    #      fix-cycle-3 case (independent review-3 finding): a legitimate
    #      `GIT_DIR`/`GIT_WORK_TREE` override with no physical `.git`
    #      anywhere in the tree, or an archive directory symlinked into a
    #      git repo from a non-git project, can make git affirm a work tree
    #      even though the plain on-disk walk (following no symlinks,
    #      ignoring env overrides) finds nothing (GIT_DIR_FOUND=0) — that
    #      exact combination used to fall straight into case 2's
    #      unconditional delete without git ever being consulted. For EACH
    #      prune-candidate file, run `git ls-files --error-unmatch --
    #      "$FILE"` and branch on its exit code, which has exactly three
    #      cases:
    #        a. exit 0 (tracked)                         -> SKIP this file
    #        b. exit 1 (positively confirmed untracked)   -> DELETE this file
    #        c. any other exit code (128 = git error / corrupt index, or
    #           any code not specifically enumerated here) -> SKIP this file
    #      There is no unconditional "else -> delete" branch in this loop;
    #      delete only ever fires on the single exit-code-1 case (4b). A
    #      hijacked GIT_DIR that falsely affirms a work tree and then
    #      falsely answers `ls-files` too is an accepted, orthogonal risk
    #      (unchanged since before #433) — this block only closes the gap
    #      where git was never asked at all.
    #
    # git is now asked directly (`rev-parse --is-inside-work-tree`)
    # unconditionally — whether or not the on-disk walk found a `.git` —
    # because the walk alone can miss a work tree git would otherwise
    # affirm (case 4). The on-disk walk still also runs unconditionally,
    # whether or not git is on PATH: it is what distinguishes case 2 (walk
    # found nothing, and git does not affirm either -> not git-managed) from
    # case 3 (walk found something, but git can't/won't confirm it ->
    # unknowable) for the one combination where git itself does not
    # affirmatively answer. The walk used to be nested inside a `command -v
    # git` guard, which meant git-absent-from-PATH skipped the walk entirely
    # and fell through to unconditional delete (#433 fix-cycle-2 finding) —
    # that guard is gone; the walk always runs. `test -e "$DIR/.git"` needs
    # only directory-search permission, not any permission on .git's own
    # contents, and ignores GIT_DIR/GIT_WORK_TREE env overrides entirely, so
    # it still answers correctly when git itself cannot — but (as of
    # fix-cycle-3) its "nothing found" result is never trusted on its own to
    # rule out a git-managed directory; git is always given the chance to
    # override it toward case 4.
    if cd "$ARCHIVE_DIR" 2>/dev/null; then
      GIT_DIR_FOUND=0
      WALK_DIR="$PWD"
      while true; do
        if [ -e "$WALK_DIR/.git" ]; then
          GIT_DIR_FOUND=1
          break
        fi
        [ "$WALK_DIR" = "/" ] && break
        WALK_DIR="$(dirname "$WALK_DIR")"
      done

      IS_GIT_REPO=0
      GIT_STATE_UNKNOWN=0
      # Ask git directly regardless of what the walk found (fix-cycle-3):
      # a GIT_DIR/GIT_WORK_TREE override or a symlinked archive directory
      # can make git affirm a work tree the walk above missed entirely.
      if command -v git >/dev/null 2>&1 && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        IS_GIT_REPO=1
      elif [ "$GIT_DIR_FOUND" -eq 1 ]; then
        GIT_STATE_UNKNOWN=1
      fi

      if [ "$GIT_STATE_UNKNOWN" -eq 1 ]; then
        : # Case 3: unknowable git state — skip the prune, delete nothing.
      elif [ "$IS_GIT_REPO" -eq 1 ]; then
        # Case 4: per-file, three-way exit-code branch (4a/4b/4c above).
        ls -1t observations-archive-*.jsonl 2>/dev/null | tail -n +4 | while IFS= read -r OLD_ARCHIVE; do
          git ls-files --error-unmatch -- "$OLD_ARCHIVE" >/dev/null 2>&1
          LS_EXIT=$?
          if [ "$LS_EXIT" -eq 1 ]; then
            rm -f "$OLD_ARCHIVE" 2>/dev/null
          fi
        done
      else
        # Case 2: no .git discoverable anywhere above this directory, AND
        # git itself (asked directly, above) did not affirm a work tree
        # either — genuinely not a git-managed directory. Keep the pre-#433
        # unconditional delete fallback, unchanged.
        ls -1t observations-archive-*.jsonl 2>/dev/null | tail -n +4 | xargs rm -f 2>/dev/null
      fi
    fi
  fi
fi

exit 0
