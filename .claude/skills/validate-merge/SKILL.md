---
name: wa:validate-merge
version: "0.9.2"
description: "Merge approved PR to integration branch with configurable merge strategy."
consumes: [pr-view, visual-framework]
disable-model-invocation: false
---

# Validate Merge

Merge PR for: $ARGUMENTS

---

## Visual Framework

Follow the visual framework defined in the `output:visual-framework` primitive.

---

## Task Registration

| Stage | Subject            | Active Form    | Statusline     |
| ----- | ------------------ | -------------- | -------------- |
| 1     | Stage 1: Pre-Merge | Checking merge | PreMerge (1/3) |
| 2     | Stage 2: Merge     | Merging PR     | Merge (2/3)    |
| 3     | Stage 3: Cleanup   | Cleaning up    | Cleanup (3/3)  |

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
/wa:validate-merge
/wa:validate-merge 42
/wa:validate-merge 42 --squash
/wa:validate-merge 42 --ff-only
```

Arguments: optional PR number and optional merge strategy flag (`--squash`, `--ff-only`, `--merge`).

---

## Stage 1: Pre-Merge

### Inputs

- $ARGUMENTS for optional PR number and merge strategy flag
- PR approval and CI status via `tracker:pr-view` (resolve backend via `tracker:router`)
- PR base branch via `tracker:pr-view` (field: `baseRefName`)
- Merge conflict status via `tracker:pr-view` (field: mergeable)
- `standard` for mode-calibrated merge strategy default

### Activities

1. Resolve the PR to merge:
   - If a PR number is given in $ARGUMENTS → use it.
   - Otherwise → use the open PR for the current branch.

2. Verify the PR is approved and all required CI checks are passing, and resolve the PR's base branch (the integration branch it merges into — e.g. `dev`, not necessarily `main`). Capture `baseRefName` as `{base-branch}`, used for the rest of this skill (the ADR-collision guard in step 4 below, and the merge/cleanup targets in Stages 2–3):

   ```bash
   # Resolve via tracker:router → tracker:pr-view
   tracker:pr-view {pr-number} --json reviewDecision,statusCheckRollup,baseRefName
   ```

   If not approved or CI is failing → stop and report. Do not merge a PR that has not passed the gate. Suggest running `/wa:validate-approval` first.

3. Check for merge conflicts:

   ```bash
   # Resolve via tracker:router → tracker:pr-view
   tracker:pr-view {pr-number} --json mergeable
   ```

   If `mergeable` is `CONFLICTING` → stop. Report the conflicting files and guide the user to resolve conflicts manually. Never auto-resolve conflicts.

4. **Check for ADR-number collisions and renumber BEFORE merging** (durable fix for the cross-branch ADR-number treadmill — see `design-adr`):

   ```bash
   bash "$CLAUDE_PROJECT_DIR/.claude/scripts/check-adr-collision.sh" {base-branch}
   ```

   `design-adr` numbers new ADRs above the highest number it can see at **design time** — but two branches open at once can each number above the **same** remote max and pick the same number, so the collision only manifests at merge. Design-time remote-aware numbering is necessary but **not sufficient**; this merge-time check is the half that actually prevents the collision from reaching the base branch. Always pass `{base-branch}` (resolved in step 2 above) — checking `main` when the PR actually targets `dev` misses the collision the guard exists to catch.

   If the guard reports a collision, **renumber this branch's colliding ADR(s) now, before the merge** — do not merge a duplicate ADR number onto the base branch:
   - **Re-fetch and find the next free number** above the base branch's **current** max for that ADR prefix (`git fetch origin {base-branch}`; a sibling may have advanced it again since this branch was cut).
   - **Rename** the ADR file (`git mv docs/adrs/<OLD>-*.md docs/adrs/<NEW>-*.md`) and update its in-file header.
   - **Update every reference to the old number**, not just the file: `grep -rn "<OLD-ID>"` across the repo and fix the decisions ledger (entry + section header + "Full ADR" path), the roadmap, feature docs, and any code/migration comments. The blast radius is wide by design — a single stale reference defeats the renumber.
   - **Re-run the guard** to confirm `0` collisions, then commit the renumber as its own commit before proceeding.

   This step is mandatory whenever the guard exits non-zero; a clean exit (or "no new ADRs") proceeds silently.

5. Determine the merge strategy:
   - Use `--squash` / `--ff-only` / `--merge` from $ARGUMENTS if provided.
   - Otherwise apply the mode-calibrated default:
     - **Lite**: squash merge
     - **Standard**: merge commit
     - **Strict**: merge commit with sign-off
   - Confirm the chosen strategy with the user before proceeding.

### Outputs

- PR number resolved
- Base branch (`{base-branch}`) resolved via `baseRefName`
- Merge strategy confirmed with user
- Pre-merge validation results (CI, reviews, conflicts)

### Exit Criteria

- PR is approved and CI is passing
- No merge conflicts
- Merge strategy is confirmed by user

---

## Stage 2: Merge

### Inputs

- PR number and merge strategy from Stage 1
- User name and email (for strict mode sign-off)

### Activities

1. Execute the merge using the confirmed strategy from Stage 1.

2. For squash merges, compose a single consolidated commit message covering all commits in the PR.

3. For strict mode with sign-off, append `Signed-off-by: {user-name} <{user-email}>` to the merge commit message.

4. Display the merge result:
   ```
   Merged: {branch-name} -> {base-branch}
   Strategy: {squash|merge commit|fast-forward}
   SHA: {merge-commit-sha}
   ```

### Outputs

- Merge commit created on base branch
- Merge commit SHA

### Exit Criteria

- Base branch contains all commits from the feature branch
- Merge commit SHA is confirmed

---

## Stage 3: Cleanup

### Inputs

- Feature branch name from Stage 1
- Base branch name
- Merge commit SHA from Stage 2

### Activities

1. Ask the user for confirmation before deleting the feature branch. Default suggestion is to delete.

2. If confirmed, delete the remote branch:

   ```bash
   git push origin --delete {branch-name}
   ```

3. Delete the local branch:

   ```bash
   git branch -d {branch-name}
   ```

4. Update local `dev` (and `main` if the merge target was `main`):

   ```bash
   git checkout {base-branch}
   ```

   ```bash
   git pull --ff-only origin {base-branch}
   ```

5. Display the post-merge summary:
   ```
   Branch {branch-name} deleted (local + remote)
   {base-branch} is now at {short-sha}
   ```

### Outputs

- Feature branch deleted (local and remote, if confirmed)
- Base branch updated to latest

### Exit Criteria

- Working directory is on the base branch at the merge commit
- Feature branch is cleaned up (or retained if user declined)

---

## Error Handling

- **PR not approved**: Stop before merging. Do not override review requirements.
- **Merge conflicts**: Report each conflicting file. Do not auto-resolve. Guide the user to resolve conflicts on the branch and push again.
- **ADR-number collision** (guard exits non-zero in Stage 1, step 4): renumber the branch's colliding ADR above the base branch's current max and update **all** references before merging. Do not merge a duplicate ADR number — it forces a worse multi-file renumber after the fact, on the base branch.
- **Branch deletion failure**: Report the error. The merge itself is complete — branch cleanup failure is not a blocking error, but must be reported.
- **Fast-forward not possible with `--ff-only`**: Report that the branch has diverged and suggest switching to a merge commit strategy.
- **On error**: Reset the statusline before exiting.
  ```bash
  bash $ECK_HOME/update-stage.sh
  ```
