---
name: tracker/gh-cli:pr-comment
description: Add a comment to a GitHub pull request
version: "0.9.2"
---

# PR Comment (GitHub)

gh-cli implementation of the abstract `tracker:pr-comment` operation. Like `pr-create`/`pr-view`/`pr-list`, this is a **VCS-host operation, not a tracker operation** (see the PR Operations section of `tracker:router`) — it dispatches on the repo host, never on `TRACKER_TYPE`. Adds a comment to a GitHub pull request.

## Parameters

| Parameter | Type   | Required | Description                                |
| --------- | ------ | -------- | ------------------------------------------ |
| number    | string | No       | PR number (default: PR for current branch) |
| body      | string | Yes      | Comment body (markdown)                    |

## Implementation

```bash
gh pr comment {number} --body "{body}"
```

Prefer `--body-file` (or `-F -` with the body piped in) over `--body` for multi-line synthesis reports — it avoids shell-quoting corruption of the markdown table/list content.

## Output

| Field       | Type   | Description                |
| ----------- | ------ | -------------------------- |
| comment_url | string | URL of the created comment |

## Errors

| Code         | Cause                         | Recovery             |
| ------------ | ----------------------------- | -------------------- |
| PR_NOT_FOUND | PR number does not exist      | Verify PR number     |
| AUTH_FAILED  | Not authenticated with gh CLI | Run `gh auth login`  |
| EMPTY_BODY   | Comment body is empty         | Provide comment text |

## Used By

- pr-review
- pr-merge
