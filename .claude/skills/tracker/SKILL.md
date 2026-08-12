---
name: wa:tracker
version: "0.9.2"
description: "Manage work-tracking documents (trackers, audits, checklists, plans, roadmaps, triage, runbooks) in docs/tasks/. Create from template, update with grounded activity-log entries, list active set with staleness flags, archive consumed docs to archive/tasks/. Use when creating or updating a PR/program/campaign tracker, recording audit findings, logging merge/deploy activity, or when a tracking doc is complete and needs archiving."
disable-model-invocation: false
---

# Tracker Skill

Manage work-tracking documents. Input: $ARGUMENTS

---

## Visual Framework

Follow the visual framework defined in the `output:visual-framework` primitive.

---

## Usage

```bash
/wa:tracker create <type> <topic>  # New doc from template (type: tracker|audit|checklist|plan|roadmap|triage|runbook)
/wa:tracker update <name> <entry>  # Append a grounded activity-log entry + sync the status matrix
/wa:tracker list                   # Active set + staleness + convention violations
/wa:tracker archive <name>         # Archive a completed/superseded doc
```

Mode detection: first word of `$ARGUMENTS` (`create` / `update` / `list` / `archive`). Bare invocation = `list`.

---

## Conventions

- **Active**: `docs/tasks/` · **Consumed**: `archive/tasks/` · template + full rules: `docs/tasks/README.md`
- Naming: `TRACKER-{topic}.md` (undated, long-running) · `AUDIT-/TRIAGE-YYYY-MM-DD-{topic}.md` (dated, point-in-time) · `CHECKLIST-/ROADMAP-/RUNBOOK-{topic}.md` · `PLAN-[date-]{topic}.md`
- **Human-only operator documents**: frontmatter `type:` from the list above, `status: "active" | "archived"` — never compiled into agent context by `/sync-context` (its taxonomy excludes these types)
- **The tracker (JIRA/GitHub/Linear/local) is the system of record for issue state**; repo tracking docs hold only what the tracker can't (merge ordering, wave grouping, cross-repo activity logs)
- One tracker per program/campaign; supersession is explicit and bidirectional
- Feature-scoped tracking (`TASKS.md`, AC matrices) stays in the feature folder under `docs/features/`

---

## Task Registration

| Stage | Subject          | Active Form           | Statusline    |
| ----- | ---------------- | --------------------- | ------------- |
| 1     | Stage 1: Locate  | Locating documents    | Locate (1/3)  |
| 2     | Stage 2: Execute | Executing mode action | Execute (2/3) |
| 3     | Stage 3: Confirm | Confirming changes    | Confirm (3/3) |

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

## Mode: create

1. Validate type + topic; refuse if a doc for the same program already exists (point to `update`).
2. Path: `docs/tasks/<TYPE>-[{YYYY-MM-DD}-]{topic-slug}.md` (date for audit/triage, today UTC).
3. Write from the template in `docs/tasks/README.md`: frontmatter (`title`, `date`, `status: "active"`, `type`, `owner`), scope line with source-of-truth pointers (tracker epic, repos), status matrix, empty activity log.
4. Add the doc to `docs/INDEX.md` under a "Task & Tracker Documents" section (one line, linked; create the section if missing).

## Mode: update

1. Locate the doc (filename or topic substring in `docs/tasks/`); ambiguous → list matches, ask.
2. **Ground the entry**: verify every claim before writing — PR state via `gh pr view`, merge SHAs via `git log`, tracker status via the `tracker:issue-read` primitive. No invented content.
3. Append to **Activity log** (newest first): `- **YYYY-MM-DD — {what happened}.** {links}` — every issue key / PR / commit a markdown link, commits with full 40-char SHA (`git rev-parse`).
4. Sync the **Status matrix** rows the entry affects (state column, refs).
5. Commit per the project's commit conventions when on the integration branch (`docs(WA-XXX): tracker update — {summary}` + `Refs:`); if the checkout is on another branch, commit via a temp worktree on the integration branch.

## Mode: list

Table of `docs/tasks/*` with: name, type, owner, last activity-log date, staleness flag (no entry in 30+ days for trackers/roadmaps), plus convention violations anywhere in the repo (tracker-type docs in `docs/project/` or the repo root → canonical fix is a move here). End with the 5 newest entries in `archive/tasks/`.

## Mode: archive

1. Confirm the doc's work is complete or superseded (its own status matrix / linked tracker epic Done) — this is a structural check, not a content audit.
2. Set frontmatter `status: "archived"`; for an undated superseded PLAN, add the date to the filename.
3. `git mv docs/tasks/{file} archive/tasks/{file}` (create `archive/tasks/` if missing); update the predecessor/successor links if superseded.
4. Remove its line from `docs/INDEX.md` "Task & Tracker Documents".
5. Commit (`docs(WA-XXX): archive {name} — {reason}` + `Refs:`), respecting the integration-branch worktree rule.

---

## Error Handling

| Condition                               | Behavior                                                         |
| --------------------------------------- | ---------------------------------------------------------------- |
| Ground-truth command fails (gh/tracker) | Record the gap explicitly in the entry — never substitute memory |
| Same-topic doc exists on create         | Point to it; offer `update` instead                              |
| Archive target still has open items     | Report the open rows; require explicit confirmation              |
| Name collision in `archive/tasks/`      | Suffix `-2`, `-3`, … and note it                                 |

Follow the error display and statusline reset patterns defined in the `output:error-handler` primitive.
