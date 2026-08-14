# Research: Weather Lookup — WA-5

**Date:** 2026-08-14
**Requested by:** design-research
**Dimensions:** Feasibility, Ecosystem, Implementation, Comparison

## Executive Summary

The WA-3 production code already satisfies AC-03 at runtime: `errorHandler.js` emits `type: "/problems/resource-not-found"` with `Content-Type: application/problem+json` for all 404 responses. The sole gap is a missing test assertion — `assert.equal(res.body.type, "/problems/resource-not-found")` — in the existing 404 test case. No production code changes are required.

## Findings by Dimension

### Feasibility

The route handler (`backend/src/routes/weather.js`) creates a 404 error with `status` and `instance` when a city is not found, then delegates to `next(err)`. The `errorHandler` middleware maps status 404 to `type: "/problems/resource-not-found"` and `title: "City not found"` via a `typeMap` lookup. It sets `Content-Type: application/problem+json` and returns all five RFC 9457 fields.

The 404 test (`backend/test/weather.test.js`, lines 55–67) asserts status code, content-type header, `body.status`, and `body.detail` — but does NOT assert `body.type`. This is the exact gap flagged as AC-03 (status: Pending) and Open Question Q-1 in the FRD.

**Effort:** One line added to the test suite. No production changes needed.

### Ecosystem

The implementation is hand-rolled (no third-party problem+json library). The sole HTTP dependency is `express@^4.21.2`. The middleware already follows RFC 9457 §3.1 by using URI reference slugs for `type` values (`/problems/resource-not-found`, `/problems/bad-request`, `/problems/internal-error`).

Two ecosystem gaps exist but are out of WA-5 scope:

- The `about:blank` fallback required by RFC 9457 §4.2.1 and the project's core standards is not implemented; unmapped status codes fall back to `/problems/internal-error`.
- Extension fields `request_id` and `timestamp` required by the org error contract are absent.

### Implementation

The test suite uses `node:assert/strict` with `assert.equal(actual, expected)` for exact field equality. The pattern for the missing assertion is:

```js
assert.equal(res.body.type, "/problems/resource-not-found");
```

This follows the same pattern as the existing `assert.equal(res.body.status, 404)` on the line above. No imports, helpers, or infrastructure changes are needed.

### Comparison

| Field           | Current response                                      | AC-03 target                   | Delta              |
| --------------- | ----------------------------------------------------- | ------------------------------ | ------------------ |
| HTTP status     | 404                                                   | 404                            | none               |
| Content-Type    | `application/problem+json`                            | `application/problem+json`     | none               |
| `body.type`     | `/problems/resource-not-found` (emitted but untested) | `/problems/resource-not-found` | add test assertion |
| `body.title`    | `"City not found"`                                    | not specified                  | none               |
| `body.status`   | `404`                                                 | not specified                  | none               |
| `body.detail`   | city-specific message                                 | not specified                  | none               |
| `body.instance` | request path                                          | not specified                  | none               |

Other error cases and their current compliance:

| Case                | Shape                                                           | Compliant              | Test coverage                      |
| ------------------- | --------------------------------------------------------------- | ---------------------- | ---------------------------------- |
| 400 invalid city    | `type: /problems/bad-request`                                   | yes                    | none                               |
| 404 unknown city    | `type: /problems/resource-not-found`                            | yes (untested)         | partial (missing `type` assertion) |
| 404 unmatched route | `type: /problems/resource-not-found`, `title: "City not found"` | semantically imprecise | none                               |
| 500 unexpected      | `type: /problems/internal-error`                                | yes                    | none                               |

## Risk Flags

| Risk                                                        | Severity | Mitigation                                         |
| ----------------------------------------------------------- | -------- | -------------------------------------------------- |
| `typeMap` string changes silently break the `type` contract | Low      | The new test assertion will catch any future drift |
| `about:blank` fallback absent for unmapped codes            | Low      | Out of WA-5 scope; track as separate issue         |
| Route-level 404 uses misleading `title: "City not found"`   | Low      | Out of WA-5 scope; no AC specifies title content   |

## Heuristic Warnings

Heuristic pipeline not available (no active guidance found).

## Recommended Approach

**Add one test assertion to close AC-03.** Insert `assert.equal(res.body.type, "/problems/resource-not-found")` after the existing `assert.equal(res.body.status, 404)` line in `backend/test/weather.test.js`. The production code is already correct; the test is the only gap. This is the minimal, zero-risk change that satisfies the AC.

The secondary findings (`about:blank` fallback, missing `request_id`/`timestamp` fields) are real standards gaps but are out of WA-5 scope. They should be tracked as separate backlog items.
