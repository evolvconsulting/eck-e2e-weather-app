#!/usr/bin/env python3
"""Find walls of text and repeated blocks in project-owned docs.

Structure, not vocabulary -- the companion to plain-language-check.sh.
Standard: docs/guides/writing-style.md, "Structure: bullets over paragraphs".

Excluded, because condensing them here is undone on the next sync:
  .claude/context/standards/   compiled from evolv-coder-standards
  .claude/{skills,primitives,agents,output-modes}/
                               catalog components, refreshed by
                               /eck:pull-from-global-catalog
  docs/features/, archive/     historical record

Usage:
  doc-bloat-report.py                 full report
  doc-bloat-report.py --top 30        show more rows
  doc-bloat-report.py <path>...       report on specific files
"""
import argparse
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

EXCLUDE = re.compile(
    r"^(docs/features/|archive/|docs/archive/"
    r"|\.claude/(context/standards|skills|primitives|agents|output-modes)/)"
)

# A paragraph over this many words is almost always a list, a table, or
# several paragraphs. 60 is "needs a reason"; 120 is "rewrite it".
WARN, HARD = 60, 120


def _safe():
    """Windows consoles are cp1252; report text must never crash on a glyph."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def tracked():
    out = subprocess.run(["git", "ls-files", "*.md"], capture_output=True, text=True)
    return [p for p in out.stdout.splitlines()
            if p and not EXCLUDE.match(p.replace("\\", "/"))]


LIST_LINE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s")

# CommonMark-aware fence-open/close marker detector, ported from
# bin/lib/md-fence-scanner.js's FENCE_OPEN_RE / scanMarkdown() -- the same
# 3-rule state machine already ported into compile-standards.py's
# rewrite_bundle_links() and plain-language-sweep.py's _fence_flags()
# (evolv-coder-kit#414/#415). Indent is unbounded (`^\s*`, not `^\s{0,3}`): a
# fence nested inside a list item is commonly indented 4+ spaces and is
# still a real CommonMark fence, not literal prose.
#
# evolv-coder-kit#424: one of 5 copies kept in lockstep (by test, not a
# shared module -- see #424) with bin/lib/md-fence-scanner.js (the
# canonical reference), compile-standards.py, plain-language-sweep.py, and
# plain-language-check.sh. See tests/fence-tracker-differential.test.cjs.
#
# KNOWN GAP (#424 AC-3, deferred): unlike md-fence-scanner.js and
# plain-language-sweep.py, this tracker has no frontmatter awareness -- a
# fence-like marker inside a YAML frontmatter block is (wrongly) treated as
# a real fence opener. Verified 0 real-world impact across the tracked
# corpus at authoring time; see the "frontmatter-awareness gap" describe
# block in tests/fence-tracker-differential.test.cjs for the full
# reasoning and the pinned regression test.
_FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")


def _fence_flags(lines):
    """Per-line in_fence booleans for LINES (== text.split("\\n")), via the
    same 3-rule CommonMark state machine as the sibling ports: unbounded
    indent, an open guard that refuses a backtick fence whose remainder
    itself contains a backtick, and a close guard that only closes a
    same-char, same-or-longer-length candidate when its trailing remainder
    is whitespace-only.
    """
    flags = []
    in_fence = False
    fence_char = None
    fence_len = 0
    for line in lines:
        matched_marker = False
        m = _FENCE_OPEN_RE.match(line)
        if m:
            marker, remainder = m.group(1), m.group(2)
            ch, length = marker[0], len(marker)
            if not in_fence:
                if ch != "`" or "`" not in remainder:
                    in_fence = True
                    fence_char = ch
                    fence_len = length
                    flags.append(True)
                    matched_marker = True
            elif ch == fence_char and length >= fence_len:
                if remainder.strip() == "":
                    in_fence = False
                    fence_char = None
                    fence_len = 0
                    flags.append(True)
                    matched_marker = True
        if not matched_marker:
            flags.append(in_fence)
    return flags


def _strip_fenced_code(text):
    """Drop every real fenced code block from TEXT, marker lines included,
    via the tracker above. Replaces the old
    `re.sub(r"^(?:```|~~~).*?^(?:```|~~~)", "", text, flags=re.M | re.S)`
    pair (evolv-coder-kit#419): that regex had no indent tolerance (a fence
    nested in a list item, indented 4+ spaces, was never recognized as an
    opener -- it fell through as ordinary prose, so an indented code block's
    contents were counted as a bloated paragraph) and no requirement that
    the closing marker match the opener's character or length (an
    unrelated `~~~` line, or a shorter run of backticks, inside real fenced
    content could "close" early and expose the rest of the block as
    prose). Lines outside any fence pass through unchanged, including
    blank lines around a stripped block.

    A dropped run collapses to exactly one blank line rather than zero: per
    CommonMark a fenced block interrupts a paragraph, so prose directly
    abutting the fence on either side (no blank line in the source) must
    still land in separate paragraphs once the fence is gone. paragraphs()
    below splits on blank-line boundaries, and a bare deletion (zero blank
    lines) would silently re-fuse that prose back into one paragraph.
    """
    lines = text.split("\n")
    flags = _fence_flags(lines)
    out = []
    dropped_run = False
    for line, in_fence in zip(lines, flags):
        if in_fence:
            dropped_run = True
            continue
        if dropped_run:
            out.append("")
            dropped_run = False
        out.append(line)
    return "\n".join(out)


def paragraphs(text):
    """Yield the PROSE part of each block, measured on non-list lines only.

    A bulleted list under a "**How to avoid:**" lead-in is already the shape we
    want. Counting its bullets as one giant paragraph flags the well-written
    docs and hides the badly-written ones -- that false positive made
    PITFALLS.md look like the worst file in the repo when its lists are fine.
    Code fences, tables and block quotes are dropped entirely.
    """
    text = _strip_fenced_code(text)
    for block in re.split(r"\n\s*\n", text):
        b = block.strip()
        if not b or b.startswith(("|", "#", ">")):
            continue
        prose = [ln for ln in b.splitlines()
                 if ln.strip()
                 and not LIST_LINE.match(ln)
                 and not ln.lstrip().startswith("|")]
        if prose:
            yield "\n".join(prose)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--top", type=int, default=15)
    a = ap.parse_args()
    _safe()

    files = a.paths or tracked()
    per_file, worst, blocks = Counter(), [], Counter()
    total_words = over = 0

    for f in files:
        try:
            text = Path(f).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        for p in paragraphs(text):
            n = len(p.split())
            total_words += n
            if n > HARD:
                per_file[f] += 1
                worst.append((n, f, " ".join(p.split())[:88]))
                over += n
            norm = " ".join(p.split())
            if len(norm) > 90:
                blocks[norm] += 1

    print("Doc bloat report -- project-owned docs only (%d files)" % len(files))
    print("Guide: docs/guides/writing-style.md")
    print()
    print("Prose words: %s. In paragraphs over %d words: %s (%.0f%%)."
          % (f"{total_words:,}", HARD, f"{over:,}",
             100.0 * over / total_words if total_words else 0))
    print()

    print("Files with the most paragraphs over %d words:" % HARD)
    for f, n in per_file.most_common(a.top):
        print("  %4d  %s" % (n, f))
    if not per_file:
        print("  none")
    print()

    print("Longest single paragraphs:")
    for n, f, snip in sorted(worst, reverse=True)[:a.top]:
        print("  %4d words  %s" % (n, f))
        print("             %s..." % snip)
    if not worst:
        print("  none")
    print()

    dupes = [(c, b) for b, c in blocks.items() if c > 1]
    print("Blocks written more than once (say it once, link the rest):")
    for c, b in sorted(dupes, reverse=True)[:a.top]:
        print("  %3dx  %s..." % (c, b[:96]))
    if not dupes:
        print("  none")


if __name__ == "__main__":
    sys.exit(main())
