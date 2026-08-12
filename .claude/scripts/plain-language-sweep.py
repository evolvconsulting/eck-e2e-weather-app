#!/usr/bin/env python3
"""Replace academic jargon with plain words across markdown prose.

Standard: docs/guides/writing-style.md

WHAT IT WILL NOT TOUCH. Everything below is masked out before any replacement
and restored afterwards, byte for byte:

  * fenced code blocks (``` and ~~~)
  * indented code blocks (4+ spaces) inside lists are NOT masked -- see caveat
  * inline `code`
  * ALL_CAPS identifiers (MAX_PLANE_COUNT keeps its PLANE)
  * URLs and markdown link targets
  * YAML frontmatter
  * HTML comments

Only lowercase and Capitalised word forms are replaced. An identifier that
survives masking because it is lowercase (a column name written bare in prose,
say) is the one real failure mode -- run with --dry-run and read the samples.

Usage:
  plain-language-sweep.py --dry-run [paths...]     counts + sample diffs
  plain-language-sweep.py --apply   [paths...]     rewrite in place
  plain-language-sweep.py --apply --scope=living   skip docs/features/, archive/

Default paths: every tracked *.md.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

# plain, context-free drop-ins only. Anything needing judgement per sentence is
# deliberately absent -- the checker flags those for a human.
#
# NOT swept, on purpose: "provenance" and "idempotent". Both are real terms of
# art with no crisp synonym (SLSA build provenance, HTTP idempotency), and a
# blind swap degrades them -- a dry run turned "signed artifacts + provenance"
# into "signed artifacts + source".
#
# Also not swept: "substrate" and the "discriminator" family. "discriminator
# column" is standard data-modelling vocabulary and every short replacement read
# worse. "substrate" means a different thing in nearly every sentence it appears
# in -- sometimes a table, sometimes the CI source files -- so any single
# replacement asserts something false somewhere.
#
# All four stay in the checker's word list. A human decides per sentence.
REPLACEMENTS = [
    ("arms", "branches"),
    ("arm", "branch"),
    ("planes", "layers"),
    ("plane", "layer"),
    ("hermetically", "offline"),
    ("hermetic", "offline"),
    ("load-bearing", "required"),
    ("orthogonal", "unrelated"),
    ("vacuously", "trivially"),
    ("vacuous", "empty"),
    ("monotonic", "one-way"),
    ("tautological", "circular"),
    ("tautology", "circular claim"),
    ("correct-by-construction", "correct by design"),
    ("silent-dark", "unmonitored"),
    ("born advisory", "starts advisory"),
    ("leveraging", "using"),
    ("leverage", "use"),
    ("utilization", "use"),
    ("utilizing", "using"),
    ("utilizes", "uses"),
    ("utilize", "use"),
    ("facilitates", "helps"),
    ("facilitate", "help"),
    ("instantiated", "created"),
    ("instantiates", "creates"),
    ("instantiate", "create"),
    ("subsumed", "replaced"),
    ("subsumes", "replaces"),
    ("subsume", "replace"),
    ("obviates", "removes the need for"),
    ("obviate", "remove the need for"),
    ("elided", "left out"),
    ("elide", "leave out"),
    ("non-trivial", "hard"),
    ("aforementioned", "this"),
    ("nomenclature", "naming"),
    ("heretofore", "until now"),
    ("thereof", "of it"),
    ("wherein", "where"),
]

# `None` marks the fenced-code slot: handled by `_mask_fenced_code()` below
# (a line-based CommonMark tracker), not a single whole-text regex like every
# other entry here.
#
# The prior regex pair, `^(?:```|~~~).*?^(?:```|~~~)` (re.M | re.S), was a
# naive, unguarded fence toggle -- the same class of bug ported out of
# compile-standards.py's rewrite_bundle_links() in evolv-coder-kit#415 and
# bin/lib/md-fence-scanner.js in evolv-coder-kit#414: no indent tolerance (a
# fence nested in a list item, indented 4+ spaces, was never recognized as
# an opener at all -- it fell through as ordinary prose, exposing indented
# example code to word-swaps), and -- the sharper risk for THIS script's
# actual job of protecting code from replacement -- no requirement that
# the closing marker match the opener's character or length. A
# backtick-opened fence could be closed early by an unrelated `~~~` line
# (or a shorter run of backticks) appearing inside the real fenced
# content, silently un-masking the rest of that code block and
# leaving it exposed to REPLACEMENTS. `_mask_fenced_code()` closes both gaps
# with the same 3-rule state machine (indent, open guard, close guard) used
# by the two sibling implementations, so all three now agree on what counts
# as "inside a fence."
MASKS = [
    re.compile(r"\A---\n.*?\n---(?=\n|\Z)", re.S),  # yaml frontmatter
    None,  # fenced code -- see _mask_fenced_code()
    re.compile(r"<!--.*?-->", re.S),  # html comments
    re.compile(r"`[^`\n]*`"),  # inline code
    re.compile(r"\]\([^)]*\)"),  # link targets
    re.compile(r"https?://\S+"),  # bare urls
    re.compile(r"\b[A-Z][A-Z0-9_]{2,}\b"),  # ALL_CAPS ids
]

# CommonMark-aware fence-open/close marker detector -- kept in lockstep with
# bin/lib/md-fence-scanner.js's FENCE_OPEN_RE and compile-standards.py's
# _FENCE_OPEN_RE (evolv-coder-kit#415). Indent is unbounded (`^\s*`), not
# column-0-anchored, so a fence nested inside a list item is still detected.
#
# evolv-coder-kit#424: one of 5 copies kept in lockstep (by test, not a
# shared module -- see #424) with bin/lib/md-fence-scanner.js (the
# canonical reference), compile-standards.py, doc-bloat-report.py, and
# plain-language-check.sh. See tests/fence-tracker-differential.test.cjs.
_FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")


def _fence_flags(lines):
    """Per-line in_fence booleans for LINES (== text.split("\\n")), via the
    same 3-rule CommonMark state machine as compile-standards.py's
    rewrite_bundle_links() / bin/lib/md-fence-scanner.js's scanMarkdown()
    (evolv-coder-kit#415): unbounded indent, an open guard that refuses a
    backtick fence whose remainder itself contains a backtick, and a close
    guard that only closes a same-char, same-or-longer-length candidate when
    its trailing remainder is whitespace-only.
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


def _mask_fenced_code(text, put):
    """Replace every real fenced code block in TEXT with one placeholder
    token per block, via PUT (a `str -> token` callback shared with the other
    masks). `text.split("\\n")` / `"\\n".join(...)` round-trips exactly for
    any input (no line is added, removed, or altered outside a masked span),
    so this is a safe drop-in replacement for the old single-regex mask.
    """
    lines = text.split("\n")
    flags = _fence_flags(lines)
    out = []
    i, n = 0, len(lines)
    while i < n:
        if flags[i]:
            j = i
            while j < n and flags[j]:
                j += 1
            out.append(put("\n".join(lines[i:j])))
            i = j
        else:
            out.append(lines[i])
            i += 1
    return "\n".join(out)


def mask(text):
    store = []

    def put(s):
        store.append(s)
        return "\x00%d\x00" % (len(store) - 1)

    for rx in MASKS:
        if rx is None:
            text = _mask_fenced_code(text, put)
        else:
            text = rx.sub(lambda m: put(m.group(0)), text)
    return text, store


_TOKEN_RE = re.compile(r"\x00(\d+)\x00")


def unmask(text, store):
    """Restore every masked span. Recursive, not a single pass: a LATER
    mask's match can swallow an EARLIER mask's already-substituted token --
    e.g. the inline-code mask matching across an HTML comment's placeholder
    in `` `<!-- START:CONFLUENCE ... END:CONFLUENCE -->` `` -- so a token can
    itself be nested inside another token's stored text (evolv-coder-kit#417).
    A single `re.sub` restores the outer placeholder but never revisits the
    newly-exposed inner one. Loop `re.subn` passes until a pass makes zero
    replacements -- that "no more work to do" condition is the real stop
    condition, not a small fixed iteration count that could leave tokens
    unresolved on deeply-nested input.

    This is guaranteed to terminate: `mask()` assigns store indices in
    strictly increasing order as MASKS run in sequence, so by the time a mask
    captures a span, the text can only contain tokens from EARLIER masks --
    never its own index or higher. Any token nested inside store[i] therefore
    has index < i, so nesting depth is bounded by len(store). The `+ 1` bound
    below is a defensive backstop derived from that proof (never hit in
    practice -- the loop breaks on zero replacements first), not a magic
    number that could undercut correctness.
    """
    for _ in range(len(store) + 1):
        text, n = _TOKEN_RE.subn(lambda m: store[int(m.group(1))], text)
        if n == 0:
            break
    return text


def apply_case(src, dst):
    if src[:1].isupper():
        return dst[:1].upper() + dst[1:]
    return dst


def sweep(text):
    text, store = mask(text)
    counts = {}
    for word, repl in REPLACEMENTS:
        rx = re.compile(r"\b(%s)\b" % re.escape(word), re.I)

        def sub(m):
            got = m.group(1)
            if got.isupper() and len(got) > 1:
                return got  # never touch an ALL-CAPS survivor
            counts[word] = counts.get(word, 0) + 1
            return apply_case(got, repl)

        text = rx.sub(sub, text)
    return unmask(text, store), counts


def tracked_md():
    out = subprocess.run(["git", "ls-files", "*.md"], capture_output=True, text=True)
    return [Path(p) for p in out.stdout.splitlines() if p]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--scope", default="all", choices=["all", "living"])
    ap.add_argument("--samples", type=int, default=12)
    a = ap.parse_args()
    if not (a.apply or a.dry_run):
        ap.error("pass --dry-run or --apply")

    files = [Path(p) for p in a.paths] if a.paths else tracked_md()
    # Compiled from evolv-coder-standards and regenerated by
    # /eck:pull-from-standards -- editing them here is silently undone.
    files = [
        f
        for f in files
        if not str(f).replace("\\", "/").startswith(".claude/context/standards/")
    ]
    # The style guide documents the banned words, so sweeping it rewrites its own
    # before/after examples into nonsense ("layer -> layer"). Same trap hit
    # CLAUDE.md on the first run; its examples are backticked now, which the
    # inline-code mask already protects.
    SELF = {"docs/guides/writing-style.md"}
    files = [f for f in files if str(f).replace("\\", "/") not in SELF]
    if a.scope == "living":
        files = [
            f
            for f in files
            if not str(f)
            .replace("\\", "/")
            .startswith(("docs/features/", "archive/", "docs/archive/"))
        ]

    total = {}
    changed = 0
    samples = []
    for f in files:
        try:
            src = f.read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        new, counts = sweep(src)
        if not counts:
            continue
        changed += 1
        for k, v in counts.items():
            total[k] = total.get(k, 0) + v
        if a.dry_run and len(samples) < a.samples:
            for so, sn in zip(src.splitlines(), new.splitlines()):
                if so != sn:
                    samples.append((str(f), so.strip()[:110], sn.strip()[:110]))
                    break
        if a.apply:
            f.write_text(new, encoding="utf-8", newline="")

    print("files changed: %d of %d" % (changed, len(files)))
    print("replacements:  %d" % sum(total.values()))
    print()
    for k in sorted(total, key=lambda x: -total[x]):
        print("  %-26s %6d" % (k, total[k]))
    if samples:
        print("\nsample lines:")
        for fn, so, sn in samples:
            print("\n  %s" % fn)
            print("   -  %s" % so)
            print("   +  %s" % sn)
    if a.dry_run:
        print("\n(dry run -- nothing written)")


if __name__ == "__main__":
    sys.exit(main())
