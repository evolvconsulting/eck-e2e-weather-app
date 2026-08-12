---
name: wa:deploy-release
version: "0.9.2"
description: "Create release: git tag, changelog generation, and release notes."
consumes: [commit-format, visual-framework]
disable-model-invocation: false
---

# Deploy Release

Create release for: $ARGUMENTS

---

## Visual Framework

Follow the visual framework defined in the `output:visual-framework` primitive.

---

## Task Registration

| Stage | Subject            | Active Form         | Statusline      |
| ----- | ------------------ | ------------------- | --------------- |
| 1     | Stage 1: Version   | Determining version | Version (1/4)   |
| 2     | Stage 2: Changelog | Writing changelog   | Changelog (2/4) |
| 3     | Stage 3: Tag       | Creating tag        | Tag (3/4)       |
| 4     | Stage 4: Publish   | Publishing release  | Publish (4/4)   |

### Statusline Stage Updates

At the **start** of each stage, update the statusline:

```bash
bash $ECK_HOME/update-stage.sh "{Statusline text from table}"
```

At **skill completion** (success or error), reset:

```bash
bash $ECK_HOME/update-stage.sh
```

## Usage

```
/wa:deploy-release 1.3.0
/wa:deploy-release --minor
/wa:deploy-release --patch
/wa:deploy-release --major
```

Arguments: explicit version string (e.g., `1.3.0`) or a semver bump flag. If omitted, the version is suggested from commit analysis.

---

## Stage 1: Version

### Inputs

- $ARGUMENTS for optional version string or bump flag (`--major`, `--minor`, `--patch`)
- Last release tag via `git describe --tags --abbrev=0`
- Commit history since last tag via `git log`

### Activities

1. Check whether a version was provided in $ARGUMENTS:
   - Explicit version string (e.g., `1.3.0`) → validate it is a valid semver value and use it.
   - Bump flag (`--major`, `--minor`, `--patch`) → calculate from the last tag.
   - No argument → proceed to auto-suggest.

2. Find the last release tag:

   ```bash
   git describe --tags --abbrev=0
   ```

3. If no version was provided, analyze commits since the last tag using `git log` to suggest a semver bump:
   - Any `feat` commit → minor bump.
   - Any `BREAKING CHANGE` in commit footer → major bump.
   - All other types → patch bump.
   - Display the suggested version and the reasoning, then **wait for user confirmation** before proceeding.
   - This reads whatever branch is currently checked out — normally `main` immediately after promotion (`deploy-promote`'s `--ff-only` merge keeps `dev` and `main` identical at this point, so it doesn't matter which one HEAD is on yet). Stage 2 Activity 1 anchors `HEAD` to `main` explicitly for the rest of this skill; if this skill is run standalone with `dev` already ahead of `main` by unpromoted commits, this suggestion may reflect commits that Stage 2's derivation (run against `main`) will not include — review the suggestion against the actual release scope before confirming.

4. Confirm the final version with the user. Never proceed without confirmation.

### Outputs

- Confirmed version string (valid semver)
- Last release tag for changelog range

### Exit Criteria

- Version is confirmed by user
- Version is valid semver

---

## Stage 2: Changelog

### Inputs

- Confirmed version from Stage 1
- Last release tag from Stage 1
- Commit history since last tag
- Existing `## [Unreleased]` section content from `CHANGELOG.md` (if any)
- `GitHub Issues` and `WA` from `.claude/project-constants.md` — resolved the same way `dev-task/SKILL.md` Stage 3 and `dev-sprint/phases/prereq.md` Step 2.1 resolve tracker context; drives the match key in the Reconciliation rule below
- `main` and `dev` from `.claude/project-constants.md` — resolved the same way `deploy-promote/SKILL.md` Stage 1 resolves them. Releases are cut from `main`; see Activity 1
- `technical-writer` agent for release notes prose
- Direct edit to `CHANGELOG.md` at the repo root (not routed through the doc-update primitive at `primitives/docs/local/doc-update.md` — its contract is `docs/{path}`-scoped and cannot address a repo-root file; see Activity 7)

### Reconciliation rule

`[Unreleased]` accumulates hand-written entries between releases (added by `dev-sprint`'s closure phase or `backlog-handover` as work merges). This section's content and the commit-derived grouping in Activity 4 below **cover the same commit range**, so composing a second, independent synthesis from `git log` and merging it with an untouched `[Unreleased]` duplicates every change that already has a hand-written entry.

The rule: **`[Unreleased]`'s existing content is authoritative for any commit it already documents; the commit log is used only to catch commits `[Unreleased]` does not yet cover ("gap" commits).** A bare `#N` is GitHub-squash-specific and is the wrong default match key for the other three `GitHub Issues` values (JIRA, Linear, local) the scaffold itself supports — the match key below is derived from tracker configuration, not hardcoded. Concretely:

- **Match key.** Build the key from `WA` (always) and `GitHub Issues` (conditionally):
  - Always match the kit's canonical scope/trailer form, case-insensitive: `WA-\d+` (e.g. `ACME-123`) — the format every commit is expected to carry per `core/validation:commit-format`, regardless of tracker backend.
  - **Only** when `GitHub Issues` is `GitHub Issues` — matched case-insensitively, and tolerant of any value beginning with `GitHub` rather than requiring the exact canonical string, since a defensive prefix match here costs nothing and this project's own scaffold has already been observed to drift toward the shorter `GitHub` form in comparison prose elsewhere (`create-feature/SKILL.md`, `switch-tracker/SKILL.md`) — additionally match a bare, **unqualified** `#N` — `#N` not immediately preceded (ignoring whitespace/punctuation) by another repo or tracker-key token, **and not part of a comma-joined run of `#N` references whose nearest earlier member in that same run is itself qualified.** A run-on list like `ECK-DEV #69, #70, #72, #73` cites four issues in one foreign tracker, not one foreign reference followed by three same-repo ones — walk back through the comma-joined chain to the token that actually precedes the run (not merely the literal previous `#N`), and inherit that token's qualification for every `#N` in the run until a semicolon, a closing paren, or a different qualifying token resets it. This kit's own `CHANGELOG.md` carries exactly this shape at `ECK-DEV #69, #70, #72, #73` and `ECK-DEV #75, #76` — reading only the literal preceding token would wrongly classify `#70`/`#72`/`#73`/`#76` as bare same-repo matches. A qualifying token has the shape `owner/repo` or a tracker-key pattern `[A-Z][A-Z0-9]*(-[A-Z][A-Z0-9]*)*(-\d+)?` (e.g. `ECK-DEV`, `JIRA`, `OTHER-KEY`, `ECK-DEV-127`, `PROJ-2026`) — a run of ALL-CAPS, letter-led, hyphen-joined segments, optionally followed by one trailing all-digit segment. Whether that trailing digit segment (when present) is a foreign tracker's own issue number or this project's own `WA-\d+` match-key form is resolved by the same carve-out used below, generalized: strip a trailing all-digit segment if one is present, then compare what is left to `WA`, case-insensitively. If it is equal, the whole token is this project's own key — alone (`ECK`) or joined to its own issue number (`ECK-68`) — and is **not** a cross-repo qualifier; only when the stripped remainder differs from `WA` does the token qualify as a foreign tracker key. This generalization is load-bearing in both directions: without stripping the trailing digit segment before comparing, the shape would still (wrongly) match this kit's own `WA-\d+` match-key form as a qualifier — the original hole a blanket "no digit-led segments" restriction was built to close — but a blanket ban on _any_ trailing digit segment reopens a different hole: a foreign tracker that happens to write its own key in that same `KEY-\d+` shape (e.g. a sibling repo's own `ECK-DEV-127`, or an unrelated `PROJ-2026`) would then fail to qualify at all and wrongly read as a same-repo match instead of the cross-repo reference it is. This kit's own `CHANGELOG.md` carries 13 real `WA-N, #N` bullets (`ECK-59, #61`; `ECK-60, #62`; `ECK-68, #69` ×3; `ECK-70, #71` ×4; `ECK-72, #75`; `ECK-74, #76`; `ECK-79, #82`; `ECK-80, #81`) where the stripped remainder (`ECK`) equals `WA`, so `ECK-68` correctly does not exclude the paired `#69` from the coverage set. A token that exactly equals this project's own `WA` with no trailing digit segment at all (e.g. `ECK #83` in a project whose `WA` is `ECK` — a real pattern in this kit's own `CHANGELOG.md`) falls out of the same rule (nothing to strip; the remainder equals `WA` unchanged) and is likewise **not** a cross-repo qualifier: it is this project's own key written without its usual `-N` join, and the following `#N` is a same-repo, unqualified match. Only a token whose stripped remainder differs from `WA` qualifies a following `#N` as cross-repo. `owner/repo#N` and `OTHER-KEY #N` forms (cross-repo notes, e.g. `ECK-DEV #106`) are qualified and never count as a same-repo match — see the cross-repo rule below. Example: in `(#255, ECK-DEV #106)`, `#255` is bare/unqualified (counts); `#106` is qualified by the preceding `ECK-DEV` token (excluded, it documents a different repo's tracker — `ECK-DEV` has no trailing digit segment to strip, and differs from this project's own `WA` unchanged). A bare `#N` is otherwise ambiguous between a GitHub PR number (squash-merge auto-append) and a GitHub Issue number, but both share this repo's single GitHub number space, so either is a legitimate same-repo match for a GitHub Issues tracker.
  - For every other `GitHub Issues` (JIRA, Linear, local), bare `#N` is **never** part of the match key — a squash-merge `(#PR)` suffix is a PR number in an unrelated number space, and matching it would suppress or duplicate content on a false key collision.
  - **Digit-boundary match.** Both forms above require a boundary immediately after the digits — the matched digit run must not itself be immediately followed by another digit. Plain substring containment is not sufficient (digit-boundary match — `ACME-12` must never match `ACME-123`, and `#5` must never match `#51`). This applies wherever a match key's presence is tested, including the `[Unreleased]`-body containment check below.
- **Scan scope.** Search each commit's full message — subject **and** body — for the match key; `Refs:` trailers live in the body, never the subject, so subject-only scanning misses them.
- A commit is **covered** (already documented) if the match key appears anywhere in its full message AND that same key-string also appears in the current `[Unreleased]` body (per the cross-repo rule below). Covered commits are **not** re-synthesized — the existing hand-written bullet stands in for them.
- A commit is a **gap** if none of its match-key occurrences appear in the `[Unreleased]` body (including commits with no match-key reference at all — unverifiable, so treated conservatively as uncovered). Gap commits are grouped and drafted into new bullets so nothing user-visible ships undocumented — **except** a gap commit that Activity 4's per-type rule below classifies internal-only, which by design gets no bullet at all. That exclusion is deliberate (the embedded standard forbids drafting it), not a coverage failure, and it is never silent: Activity 4 counts every commit it excludes this way, and Stage 4 Activity 5's report surfaces that count, so an operator can always tell "correctly excluded as internal" apart from "lost to a bug."
- **Cross-repo references never count as coverage.** When scanning `[Unreleased]`'s body to build the coverage set, count only **bare, unqualified** occurrences of the match key — skip any `#N` or `WA-N` that is qualified by a different repo/project token immediately before it. A qualified reference documents a change in a _different_ repository's tracker; treating it as coverage for a same-repo commit would silently drop that commit's undocumented local change.
- There is no special-cased exclusion for `docs(changelog):` / `chore(changelog):` commit types — no producer emits that _scoped_ form (`dev-sprint/phases/closure.md` commits as `docs: add specifications for {sprint-name}` with `Refs: {epic-key}` in the body; `backlog-handover/SKILL.md` commits per the project's own commit conventions — see its Conventions table — always carrying a `Refs: #<N>` trailer). Both producers are ordinary commits under the same match-key rule above, and in practice both are classified **covered** without a special case: each puts the same tracker key in its `Refs:` that it also put in the `[Unreleased]` bullet it just added (closure phase: `Refs: {epic-key}` alongside a bullet citing `WA-XXX`; `backlog-handover`: `Refs: #<N>` alongside a bullet citing that same `#<N>` — the bare-`#N` form the match key above already covers for a `GitHub Issues` tracker). If a maintenance commit's message happens not to share a key with the bullet it wrote (e.g. a prose-only summary with no discrete task key), it is conservatively treated as a gap and re-drafted — a redundant note, not lost content, consistent with "when in doubt, keep." Stage 2 Activity 8 of this skill is a third, unscoped producer (`chore: changelog entry for {version}`, no tracked key) — it carries no match key at all, so on the _next_ release cycle it is conservatively classified a **gap**, not covered; per the internal-only rule below (Activity 4), a `chore` commit is drafted only when its own message asserts a user-visible effect, and this one — a purely mechanical changelog-commit marker — never does, so it simply has no representation, same as any other internal-only commit.
- Every existing `[Unreleased]` bullet is carried into the new version entry **verbatim, unconditionally** — including one with no match-key reference at all (e.g. a hand-written note with no tracked issue). Content is never dropped on the strength of a suspected duplicate; only the _regeneration_ of an already-covered commit is suppressed. When in doubt, keep — losing a hand-written entry is worse than an occasional redundant gap bullet.
- **Identifier-model note.** In a `FEATURE_ID_SRC = github-issue` project, the feature ID _is_ the GitHub issue number (`create-feature/SKILL.md`), so `WA-42` and `#42` can denote the same underlying item — but the match key above is compared string-for-string, not semantically unified, so a commit's `Refs: WA-42` is not recognized as covering an `[Unreleased]` bullet that instead cites `(#42)`, or vice versa. The result is an occasional redundant gap bullet, not lost content — consistent with "when in doubt, keep" above.

This means: `[Unreleased]` empty → the new entry is exactly the freshly-derived commit grouping. `[Unreleased]` fully covering the release's commits → the new entry is exactly `[Unreleased]`'s existing content, with no second copy generated. `[Unreleased]` partially covering the range → the new entry is the existing content plus freshly-drafted bullets for the gap commits only, merged into matching subsections (`Added`/`Changed`/`Fixed`/etc.; a subsection is created only if a gap commit needs one that `[Unreleased]` didn't already have).

### Activities

1. **Resolve and check out `main`, then run the idempotency precondition — before anything else in this stage.**

   Releases are cut from `main`, never from whatever branch happens to be checked out when this skill runs. In the kit's own `/eck:deploy` flow, `deploy-promote` Stage 3 Activity 2 returns the working tree to `dev` once promotion finishes — so by the time this skill starts, `dev`, not `main`, is what's checked out. Anchor `HEAD` to `main` explicitly, before any read or write below, so the changelog commit (Activity 8), the tag (Stage 3), and the push (Stage 4) all land on `main` regardless of which branch was current when this skill started:

   ```bash
   git checkout main
   ```

   (Lifecycle skills run their own git commands inline — `git/SKILL.md`'s interactive confirm-before-committing/pushing conventions apply to the user-invoked `/git` skill, not to automated lifecycle skills like this one. `deploy-promote/SKILL.md` already commits and pushes `main` the same way, unprompted.)

   If the checkout itself fails (e.g. an unrelated uncommitted change in the working tree conflicts with `main`'s copy of the same file), stop and report the git error — see Error Handling. Otherwise, continue: check whether `CHANGELOG.md` already contains a heading for the confirmed version, in the working tree and, separately, in `HEAD`'s last commit (`HEAD` is now `main`'s tip). Materialize `HEAD`'s copy for the check (the working tree's own copy is already on disk):

   ```bash
   git show HEAD:CHANGELOG.md 2>/dev/null
   ```

   Scan each copy for a `## [{version}]` heading using the same fence-aware `## [` scan Activity 3 below defines — a `## [{version}]` sequence encountered while inside an open fence is quoted example content (e.g. a changelog authoring guide's own preamble showing a sample `## [1.0.0] - 2024-01-01` line), not a real heading, and does not count toward this check; only an occurrence found outside any fence means the heading is genuinely present. Plain substring/`grep -qF` containment is not fence-aware and must not be used as a shortcut here, for the identical reason it is insufficient for Activity 3's own boundary read — a preamble fence quoting an example release heading (including a first-ever `1.0.0` release, whose CHANGELOG a changelog authoring guide's own preamble is especially likely to quote) would otherwise be misread as the real heading and flip this idempotency check's outcome.

   Treat the heading as "absent" for either copy when: no matching occurrence is found outside any fence, `CHANGELOG.md` does not exist yet in the working tree at all (e.g. a first-ever release), or the `git show` command above produces no output (the file is untracked at `HEAD`). All three are the correct "absent" classification, not a distinct error state.

   This is a 2×2 state space — working tree × `HEAD` — with the "present / absent" cell further split by whether `[Unreleased]` looks drained.

   **Definition — drained.** `[Unreleased]`'s header is present, and nothing but whitespace follows it up to the next `## [` heading — that next-heading bound is found via the same fence-aware `## [` scan Activity 3 below defines, so a `## [` sequence quoted inside a fenced example within `[Unreleased]`'s own body (e.g. documentation content demonstrating a sample release heading) does not terminate the drained range early or count as a false boundary — no subsections, no bullets, no prose paragraph, no HTML comment placeholder. Any non-whitespace content there, of any shape, means it is **not** drained. Every reference to "drained" / "un-drained" below — in this Activity, in Error Handling, and in `deploy-review/SKILL.md`'s item 6 (an identical predicate over the same file, including this same fence-aware next-heading bound) — means exactly this, and only this.

   **Malformed input.** More than one `## [Unreleased]` header anywhere in `CHANGELOG.md` is not a state any bullet below classifies — nothing designates which header is "the" one, and Activity 3's own range read ("the block from its header to the next `## [` heading") assumes a single header. Count headers using the same fence-aware `## [` scan Activity 3 below defines for section boundaries: a `## [Unreleased]` sequence encountered while inside an open fence is quoted example content (e.g. a changelog authoring guide's own preamble), not a real heading, and does not count toward this check — only occurrences found outside any fence are real headers. If more than one such real header is found, **STOP.** Nothing resumes at Stage 3 from this state, so return the working tree to `dev` before reporting (`git checkout dev`, skipped if `dev` == `main`; if that checkout aborts, note it in the report and leave `HEAD` on `main` — it doesn't change the reconciliation needed), then direct the user to consolidate to a single `[Unreleased]` header before re-running `/deploy-release`, rather than guessing which one is authoritative.

   Both checks matter; do not key on the working tree alone:

   - **Absent from the working tree, absent from `HEAD`.** No prior run reached Activity 7 (this also covers a `CHANGELOG.md` that is simply untracked at `HEAD` — it reads the same as "absent" for this check). Proceed with the rest of this stage from Activity 2.
   - **Present in the working tree, and also present in `HEAD`'s committed `CHANGELOG.md`.** A prior (possibly interrupted) run already completed this stage — edit (Activity 7) and commit (Activity 8) both — do not re-derive anything. **STOP.** Do not collect commits, do not dispatch an agent, do not touch `[Unreleased]` again, do not re-run Activity 8. Report that `## [{version}]` already exists in `CHANGELOG.md` and is committed. If no tag exists yet for `{version}` (`git tag -l "{version}"` is empty), direct the user to resume at Stage 3 — Stage 2's output is already in place, and `HEAD` must stay on `main` for that resume to tag the right commit, so do not switch branches here. If the tag also already exists, the release is already fully cut — nothing further runs on `main` in this invocation, so before reporting, fast-forward `dev` to bring across whatever commits `main` has that `dev` lacks and return the working tree to it, running Stage 4 Activity 3's own three commands verbatim (`git checkout dev`, `git merge --ff-only main`, `git push origin dev`) — skipped entirely if `dev` == `main`. Note there may be no single "this commit" to name here at all: the tag already existing means Stage 2 Activity 8 did not run in this invocation, so `git merge --ff-only main` may be bringing across a commit from an earlier invocation, or several. Without this fast-forward, `main` is left one or more commits ahead of `dev` — breaking `deploy-promote`'s own `--ff-only` precondition (its Stage 1 Activity 4) on every subsequent promotion, exactly the risk Stage 4 Activity 3 exists to close on the mainline path; this STOP path reaches the identical risk if the sync is skipped here, since Stage 4 never runs in this invocation. If the checkout, the fast-forward, or the push fails (e.g. `dev` picked up commits `main` lacks), report the divergence and leave it to the user to reconcile manually — same as Stage 4 Activity 3's own failure handling (see Error Handling's "`dev` fast-forward or push failure" bullet), never force or rebase either branch; note it in the report and leave `HEAD` wherever the failed command left it. This doesn't change the "already fully cut" outcome being reported. Stage 3's own "tag already exists" guard will confirm this.

   - **Present in the working tree, absent from `HEAD`, and `[Unreleased]` is drained** (see the definition above). Activity 7 always produces the version heading and a drained `[Unreleased]` together, in one atomic edit — seeing both is what distinguishes a genuine interrupted prior run from a coincidence. A missing `[Unreleased]` header does not satisfy this bullet — see the next bullet. Self-heal: run Activity 8 now, exactly as written, against the edit already in the working tree. Do not re-derive anything and do not re-run Activities 2-7. Once Activity 8 completes, **STOP** and handle the tag-existence branches — branch return and `dev` fast-forward included — exactly as in the previous bullet — the commit just finished producing Stage 2's output. One wrinkle unique to this branch: if the previous bullet's "already fully cut" condition is what fires here (a tag for `{version}` already exists), that tag cannot be the tag that _this_ commit's own `deploy-release` run would cut for it — Activity 8 just now made the changelog commit, on `main`, for the first time, so a tag this same invocation created cannot already point at it. That does not mean the tag necessarily predates this fix, though: a tag cut by hand (or by a different tool) outside `deploy-release` can point at any commit on `main` at any time, including one immediately before the commit Activity 8 just made — reaching this exact state under any version of this skill, not only a pre-fix one. Note in the report that the commit just made is not the tag's own commit — the entry is now correctly part of `main`'s history regardless, just not at the exact commit the pre-existing tag points to. This is benign, not a fresh defect, but it is reachable any time a tag for `{version}` is cut ahead of this skill's own commit step, not only via a stale pre-fix invocation.
   - **Present in the working tree, absent from `HEAD`, but `[Unreleased]` is not drained** (its header carries subsections, bullets, prose, an HTML comment, or any other non-whitespace content — see the definition above), **or has no header at all.** Neither shape carries Activity 7's signature — a genuine prior run always drains `[Unreleased]` (leaving its header present and empty) in the same edit that adds the version heading, so a present version heading paired with either an un-drained `[Unreleased]` or a `[Unreleased]` header missing outright means the working-tree content did not come from this skill (e.g. a hand-typed or copied-in `CHANGELOG.md`, or a hand-edit that deleted the `[Unreleased]` header while leaving the version heading behind). Do not self-heal against unverified content, and do not proceed into Activity 2 either: Activity 7's replaced byte range explicitly excludes the next `## [` heading, and in this state that heading _is_ the `## [{version}]` section under suspicion — re-deriving here composes a fresh entry and inserts it _above_ the untrusted one instead of replacing it, leaving two `## [{version}]` headings in the file for Stage 2 Activity 8 to commit and Stage 3 to tag. Error Handling's "`[Unreleased]` section missing from CHANGELOG.md — treat it as empty" note is scoped to Activity 7's own insertion decision on the mainline path below, not to this check — a missing `[Unreleased]` here is not "empty", it is evidence the content is untrusted, exactly like the un-drained case. **STOP.** Report that `CHANGELOG.md`'s working tree already contains a `## [{version}]` heading with either an un-drained `[Unreleased]` above it or no `[Unreleased]` header at all, and direct the user to reconcile it by hand — either discard the working-tree edit, or fold its content into a `[Unreleased]` header (adding one if it is missing) and delete the stray heading — before re-running `/deploy-release`. Nothing resumes at Stage 3 from this state, so return the working tree to `dev` before reporting (`git checkout dev`, skipped if `dev` == `main`; if that checkout aborts — e.g. the same dirty-`CHANGELOG.md` conflict Activity 1's own `main` checkout can hit — note it in the report and leave `HEAD` on `main`; it doesn't change the reconciliation the user needs to do).
   - **Absent from the working tree, present in `HEAD`.** The entry is already committed at `HEAD`; something (a hand-edit, a `git revert` of the changelog commit, a stale working copy) removed the heading from the working tree only. Treat identically to the second outcome above — **STOP**, report that `## [{version}]` is already committed at `HEAD`, and direct the user to Stage 3 (`HEAD` stays on `main` for that resume), or, if `git tag -l` shows the release is already fully cut, return the working tree to `dev` the same way as the second outcome above before reporting. Do not proceed into Activities 2-7: `HEAD` already carries the entry, so re-deriving would either duplicate work or, once the working tree is regenerated back to match `HEAD`, leave Activity 8 with no real diff to commit.

   **Known limitations of the checks above, carried forward deliberately:** (1) "the release is already fully cut" is decided solely from `git tag -l "{version}"` being non-empty — it does not independently re-verify that Stage 4's push and GitHub release actually reached the remote (e.g. via `git ls-remote` or `git branch -r --contains`). A local tag left behind by an interrupted Stage 4 reads identically to a fully-published one. (2) "resume at Stage 3" and "resume at Stage 4" name manual re-entry points in this prose, not an implemented `--resume`/`--from-stage` flag — re-invoking `/deploy-release` always re-runs Stage 1 and lands back on this same Activity 1 check, which is itself the mechanism that gets the user to the right state before they proceed by hand into the named stage. Both are real gaps a future change could close, but closing them is a new verification/resume mechanism, not a prose reconciliation — out of scope here; the existing STOP messages above are the current, sole recourse.

2. Collect all commits since the last release tag using `git log`, including each commit's full body so `Refs:` trailers are visible (subject-only misses them — see Reconciliation rule):

   ```bash
   git log {last-tag}..HEAD --pretty=format:"%h %s%n%b%n===" --no-merges
   ```

3. Read the current `## [Unreleased]` section from `CHANGELOG.md` (the block from its header to the next `## [` heading, or absent if the file has no such section yet).

   **Fence-aware heading scan.** Every `## [` match used anywhere in this stage to test presence or find a section boundary — Activity 1's version-heading presence check above (both the working-tree and `HEAD` copy), the "drained" definition's next-heading bound above, the "Malformed input" header count above and its Error Handling mirror, here, and in Activity 7's insert and replace bounds below — is found by scanning the file top-to-bottom while tracking whether the scan is currently inside a fenced code block: a line consisting of ` ``` ` or `~~~` (optionally followed by a language tag) toggles the fence state, closed by a matching marker. A `## [` sequence encountered while inside an open fence is not a heading — it is quoted example content (e.g. a changelog authoring guide's own preamble showing a sample `## [1.0.0] - 2024-01-01` line) — and must be skipped; only `## [` sequences found outside any fence count as real section boundaries. Without this, a preamble fence quoting an example release heading gets mistaken for the real one, corrupting the range this Activity reads and the bounds Activity 7 writes to. This fence-awareness extends to every heading and link-reference-definition line used as a bound in Activity 7, including its no-next-heading fallbacks — a `## Contributing` heading, any other-level heading, or a `[{version}]: https://...`-style link-reference line encountered while inside an open fence (e.g. quoted inside `[Unreleased]`'s own body as documentation example content) is not a real bound and must be skipped, exactly like a quoted `## [` sequence. If the scan reaches end-of-file with a fence still open, the file's fences are unbalanced — do not trust the scan: **STOP.** This can be reached directly from here or from Activity 1's version-heading presence check above (which cites this same scan), and in either case nothing resumes at Stage 3 from this state, so return the working tree to `dev` before reporting (`git checkout dev`, skipped if `dev` == `main`; if that checkout aborts, note it in the report and leave `HEAD` on `main` — it doesn't change the reconciliation needed), then report that `CHANGELOG.md` has an unterminated code fence for the user to fix. Likewise, if the scan finds no `## [` heading at all while a plain `grep -F '## ['` does find one, treat that as the same unbalanced-fence condition — including the branch-return step — rather than as "no heading exists". A closing fence must use the same marker character as its opener and be at least as long as it (so a block opened with four-backtick fences stays open across an inner three-backtick line, since three backticks are shorter than the four-backtick opener and cannot close it); up to three leading spaces are permitted on a fence line.

   Extract the coverage set per the Reconciliation rule above — bare/unqualified match-key occurrences only, per the cross-repo rule.

4. Group commits by conventional commit type, **excluding** any commit already covered per the Reconciliation rule. The embedded documentation standard (`documentation-standards.md`'s Changelog Standard) permits only six release-entry subsections (`Added`/`Changed`/`Deprecated`/`Removed`/`Fixed`/`Security` — this mapping populates only `Added`, `Changed`, and `Fixed` (plus `Security`, for a CVE-carrying commit — see the `fix` and `test`/`ci`/`build`/`chore` rows below); a `Deprecated`, `Removed`, or non-CVE `Security` entry, when a release needs one, is a hand edit the Reconciliation rule's "hand-written content is authoritative" clause already accommodates, not something this Activity derives from commit type alone) and requires that internal-only changes **that produce no user-visible effect** not appear in `CHANGELOG.md` at all. The standard names refactors, test-only changes, and CI changes explicitly for that conditional exclusion — it does not name `build`/`chore`, and it does not make any of them unconditional. This skill applies the same effect-based test to every non-`feat`/`fix` type, because the same "no user-visible effect" rationale is what actually governs all of them, and real releases have shipped user-visible `chore` changes that a type-only exclusion would have dropped (e.g. a `chore(release):` distribution-mechanism switch consumers had to configure around; a `chore(ci):` workflow that deprecated every published public package version; a `chore(deps):` bump that closes a CVE, which the standard's own Security-entries rule separately requires to appear):
   - `feat` → Features (`### Added`)
   - `fix` → Bug Fixes (`### Fixed`) — or `### Security` with the CVE identifier when the fix closes a vulnerability, per the standard's Security-entries rule (the same CVE-routing test the `test`/`ci`/`build`/`chore` row applies below; a `fix(deps)` bumping a package for a CVE routes here just as a `chore(deps)` bump for the same reason routes there)
   - `refactor` / `perf` → Refactors / Performance (`### Changed`) — only when the change has a user-visible effect (e.g. a measurable performance improvement); a purely internal refactor with no observable effect is internal-only, same as below
   - `docs` → Documentation (`### Changed`) — only when the change affects published, user-facing documentation (e.g. API usage or migration notes); purely internal documentation (contributor guides, dev notes) is internal-only, same as below
   - `test` / `ci` / `build` / `chore` → **internal-only by default; drafted only when the commit's own message asserts a user-visible effect** — into `### Changed` normally, or `### Security` when it fixes a vulnerability (carrying a CVE identifier per the standard's Security-entries rule, when one exists). The large majority of these types carry no such assertion and stay internal-only, exactly as `refactor`/`docs` above; a commit judged internal-only under this rule is neither drafted into a bullet nor counted toward "nothing ships undocumented" in the Reconciliation rule above — it simply has no changelog representation.

   This exclusion is never silent: count every commit excluded as internal-only under this step (across every conditional type above — `refactor`/`perf`, `docs`, `test`, `ci`, `build`, `chore`) as `M`. `M` is carried through Activity 5 and reported verbatim by Stage 4 Activity 5, even when `M` is zero, so an operator reviewing the release can always see how many commits were deliberately left out and distinguish that from a coverage gap.

5. **MUST** dispatch a `technical-writer` agent to compose release notes prose — always, in every case, never conditionally. (Skipping dispatch when there are no gap commits left the exit criteria below unsatisfiable for exactly the fully-maintained `[Unreleased]` state this rule exists to produce.) Do NOT skip agent dispatch and write release notes inline. Give the agent the gap commit list (if any — excluding any commit Activity 4 classified internal-only) and the existing `[Unreleased]` content, and instruct it to branch its own composition:
   - **Gap commits exist:** draft prose from the gap commits only (never the full commit list — covered commits are already documented by the existing `[Unreleased]` bullets), informed by the existing `[Unreleased]` content for tone/theme continuity.
   - **No gap bullets to draft (every remaining commit is either already covered, or internal-only per Activity 4):** compose the release notes prose **from** the existing `[Unreleased]` content itself — summarize and format it as release notes prose. Do not fabricate new bullets and do not re-synthesize from the full commit list. Note this is not the same state as "every commit is already covered" — an empty gap-bullet list can equally mean every gap commit was internal-only; either way, there is nothing new to draft.

   Either way the agent produces: a short paragraph summarizing the release theme, and bulleted entries for each changelog group that has at least one entry (gap groups in the gap-commits case; the existing `[Unreleased]` groups in the no-gap case).

6. Compose the new version entry's **body** — a `### Summary` heading followed by the summary paragraph from Activity 5, then `[Unreleased]`'s existing content verbatim, plus the gap bullets from Activity 5 merged into matching subsections (new subsections appended after existing ones). This body does **not** include the `## [{version}]` heading itself — Activity 7's Result template below is the single place that heading is emitted; composing it here too would render it twice. When Activity 7 assembles the full entry, the heading it prepends uses this format — a hyphen, not an em dash, per `documentation-standards.md`'s Changelog Standard:

   ```markdown
   ## [{version}] - {YYYY-MM-DD}
   ```

7. **Replace or insert the `[Unreleased]` section — header and body — with an empty `## [Unreleased]` header followed immediately by the composed version entry (Activity 6's body, prefixed by the `## [{version}]` heading — see Result below, the single place that heading is emitted), in one atomic edit.** This is a direct edit to `CHANGELOG.md` at the repo root, not routed through the doc-update primitive — its contract (`primitives/docs/local/doc-update.md`) implements as `docs/{path}` and so cannot address a repo-root file, and cannot create a file either way; every other producer that touches `CHANGELOG.md` (`dev-sprint/phases/closure.md`, `backlog-handover/SKILL.md`) edits it directly the same way.

   **Tool choice.** Use the Edit tool when `CHANGELOG.md` already exists in the working tree — true on every release except the very first, and by this point in the skill Activity 3 has already read the file and Activity 6 has already quoted its content verbatim, so its existence is direct evidence already in hand, not an inference from Activity 1's state classification. Use the Write tool only when `CHANGELOG.md` itself is absent from the working tree — the rare first-ever-release case, where this Activity produces the file fresh (title and preamble included — see the no-header case below). Do not use Activity 1's "absent from both the working tree and `HEAD`" phrase as the Write-vs-Edit discriminator: that phrase names the mainline path on every ordinary release (Activity 1's first 2×2 bullet, and the identical phrase Activity 8 below reuses for that same meaning) — it is a statement about whether the _version heading_ is present, not about whether `CHANGELOG.md` itself exists, and reading it as a file-existence test would authorize a full-file `Write` overwrite on 100% of releases.

   **When `[Unreleased]` already has a header,** this is a single replacement, not an insert followed by a separate reset: performing it as two sequential steps (insert the version entry below the header, then separately "reset" `[Unreleased]`) is a no-op/duplication trap — once the version entry is inserted, `[Unreleased]` is already bounded by that new heading, so a later "reset" step finds nothing to drain, and the original body is left stranded at the tail of the new entry instead of at the top under `[Unreleased]`. The replaced byte range runs from `[Unreleased]`'s existing header through — but not including — the next `## [` heading found by the fence-aware scan in Activity 3 above. If no such heading follows, do not default straight to end-of-file: stop instead at whichever comes first of (a) the next `#` or `##` heading that is not itself a `## [...]` release heading (e.g. a trailing `## Contributing` section some projects keep at the bottom of `CHANGELOG.md`) — `###` subsections beneath `[Unreleased]` are part of the replaced range and never terminate it — or (b) the start of a trailing link-reference-definition block (Keep-a-Changelog's compare-link footer — lines of the form `[{version}]: https://...` or `[Unreleased]: https://...`). Only when neither follows does the range extend through true end-of-file. This preserves trailing content that isn't part of any release entry — destroying it (a `## Contributing` section, or the link-reference footer) is exactly the failure mode this bound exists to avoid.

   **When `[Unreleased]` has no header at all** — no prior run has ever reached this Activity for this file, regardless of whether the file already exists or already carries prior release entries — do **not** start the replaced range at byte 0. The `# Changelog` title and the Keep-a-Changelog preamble above the first `## [` heading are content this Activity has no cause to touch, and starting there destroys them. This case is an **insert**, not a replace, of zero width, positioned:
   - immediately before the file's first existing `## [` heading found by the fence-aware scan in Activity 3 above, if one exists outside a fence (a changelog someone hand-maintained without ever adopting `[Unreleased]`; a `## [` sequence quoted inside a fenced example in the preamble does not count and must never anchor the insert) — the title, preamble, and every existing release entry survive untouched, with the new block inserted ahead of the first one;
   - otherwise at end-of-file, appended after the preamble — the true first-ever-release case, where the file has no `## [` heading of any kind yet;
   - and if `CHANGELOG.md` does not exist in the working tree at all, the Write tool creates it with the title and Keep-a-Changelog preamble (per this project's `documentation-standards.md` Changelog Standard) followed immediately by this block.

   Result:

   ```markdown
   ## [Unreleased]

   ## [{version}] - {YYYY-MM-DD}

   {composed entry from Activity 6}
   ```

   The section must exist afterward regardless of whether it existed before this edit.

8. **Commit the changelog edit.** Activity 7's edit is working-tree only until this step — Stage 3 tags `HEAD`, so the tag will only carry the new version entry in its own committed tree if that edit is committed first. Stage `CHANGELOG.md` by itself, then commit it by explicit pathspec, never a bare `git commit`:

   ```bash
   git add CHANGELOG.md
   git commit CHANGELOG.md -m "chore: changelog entry for {version}"
   ```

   The `git add` exists only to cover `CHANGELOG.md` being untracked at `HEAD` (e.g. a first-ever release, or any case where Activity 7 just created the file fresh) — `git commit <pathspec>` alone fails with `pathspec 'CHANGELOG.md' did not match any file(s)` for a path git doesn't yet know about, since the commit pathspec restriction only recognizes paths already in the index. Staging `CHANGELOG.md` first makes the pathspec resolve. The following `git commit CHANGELOG.md` still restricts the commit to that one path's current working-tree content, ignoring the rest of the index entirely — unlike a bare `git add CHANGELOG.md && git commit` (no pathspec on the commit itself), which would commit whatever else happens to already be staged in the index at that moment. This commit is immediately tagged (Stage 3) and pushed (Stage 4), so anything unrelated it swept in would ship in the release; the two-step pathspec form is immune to that regardless of what else is staged when this activity runs, and regardless of whether `CHANGELOG.md` itself was already tracked.

   This activity only ever runs when Activity 1 has just proven there is a real change to commit — either the edit Activity 7 just made (the mainline path, where Activity 1 already confirmed the heading was absent from both the working tree and `HEAD`) or a pre-existing uncommitted edit from an interrupted prior run (the self-heal path, where Activity 1 already confirmed the working tree carries both the heading and a drained `[Unreleased]`, with `HEAD` still missing the heading). Do not add an `--allow-empty` guard or a "nothing to commit" check — by construction, both callers of this activity have already verified a diff exists; a `git commit` here reporting nothing to commit is an ordering bug upstream, not a normal condition to swallow silently.

### Outputs

- CHANGELOG.md updated with new release entry (existing `[Unreleased]` content folded in, reconciled against gap commits per the rule above)
- `[Unreleased]` left empty as part of the same atomic replacement in Activity 7 — never a separate reset step
- The new version entry committed to `HEAD` (Activity 8) — never left as a working-tree-only edit
- Release notes prose for GitHub release, produced in every case (gap-commit prose when gaps exist; a summary of the carried-over `[Unreleased]` content otherwise)
- Count of commits Activity 4 classified internal-only (`M`, zero or more) — carried to Stage 4 Activity 5's report line so the exclusion is never silent to the operator

### Exit Criteria

- CHANGELOG.md contains the new version entry, OR Stage 2 stopped cleanly at the Activity 1 idempotency precondition because it already did (committed, or just self-healed to committed)
- The new version entry is committed at `HEAD`, not merely present in the working tree
- CHANGELOG.md's `[Unreleased]` section exists and is empty
- No commit's change is represented twice in the new version entry
- Release notes prose is ready for Stage 4 in every case, including a fully-covered `[Unreleased]`

---

## Stage 3: Tag

### Inputs

- Confirmed version from Stage 1
- The changelog entry committed at `HEAD` by Stage 2 Activity 8 — `HEAD` is `main`'s tip, anchored there by Stage 2 Activity 1
- `git tag` command

### Activities

1. **MUST** verify the version does not already exist as a tag:

   ```bash
   git tag -l "{version}"
   ```

   If the tag exists → stop immediately and report an error. Never overwrite an existing tag.

2. Create an annotated tag:

   ```bash
   git tag -a "{version}" -m "Release {version} — {YYYY-MM-DD}"
   ```

   `HEAD` at this point is the changelog commit from Stage 2 Activity 8, so the tag's own committed tree carries the `## [{version}]` entry — no separate step is needed to fold the changelog into the tag.

3. Confirm the tag was created and inspect the diffstat:

   ```bash
   git show {version} --stat
   ```

   The "only changed file" check below applies **only when `HEAD` is the commit Stage 2 Activity 8 just made in this same invocation** (the mainline path — the self-heal path STOPs after Activity 8 and reports/directs the user to resume here in a later invocation; it never reaches this Activity in the same run). In that case, `CHANGELOG.md` must be the **only** changed file — Activity 8's commit is path-scoped (see Activity 8) and should never sweep in anything else; if it does, stop and investigate before proceeding to Stage 4, do not push a tag whose commit contains unreviewed, unrelated changes.

   When this stage is instead reached via Stage 2 Activity 1's "resume at Stage 3" STOP, `HEAD` is whatever pre-existing commit already carried the entry — not Activity 8's commit from this run — and may legitimately touch other files (e.g. a bundled `release: v{version}` commit, which is this kit's own release practice). In that case treat the diffstat as advisory only: review it, but do not block Stage 4 on files beyond `CHANGELOG.md`.

### Outputs

- Annotated git tag created locally

### Exit Criteria

- Tag exists in local repository
- Tag points to correct commit

---

## Stage 4: Publish

### Inputs

- Tag from Stage 3
- `main`, carrying the changelog commit from Stage 2 Activity 8 (Stage 2 Activity 1 anchored `HEAD` there for the whole skill)
- `dev` from `.claude/project-constants.md`
- Release notes prose from Stage 2
- Count of commits classified internal-only (`M`) from Stage 2 Activity 4, printed by Activity 5's report line below
- Remote origin URL

### Activities

1. Push `main` by name so the remote's branch history includes the changelog commit the tag points to:

   ```bash
   git push origin main
   ```

   Push this **before** the tag, and push the branch by its resolved name — not `git push origin HEAD`. `HEAD` is ambiguous (it fails outright in a detached-HEAD state, and even when it succeeds it pushes to a remote ref named after whatever the _local_ branch happens to be called, which silently diverges from a configured upstream if the two differ); a named push always lands on `main` regardless of local branch name or upstream configuration. Pushing the tag alone (Activity 2) does transfer the changelog commit's object to the remote — git always sends whatever objects a pushed ref needs — but it does **not** advance any branch there to include it: the commit would sit on the remote reachable only through the tag, not through `main`, until some later, unrelated push happens to carry it forward. That is still a broken release — a released version whose changelog commit is not part of any branch's history on the remote — so push the branch first.

2. Push the tag to the remote:

   ```bash
   git push origin {version}
   ```

3. Fast-forward `dev` to include the changelog commit, push it, and return the working tree to `dev`:

   ```bash
   git checkout dev
   git merge --ff-only main
   git push origin dev
   ```

   Skip this activity if `dev` and `main` resolve to the same branch (trunk-based projects with no separate integration branch — nothing to sync). Otherwise it is always a clean fast-forward, never a merge: `dev` and `main` were identical going into this skill (`deploy-promote`'s `--ff-only` promotion guarantees it — see its Stage 2 Activity 2), and this skill has only fast-forwarded `main` since (Stage 2 Activity 8's single commit). This guarantee describes a single, uninterrupted mainline run. On a resumed invocation (following one of Stage 2 Activity 1's STOP paths), `dev` may have picked up its own commits in the interim — ordinary work continuing on `dev` while the release was paused, not an anomaly — and `git merge --ff-only main` still succeeds as long as that history doesn't conflict with what it's bringing across; the mere presence of new dev-side commits since the original cut is not itself a problem, only an actual fast-forward failure is (see below). Without this step, `main` would permanently carry one commit `dev` lacks, which breaks `deploy-promote`'s own `--ff-only` precondition (Stage 1 Activity 4) on every subsequent promotion. This also restores the working tree to `dev`, matching the state `deploy-promote` Stage 3 already leaves it in and what `deploy-review` Stage 1 Activity 5 expects to find.

   If the fast-forward fails (`dev` picked up commits after the promote that aren't on `main`), report the divergence and leave it to the user to reconcile manually — never force or rebase either branch. `main` and the tag are already fully published at this point; only the `dev` sync is incomplete.

4. If the repository is hosted on GitHub, create a GitHub release:
   - Title: `{version}`
   - Body: release notes prose from Stage 2
   - Tag: `{version}`
   - Mark as latest release

5. Display the release summary:

   ```
   Released:  {version}
   Tag:       {version}
   Date:      {YYYY-MM-DD}
   URL:       {release-url or "N/A"}
   Entries:   {N} changelog items
   Excluded:  {M} internal-only commit(s) (refactor/perf/docs/test/ci/build/chore judged to have no user-visible effect — Stage 2 Activity 4)
   ```

   Always print the `Excluded:` line, including when `M` is `0` — a positive "0 excluded" is how an operator distinguishes "correctly excluded as internal" from "silently lost," which an absent line cannot do.

### Outputs

- `main` pushed to remote, carrying the changelog commit
- Tag pushed to remote
- `dev` fast-forwarded to include the changelog commit and pushed (skipped if `dev` == `main`)
- Working directory back on `dev` at the end of a full Stage 4 run. Stage 2 Activity 1 can also STOP before any of this stage runs — directly, or via the fence-aware scan (Activity 3) its own version-heading check cites — and its STOP shapes, listed below, leave the branch differently: a resume-at-Stage-3 STOP intentionally leaves `HEAD` on `main`, since Stage 3 depends on it being there; the "release already fully cut" STOP returns to `dev` on its own, same as this stage; the hand-reconcile STOP (un-drained or missing `[Unreleased]` alongside a present version heading) also returns to `dev` on its own — there is nothing to resume at Stage 3 from that state, only a dirty `CHANGELOG.md` for the user to fix by hand; the malformed-input STOP (more than one `## [Unreleased]` header) likewise returns to `dev` on its own (`git checkout dev`, skipped if `dev` == `main`, noted and left on `main` if that checkout itself fails) — there is nothing to resume at Stage 3 from that state either, only a `CHANGELOG.md` with more than one `[Unreleased]` header for the user to consolidate by hand (see Stage 2 Activity 1); and the fence-aware scan's own unterminated-fence STOP (Activity 3) returns to `dev` the same way — there is nothing to resume at Stage 3 from that state either, only an unbalanced code fence in `CHANGELOG.md` for the user to fix by hand before re-running `/deploy-release`.
- GitHub release created (if applicable)

### Exit Criteria

- Remote `main` contains the changelog commit that the tag points to — i.e. `git branch --contains {tag}` (or equivalent) lists `main`, not only `dev` or the tag itself
- Tag is visible on remote
- Remote `dev` also contains the changelog commit, unless it is the same branch as `main`
- Release summary displayed with URL

---

## Error Handling

- **Tag already exists**: Stop immediately. Report the existing tag SHA. Suggest a different version number — never overwrite tags.
- **Checkout to `main` fails (Stage 2 Activity 1)**: Report the git error and **STOP** — do not fall back to committing on whatever branch is currently checked out; that reproduces the exact defect this checkout step exists to close. This is most likely an unrelated uncommitted change conflicting with `main`'s copy of the same file. The user resolves or stashes the conflict, then re-runs `/deploy-release`.
- **`## [{version}]` already exists in CHANGELOG.md, and `[Unreleased]` is drained (Stage 2 already ran for this version)**: Not an error — this is the Stage 2 Activity 1 idempotency precondition. Stop before re-deriving anything. Self-heal an uncommitted-but-edited working tree into a commit first, but **only when `[Unreleased]` is drained** (its header present, and nothing but whitespace until the next `## [` heading — see Activity 1's definition); if `[Unreleased]` is not drained, or its header is missing entirely, do not self-heal here — see the next bullet below, which STOPs instead. If no tag exists yet, direct the user to resume at Stage 3; if a tag also exists, the release is already fully cut and `dev` is fast-forwarded to include the commit before returning to it (see Activity 1).
- **`## [{version}]` present in the working tree but absent from `HEAD`, with `[Unreleased]` not drained or its header missing entirely (Stage 2 Activity 1)**: Not a state this skill produced — a genuine prior run always leaves `[Unreleased]` drained (header present, nothing but whitespace beneath it) in the same edit that adds the heading, so either shape (subsections/bullets/prose/an HTML comment beneath the header, or no header at all) means the working-tree content is unverified (e.g. hand-typed or copied in). **STOP** without editing `CHANGELOG.md` or re-deriving anything. The user reconciles the file by hand (discard the edit, or fold its content into a `[Unreleased]` header — adding one if it is missing — and remove the stray heading) before re-running `/deploy-release`. Nothing resumes at Stage 3 from this state, so return the working tree to `dev` first (`git checkout dev`, skipped if `dev` == `main`; if that checkout aborts, note it in the report and leave `HEAD` on `main` — it doesn't change the reconciliation needed).
- **Multiple `## [Unreleased]` headers in CHANGELOG.md (Stage 2 Activity 1)**: Malformed input — nothing designates which header is authoritative, and none of Activity 1's classifications above apply. Count headers using the same fence-aware `## [` scan Activity 3 defines — a `## [Unreleased]` sequence quoted inside a fenced code block (e.g. an authoring guide's own preamble) is example content, not a real heading, and does not count. **STOP** only when more than one real header is found. Nothing resumes at Stage 3 from this state, so return the working tree to `dev` first (`git checkout dev`, skipped if `dev` == `main`; if that checkout aborts, note it in the report and leave `HEAD` on `main` — it doesn't change the reconciliation needed), then direct the user to consolidate to a single `[Unreleased]` header before re-running `/deploy-release`, rather than guessing which one is "the" one.
- **No commits since last tag**: Report that there is nothing to release. Allow the user to override and release anyway if needed.
- **Changelog write failure (Stage 2 Activity 7 — the `CHANGELOG.md` edit itself fails, e.g. a permission or disk-write error)**: Report the error but continue — the tag and GitHub release are more critical than the CHANGELOG.md write. Skip Activity 8 in this case; there is nothing new to commit.
- **Changelog commit failure (Stage 2 Activity 8 — `git add CHANGELOG.md && git commit CHANGELOG.md` errors, e.g. no git identity configured)**: Report the error and **STOP before Stage 3**. Do not tag over an uncommitted edit — that reproduces the exact defect this commit step exists to close. The working-tree edit from Activity 7 is left in place (staged too, if the `git add` already ran); once the git error is resolved, re-running `/deploy-release` will land on Activity 1's self-heal branch and commit it without re-deriving anything. Activity 8's `git add` already covers `CHANGELOG.md` being untracked at `HEAD` (e.g. a first-ever release) — the pathspec-match failure that case used to produce no longer occurs.
- **`[Unreleased]` section missing from CHANGELOG.md, on the mainline path (Stage 2 Activity 1's "absent from the working tree, absent from `HEAD`" bullet)**: Not an error — Stage 2 Activity 7 inserts a fresh `## [Unreleased]` header ahead of the composed entry, at the position its no-header case specifies (immediately before the file's first existing `## [` heading, or at end-of-file if there is none, or via the Write tool with a fresh title/preamble if `CHANGELOG.md` doesn't exist at all) — never at byte 0, so any existing title, preamble, and release history survive. This note is scoped to that insertion decision only; it does not apply to Stage 2 Activity 1's self-heal check, where a present `## [{version}]` heading paired with a `[Unreleased]` header missing entirely is not Activity 7's atomic-edit signature and must STOP, not self-heal (see Activity 1's "un-drained or missing `[Unreleased]`" bullet).
- **`main` push failure (Stage 4 Activity 1)**: Report the error and **stop before pushing the tag** — the changelog commit has not reached `main` on the remote yet, so pushing the tag anyway would leave it reachable only through the tag, not through `main`. The tag and commit both still exist locally; the user resolves the push conflict (e.g. `git pull --rebase`) and re-runs Stage 4.
- **`dev` fast-forward or push failure (Stage 4 Activity 3)**: `main` and the tag are already published at this point — do not undo them. Report the divergence and let the user reconcile `dev` manually (e.g. `git merge main` to resolve non-fast-forward history, then push). Never force-push or rebase `dev` to force the sync.
- **GitHub release creation failure**: Report the API error. The tag was already pushed; the user can create the GitHub release manually.
- **On error**: Reset the statusline before exiting.
  ```bash
  bash $ECK_HOME/update-stage.sh
  ```
