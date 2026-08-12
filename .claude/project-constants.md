# Project Constants

Pre-computed task tracker and project values. Referenced by skills and agents.

**Last Updated:** 2026-08-12

---

## Project Identity

| Constant              | Value                   | Description                                        |
| --------------------- | ----------------------- | -------------------------------------------------- |
| PROJECT_NAME          | Weather App          | Project display name                               |
| PROJECT_KEY           | WA           | Project identifier                                 |
| PROJECT_KEY_LOWERCASE | wa | Lowercased PROJECT_KEY — derived, do not edit      |
| PROJECT_DESCRIPTION   | A full-stack weather app with Express.js backend and HTML frontend   | Project description                                |
| CONFLUENCE_ENABLED    | false    | Enable Confluence publishing (boolean: true/false) |

<!-- Migration: DOC_PLATFORM is deprecated. If found, map Confluence→true, Local→false -->

---

## Task Tracker Constants

| Constant             | Value            | Description                                                                        |
| -------------------- | ---------------- | ---------------------------------------------------------------------------------- |
| TRACKER_TYPE         | GitHub Issues   | JIRA \| GitHub Issues \| Linear \| local                                           |
| FEATURE_ID_SRC       | counter | counter (default) \| github-issue — only honored when TRACKER_TYPE = GitHub Issues |
| TRACKER_URL          | https://github.com/evolvconsulting/eck-e2e-weather-app    | Task tracker instance URL                                                          |
| BOARD_ID             |        | Agile board ID                                                                     |
| BOARD_NAME           |      | Board display name                                                                 |
| ASSIGNEE_ID          |     | Default assignee ID                                                                |
| ASSIGNEE_NAME        |   | Default assignee name                                                              |
| TRACKER_SYNC_ENABLED | false (derived)  | Set by preflight, not user-configurable. true when tracker preflight passes.       |

---

## Data Platform Constants

| Constant      | Value           | Description                                                         |
| ------------- | --------------- | ------------------------------------------------------------------- |
| DATA_PLATFORM | none | Snowflake \| none — gates Snowflake-conditional skills / components |

---

<!-- START:CONFLUENCE — Remove this section if CONFLUENCE_ENABLED != true -->

## Confluence Constants

| Constant               | Value                    | Description        |
| ---------------------- | ------------------------ | ------------------ |
| CONFLUENCE_SPACE_KEY   |    | Space key          |
| CONFLUENCE_SPACE_ID    |     | Space numeric ID   |
| CONFLUENCE_SPACE_NAME  |   | Space display name |
| CONFLUENCE_HOMEPAGE_ID |  | Homepage page ID   |
| LABEL_PREFIX           | wa           | Label prefix       |

<!-- END:CONFLUENCE -->

---

## Repository Paths

> Machine-local paths are not stored in this file. See `.claude/project-paths.local.md` (copy from `project-paths.local.md.example` on first checkout — gitignored, machine-specific).

---

## Application Paths

| Constant      | Value           | Description                          |
| ------------- | --------------- | ------------------------------------ |
| FRONTEND_PATH | frontend/ | Frontend source root (if applicable) |
| BACKEND_PATH  | backend/  | Backend source root (if applicable)  |

---

## Documentation Paths

| Constant          | Value         | Description                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| ----------------- | ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| FEATURE_DOCS_ROOT | docs/features | Root directory for per-feature documentation folders: `docs/features/<ID>-<slug>/`. `docs/features` is the canonical default and applies when unset. Override to relocate feature docs (e.g. `docs`) — every SDD lifecycle skill resolves it at runtime from this table, and every agent definition resolves `docs/features` from it at install time, so an override applies everywhere. Edit the Value cell, then re-run `/eck:pull-from-global-catalog` to re-resolve the agent definitions against the new value. |

---

## Roadmap Sync Configuration

> Read at runtime by `.claude/hooks/roadmap-sync-guard.sh` (opt-in — see `enforceRoadmapSync` in `global-state.json`). Not every project keeps a hand-maintained roadmap; `(none)` disables the hook entirely (NOOP), independent of the opt-in flag.

| Constant                       | Value         | Description                                                                                                                                                                                                       |
| ------------------------------ | ------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| ROADMAP_SYNC_PATH              | (none)        | Path (relative to project root) to the human-facing roadmap doc that mirrors lifecycle status (e.g. `docs/project/ROADMAP.md`). `(none)` = no roadmap to guard — the hook NOOPs even when opted in.               |
| ROADMAP_SYNC_WINDOW_SECONDS    | 600           | Fallback only: used when all of the token rows below are blanked out (roadmap format can't be substring-matched). How recently (seconds) the roadmap must have been touched, relative to now, to count as synced. |
| ROADMAP_SYNC_TOKEN_NOT_STARTED | ○ Not started | Status text to look for (same line as the feature ID, anywhere in the roadmap) when a new feature is registered.                                                                                                  |
| ROADMAP_SYNC_TOKEN_IN_FLIGHT   | 🔄 in flight  | Status text to look for when a feature's `spec` or `design` step starts.                                                                                                                                          |
| ROADMAP_SYNC_TOKEN_SHIPPED     | ✓ shipped     | Status text to look for when a feature's `deploy` step completes. Matched as a substring, so a version suffix (e.g. `✓ shipped v1.2.0`) still matches.                                                            |

Blank any of the token rows above (leave the Value cell empty) to fall back to the `ROADMAP_SYNC_WINDOW_SECONDS` recency heuristic instead of a content check — useful for roadmap formats that don't use fixed status tokens.

---

## Branch Configuration

| Branch                        | Purpose                 |
| ----------------------------- | ----------------------- |
| main                 | Production (protected)  |
| dev                  | Integration (protected) |
| feat/WA-XXX-name   | Feature development     |
| hotfix/WA-XXX-name | Emergency fixes         |

### Branch Names (Constants)

| Constant    | Value         | Description             |
| ----------- | ------------- | ----------------------- |
| DEV_BRANCH  | dev  | Integration branch name |
| MAIN_BRANCH | main | Production branch name  |

---

## Quality Gate Configuration

| Gate   | Backend Command         | Frontend Command         |
| ------ | ----------------------- | ------------------------ |
| Tests  | node --test      | node --test      |
| Lint   | npm run lint      | npm run lint      |
| Format | npm run format    | npm run format    |
| Types  | N/A | N/A |

<!-- Type check examples by language:
  Python (mypy):   uv run mypy .        or  mypy .
  Python (pyright): uv run pyright      or  pyright
  TypeScript:      npx tsc --noEmit     or  tsc --noEmit
  Go:              go vet ./...
  If N/A, validate-quality auto-detects from config files (mypy.ini, pyrightconfig.json, pyproject.toml, tsconfig.json).
-->

### Command Constants

| Constant          | Value               | Description                        |
| ----------------- | ------------------- | ---------------------------------- |
| TEST_COMMAND      | node --test      | Primary test command               |
| LINT_COMMAND      | npm run lint      | Lint command for this project      |
| TYPECHECK_COMMAND | N/A | Typecheck command for this project |

---

## Project Configuration

| Constant             | Value                  | Description                                              |
| -------------------- | ---------------------- | -------------------------------------------------------- |
| PROJECT_TYPE         | 3         | Project type level (1-5) — source of truth               |
| DEV_RIGOR            | standard            | Auto-derived from project type (do not set directly)     |
| CONFLUENCE_SPACE_KEY |  | Confluence space key (n/a when CONFLUENCE_ENABLED=false) |

Type mapping: 1-2=lite, 3=standard, 4-5=strict
Override per-session with: --rigor lite|standard|strict

---

## Learning Configuration

| Constant          | Value               | Description                                             |
| ----------------- | ------------------- | ------------------------------------------------------- |
| LEARNING_AUTONOMY | advisor | Learning autonomy level (observer\|advisor\|autonomous) |

---

## Standards Repository

| Constant              | Value                   | Description                   |
| --------------------- | ----------------------- | ----------------------------- |
| STANDARDS_REPO_URL    | https://github.com/evolvconsulting/evolv-coder-standards    | GitHub repo URL for standards |
| STANDARDS_REPO_BRANCH | main | Branch to pull from           |
| STANDARDS_REPO_REF    |     | Pinned tag (overrides branch) |

**Defaults:**

- `STANDARDS_REPO_URL`: `https://github.com/evolvconsulting/evolv-coder-standards`
- `STANDARDS_REPO_BRANCH`: `main`
- `STANDARDS_REPO_REF`: empty — track the branch. Set to a release tag (e.g. `2026.05.24`) to pin standards to that snapshot.

---

## Loop & Retry Configuration

> Controls iteration limits for retry/rework loops across skills. See audit inventory for full details.

| Constant                  | Value    | Description                                                                               |
| ------------------------- | -------- | ----------------------------------------------------------------------------------------- |
| MAX_GATE_RETRIES          | 3        | Max re-runs for review gates (spec-review, design-review, validate-review, deploy-review) |
| MAX_APPROVAL_ROUNDS       | 10       | Max approval iterations (spec-criteria, spec-discovery)                                   |
| MAX_AGENT_LOOP_ITERATIONS | 5        | Default for agent:loop primitive (orchestrate)                                            |
| MAX_AGENT_LOOP_HARD_CAP   | 10       | Absolute ceiling for agent:loop                                                           |
| MAX_SPRINT_TASK_RETRIES   | 2        | Max retries per task in dev-sprint                                                        |
| LOOP_EXHAUSTION_ACTION    | escalate | What happens at max: escalate (to user) or fail                                           |

---

## Code Review Configuration

| Constant           | Value                | Description                                       |
| ------------------ | -------------------- | ------------------------------------------------- |
| CODE_REVIEW_PLUGIN | not-installed | PR code review plugin: installed \| not-installed |

Set by `/start-project` preflight. Determines review mechanism in `/validate-code`:
Greptile (if MCP configured) > code-review plugin (if installed) > ECK reviewer agents (fallback)

---

<!-- START:OVERRIDES — Remove if no backend overrides configured -->

## Plugin & Backend Overrides

| Constant                 | Value                      | Description                            |
| ------------------------ | -------------------------- | -------------------------------------- |
| TRACKER_BACKEND_OVERRIDE |  | Custom tracker backend (empty=default) |
| DOC_BACKEND_OVERRIDE     |      | Custom docs backend (empty=default)    |

<!-- END:OVERRIDES -->
