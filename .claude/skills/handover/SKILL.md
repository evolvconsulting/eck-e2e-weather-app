---
name: wa:handover
version: "0.9.1"
description: "Write or restore session handovers. Write mode: update working documents first, then write a grounded handover with a paste-ready continuation prompt to .claude/handovers/. Restore mode: verify the handover against live ground truth (git/PRs/tracker), reconcile drift into working documents, archive the consumed handover, and continue the workflow. Use when ending a session with pending work, when asked to 'write a handover', or when resuming from a prior session's handover."
disable-model-invocation: false
---

# Handover Skill

Write or restore session handovers. Input: $ARGUMENTS

---

## Visual Framework

Follow the visual framework defined in the `output:visual-framework` primitive.

---

## Usage

```bash
/wa:handover                          # Write mode — handover for current session's pending work
/wa:handover write <topic>            # Write mode with explicit topic slug
/wa:handover restore                  # Restore mode — newest manual handover
/wa:handover restore <file-or-topic>  # Restore a specific handover
/wa:handover list                     # List active + recently archived handovers
```

Mode detection: `restore` / `list` keyword in `$ARGUMENTS` selects the mode; anything else (including empty) is **write** mode, with remaining words used as the topic.

---

## Conventions

| Kind                | Location             | Pattern                          | Tracked |
| ------------------- | -------------------- | -------------------------------- | ------- |
| Active (manual)     | `.claude/handovers/` | `HANDOVER-YYYY-MM-DD-{topic}.md` | No      |
| Auto (PreCompact)   | `.claude/handovers/` | `HANDOVER-YYYY-MM-DDTHHMMSSZ.md` | No      |
| Consumed/superseded | `archive/handovers/` | `HANDOVER-YYYY-MM-DD-{topic}.md` | Yes     |

- `{topic}` kebab-case; issue keys uppercase (e.g., `HANDOVER-2026-06-07-WA-214-followup.md`).
- **One active handover per topic** — writing a new one on the same topic archives the old one.
- **Never** write handovers to the repo root or `docs/` — only `.claude/handovers/` is scanned by `context-recovery.sh` at session start, and only the auto-snapshot pattern is rotated by `pre-compact.sh` (manual handovers are never auto-deleted).

---

## Task Registration

| Stage | Subject          | Active Form            | Statusline    |
| ----- | ---------------- | ---------------------- | ------------- |
| 1     | Stage 1: Ground  | Gathering ground truth | Ground (1/4)  |
| 2     | Stage 2: Flush   | Updating working docs  | Flush (2/4)   |
| 3     | Stage 3: Write   | Writing handover       | Write (3/4)   |
| 4     | Stage 4: Confirm | Confirming handover    | Confirm (4/4) |

(Restore mode reuses the table with subjects Locate / Verify / Reconcile / Continue.)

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

## Write Mode

### Stage W1: Gather Ground Truth

Collect — do NOT trust memory; verify each with commands:

1. **Git state**: current branch + HEAD SHA for every involved repo/worktree (`git -C <path> rev-parse --abbrev-ref HEAD; git rev-parse HEAD`), uncommitted changes (`git status --porcelain`), unpushed commits.
2. **PR state**: open PRs touched this session (`gh pr list` / `gh pr view` per repo).
3. **Tracker state**: issues touched or blocking (via the `tracker:issue-read` / `tracker:issue-search` primitives) — key, status, what remains.
4. **CI state** if relevant: job-level reads, noting that check results can lag the latest push.

### Stage W2: Update Working Documents FIRST

Durable facts belong in the system of record, not the handover. Before writing the handover, flush session facts into the documents that own them:

| Fact type                         | Working document                                                 |
| --------------------------------- | ---------------------------------------------------------------- |
| Implementation decisions, gotchas | Feature `DEV-NOTES.md`                                           |
| Research findings                 | Feature `RESEARCH.md` / research docs                            |
| Validation/AC evidence            | Feature `VALIDATION.md` / AC matrix                              |
| Issue-level state                 | Tracker comment on the issue (`tracker:comment-add`)             |
| Long-running campaign status      | The owning tracking doc (see `/wa:tracker`) |
| Reusable cross-session learnings  | `/wa:learn` (auto-memory), not the handover |

Only update documents that actually have new facts from this session. Commit doc updates per the project's commit conventions (`docs(WA-XXX): ...` + `Refs:` trailer) when on the integration branch or a feature branch that will land; otherwise note uncommitted state in the handover.

### Stage W3: Write the Handover

Path: `.claude/handovers/HANDOVER-{YYYY-MM-DD}-{topic}.md` (today's date, UTC).
If an active handover for the same topic exists, move it to `archive/handovers/` first (superseded).

Template — omit sections that would be empty rather than padding them:

```markdown
# Handover — {one-line goal} ({issue keys})

**Date**: {YYYY-MM-DD} | **Grounded against**: {repo: SHA, repo: SHA} | **Tracker**: {authoritative doc, if any}

## Paste-ready prompt for the next session

​`
{Exact prompt to paste: the command or task, locked decisions, execution order,
what to trust. Written so a fresh session needs nothing else.}
​`

## State

| Item              | Status                             |
| ----------------- | ---------------------------------- |
| {PR/issue/deploy} | {merged SHA / open / blocked-on-X} |

## Next steps

1. {ordered, concrete, with file:line / PR / issue references}

## Critical context / traps

- {non-obvious constraints, environment traps, ordering requirements}

## Do not repeat

- {failed approaches: "tried X, failed because Y"}

## Working documents updated

- {doc → what was flushed there}
```

Content rules (enforced):

- **No invented content** — every SHA/PR/status verified in W1. A gap is stated as a gap.
- **Failed approaches are mandatory** when any approach failed this session.
- Keep it pointer-dense and short; the working documents hold the detail.
- No secrets. Machine/env names are allowed only because the file is gitignored — never copy them into anything that gets committed or posted.

### Stage W4: Confirm

Output: handover path, topic, the one-line goal, working documents updated, and a reminder that `context-recovery.sh` will surface it at next session start (`/wa:handover restore` to resume).

---

## Restore Mode

### Stage R1: Locate

- Explicit arg → match by filename or topic substring in `.claude/handovers/`.
- No arg → newest `HANDOVER-????-??-??-*.md` (manual). If none, newest auto snapshot `HANDOVER-*Z.md` (lower fidelity — say so).
- Nothing found → check `archive/handovers/` for a recent match and report; STOP (nothing to restore).

### Stage R2: Verify Ground Truth (drift check)

The handover reflects when it was written. Before acting, re-verify every grounded claim:

1. Repo SHAs: has the integration branch (or the named branch) moved past the grounding SHA? (`git fetch` + compare)
2. PRs: still open? merged by someone else? new review comments? (`gh pr view`)
3. Tracker: issue statuses changed? (`tracker:issue-read`)
4. CI/deploys: re-check live state where the handover asserts it.

Produce a short drift table: `claim → handover said → now`. If drift invalidates the plan (e.g., PR already merged), adapt the next steps and say so — do not execute stale instructions.

### Stage R3: Reconcile Working Documents

If drift or completed-but-unrecorded work is found, update the owning working documents (same table as W2) so the system of record is current before new work starts.

### Stage R4: Continue Workflow

Execute the handover's paste-ready prompt / next steps, adjusted for drift. This is the main body of the session — follow the referenced skill/workflow exactly as the handover directs, honoring its locked decisions and traps.

### Stage R5: Archive on Consumption

When the handover's work is **complete or superseded**:

1. `mv .claude/handovers/{file} archive/handovers/{file}` (rename to convention if needed; create `archive/handovers/` if missing).
2. Commit per the project's commit conventions (`docs(WA-XXX): archive consumed handover {topic}` + `Refs:`), respecting the branch hazard: check `git branch --show-current` first; if the checkout is not on the integration branch, commit via a temp worktree.
3. If the work is NOT complete at session end, do not archive — write a fresh handover (Write Mode), which supersedes and archives this one.

---

## List Mode

Show two tables: active (`.claude/handovers/`, split manual vs auto) and the 10 newest in `archive/handovers/`. Flag convention violations (wrong pattern, handovers at repo root or in `docs/`) with the canonical fix.

---

## Error Handling

| Condition                                   | Behavior                                                              |
| ------------------------------------------- | --------------------------------------------------------------------- |
| No pending work to hand over (write mode)   | Say so; offer to write a session-summary comment to the tracker issue |
| Ground-truth command fails (gh/tracker/git) | Record the gap explicitly in the handover — never substitute memory   |
| Restore target ambiguous (multiple matches) | List matches, ask user to pick                                        |
| Archive move conflicts (name exists)        | Suffix `-2`, `-3`, … and note it                                      |

Follow the error display and statusline reset patterns defined in the `output:error-handler` primitive.
