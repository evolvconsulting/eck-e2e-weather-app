---
name: tracker:router
description: Dispatch tracker operations to the configured backend
version: "0.9.2"
type: router
---

# Tracker Router

Routes abstract `tracker:*` operations to concrete backend primitives based on the project's `TRACKER_TYPE` setting.

## Dispatch Table

| TRACKER_TYPE  | Default Backend | Plugin Required                   | CLI Required |
| ------------- | --------------- | --------------------------------- | ------------ |
| JIRA          | jira-official   | atlassian@claude-plugins-official | —            |
| GitHub Issues | gh-cli          | —                                 | gh           |
| Linear        | linear-official | linear@claude-plugins-official    | —            |
| local         | local           | —                                 | —            |

## PR Operations (Host-Gated)

`pr-create`, `pr-view`, `pr-list`, and `pr-comment` are VCS-host operations, not tracker operations — only the `gh-cli` backend implements them. They dispatch on the **repo host**, never on `TRACKER_TYPE` or `TRACKER_BACKEND_OVERRIDE`:

1. Determine the host: `git remote get-url origin` — GitHub-hosted when the URL's host is `github.com`
2. GitHub-hosted → resolve to `gh-cli/{operation}.md` (verify `gh auth status` first, per the gh-cli rule)
3. Not GitHub-hosted, or no `origin` remote → STOP with:

   ```
   PR operations require a GitHub-hosted repository.
   origin is not GitHub, and tracker backend 'GitHub Issues' has no PR capability.
   ```

> PR/repo/release/workflow functionality is VCS-host capability, not tracker capability; the full host-resolved carve-out is deferred to the v0.9 compiler ADR. This guard closes the phantom-dispatch path — previously a JIRA/Linear/local project invoking `tracker:pr-view` resolved to a file that does not exist.

## Resolution Protocol

1. If the operation is `pr-*`: resolve via **PR Operations (Host-Gated)** above — the dispatch table and overrides do not apply
2. Read `TRACKER_TYPE` from `.claude/project-constants.md`
3. Check `TRACKER_BACKEND_OVERRIDE` — if set, use that backend instead of default
4. Match backend from Dispatch Table (or override)
5. If backend is `*-official`:
   a. Run `core/ops:plugin-preflight` for the required plugin
   b. If plugin missing: STOP with install guidance
   c. Run `core/ops:mcp-preflight` with the plugin's probe tool
   d. If MCP unreachable: STOP with connectivity error
6. If backend is `gh-cli`: verify `gh auth status`
7. If backend is `local`: proceed directly
8. If backend is `*-custom`: run `core/ops:mcp-preflight` with custom probe tool
9. Resolve primitive at `{backend}/{operation}.md`
10. Execute per that file's Implementation section

### GitHub Issues Fallback

GitHub Issues uses `gh-cli` exclusively — no MCP plugin dependency. The `github@claude-plugins-official` plugin is NOT required. If `gh auth status` fails, STOP with:

```
GitHub CLI is not authenticated.
Run: gh auth login
```

### Override Mechanism

Set `TRACKER_BACKEND_OVERRIDE` in `.claude/project-constants.md` to bypass the default backend:

- `jira-custom` — use custom JIRA MCP server tools (requires scaffold/custom/ primitives)
- `github-custom` — use custom GitHub MCP server tools
- `linear-custom` — use custom Linear MCP server tools

When an override is set, `core/ops:mcp-preflight` validates the custom MCP server instead of checking for an official plugin.

## Core Operations

All **default** backends — `jira-official`, `gh-cli`, `linear-official`, `local` — implement these core operations:

- `issue-create` - Create a new issue
- `issue-read` - Read issue details
- `issue-update` - Update issue fields
- `issue-search` - Search/query issues
- `issue-transition` - Change issue status
- `comment-add` - Add a comment to an issue

> **Backend notes:**
>
> - `gh-cli`: GitHub issues have only `open`/`closed` states, so `issue-transition` maps terminal statuses to close and the rest to reopen; apply a status label via `issue-update` for finer-grained workflow status.

## Extended Operations

Not all backends support these. Check the backend directory for availability.

| Operation      | Available In         |
| -------------- | -------------------- |
| issue-close    | gh-cli, local        |
| issue-list     | local                |
| issue-view     | gh-cli               |
| issue-link     | jira-official        |
| pr-create      | gh-cli (host-gated)  |
| pr-view        | gh-cli (host-gated)  |
| pr-list        | gh-cli (host-gated)  |
| pr-comment     | gh-cli (host-gated)  |
| epic-create    | jira-official, local |
| epic-read      | jira-official, local |
| epic-list      | local                |
| sprint-read    | jira-official, local |
| sprint-manage  | jira-official        |
| cycle-read     | linear-official      |
| project-create | linear-official      |
| project-read   | linear-official      |
| label-add      | local                |
| comment-read   | jira-official, local |
| attachment-add | jira-official        |
| board-read     | jira-official        |
| field-read     | jira-official        |

## Used By

- deploy-status
- deploy-tracker
- dev-feature
- dev-plan
- dev-sprint
- dev-task
- dev-test
- develop-review
- git-status
- pr-merge
- pr-review
- project-status
- quick-task
- start-project
- switch-tracker
- validate-approval
- validate-merge
- validate-review
