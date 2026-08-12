#!/bin/bash
# Error detection hook for PostToolUseFailure
# Logs tool failures to session-errors.jsonl
# Exit 0 always (non-blocking, informational)

. "$(dirname "$0")/_common.sh"

INPUT=$(cat)

# Skip if user interrupt (not a real error)
IS_INTERRUPT=$(echo "$INPUT" | jq -r '.is_interrupt // false')
if [ "$IS_INTERRUPT" = "true" ]; then
  exit 0
fi

TOOL_NAME=$(echo "$INPUT" | jq -r '.tool_name // "unknown"')
ERROR=$(echo "$INPUT" | jq -r '.error // "unknown"' | head -c 500)
INPUT_SUMMARY=$(echo "$INPUT" | jq -c '.tool_input // {}' | head -c 300)

ERRORS_FILE="$CLAUDE_PROJECT_DIR/.claude/session-errors.jsonl"

# Session ID — durable across hook invocations within one real session.
#
# CLAUDE_SESSION_ID is never set in the hook subprocess's environment, so
# the prior "${CLAUDE_SESSION_ID:-$(date -u ...)-$$}" fallback always took
# the PID+epoch branch — and since every hook invocation is a *new*
# process, every session-errors.jsonl entry got its own unique, throwaway
# "session_id", even within one real session (see #460; heuristic-capture.sh
# had — and fixed — this exact defect under #432).
#
# What Claude Code *does* provide is the hook's JSON stdin payload, which
# carries top-level "session_id" and "transcript_path" fields on every hook
# event, both fixed for the lifetime of one real session. Prefer
# "session_id" directly; fall back to hashing "transcript_path" (also
# session-scoped, via _common.sh's _sha256) in case a Claude Code build
# ever omits "session_id" but still sets "transcript_path".
SESSION_ID_RAW=$(echo "$INPUT" | jq -r '.session_id // empty')
if [ -n "$SESSION_ID_RAW" ]; then
  SESSION_ID="$SESSION_ID_RAW"
else
  TRANSCRIPT_PATH=$(echo "$INPUT" | jq -r '.transcript_path // empty')
  if [ -n "$TRANSCRIPT_PATH" ]; then
    SESSION_ID=$(echo "$TRANSCRIPT_PATH" | _sha256)
  else
    # Last resort: stdin carried neither field — PID+epoch means every
    # invocation is its own "session" again, same as before this fix, but
    # only for the rare case where the hook fires outside a real Claude
    # Code session (or a future schema change drops both fields).
    SESSION_ID=$(echo "$$-$(date +%s)" | _sha256)
  fi
fi

TIMESTAMP=$(date -u +%Y-%m-%dT%H:%M:%SZ)

# Generate fingerprint: md5 of tool + first line of error (for dedup)
ERROR_FIRST_LINE=$(echo "$ERROR" | head -1)
FINGERPRINT=$(printf '%s|%s' "$TOOL_NAME" "$ERROR_FIRST_LINE" | md5 -q 2>/dev/null || printf '%s|%s' "$TOOL_NAME" "$ERROR_FIRST_LINE" | md5sum | cut -d' ' -f1)

# Append JSONL entry with fingerprint
jq -nc --arg ts "$TIMESTAMP" --arg tool "$TOOL_NAME" --arg error "$ERROR" \
  --arg input_summary "$INPUT_SUMMARY" --arg session_id "$SESSION_ID" \
  --arg fingerprint "$FINGERPRINT" \
  '{ts: $ts, tool: $tool, error: $error, input_summary: $input_summary, session_id: $session_id, fingerprint: $fingerprint}' >> "$ERRORS_FILE"

exit 0
