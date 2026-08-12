---
name: docs:router
description: Dispatch documentation operations to the configured backend
version: "0.9.1"
type: router
---

# Docs Router

Routes abstract `docs:*` operations to concrete backend primitives. Core operations always resolve to the local backend. Confluence operations are conditionally available based on `CONFLUENCE_ENABLED`.

## Local-First Design (contract)

This router is deliberately asymmetric — three facts that are **design, not defect**:

1. **Core `doc-*` ops always resolve to the local backend**, regardless of `CONFLUENCE_ENABLED`. Documentation lives in `docs/` first; remote sync is additive, never authoritative.
2. **The publish path is reached only through the virtual op `doc-publish`.** Consumers that write documentation never restate the publish conditional or name `confluence-official:page-*` for publishing — they call `docs:doc-publish`, which owns the full conditional protocol (read `CONFLUENCE_ENABLED`, plugin/MCP preflight, derive labels from type, execute or skip, warn-never-block). The remote _read/compare_ path is exposed as `doc-pull` / `doc-diff`, implemented by `confluence-reconcile`. Skills that genuinely own a remote interaction (`confluence-publish`, `confluence-reconcile`, and `update-project`'s post-upgrade reconcile) name `confluence-official:*` directly **as the leaf/owner of that interaction** — that is expected; a write-side consumer doing so is not.
3. **The two backends intentionally share no op names** (`doc-*` local vs `page-*` Confluence). The virtual ops are the only bridge between the two naming sets; an op that exists on one backend but not the other is expected, not a gap.

Consumers should therefore reference the abstract `docs:*` form for all local ops and for publishing (e.g. `docs:doc-update`, `docs:doc-publish`) and let this router resolve the backend; backend-direct references (`docs/local:*`, `confluence-official:*`) belong only inside the resolved leaf primitives, the skills that own a remote interaction, and concrete-form documentation examples.

## Dispatch Table

| Operation   | Backend             | Condition               | Plugin Required                   |
| ----------- | ------------------- | ----------------------- | --------------------------------- |
| doc-create  | local               | always                  | —                                 |
| doc-read    | local               | always                  | —                                 |
| doc-update  | local               | always                  | —                                 |
| doc-search  | local               | always                  | —                                 |
| doc-list    | local               | always                  | —                                 |
| doc-publish | confluence-official | CONFLUENCE_ENABLED=true | atlassian@claude-plugins-official |
| doc-pull    | confluence-official | CONFLUENCE_ENABLED=true | atlassian@claude-plugins-official |
| doc-diff    | confluence-official | CONFLUENCE_ENABLED=true | atlassian@claude-plugins-official |

## Resolution Protocol

1. Read `CONFLUENCE_ENABLED` from `.claude/project-constants.md`
2. Backward compat: if `CONFLUENCE_ENABLED` is absent but `DOC_PLATFORM` is present:
   - `DOC_PLATFORM=Confluence` → treat as `CONFLUENCE_ENABLED=true`
   - `DOC_PLATFORM=Local` → treat as `CONFLUENCE_ENABLED=false`
   - Emit: `[>] DOC_PLATFORM is deprecated and will be removed in v0.7.4. Use CONFLUENCE_ENABLED instead.`
3. Core operations always resolve to the local backend:
   - `doc-create` → `local/doc-create.md`
   - `doc-read` → `local/doc-read.md`
   - `doc-update` → `local/doc-update.md`
   - `doc-search` → `local/doc-search.md`
   - `doc-list` → `local/doc-list.md`
4. Confluence operations (only when `CONFLUENCE_ENABLED=true`):
   - `doc-publish` → `confluence-official/page-create.md` (new) or `confluence-official/page-update.md` (existing)
   - `doc-pull` → read from Confluence, write to local
   - `doc-diff` → compare local hash vs Confluence content
   - For all confluence-official operations:
     a. Run `core/ops:plugin-preflight` for `atlassian@claude-plugins-official`
     b. Run `core/ops:mcp-preflight` with probe tool `mcp__atlassian__getConfluenceSpaces`
   - `doc-publish` derives Confluence **labels from the document's type** via the canonical type→labels mapping (single source: `confluence-publish` §create — e.g. `specdesign` → `[accepted, specdesign]`, `research` → `[accepted, research]`), applied natively through the `page-create`/`page-update` `labels` parameter (never `label-add`/`label-remove`). Page placement (space, parent) comes from config (`CONFLUENCE_SPACE_KEY`, `CONFLUENCE_HOMEPAGE_ID`). Callers therefore neither pass nor restate labels/space/parent — they belong to this op, not the consumer. This is the redundancy the inline restatements used to carry.
   - **Failure handling depends on the virtual op:**
     - `doc-publish` is **best-effort and never blocks** the calling workflow. If `CONFLUENCE_ENABLED` is unset/false: **skip silently** (publishing is simply not configured — no warning). If publishing is enabled but fails (plugin missing, MCP unreachable, or the page create/update errors): **emit a warning, preserve the local artifact, and continue.** This is the single conditional that the design lifecycle and publish skills used to restate inline — it lives here now.
     - `doc-pull` and `doc-diff` are explicitly user-invoked (reconcile/compare): on missing plugin **STOP with install guidance**, on unreachable MCP **STOP with connectivity error** — surfacing the failure is the point.
5. Check `DOC_BACKEND_OVERRIDE` — if set, use that backend instead of the default for the matched operation
6. If backend is `*-custom`: run `core/ops:mcp-preflight` with custom probe tool
7. Execute per the resolved primitive file's Implementation section

### Override Mechanism

Set `DOC_BACKEND_OVERRIDE` in `.claude/project-constants.md` to bypass the default backend:

- `confluence-custom` — use custom Confluence MCP server tools (requires scaffold/custom/ primitives)

When an override is set, `core/ops:mcp-preflight` validates the custom MCP server instead of checking for an official plugin.

## Core Operations

Always resolved to the local backend, regardless of `CONFLUENCE_ENABLED`:

- `doc-create` — create a new local document
- `doc-read` — read local document content
- `doc-update` — update local document content
- `doc-search` — search local documents
- `doc-list` — list local documents

## Confluence Operations

Available only when `CONFLUENCE_ENABLED=true`:

- `doc-publish` — publish local document to Confluence (creates or updates remote page)
- `doc-pull` — pull Confluence page content into local storage
- `doc-diff` — compare local document hash against current Confluence content

## Extended Operations

| Operation     | Available In        |
| ------------- | ------------------- |
| page-children | confluence-official |
| label-add     | confluence-official |
| label-remove  | confluence-official |

## Used By

- confluence-publish
- confluence-reconcile
- dev-feature
- dev-task
- quick-task
- switch-docs
- Agent: `technical-writer`
