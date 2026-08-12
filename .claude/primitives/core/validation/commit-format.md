---
name: core/validation:commit-format
description: Validate commit message format
version: "0.9.2"
---

# Commit Format

## Parameters

| Parameter | Type   | Required | Description                |
| --------- | ------ | -------- | -------------------------- |
| message   | string | Yes      | Commit message to validate |

## Implementation

Canonical message format (N is the tracker issue number):

```
type(WA-N): subject

body — briefly explain why, not what

Refs: WA-N
```

Rules:

- The issue ID is the commit scope. When no issue applies, `type: subject` with no `Refs:` footer is acceptable.
- The `Refs: WA-N` footer is retained for traceability even though the ID also appears in the scope.
- Auto-close footers (e.g. `Closes #N`) are tracker-specific; the consuming skill decides when to add them.

Standard types:

| Type       | When                                 |
| ---------- | ------------------------------------ |
| `feat`     | New feature or capability            |
| `fix`      | Bug fix                              |
| `refactor` | Code restructure, no behavior change |
| `docs`     | Documentation only                   |
| `test`     | Test additions or fixes              |
| `chore`    | Build, CI, or tooling changes        |

Additional conventional-commit types (`style`, `perf`, `ci`, `build`) are acceptable where the project uses them.

## Output

| Field   | Type    | Description                                                |
| ------- | ------- | ---------------------------------------------------------- |
| valid   | boolean | True if commit message matches the required format         |
| message | string  | The commit message that was checked                        |
| reason  | string  | Why validation failed (only present when `valid` is false) |

## Errors

| Code                | Cause                                                        | Recovery                                         |
| ------------------- | ------------------------------------------------------------ | ------------------------------------------------ |
| INVALID_HEADER      | First line does not match `type(WA-N): subject`   | Display required format and halt                 |
| MISSING_REFS        | Commit message references an issue but has no `Refs:` footer | Display required format and halt                 |
| INVALID_REFS_FORMAT | `Refs:` footer does not match the `WA-N` pattern  | Display expected pattern and halt                |
| MISSING_PROJECT_KEY | `WA` not set in `project-constants.md`            | Halt and request project constants be configured |

## Used By

- deploy-release
- dev-feature
- dev-feature-tdd
- dev-sprint
- dev-task
- git
- quick-task
