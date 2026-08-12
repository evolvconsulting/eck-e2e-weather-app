---
name: wa:sync-context
version: "0.9.2"
description: "Sync project documentation to agent context files. Reads from local docs/ directory."
consumes: [error-handler, visual-framework]
disable-model-invocation: false
---

# Sync Context

Fetch project documentation and compile domain-specific context files for agents. Always reads from the local `docs/` directory, resolving each doc's status and type from frontmatter when present and falling back to path/header inference so authored docs without machine frontmatter still sync.

---

## Visual Framework

Follow the visual framework defined in the `output:visual-framework` primitive.

---

## Usage

```bash
/wa:sync-context                      # Sync all context files
/wa:sync-context api                  # Sync API context only
/wa:sync-context design               # Sync design context only
```

---

## Task Registration

| Stage | Subject            | Active Form       | Statusline      |
| ----- | ------------------ | ----------------- | --------------- |
| 1     | Stage 1: Preflight | Running preflight | Preflight (1/3) |
| 2     | Stage 2: Fetch     | Fetching content  | Fetch (2/3)     |
| 3     | Stage 3: Write     | Writing context   | Write (3/3)     |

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

## Stage 1: Preflight

### Inputs

- `project-constants.md` — for `WA`

### Activities

1. **MUST** read `project-constants.md` -> load `WA`
2. Verify `docs/` directory exists in the project root

### Outputs

- Confirmed `docs/` directory is present

### Exit Criteria

- `docs/` directory exists; skill may continue to Stage 2
- If `docs/` does not exist, skill has stopped with an error message

---

## Label / Frontmatter Taxonomy

- **Status**: not synced iff the resolved status is `draft` / `superseded` / `deprecated`; every other value — `accepted`, `released`, `approved`, `final`, or no status marker at all — is treated as accepted and synced. This three-value denylist is a deliberate, closed decision (#269), not an omission: a doc whose status is `proposed`, `parked`, `planned`, `archived`, or any other value outside the denylist IS synced and IS compiled into agent context; a project that wants such docs excluded from sync must set that doc's status to one of the three denylist values above rather than relying on an implicit allowlist. `check-context-sync.py`'s `_DENYLIST_STATUSES` mirrors this exact three-value set — see `is_synced_status()`. <!-- denylist-statuses: draft, superseded, deprecated -->
- **Types**: `specapi`/`spec-api`/`api-spec`/`spec-api-contracts`, `specfeat`/`spec-feat`/`frd`, `specdesign`/`spec-design`/`design`/`design-spec`/`spec-sequence-diagrams`, `specdata`/`spec-data`/`data-spec`/`spec-db-schema`, `architecture`, `prd`, `brd`, `glossary`, `datamodel`, `adr` — `datamodel` compiles into **`core-context.md`** alongside `architecture`/`prd`/`brd`/`glossary` (not `data-context.md`): it is the system-wide data model (`DB-SCHEMA.md`/`ENTITY-CATALOG.md`, architecture-docs' corpus), a different artifact from the per-feature `specdata`/`spec-data` schemas produced by `/design-specs` — see architecture-docs/SKILL.md's compiled-context contract, which depends on this placement
- **Recognized, never synced**: `tracker`, `audit`, `checklist`, `plan`, `roadmap`, `triage`, `runbook`, `tech-stack`, `index`, `changelog`, `target-architecture`, `standard`, `pattern`, `rubric`, `guardrail`, `compliance-checklist`, `coverage-criteria`, `overview`, `template`, `specnfr`, `spec-nfr`, `llm`, `research`, `interview`, `riskassessment`, `risk`, `vision`, `backlog`, `tasks`, `discovery`, `design-discovery`, `dev-notes`, `qa-plan`, `doc`, `specs`, `validation`, `traceability`, `deploy-record`, `release`, `design-review`, `spec-review`, `develop-review`, `validate-review`, `deploy-review` — recognized but intentionally never compiled, grouped by family: (1) work-tracking documents under `docs/tasks/` (managed by `/tracker`), human-only operator docs; (2) architecture-docs skill's corpus-support files (`TECHNOLOGY-STACK.md`, `INDEX.md`, `CHANGELOG.md`) plus `target-architecture` (a deliberate future-state/aspirational architecture doc, e.g. `TARGET-ARCHITECTURE-<date>.md` — recognized so it isn't flagged by the corpus's frontmatter lint, but never compiled since it describes where the system is headed, not where it stands), all load-bearing for that skill but outside this skill's Output Files table; (3) technical-writer agent's OKF closed vocabulary for concept docs (READMEs, standards, patterns, evaluation rubrics/guardrails/compliance-checklists/coverage-criteria, templates), out of scope for compiled agent context; (4) `llm`: no kit skill ever emits `type: llm`; a prior Output Files row mapped it to a permanently-empty `llm-context.md` placeholder that looked like coverage but was a silent-drop trap (dropped, see #63); the BOT agent reads `core-context.md`/`ai-standards.md` directly instead; (5) `research`/`interview`/`riskassessment`/`risk`: `RESEARCH.md`/`INTERVIEW.md`/`RISK.md` are per-feature exploratory artifacts with no compiled-context consumer; (6) project-narrative docs: `vision` (`VISION.md`) and `backlog` (`BACKLOG.md`); (7) lifecycle and gate-record artifacts: `tasks`, `discovery`, `design-discovery`, `dev-notes`, `qa-plan`, `doc`, `specs`, `validation`, `traceability`, `deploy-record` (`DEPLOY-RECORD.md.template`'s `type:`), `release` (`RELEASE.md.template`'s `type:`), and the per-phase gate verdicts (`design-review`, `spec-review`, `develop-review`, `validate-review`, `deploy-review`), internal process records, not knowledge for agents to consume — `deploy-record`/`release` ship at `status: "draft"` in both templates and nothing in the kit promotes them, but the moment a project accepts one (increasingly likely once `/deploy-release` relies on their joint presence as its own deployed-feature gate-file signal) an unrecognized `type:` would otherwise hard-error the lint gate. Also recognized without a dedicated compiled context file: design-specs' NFR artifacts (`NFR-{slug}.md`), whose frontmatter uses spec-nfr/specnfr; accepted NFRs have no Types-list slot yet (no output file has been proposed for NFR content), so they are recognized here rather than erroring the lint gate the moment they leave draft. Recognize every one of them silently and exclude them from every compiled context file, never report them as unrecognized

**YAML frontmatter is the fast path, not a requirement.** Docs produced by the kit's own authoring flow (`technical-writer`, `design-document`, the ADR path) carry a human-readable header (`**Status**: …`, `**PRD ID**: …`) and often have **no YAML `type:`/`status:`**. Do not silently drop them — resolve type and status with fallbacks:

- **Type — infer from path when YAML `type:` is absent:**

  | Path / filename                                     | Inferred type  |
  | --------------------------------------------------- | -------------- |
  | `docs/adrs/*.md`, `docs/adr/*.md`                   | `adr`          |
  | `docs/**/PRD.md`, `docs/**/*PRD*.md`                | `prd`          |
  | `docs/**/BRD.md`, `docs/**/*BRD*.md`                | `brd`          |
  | `docs/glossary.md`, `docs/**/glossary*.md`          | `glossary`     |
  | `docs/**/architecture*.md`                          | `architecture` |
  | `docs/**/data-model*.md`, `docs/**/datamodel*.md`   | `datamodel`    |
  | `docs/**/*api-contract*.md`, `docs/**/spec-api*.md` | `spec-api`     |
  | `docs/**/design*.md`                                | `design`       |
  | `docs/**/FRD.md`, `docs/**/*FRD*.md`                | `frd`          |

  A file that matches no rule **and** carries no YAML `type:` is skipped silently (not an error).

- **Status — default when YAML `status:` is absent:** read a human-readable status header (`**Status**:` or `- **Status:**`). If it resolves to `draft` / `superseded` / `deprecated`, do **not** sync. Otherwise — an `accepted` header, or no status marker at all — treat the doc as `accepted`. (Authoring emits accepted docs without machine frontmatter; defaulting to skip would make every freshly-authored BRD/PRD/ADR invisible.)

---

## Output Files

| File               | Source Types                                                             | Agents     |
| ------------------ | ------------------------------------------------------------------------ | ---------- |
| core-context.md    | architecture, prd, brd, glossary, datamodel                              | All        |
| api-context.md     | specapi / spec-api / api-spec / spec-api-contracts                       | BE, FE     |
| feature-context.md | specfeat / spec-feat / frd                                               | BE, FE, UI |
| design-context.md  | specdesign / spec-design / design / design-spec / spec-sequence-diagrams | FE, UI     |
| data-context.md    | specdata / spec-data / data-spec / spec-db-schema                        | DB, BE     |
| adr-context.md     | adr                                                                      | All        |

**Retired output files** (safe to prune regardless of the generated-on marker): `llm-context.md`.

`llm-context.md` was removed (see #63): no kit skill ever emits `type: llm`, so the mapping produced a permanently-empty placeholder — a mapped-but-empty file that looked like coverage and was actually a silent drop. The BOT agent reads `core-context.md` (architecture) and `ai-standards.md` (Tier 1) directly instead. An already-synced project that ran `/sync-context` before this row was removed still has a compiled `llm-context.md` on disk; Stage 3 step 5 prunes it on the next run via the Retired output files list above, not the generated-on marker — the marker was introduced in `effe5ae` (after v0.9.1), so an `llm-context.md` compiled by v0.9.1 or earlier carries no marker and would never match a marker-only predicate. A future type removed from the Output Files table on a scaffold new enough to have written the marker is pruned the marker-checked way instead; add its filename to the Retired output files list above only if it predates the marker the same way `llm-context.md` does.

---

## Stage 2: Fetch & Compile

### Inputs

- `WA` from Stage 1
- Output Files table (source types per context file)
- Label / Frontmatter Taxonomy (status and type filters)

### Activities

For each output file in the table above:

1. Glob `docs/**/*.md`
2. For each doc, resolve its **type** (YAML `type:`, else inferred from path per the Taxonomy table) and **status** (YAML `status:`, else a `**Status:**` header, else default `accepted`). Filter in a doc when its resolved status is **not** `draft`/`superseded`/`deprecated` (i.e. `accepted`, any other value, or defaulted) AND its resolved type matches this output file's Source Types; never include `draft`/`superseded`/`deprecated` docs or the recognized-never-synced types
3. **Deployed-feature prune** (#64): for a filtered doc under `${FEATURE_DOCS_ROOT}/{folder}/` (the `FEATURE_DOCS_ROOT` row in `project-constants.md`; default `docs/features`, applies when unset — resolve it the same grep+awk way `dev-plan/SKILL.md` does: `grep -E '^\|\s*FEATURE_DOCS_ROOT\s*\|' project-constants.md | awk -F'|' '{gsub(/ /,"",$3); print $3}'` — note this `awk` idiom strips ALL spaces from the Value cell, so a root containing internal spaces (e.g. `docs/my features`) would collapse to `docs/myfeatures`; `check-context-sync.py`'s own resolver only trims the cell's edges (backticks/quotes/whitespace) and preserves internal spaces, and is the behavior to treat as authoritative if the two ever disagree, falling back to `docs/features` when the row is absent) whose output file is `feature-context.md`, `design-context.md`, `api-context.md`, or `data-context.md` — never `core-context.md`/`adr-context.md`; project-wide types (`architecture`/`prd`/`brd`/`glossary`/`datamodel`/`adr`) are never pruned regardless of where the file physically lives — mark the doc **index-only** when `{folder}` carries BOTH `DEPLOY-RECORD.md` AND `RELEASE.md` (the same gate-file pair `docs-structure.md`'s Deploy row documents for `/deploy-release`), UNLESS `{folder}` is the ACTIVE feature. Resolve the active feature the same way `dev-plan/SKILL.md` and other consuming skills already do: `node $ECK_HOME/update-lifecycle.js read 2>/dev/null`'s `.active_feature` — the active feature is a feature **ID** (e.g. `ECK-42`), while `{folder}` is `<ID>-<slug>` (e.g. `ECK-42-checkout`, per `docs-structure.md`'s Directory Naming), so `{folder}` counts as the active feature when it equals `.active_feature` exactly or begins with `<.active_feature>-`; when `.active_feature` is `null` or absent, no feature is exempt from the prune. Never prune the active feature even if its folder already carries both gate files from an earlier deploy (e.g. a shipped feature reopened for a hotfix) — a doc still being worked always gets full-fidelity context.
4. Read the full body of every non-pruned matching file -> compile into a single markdown file per domain. A doc marked index-only in step 3 contributes only its path to the domain's index (Stage 3) — do not read or compile its body

### Outputs

- Compiled markdown content for each domain context file (one per output file)

### Exit Criteria

- All source types have been queried and matching content compiled per domain
- Failures for individual pages/queries are logged but do not block compilation

---

## Stage 3: Write & Report

### Inputs

- Compiled markdown content per domain from Stage 2
- Output Files table (target filenames and agent mappings)

### Activities

For each compiled file:

1. Check size — if >50KB, summarize (extract headings, requirements, decisions) instead of full content
2. Write to `.claude/context/project/{filename}`, beginning each file with a generated-on marker so downstream drift detection (e.g. `check-arch-drift.sh`) can tell when the context was last compiled: `<!-- Auto-generated by /wa:sync-context on YYYY-MM-DD. Do not edit; re-run /wa:sync-context to update. -->` (substitute today's date; `wa` is this project's actual command namespace — e.g. `/eck:sync-context` — matching the Usage section above and this skill's own `name:` frontmatter, not the bare `/sync-context` step 2 wrote before #291; step 5 clause (b) below still recognizes that older bare form too, for compatibility with files already stamped by it)
3. Immediately after the marker, write an `## Index` section: run `python3 .claude/scripts/check-context-sync.py --emit-index {filename}` and start from its output — it already prints every current accepted doc for that output file as ``- `<relative path>` (sha256:<hash>)`` (or the empty-index placeholder text when there are none), computed with the same CRLF-normalized SHA-256 (truncated to 12 hex chars) that `--check` recomputes, so there is nothing to hash by hand. For a doc pruned per Stage 2 step 3, append ` — deployed — index only` to its line — the line becomes its entire compiled representation, and its `` ## Source: `<relative path>` `` body section is omitted entirely (the full doc stays reachable by that same path). Precede every OTHER doc's compiled body with `` ## Source: `<relative path>` `` so the Index and the body content stay independently checkable
4. If an output file has 0 matches, write a placeholder noting no current docs of that type exist (still write an `## Index` section — empty is fine — so `--check` has something to compare against)

After all files above have been written, run this cleanup once (not per-file):

5. **Prune orphaned compiled files**: list every `.md` file directly under `.claude/context/project/` (do not recurse into subdirectories). For each one, delete it if — and only if — (a) its filename is **not** a key in the Output Files table above (a 0-match output file still in the table gets step 4's placeholder, never deletion), AND EITHER (b) its first line matches this skill's own generated-on marker prefix from step 2 — either the current `<!-- Auto-generated by /wa:sync-context on ` or the historical bare `<!-- Auto-generated by /sync-context on ` (step 2 wrote the bare form before #291; an orphaned file's marker is frozen at whatever step 2 last wrote before its type left the Output Files table, so an already-deployed project can carry either prefix — match BOTH, not just the current one) — proof this skill produced it, not a file some other tool or a human placed in that directory — OR (c) its filename appears in the Retired output files list immediately below the Output Files table (a bounded, hand-maintained allowlist for files this skill produced before the marker existed — a retired filename is deleted even if the file carries no marker and was hand-authored, that is the point of the list, and the sync report must name it and say it matched via the retired list — e.g. `llm-context.md`, whose scaffolds predate `effe5ae` and so carry no marker to check). A file failing (a), or failing both (b) and (c), is left untouched. This is how a type removed from the Output Files table in a later SKILL.md revision (e.g. the historical `llm-context.md`, removed by #63) stops lingering on disk forever instead of only stopping being written to — even for a project whose compiled files predate the generated-on marker. If you cannot unambiguously identify the Output Files table above, skip step 5 entirely and note the skip in the sync report. List each pruned file in the sync report, noting whether it matched via the marker or the retired list

Report:

- Files synced, page/doc counts per file, sizes
- Any content that was summarized due to size
- Any orphaned compiled files pruned per step 5, by filename

#### Size Guidance

- **50KB warning threshold** per file
- Summarize large pages/docs instead of including full body
- `.claude/context/project/` files are read-only snapshots — re-run `/sync-context` to update

### Outputs

- Context files written to `.claude/context/project/` (one per domain)
- Any orphaned compiled files (step 5) removed from `.claude/context/project/`
- Sync report (file counts, sizes, summarization notes)

### Exit Criteria

- All context files are written (or placeholders created for empty domains)
- `.claude/context/project/` contains no leftover compiled file that step 5's deletion predicate identified as prunable — i.e. satisfied (a) AND EITHER (b) OR (c) — or, if step 5 could not unambiguously identify the Output Files table, its skip has been noted in the sync report per step 5's fail-safe; a file step 5 deliberately leaves in place (failing (a), or satisfying (a) but failing both (b) and (c)) does not violate this criterion
- Sync report has been displayed to the user

## Error Handling

| Condition                                                                              | Behavior                                                                                                                                            |
| -------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| `docs/` directory missing                                                              | STOP with error: "docs/ directory not found. Create it and add markdown files to sync."                                                             |
| Individual file parse error (bad frontmatter)                                          | Log warning with the filename, skip that file, continue syncing remaining content                                                                   |
| Context write fails (cannot write to `.claude/context/project/`)                       | Display the error, STOP — context files are required for downstream agents                                                                          |
| Accepted doc has no recognized `type:` (missing, typo'd, or living in `tags:` instead) | Doc is skipped from every context file — report it in the sync summary. Run `check-context-sync.py` (below) to catch this class before/after a sync |

Follow the error display and statusline reset patterns defined in the `output:error-handler` primitive.

---

## Verification

`.claude/scripts/check-context-sync.py` guards this pipeline against the silent-drop class above — an accepted doc whose `type:` is missing, typo'd, or living in `tags:` instead of `type:` never reaches a compiled context file, with no signal by default:

```bash
python3 .claude/scripts/check-context-sync.py            # lint: every accepted doc under docs/ (excluding docs/tasks/) must resolve a recognized type
python3 .claude/scripts/check-context-sync.py --check    # lint + freshness: compiled `## Index` entries and per-doc content hashes must match the current accepted-doc set, and any `deployed — index only` prune marker (#64) must be backed by real gate files
```

`--check` also validates the Stage 2 prune marker's three mechanically-checkable invariants: a `deployed — index only` entry's `${FEATURE_DOCS_ROOT}/{folder}/` (resolved from `project-constants.md`'s `FEATURE_DOCS_ROOT` row the same way Stage 2 step 3 does, default `docs/features`) must currently carry BOTH `DEPLOY-RECORD.md` and `RELEASE.md` (catches a folder with only one gate file, or gate files deleted after the compile); `core-context.md`/`adr-context.md` entries may never carry the marker (project-wide types are never pruned); and a marked entry may never still carry a `` ## Source: `<relative path>` `` body section (the marker's entire point is that the index line becomes the doc's complete compiled representation — a marker with a surviving body means this feature's whole token-saving benefit never actually happened, even though the other checks are green). A malformed/near-miss marker (wrong punctuation or case) is reported as an unrecognized trailing suffix rather than "doc missing from the index" — `--emit-index` never emits the marker itself (Stage 3 hand-appends it), so a hand-typo there is a distinct failure mode from a doc genuinely never compiled. It does **not** verify the marker's active-feature carve-out — that half of the rule is enforced when the doc is authored (Stage 2 step 3), not at check time, since it would require this script to resolve `.active_feature` the same way `update-lifecycle.js` does, state this checker otherwise has no dependency on.

Exit codes match `check-doc-facts.py`'s contract: `0` clean, `1` drift/lint failure (fix the docs), `2` setup/contract problem (fix the checker). The script parses its type taxonomy directly from this SKILL's `Label / Frontmatter Taxonomy` and `Output Files` sections above — it has no _type_ taxonomy of its own to fall out of sync (the status keywords, the `docs/tasks/` carve-out, the `## Index` entry format, and the `DEPLOY-RECORD.md`/`RELEASE.md` gate-file pair are still fixed conventions in the script, mirrored by hand from this SKILL — `FEATURE_DOCS_ROOT` is the one exception: it is resolved at runtime from `project-constants.md`, not hardcoded). Wire `--check` into CI as a required status check once a project has compiled context files to guard.
