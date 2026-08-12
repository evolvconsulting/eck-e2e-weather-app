# Primitives

> **Status: Implemented** -- 96 primitive operations across 3 domains.

Primitives are the atomic building blocks that skills compose into workflows. Each primitive is a single, well-defined operation.

## Domain Architecture

Primitives are organized into **domains**. Each domain has a **router** that dispatches abstract operations to concrete backends based on project configuration.

```
skill says:     tracker:issue-create
router reads:   TRACKER_TYPE = JIRA  (from project-constants.md)
router resolves: tracker/jira-official/issue-create.md
agent executes: that file's Implementation section
```

### Domains

| Domain  | Router Key         | Backends                                              | Count |
| ------- | ------------------ | ----------------------------------------------------- | ----- |
| tracker | TRACKER_TYPE       | jira-official, gh-cli, linear-official, local         | 49    |
| docs    | CONFLUENCE_ENABLED | local-docs (always), confluence-official (if enabled) | 12    |
| core    | (always deployed)  | 9 namespaces                                          | 35    |

### Core Namespaces (always deployed)

| Namespace    | Count | Purpose                                         |
| ------------ | ----- | ----------------------------------------------- |
| agent        | 5     | Subagent orchestration                          |
| codebase     | 3     | Code exploration                                |
| mode         | 1     | Development mode resolution                     |
| ops          | 7     | System health checks and state                  |
| output       | 2     | Visual framework and error handling (reference) |
| planning     | 4     | Planning phase operations                       |
| review       | 5     | Code quality operations                         |
| traceability | 1     | AC-ID coverage reporting                        |
| validation   | 7     | Zero-trust enforcement                          |

## Tracker Backends

| Backend         | Type | Count | Condition                          |
| --------------- | ---- | ----- | ---------------------------------- |
| jira-official   | MCP  | 15    | `TRACKER_TYPE == JIRA`             |
| gh-cli          | CLI  | 11    | `TRACKER_TYPE == GitHub Issues`    |
| linear-official | MCP  | 9     | `TRACKER_TYPE == Linear`           |
| local           | File | 14    | `TRACKER_TYPE == local` (fallback) |

MCP backends use MCP server tools. CLI backends wrap native CLI tools via Bash. Both can coexist.

## Usage

Skills reference primitives by domain:operation format.

**Abstract** (router-dispatched): `tracker:issue-create`, `docs:doc-create`
**Concrete** (direct): `tracker/jira-official:issue-create`, `docs/local:doc-read`
**Core** (no routing): `core/ops:mcp-preflight`, `core/review:lint`

## Key Files

| File                  | Purpose                                                   |
| --------------------- | --------------------------------------------------------- |
| `_index.yaml`         | Compiled lookup with capabilities and aliases (generated) |
| `{domain}/_router.md` | Dispatch table for domain routing                         |
| `{domain}/_schema.md` | Interface contract for domain operations                  |
