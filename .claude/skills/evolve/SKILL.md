---
name: wa:evolve
version: "0.9.2"
description: "Cluster observation patterns into heuristics with confidence scoring and promote to active guidance"
consumes: [visual-framework]
disable-model-invocation: false
---

# Evolve Skill

Analyze behavioral observations captured by the heuristic-capture hook, cluster them into candidate heuristics, and promote user-approved patterns to active guidance.

---

## Visual Framework

Follow the visual framework defined in the `output:visual-framework` primitive.

---

## Usage

```bash
/evolve                      # Analyze observations, present candidates
/evolve --dry-run            # Show clusters only, do not promote
/evolve --threshold 0.5      # Custom confidence threshold (default: 0.3)
```

**Input:** `$ARGUMENTS` — optional flags

---

## Task Registration

| Stage | Subject           | Active Form          | Statusline     |
| ----- | ----------------- | -------------------- | -------------- |
| 1     | Stage 1: Load     | Loading learnings    | Load (1/8)     |
| 2     | Stage 2: Cluster  | Clustering learnings | Cluster (2/8)  |
| 3     | Stage 3: Score    | Scoring learnings    | Score (3/8)    |
| 4     | Stage 4: Dedup    | Deduplicating        | Dedup (4/8)    |
| 5     | Stage 5: Present  | Presenting results   | Present (5/8)  |
| 6     | Stage 6: Promote  | Promoting learnings  | Promote (6/8)  |
| 7     | Stage 7: Prune    | Pruning old entries  | Prune (7/8)    |
| 8     | Stage 8: Generate | Generating output    | Generate (8/8) |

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

## Stage 1: Load Observations

### Inputs

- `<PROJECT_DIR>/.claude/heuristics/observations.jsonl` — primary observation log
- `<PROJECT_DIR>/.claude/heuristics/observations-archive-*.jsonl` — archived observation logs (optional)
- `<PROJECT_DIR>/.claude/session-errors.jsonl` — tool failures from the current session, written by `error-detect.sh`/`mcp-error-detect.sh` (optional; see #441)
- `<PROJECT_DIR>/.claude/error-history.jsonl` — tool failures rotated out of `session-errors.jsonl` at session boundaries (optional; see #441). Unlike `observations.jsonl` (rotated/archived/capped — see Lifecycle in `heuristics.md`), nothing rotates or prunes this file — it is append-only from `context-recovery.sh`/`session-end-reminder.sh`/`/retrospective` and can grow unbounded on a long-lived project (see Stage 7's scope note). Read only the newest 500 lines, not the whole file — see Activities below.

### Activities

1. Read the observation log, its archives, and the failure logs:

   ```bash
   cat {PROJECT_DIR}/.claude/heuristics/observations.jsonl
   cat {PROJECT_DIR}/.claude/heuristics/observations-archive-*.jsonl 2>/dev/null
   cat {PROJECT_DIR}/.claude/session-errors.jsonl 2>/dev/null
   tail -n 500 {PROJECT_DIR}/.claude/error-history.jsonl 2>/dev/null
   ```

   `error-history.jsonl` is read with a `tail -n 500` cap, mirroring
   `observations.jsonl`'s own 500-line rotation threshold (see #441) —
   unlike that file, nothing rotates `error-history.jsonl` on disk, so
   without this cap a long-lived project's unbounded failure history would
   feed a growing occurrence count into Stage 3's scoring every run, while
   the success side stays bounded by comparison. This caps the per-run
   scoring impact only; it does not shrink the file on disk (see Stage 7).

2. Merge all entries and sort by `ts` ascending. Archived observations captured before #432 may still carry stale `outcome`/`correction_signal` fields, and observations captured before #441 may still carry a stale `session_tool_index` field — ignore all three; none is part of the current schema (see #432 and #441 — both were removed because they carried no real signal: `outcome`/`correction_signal` were constant or noise, and `session_tool_index` had no consumer).

   Entries from `session-errors.jsonl`/`error-history.jsonl` use a different on-disk schema (`ts, tool, error, input_summary, session_id, fingerprint`, plus an optional `type` field on `mcp-error-detect.sh` entries — no `context` field at all). Normalize every entry from either failure log before merging:
   - `outcome`: set to `"failure"` for every entry read from `session-errors.jsonl`/`error-history.jsonl`, and `"success"` for every entry read from `observations.jsonl`/its archives. This is a property of _which file the entry came from_ — derived here at read time, not a field stored in any JSONL file. Do not write it back to `observations.jsonl`, `session-errors.jsonl`, or `error-history.jsonl`: reintroducing a per-entry written `outcome` field would recreate exactly the constant-value, no-signal problem #432 removed it for.
   - `context`: failure-log entries have no `context` field. Derive one by parsing `input_summary` as JSON and taking `.file_path // .command // .pattern`; if that fails (the writer truncates `input_summary` to 300 chars, which can cut a JSON value mid-string) or none of those keys is present, fall back to the first 100 characters of `input_summary`, or of `error` when `input_summary` itself is absent (as on `mcp-error-detect.sh` entries, which have no `input_summary` field).
   - `error`: carry this field through unchanged when present. Stage 5 uses it (in place of `input_summary`) for failure-cluster examples.
   - `session_id`: carry through unchanged. `observations.jsonl`/its archives carry Claude Code's real per-session id, taken from the hook stdin payload (durable for the life of one real session — see #432). `session-errors.jsonl`/`error-history.jsonl` entries now carry the same durable id: `error-detect.sh`/`mcp-error-detect.sh` derive `session_id` from that same stdin payload (`.session_id`, falling back to a hash of `.transcript_path`) rather than the old `${CLAUDE_SESSION_ID:-$(date -u ...)-$$}` fallback, which never resolved in a hook subprocess and produced a unique, throwaway `session_id` per invocation (see #460, fixing the root cause #441 had worked around). Both sources are therefore session-durable as of #460 — see Stage 3's Cross-Session Boost, which now applies uniformly to `outcome: "success"` and `outcome: "failure"` clusters alike. **This durability applies only to entries written after a project upgrades to the release carrying #460.** `error-history.jsonl` is append-only and nothing in this pipeline ever rotates or prunes it (see Stage 7), so pre-#460 entries persist inside this stage's `tail -n 500` window until 500 newer failure-log entries displace them — potentially for months on a low-failure project, or indefinitely on one with fewer than 500 lifetime failures. Flag any failure-log entry whose `session_id` matches `^[0-9]{8}T[0-9]{6}-[0-9]+$` (the shape produced by the old `$(date -u +%Y%m%dT%H%M%S)-$$` fallback — an 8-digit date, literal `T`, 6-digit time, `-`, then the hook subprocess's PID, always plain digits) as **legacy**: its `session_id` is a per-invocation throwaway, not a real session identifier, and must not be counted toward a distinct session in Stage 2's `sessions` field or Stage 3's Cross-Session Boost.

3. **If no observation or failure files found or all empty:**

   ```
   No observations found. The heuristic-capture hook must be enabled to
   collect observations. Check settings.json for the PostToolUse hook entry.

   To enable: add Learning hooks via /eck:new-project Q6 or manually wire
   heuristic-capture.sh in settings.json.
   ```

   STOP if no observations.

4. Parse each JSONL line into structured entries:
   - `ts`: timestamp
   - `tool`: tool name
   - `context`: primary target (derived per above for failure-log entries)
   - `input_summary`: truncated input
   - `session_id`: session grouping
   - `outcome`: `"success"` or `"failure"` (derived per above; never read as a stored field)
   - `error`: failure message, when the entry came from a failure log

### Outputs

- Sorted array of structured observation entries with all fields populated (defaults applied for missing enriched fields; `context` and `outcome` derived for failure-log entries)

### Exit Criteria

- All observation files and both failure logs have been read and merged
- Each entry has a valid `ts`, `tool`, `context`, `input_summary`, `session_id`, and `outcome`
- Entries are sorted by `ts` ascending

---

## Stage 2: Cluster

### Inputs

- Sorted array of structured observation entries from Stage 1

### Activities

1. Group observations by similarity:

   #### Clustering Rules
   1. **Primary key**: `tool` + `outcome` + normalized `context`
      - For file paths: group by directory + extension (e.g., `.claude/hooks/*.sh`)
      - For commands: group by command prefix (e.g., `git commit`, `npm test`)
      - For patterns: group by pattern type
      - `outcome` is included in the key (see #441) so a recurring failure
        never merges into — or hides inside — a much larger cluster of
        ordinary successful calls to the same tool/context. "This is how
        this gets used" and "this is how this keeps breaking" are different
        signals worth surfacing separately, even when the tool and context
        match.
   2. **Minimum cluster size**: 3 occurrences
   3. **Cross-session bonus**: patterns appearing in 2+ sessions get +0.1 confidence boost — applies to `outcome: "success"` and `outcome: "failure"` clusters alike, since `session_id` is session-durable for both (see #460; Stage 1 and Stage 3's Cross-Session Boost).

2. Normalize context values:

   #### Normalization
   - File paths: strip to directory + extension pattern
   - Commands: extract first 2 tokens
   - Patterns: use literal pattern string

### Outputs

- For each cluster:
  - `tool`: the tool name
  - `outcome`: `"success"` or `"failure"` (uniform within a cluster, since it is part of the primary key — see #441)
  - `context_pattern`: normalized pattern
  - `occurrences`: count of matching observations
  - `sessions`: unique session count, computed over **non-legacy** entries only (see Stage 1's legacy `session_id` shape check) — a real cross-session signal for both `outcome: "success"` and `outcome: "failure"` clusters, for entries written after #460, since `session_id` is durable for both source files going forward; feeds the Stage 3 cross-session boost for either outcome. If a cluster has no non-legacy entries, set `legacy_only: true` on it and carry the raw (legacy) entry count in `sessions` for display purposes only — it does not feed the Stage 3 boost.
  - `first_seen`: earliest timestamp
  - `last_seen`: latest timestamp
  - `examples`: up to 3 representative observations (for `outcome: "failure"` clusters, carry each example's `error` field along with its `input_summary`)

### Exit Criteria

- All observations have been assigned to clusters or dropped (below minimum cluster size)
- Each cluster has at least 3 occurrences
- Every cluster's `outcome` is uniform across its member observations
- Context patterns are normalized consistently

---

## Stage 3: Score

### Inputs

- Cluster array from Stage 2
- Confidence threshold from `--threshold` flag (default: 0.3)

### Activities

1. Calculate confidence for each cluster:

   ```
   confidence = min(0.3 + (N - 3) * 0.075, 0.9)
   ```

   Where N = occurrence count.

   | Occurrences | Confidence |
   | ----------- | ---------- |
   | 3           | 0.30       |
   | 5           | 0.45       |
   | 7           | 0.60       |
   | 10          | 0.83       |
   | 11+         | 0.90 (cap) |

2. Apply boosts:

   #### Cross-Session Boost

   **Applies to `outcome: "success"` and `outcome: "failure"` clusters
   alike, counting only non-legacy `session_id`s (see Stage 1's legacy
   shape check and Stage 2's `legacy_only` field).** If a pattern appears
   in 2+ unique non-legacy sessions, add 0.1 (capped at 0.9):

   ```
   confidence = min(confidence + 0.1, 0.9)
   ```

   This boost is only meaningful when `session_id` is durable per real
   session (see #432) — true for `observations.jsonl` entries, whose
   `session_id` is Claude Code's real per-session id from the hook stdin
   payload. Until #460, it was **not** true for entries merged in from
   `session-errors.jsonl`/`error-history.jsonl`: `error-detect.sh`/
   `mcp-error-detect.sh` derived `session_id` as
   `${CLAUDE_SESSION_ID:-$(date -u +%Y%m%dT%H%M%S)-$$}`, and
   `CLAUDE_SESSION_ID` is never set in a hook subprocess, so every hook
   invocation synthesized its own unique id from `$$`. Because Stage 2's
   primary key includes `outcome`, an `outcome: "failure"` cluster is made
   up entirely of failure-log entries — so under that defect it trivially
   had as many "unique sessions" as occurrences, and with the minimum
   cluster size of 3, every surviving failure cluster would have always
   qualified for this boost without carrying real cross-session signal.
   That is exactly why #441 scoped this boost to `outcome: "success"`
   clusters only, as a stopgap. #460 fixed the root cause — both hooks now
   derive `session_id` from the same durable hook-stdin passthrough
   `heuristic-capture.sh` already used (`.session_id`, falling back to a
   hash of `.transcript_path`) — so a failure cluster's "2+ unique
   sessions" is now a genuine cross-session signal, same as a success
   cluster's, and the boost is widened to cover both.

   **#460 only fixes this going forward.** `error-history.jsonl` is
   append-only and unpruned (see Stage 7), so a project's existing file can
   still hold any number of pre-#460 entries whose `session_id` matches
   the legacy shape flagged in Stage 1 (`^[0-9]{8}T[0-9]{6}-[0-9]+$`).
   Only non-legacy `session_id`s count toward the 2+ unique-session test
   above. A `legacy_only` cluster (Stage 2) never receives this boost:
   every one of its entries would otherwise count as its own "session,"
   reproducing — one cluster at a time — the exact defect described above
   that #441's `outcome: "success"`-only stopgap existed to prevent. #460
   makes _new_ failure-log data trustworthy; it does not retroactively fix
   history already on disk.

   > The correction-signal boost (`+0.15` for clusters containing a
   > `correction_signal: true` observation) was removed — see #432. The
   > signal fired on any two consecutive edits to the same file, which is
   > ordinary iterative editing, not a real correction, and inflated
   > confidence on routine work.

3. Apply threshold filter:

   #### Threshold Filter

   Apply the confidence threshold (default: 0.3, configurable via `--threshold`):
   - Only present clusters at or above the threshold
   - Below-threshold clusters are silently skipped

### Outputs

- Scored and filtered cluster array — each cluster now includes a `confidence` value
- Below-threshold clusters removed from the working set

### Exit Criteria

- Every remaining cluster has a confidence score >= threshold
- The cross-session boost has been applied to both `outcome: "success"` and `outcome: "failure"` clusters with 2+ unique non-legacy sessions (see #460), and capped at 0.9
- No cluster received the boost on the strength of legacy pre-#460 failure-log entries

---

## Stage 4: Deduplicate

### Inputs

- Scored cluster array from Stage 3
- `<PROJECT_DIR>/.claude/heuristics/heuristics.md` — existing promoted heuristics

### Activities

1. Read existing heuristics from:

   ```bash
   cat {PROJECT_DIR}/.claude/heuristics/heuristics.md
   ```

2. For each candidate cluster, check for semantic overlap with existing heuristics:
   - Same `tool` + similar `context_pattern` + same `outcome` → mark as duplicate (see #441 — `outcome` must be part of the dedup key, not just the Stage 2 clustering key. Without it, a promoted `outcome: "success"` heuristic for a given tool/context silently swallows a new `outcome: "failure"` candidate for that same tool/context as a "duplicate," dropping the failure signal exactly where surfacing it matters most.)
   - Existing heuristic entries promoted before #441 have no `outcome` field at all — treat a missing `outcome` on an existing heuristic as `"success"` for this comparison (every heuristic promotable before #441 came from a success-only corpus), not as a wildcard that matches both outcomes.
   - Existing heuristic with `status: active` and matching pattern (same `tool` + `context_pattern` + `outcome`) → skip or update occurrence count

3. Only present truly new candidates to the user.

### Outputs

- Deduplicated candidate list containing only new, non-overlapping clusters

### Exit Criteria

- All candidates have been checked against existing heuristics
- Duplicates and already-active patterns have been filtered out

---

## Stage 5: Present

### Inputs

- Deduplicated candidate list from Stage 4
- `--dry-run` flag (if set)

### Activities

0. **Guard — reject bare command-prefix patterns (see #432).** Before showing any candidate, drop it without presenting it if its `tool` is `Bash` and its normalized `context_pattern` is a bare command prefix carrying no project- or task-specific content. **This guard applies only to read-only inspection/navigation commands** (listing, searching, printing, changing directory, checking status) — it must never drop commands that run tests, builds, or verification, or that otherwise change state, even when they share the same "command plus bare flag/subcommand" shape as a rejected example below. A pattern is a bare command prefix when, after stripping any generalized placeholder argument (e.g. `<project root>`, `<path>`, `<file>`), it consists of nothing but:
   - a single read-only inspection/navigation command name with no arguments — `cd`, `ls`, `cat`, `pwd`, `echo`, `grep`, `sed`
   - one of those same read-only commands plus a bare flag or subcommand and no further distinguishing content — `grep -n`, `grep -r`, `sed -n`, `ls -la`, `git status`

   **Must-keep examples — do not drop these, even though some share the "command plus bare flag/subcommand" shape:** `npm test`, `pytest`, `make build`, `terraform plan`, `git commit`. These run tests, builds, or verification, or change state, so they are legitimate behavioral patterns regardless of confidence score; contrast `git commit` (state-changing, keep) with `git status` (read-only, reject).

   This rejects, among others, exactly the frequency artifacts observed in practice: `cd <project root>`, `sed -n`, `grep -n`, and `git status`. These are noise from ordinary tool use (every session runs them dozens of times), not learned behavioral rules — no confidence score, however high, makes them worth promoting. Log dropped candidates in the completion summary as filtered (see `{FILTERED_COUNT}` below), not presented and not counted toward `{NEW_COUNT}`.

   This guard applies regardless of `--dry-run` — filtered candidates are excluded from the dry-run display too, since the point of `--dry-run` is to preview what _would_ be promoted.

1. Show remaining candidates to user via AskUserQuestion:

   ```
   ## Heuristic Candidates

   Found {N} new patterns from {TOTAL} observations:

   ### Candidate 1: {Generated Title}
   - Tool: {tool}
   - Pattern: {context_pattern}
   - Outcome: {success|failure}
   - Confidence: {score}
   - Occurrences: {count} across {sessions} session(s)
   - Examples:
     - {example_1}
     - {example_2}
     - {example_3}

   Suggested rule: {auto-generated rule description}

   Promote this heuristic? (Y/n/edit)
   ```

   For an `outcome: "failure"` cluster (see #441), use each example's `error`
   field — not `input_summary` — as the representative text, and phrase the
   generated title/rule as a recurring-failure warning ("Recurring failure:
   {tool} on {context_pattern}" / "has failed {count} times with {error
   excerpt} — check X before running") rather than as a habitual-usage rule.

2. For each candidate:
   1. **Yes**: Promote to heuristics.md as-is
   2. **No**: Skip (observations remain for future analysis)
   3. **Edit**: Let user refine the title, trigger, and rule before promotion

3. **If `--dry-run`**: Display candidates but skip the promotion prompt. Output summary and exit.

### Outputs

- List of user-approved candidates (with any user edits applied)
- List of rejected candidates (retained for future runs)
- List of guard-filtered candidates (bare command-prefix patterns; retained for future runs, same as rejected)

### Exit Criteria

- No bare command-prefix pattern (per the Stage 5 guard) was presented to the user
- Every remaining candidate has received a user decision (yes/no/edit) or was skipped in dry-run mode
- Approved candidates are ready for promotion

---

## Stage 6: Promote

### Inputs

- List of user-approved candidates from Stage 5
- `<PROJECT_DIR>/.claude/heuristics/heuristics.md` — target file for promoted heuristics

### Activities

1. For each approved candidate:
   1. **Append to heuristics.md** using the heuristic entry format:

      ```markdown
      ### {Title}

      - **Tool**: {tool}
      - **Trigger**: {context_pattern}
      - **Rule**: {generated or user-edited rule}
      - **Outcome**: {success|failure}
      - **Confidence**: {score}
      - **Occurrences**: {count}
      - **First seen**: {first_seen date}
      - **Last seen**: {last_seen date}
      - **Status**: active
      ```

      Always write the `Outcome` field (see #441) — it is what lets Stage
      4's dedup key tell a promoted failure heuristic apart from an
      unrelated success heuristic on the same tool/context on a future
      `/evolve` run.

   2. **Optional skill injection**: If the heuristic relates to a specific skill (detected by context pattern matching a skill's typical usage), ask user:
      ```
      This heuristic relates to {skill_name}. Inject as a rule in that skill? (Y/n)
      ```

### Outputs

- Updated `heuristics.md` with new active heuristic entries appended
- Optionally updated skill files with injected rules

### Exit Criteria

- All approved candidates have been written to `heuristics.md`
- Each new entry has `status: active`, an `Outcome` field, and all required fields populated

---

## Stage 7: Prune

### Inputs

- List of promoted clusters from Stage 6
- `<PROJECT_DIR>/.claude/heuristics/observations.jsonl` — observation log to prune

### Activities

1. Remove promoted observation entries from the JSONL file:
   - For each promoted cluster, remove matching observations from `observations.jsonl`
   - This prevents re-clustering of already-promoted patterns
   - Non-promoted observations remain for future `/evolve` runs
   - **Scope note (see #441):** this stage prunes `observations.jsonl` only.
     A promoted `outcome: "failure"` cluster's source entries are left in
     `session-errors.jsonl`/`error-history.jsonl` — those files are owned
     by the error-detect/retrospective pipeline (`/retrospective` reads and
     counts them independently), so `/evolve` does not delete from them.
     Stage 4's dedup check already keeps an already-promoted failure
     pattern from being re-_presented_ on a future `/evolve` run — but
     **the real cost of not pruning these two files is not "cheap
     re-clustering."** Unlike `observations.jsonl` (rotated at 500 lines,
     archived, capped to 3 archives), `error-history.jsonl` is append-only
     and nothing in this pipeline ever rotates or prunes it
     (`context-recovery.sh`/`session-end-reminder.sh` only append to it,
     `/retrospective` only reads it). On a long-lived project it grows
     unbounded, and because confidence is monotonic in occurrence count
     (capped at 0.9 — Stage 3 step 1), a recurring failure cluster there
     eventually pins at max confidence and the failure side of the corpus
     skews larger than the (bounded) success side purely from retention
     policy, not from a stronger real signal. The actual cost is **score
     inflation and corpus imbalance**, not recompute cost. Stage 1's
     `tail -n 500` cap on `error-history.jsonl` bounds this file's
     per-run contribution to scoring, but does not shrink the file on
     disk — real rotation/pruning of `error-history.jsonl` itself belongs
     to the writers that own it, not to `/evolve`'s read-only pipeline,
     and is deliberately out of scope for this fix pass (tracked as a
     separate follow-up).

### Outputs

- Updated `observations.jsonl` with promoted observations removed

### Exit Criteria

- All observations belonging to promoted clusters have been removed from the JSONL file
- Non-promoted observations remain intact

---

## Stage 8: Generate Active Guidance

### Inputs

- `<PROJECT_DIR>/.claude/heuristics/heuristics.md` — updated heuristics file (from Stage 6)
- `--dry-run` flag (if set)

### Activities

1. After pruning, regenerate the active guidance file that gets loaded into agent context via `@`-import in CLAUDE.md.

2. **Read** the updated `<PROJECT_DIR>/.claude/heuristics/heuristics.md`

3. **Select** the top 10 active heuristics by confidence (same logic as `heuristic-inject.sh`)

4. **Write** `<PROJECT_DIR>/.claude/heuristics/active-guidance.md`:

   ```markdown
   # Active Guidance

   _Auto-generated by /evolve on {DATE}. Do not edit manually._

   ## Behavioral Rules (Top 10 by confidence)

   1. [{confidence}] When {trigger}: {rule}
   2. ...
   ```

5. **Skip** this stage in `--dry-run` mode

6. **Empty state**: If no active heuristics exist, write a placeholder:

   ```markdown
   # Active Guidance

   _Auto-generated by /evolve. No active heuristics yet._

   Run `/evolve` after collecting observations to populate this file.
   ```

### Outputs

- `<PROJECT_DIR>/.claude/heuristics/active-guidance.md` — regenerated with top 10 active heuristics (or placeholder)

### Exit Criteria

- `active-guidance.md` has been written (or skipped in dry-run mode)
- The file contains up to 10 heuristics sorted by confidence descending
- Empty-state placeholder is written if no active heuristics exist

---

## Completion Summary

```
## Evolve Complete

- Observations analyzed: {TOTAL}
- Failure observations merged: {FAILURE_COUNT} (from session-errors.jsonl / error-history.jsonl — see #441)
- Clusters found: {CLUSTER_COUNT}
- Above threshold: {ABOVE_COUNT}
- Filtered (bare command-prefix guard): {FILTERED_COUNT}
- New candidates: {NEW_COUNT} (after dedup)
- Promoted: {PROMOTED_COUNT}
- Observations pruned: {PRUNED_COUNT}
- Remaining observations: {REMAINING_COUNT}
- Active guidance: {ACTIVE_GUIDANCE_STATUS} (regenerated / skipped / empty)

Next: Run /heuristic-status for a dashboard view.
```

---

## Error Handling

### No Observations

```
No observations found in .claude/heuristics/observations.jsonl
Enable the heuristic-capture hook to start collecting data.
```

### No Clusters Above Threshold

```
No patterns found above confidence threshold ({THRESHOLD}).
Lower the threshold with: /evolve --threshold 0.2
Or wait for more observations to accumulate.
```

### Corrupted JSONL

```
WARNING: {N} lines in observations.jsonl could not be parsed.
Skipping invalid entries. Consider running:
  /heuristic-status to check pipeline health.
```

---

## Auto-Invocation Note

After promoting heuristics that modify infrastructure files, invoke `/refresh-project-catalog` to update checksums and statuses.
