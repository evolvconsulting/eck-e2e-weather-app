---
name: core/review:typecheck
description: Run type checker
version: "0.9.1"
---

# Typecheck

## Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| target | string | Yes | Target codebase: `backend` or `frontend` |

## Implementation

Backend:

```bash
cd backend/
uv run mypy .
```

Frontend:

```bash
cd frontend/
npm run typecheck
```

## Output

| Field | Type | Description |
|-------|------|-------------|
| errors | array | Type errors with file, line, and message |
| error_count | number | Total number of type errors |
| verdict | string | `PASS` (zero errors) or `FAIL` |

## Errors

| Code | Cause | Recovery |
|------|-------|----------|
| INVALID_TARGET | `target` is not `backend` or `frontend` | Halt and report invalid parameter |
| TOOL_NOT_FOUND | `mypy` or `npm run typecheck` not available | Skip with warning |
| PATH_NOT_FOUND | `backend/` or `frontend/` does not exist | Halt and report missing path |

## Used By

- quick-task
- validate
- validate-quality
