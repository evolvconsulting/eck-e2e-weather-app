---
name: wa:deploy-review
version: "0.9.2"
description: "Deploy review gate: promotion readiness checklist for dev-to-main deployment."
consumes: [error-handler, issue-read, pr-view, read-dev-rigor, visual-framework]
disable-model-invocation: false
---

# Deploy Review

Mandatory review gate for the Deploy phase: $ARGUMENTS

Checks all promotion readiness conditions before dev-to-main deployment. Verifies that validation passed, code is merged to dev, release artifacts are ready, and tracker issues are updated; then writes `${FEATURE_DOCS_ROOT}/{feature}/DEPLOY-REVIEW.md` with the verdict. FAIL stops the deploy workflow; PASS allows it to proceed.

---

## Visual Framework

Follow the visual framework defined in the `output:visual-framework` primitive.

---

## Task Registration

| Stage | Subject           | Active Form     | Statusline     |
| ----- | ----------------- | --------------- | -------------- |
| 1     | Stage 1: Scan     | Scanning state  | Scan (1/3)     |
| 2     | Stage 2: Evaluate | Evaluating gate | Evaluate (2/3) |
| 3     | Stage 3: Report   | Writing report  | Report (3/3)   |

### Statusline Stage Updates

At the **start** of each stage, update the statusline:

```bash
bash $ECK_HOME/update-stage.sh "{Statusline text from table}"
```

At **skill completion** (success or error), reset:

```bash
bash $ECK_HOME/update-stage.sh
```

---

## Usage

```
/wa:deploy-review
/wa:deploy-review <feature-name>
```

Arguments: optional feature name. If omitted, derives from the current branch or TASKS.md context.

---

## Stage 1: Scan

```bash
bash $ECK_HOME/update-stage.sh "Scan (1/3)"
```

### Inputs

- `$ARGUMENTS` — optional feature name
- `${FEATURE_DOCS_ROOT}/{feature}/VALIDATE-REVIEW.md` if present
- Current branch name and state via `git status --short --branch`
- `dev` and `main` from `.claude/project-constants.md`

### Activities

1. Resolve the current feature context (feature ID + slug → canonical `docs/<ID>-<slug>/`):

   ```bash
   FEATURE_ID=$(node $ECK_HOME/manage-features.js resolve "$ARGUMENTS" 2>/dev/null | jq -r '.id // empty')
   [ -z "$FEATURE_ID" ] && FEATURE_ID=$(node $ECK_HOME/update-lifecycle.js read 2>/dev/null | node -e "const d=JSON.parse(require('fs').readFileSync(0,'utf-8'));console.log(d.active_feature||'')" 2>/dev/null)
   FEATURE_SLUG=$(node $ECK_HOME/manage-features.js read "$FEATURE_ID" 2>/dev/null | jq -r '.slug // empty')
   FEATURE_DOCS_ROOT=$(grep -E '^\|\s*FEATURE_DOCS_ROOT\s*\|' "$CLAUDE_PROJECT_DIR/.claude/project-constants.md" | awk -F'|' '{gsub(/ /,"",$3); print $3}' | head -1); FEATURE_DOCS_ROOT="${FEATURE_DOCS_ROOT:-docs/features}"
   ```

   If `$ARGUMENTS` is empty and no active feature is set, prompt the user to specify the feature.

2. Read the current dev rigor level and classify checks accordingly:

   ```bash
   # Execute: core/mode:read-dev-rigor primitive
   # Store result in DEV_RIGOR (lite | standard | strict)
   ```

   Check classification by rigor level:

   | Check                        | Lite     | Standard | Strict   |
   | ---------------------------- | -------- | -------- | -------- |
   | Code merged to dev           | BLOCKING | BLOCKING | BLOCKING |
   | VALIDATE-REVIEW.md PASS      | ADVISORY | BLOCKING | BLOCKING |
   | All checklist items pass     | ADVISORY | BLOCKING | BLOCKING |
   | AC-IDs threaded in artifacts | ADVISORY | ADVISORY | BLOCKING |
   | Tracker updated              | ADVISORY | ADVISORY | BLOCKING |

3. Validate that code has been merged to `dev` (mandatory promotion prerequisite):

   ```bash
   # Verify the feature branch PR is merged to dev
   # Check via git log or tracker:pr-view for merged state
   MERGED_TO_DEV=false

   # Check if the feature branch PR targeting dev is merged
   pr_data=$(gh pr list --base "${DEV_BRANCH}" --state merged --json number,headRefName 2>/dev/null)
   echo "$pr_data" | grep -q "${FEATURE_BRANCH}" && MERGED_TO_DEV=true

   if [ "$MERGED_TO_DEV" = "false" ]; then
     source $ECK_HOME/colors.sh
     printf '%b\n' "${RED}[!]${RESET} Feature branch not merged to ${DEV_BRANCH}."
     printf '%b\n' "    ${DIM}Complete /eck:validate (approval + merge) before running deploy-review.${RESET}"
     bash $ECK_HOME/update-stage.sh
     exit 1
   fi
   ```

   Code merged to dev is a BLOCKING check at all rigor levels. STOP immediately if not merged.

4. Load `${FEATURE_DOCS_ROOT}/{feature}/VALIDATE-REVIEW.md` if it exists:
   - Extract the `Verdict:` line.
   - If the file is absent, record that VALIDATE-REVIEW.md is missing (this is a gate item).

5. Check branch state:

   ```bash
   git status --short --branch
   ```

   - Verify current branch is `dev` (expected for promotion).
   - Check for uncommitted changes.

6. Check for existing release tags:

   ```bash
   git tag -l
   ```

### Outputs

- Resolved feature name
- VALIDATE-REVIEW.md verdict (or `missing`)
- Dev branch state (clean / dirty / not on dev)
- Existing release tags

### Exit Criteria

- Dev rigor level read and check severity classification applied
- Code merged to dev validated as BLOCKING; skill stopped if not merged
- Feature name is resolved
- All available state has been collected

---

## Stage 2: Evaluate

```bash
bash $ECK_HOME/update-stage.sh "Evaluate (2/3)"
```

### Inputs

- Feature name, VALIDATE-REVIEW.md verdict, dev branch state, and release tag state from Stage 1

### Activities

Apply the severity classification established in Stage 1. Checks classified as BLOCKING at the current rigor level cause a FAIL gate verdict when they do not pass. Checks classified as ADVISORY produce a WARNING result only and do not affect the gate verdict.

1. Evaluate each promotion readiness item as PASS, FAIL, or SKIP:

   | #   | Item                                     | PASS condition                                                                                                                                                                                                                                                                                                                                                                                                                              |
   | --- | ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
   | 1   | Code merged to dev (validate complete)   | Feature branch PR is merged to `dev` and branch is no longer open                                                                                                                                                                                                                                                                                                                                                                  |
   | 2   | VALIDATE-REVIEW.md exists with PASS      | File exists at `${FEATURE_DOCS_ROOT}/{feature}/VALIDATE-REVIEW.md` and `Verdict:` line contains PASS                                                                                                                                                                                                                                                                                                                                        |
   | 3   | Release tag created                      | `git tag -l` shows a tag for the expected version                                                                                                                                                                                                                                                                                                                                                                                           |
   | 4   | Changelog updated                        | `CHANGELOG.md` contains a real `## [{version}]` heading — found via the same fence-aware `## [` scan `deploy-release/SKILL.md` Stage 2 Activity 3 defines, not a plain substring/`grep` test; see the tree-selector check below, which this item shares with item 6                                                                                                                                                                         |
   | 5   | Tracker issues updated to done/closed    | Each AC-ID from VALIDATE-REVIEW.md or TASKS.md is confirmed closed via `tracker:issue-read`                                                                                                                                                                                                                                                                                                                                                 |
   | 6   | `[Unreleased]` drained as of the release | `## [Unreleased]` exists and is drained — its header present, and nothing but whitespace until the next `## [` heading, found via that same fence-aware scan (no subsections, no bullets, no prose, no HTML comment placeholder; see `deploy-release/SKILL.md` Stage 2 Activity 1's definition, which this item shares) — evaluated against whichever tree — the tag's or the working tree's — actually contains the `## [{version}]` entry |

   Item 6 is evaluated together with items 3 and 4 — SKIP it when no release tag exists yet for the expected version (`/wa:deploy-release` has not run). Once a tag exists, `deploy-release` Stage 2 Activity 8 commits the `## [{version}]` entry before Stage 3 tags `HEAD`, so a tag cut by the current `deploy-release` always carries the entry in its own committed tree. A tag cut by a `deploy-release` from before that commit step existed, however, was tagged straight from an uncommitted working-tree edit — its committed tree permanently lacks the entry, which is real, unrecoverable history that no later run can retroactively fix. Determine which tree to evaluate **before** checking whether `[Unreleased]` is drained, and evaluate items 4 and 6 against that same tree so the two items can never disagree, and so both a new-style tag (entry in the tag's own tree) and an old-style tag (entry never committed, only ever available from the working tree at the time) evaluate correctly. Both this tree-selector check and item 4's own PASS condition test for `## [{version}]` using the same fence-aware `## [` scan `deploy-release/SKILL.md` Stage 2 Activity 3 defines, not a plain substring/`grep` test — a `## [{version}]` sequence quoted inside a fenced code block (e.g. a changelog authoring guide's own preamble showing a sample release heading) is example content, not a real heading, and must not count as the entry being present, in either tree read below:

   ```bash
   git show {tag}:CHANGELOG.md 2>/dev/null
   ```

   - If that output contains a real `## [{version}]` heading — found outside any fence, per the fence-aware scan above — the entry was committed at or before the tag — the expected outcome for any tag cut after `deploy-release` gained its Stage 2 Activity 8 commit step — evaluate `[Unreleased]` drained **against the tag's tree** (this output). This is deterministic and immune to post-cut accumulation: new work merging `[Unreleased]` bullets after the tag (e.g. a follow-up fix landing before the _next_ release is cut) is normal and must not retroactively fail a prior release's gate, because the tag's tree is fixed at its historical commit and cannot see later commits.
   - Otherwise — the tag's tree has no real `## [{version}]` heading (per that same fence-aware scan), meaning this tag predates the commit step (or was cut irregularly, by hand) — evaluate `[Unreleased]` drained **against the working-tree `CHANGELOG.md`** instead. This is the same file item 4 already reads to confirm the entry exists, so items 4 and 6 read the same tree and cannot land on opposite verdicts. **A PASS reached via this fallback carries a WARNING**, distinct from the FAIL condition below: "tag predates the commit step" is indistinguishable, from this check alone, between two very different histories — a genuinely historical pre-fix tag (benign, expected, permanent) and a _current_-line tag whose changelog commit failed to land (exactly the defect class `deploy-release`'s Stage 2 Activity 8 commit step exists to prevent, and the class this dual-tree check must not silently wave through). The WARNING does not change the verdict — it names which tree was used and why, and directs the operator to confirm out-of-band (tag date, or `git log` around the tag) that this is in fact a historical tag before trusting the PASS.

   FAIL only if the selected tree's `[Unreleased]` is missing entirely (a regression — `deploy-release` must leave the section present, even if empty) or is not drained — carries subsections, bullets, prose, an HTML comment placeholder, or any other non-whitespace content beneath its header (not drained for this release, per the shared definition above). Never fall back to the working tree when the tag's tree already contains a real `## [{version}]` heading (per the fence-aware scan above) — that would discard the tag-tree immunity for a release whose entry was in fact committed.

   **This dual-tree check is permanent, not a transitional workaround** — do not simplify it to reading the tag's tree unconditionally once every current release goes through the fixed `deploy-release`. Every tag cut before that fix landed keeps a committed tree that genuinely never had the entry; that history does not change retroactively. Reading the tag's tree unconditionally would make item 6 permanently unevaluable (or falsely FAIL) for every one of those pre-fix tags, which is strictly worse than the working-tree fallback this check already has.

2. For each FAIL item, record a blocking reason and a suggested remediation action.

3. Separately — this activity runs regardless of whether any item FAILed — check item 6 for a WARNING: if Activity 1's dual-tree check produced one (a PASS reached via the working-tree fallback), record it as a warning note, distinct from the blocking-reason list above. It does not change the verdict and must never be listed under Blocking Items.

4. Derive the overall gate verdict:
   - **PASS**: all required items are PASS (SKIP items do not count against the verdict).
   - **FAIL**: one or more required items are FAIL.

### Outputs

- Evaluated checklist with per-item status (PASS / FAIL / SKIP), plus a WARNING flag on item 6 when its PASS was reached via Activity 1's working-tree fallback (distinct from a FAIL — the verdict is unaffected)
- List of blocking items with remediation actions (if any)
- Overall gate verdict (`PASS` or `FAIL`)

### Exit Criteria

- Every checklist item has been evaluated
- Overall verdict is determined

---

## Stage 3: Report

```bash
bash $ECK_HOME/update-stage.sh "Report (3/3)"
```

### Inputs

- Evaluated checklist and overall verdict from Stage 2
- Feature name from Stage 1

### Activities

1. Write `${FEATURE_DOCS_ROOT}/{feature}/DEPLOY-REVIEW.md` with the following structure:

   ```markdown
   # Deploy Review — {feature}

   **Date:** {YYYY-MM-DD}
   **Branch:** dev
   **Verdict:** {PASS | FAIL}

   ## Checklist

   | #   | Item                                     | Status               |
   | --- | ---------------------------------------- | -------------------- |
   | 1   | Code merged to dev (validate complete)   | PASS \| FAIL \| SKIP |
   | 2   | VALIDATE-REVIEW.md exists with PASS      | PASS \| FAIL \| SKIP |
   | 3   | Release tag created                      | PASS \| FAIL \| SKIP |
   | 4   | Changelog updated                        | PASS \| FAIL \| SKIP |
   | 5   | Tracker issues updated to done/closed    | PASS \| FAIL \| SKIP |
   | 6   | `[Unreleased]` drained as of the release | PASS \| FAIL \| SKIP |

   ## Warnings

   {List of WARNING notes (currently only item 6's working-tree-fallback WARNING, naming which tree was used and directing the operator to confirm out-of-band that the tag predates deploy-release's changelog-commit step), or "None" if there are none. A WARNING never appears here for a FAIL item — those are reported under Blocking Items instead — and never changes the Verdict above.}

   ## Blocking Items

   {List of FAIL items with remediation actions, or "None" if all passed. Never includes a WARNING note — see Warnings above.}

   ## Next Step

   {If PASS: "Proceed to /wa:deploy-release."}
   {If FAIL: "Resolve all blocking items above before re-running /wa:deploy-review."}
   ```

2. Display an inline summary of the checklist and verdict to the terminal — **before** the `AskUserQuestion` confirmation in the next activity, not only afterward in the written file. Append `(WARNING)` after any item whose PASS carries one (item 6 only, currently), and print a `Warnings:` section beneath the checklist, mirroring `Blocking:`, whenever at least one item warns (omit the section entirely when there are none — unlike the written file's `## Warnings`, which always renders with a `None` fallback). When both sections are present, print `Warnings:` before `Blocking:`, matching the written file's `## Warnings` / `## Blocking Items` order:

   A FAIL alongside an item 6 WARNING:

   ```
   Deploy Review: Promotion Readiness
   ────────────────────────────────────
   [x] Code merged to dev (validate complete)
   [x] VALIDATE-REVIEW.md exists with PASS
   [!] Release tag created  (FAIL)
   [x] Changelog updated
   [x] Tracker issues updated to done/closed
   [x] `[Unreleased]` drained as of the release  (WARNING)
   Verdict: FAIL

   Warnings:
     - Item 6: evaluated against the working-tree CHANGELOG.md, not tag {version}'s own committed tree — confirm out-of-band (tag date, `git log` around the tag) that this is a historical tag predating deploy-release's changelog-commit step before trusting this PASS.

   Blocking:
     - Release tag not found. Run /deploy-release to create it.
   ```

   Item 6 passing via the working-tree fallback, on an otherwise-clean run:

   ```
   Deploy Review: Promotion Readiness
   ────────────────────────────────────
   [x] Code merged to dev (validate complete)
   [x] VALIDATE-REVIEW.md exists with PASS
   [x] Release tag created
   [x] Changelog updated
   [x] Tracker issues updated to done/closed
   [x] `[Unreleased]` drained as of the release  (WARNING)
   Verdict: PASS

   Warnings:
     - Item 6: evaluated against the working-tree CHANGELOG.md, not tag {version}'s own committed tree — confirm out-of-band (tag date, `git log` around the tag) that this is a historical tag predating deploy-release's changelog-commit step before trusting this PASS.
   ```

3. Use `AskUserQuestion` to confirm the verdict with the user:
   - **PASS**: "Deploy review passed. Proceed to `/wa:deploy-release`?"
   - **FAIL**: Display blocking items, then apply rigor-based override behavior:
     - **Lite**: Display warning with failures. Proceed with 1 acknowledgment click. Record as override.
     - **Standard**: Display failures. User must type "YES" to override. Record as override.
     - **Strict**: Display failures. **Hard block — no override.** Reset statusline and STOP. User must fix all BLOCKING issues and re-run.

     If proceeding via override, append an `## Override` section to `DEPLOY-REVIEW.md` recording the rigor level, the overriding user, and timestamp. Do not modify any checklist verdicts.

4. Record the gate verdict in the feature lifecycle:

   ```bash
   node $ECK_HOME/update-lifecycle.js gate-verdict ${FEATURE_ID} deploy <VERDICT> ${FEATURE_DOCS_ROOT}/${FEATURE_ID}-${FEATURE_SLUG}/DEPLOY-REVIEW.md
   ```

   Where `<VERDICT>` is `PASS`, `CONDITIONAL`, or `FAIL`. Record immediately after the verdict is determined and any user confirmation is obtained.

5. **Mark phase complete** (PASS/CONDITIONAL only):

   ```bash
   node $ECK_HOME/update-lifecycle.js done ${FEATURE_ID} deploy
   ```

   Skip this step if verdict is FAIL.

6. **Update primary artifact status** (PASS/CONDITIONAL only):

   ```bash
   node $ECK_HOME/update-lifecycle.js artifact-status \
     "${FEATURE_DOCS_ROOT}/${FEATURE_ID}-${FEATURE_SLUG}/DEPLOY-REVIEW.md" "accepted" 2>/dev/null || true
   ```

   Skip this step if verdict is FAIL. The `|| true` ensures missing artifacts don't block the review.

7. If the verdict is **FAIL** and no override was taken (or rigor is strict), stop after confirmation. Do not invoke the next deploy skill.

8. If the verdict is **PASS**, report that the gate is clear and the deploy workflow may continue.

### Outputs

- `${FEATURE_DOCS_ROOT}/{feature}/DEPLOY-REVIEW.md` written with verdict, full checklist, and Warnings section
- Terminal summary displayed, including a `Warnings:` section when any item warns
- User confirmation obtained
- On FAIL: rigor-based override applied (warn/YES-confirm/hard-block); override recorded in file if taken
- Gate verdict recorded in lifecycle

### Exit Criteria

- `${FEATURE_DOCS_ROOT}/{feature}/DEPLOY-REVIEW.md` is written
- User has confirmed the verdict
- On FAIL: rigor-based override behavior applied; hard-blocked at strict; override appended to file if taken
- Gate verdict recorded via `update-lifecycle.js`
- Skill exits without error (FAIL verdict is a workflow stop, not an unhandled error)

---

## Error Handling

Reference the `output:error-handler` primitive for error format conventions.

| Scenario                                                   | Behavior                                                                                                              |
| ---------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| Feature name cannot be resolved                            | Prompt user with `AskUserQuestion`; do not guess                                                                      |
| Code not merged to dev                                     | STOP: "Complete /eck:validate (approval + merge) before deploy-review"                                                |
| Tracker backend unavailable                                | Report that the configured tracker backend is unreachable and exit cleanly                                            |
| `${FEATURE_DOCS_ROOT}/{feature}/` directory does not exist | Create it before writing `DEPLOY-REVIEW.md`                                                                           |
| `tracker:issue-read` unavailable                           | Mark tracker items as SKIP with a note that manual verification is required                                           |
| VALIDATE-REVIEW.md absent                                  | Mark the VALIDATE-REVIEW item as FAIL; continue evaluating remaining items                                            |
| No release tag exists yet for the expected version         | Mark items 3, 4, and 6 (release tag / changelog / `[Unreleased]` drained) as SKIP — `/deploy-release` has not run yet |

At completion (success or error), always reset the statusline:

```bash
bash $ECK_HOME/update-stage.sh
```

---

## Related Documents

- `wa:deploy-promote` — promotes dev to main (checked by this gate)
- `wa:deploy-release` — creates the release tag (checked by this gate)
- `wa:deploy-tracker` — updates tracker to deployed status
- `eck:validate` — generates VALIDATE-REVIEW.md required by this gate
- `scaffold/project/primitives/core/output/visual-framework.md`
- `scaffold/project/primitives/core/output/error-handler.md`
