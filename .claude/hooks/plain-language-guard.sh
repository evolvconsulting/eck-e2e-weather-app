#!/bin/bash
# PostToolUse (Edit|Write): flag academic jargon in prose files just written.
#
# Advisory only. Never blocks, never edits, always exits 0. The point is to
# catch a word while the author is still in the file, not to gate anything.
#
# Standard: docs/guides/writing-style.md
set -uo pipefail

FILE=$(cat | jq -r '.tool_input.file_path // empty' 2>/dev/null)
[ -z "$FILE" ] && exit 0

case "$FILE" in
  *.md|*.sql|*.yaml|*.yml) ;;
  *) exit 0 ;;
esac

# Closed features are a historical record; do not nag about them.
case "$FILE" in
  */docs/features/*|*/archive/*|*/docs/archive/*|*/node_modules/*) exit 0 ;;
esac

CHECKER="${CLAUDE_PROJECT_DIR:-.}/.claude/scripts/plain-language-check.sh"
[ -x "$CHECKER" ] || [ -f "$CHECKER" ] || exit 0

OUT=$(bash "$CHECKER" "$FILE" 2>/dev/null | head -12)
[ -z "$OUT" ] && exit 0

echo "plain-language (advisory) -- docs/guides/writing-style.md"
echo "$OUT"
exit 0
