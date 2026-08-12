---
feature: WA-3
date: 2026-08-12
reviewer: develop-review
verdict: PASS
---

# Develop Review: WA-3

## Verdict: PASS

All acceptance criteria are met, all four ADRs are satisfied, no security vulnerabilities found, and no blocking issues identified.

## AC Coverage

| ID    | Addressed | Evidence                                                                                                                 |
| ----- | --------- | ------------------------------------------------------------------------------------------------------------------------ |
| AC-01 | Yes       | `weather.js` looks up `weatherData` Map; tests for london/miami/tokyo and mixed-case London all pass 200 + correct shape |
| AC-02 | Yes       | `health.js` returns `res.json({ status: "ok" })`; test asserts 200 + deepEqual body                                      |
| AC-03 | Yes       | `weather.js` calls `next(err)` with `status: 404`; `errorHandler` emits `application/problem+json` with RFC 9457 fields  |
| AC-04 | Yes       | `index.html` has `<input id="city-input">` and `<div id="results">`; `express.static("frontend")` serves it              |
| AC-05 | Yes       | 6/6 tests passing, `npm test` exits 0                                                                                    |
| AC-06 | Yes       | `frontend/app.js` calls `e.preventDefault()` then `fetch(/api/weather/${encodeURIComponent(city)})`                      |
| AC-07 | Yes       | `errorMsg.textContent = err.detail ?? err.title ?? "Unknown error"` reads RFC 9457 `detail` field                        |

## ADR Compliance

| ADR     | Decision                                           | Compliant | Evidence                                                                                                           |
| ------- | -------------------------------------------------- | --------- | ------------------------------------------------------------------------------------------------------------------ |
| ADR-001 | RFC 9457 `application/problem+json` for all errors | Yes       | `errorHandler.js` sets `res.type("application/problem+json")` with `type`, `title`, `status`, `detail`, `instance` |
| ADR-002 | API path `/api/weather/:city` (unversioned)        | Yes       | Route declared as `/api/weather/:city`; frontend fetches same path                                                 |
| ADR-003 | One Express process serves API + static            | Yes       | `app.js` registers `express.static("frontend")` and both routers on the same app                                   |
| ADR-004 | ESM throughout                                     | Yes       | `"type": "module"` in `package.json`; all files use `import`/`export`                                              |

## Issues

- **warning** — `backend/test/weather.test.js`: the 404 test does not assert `body.type === "/problems/resource-not-found"`. Field is present in the implementation; adding this assertion would close the spec-to-test gap.
- **note** — `errorHandler.js` `typeMap` uses `"City not found"` as the title for all 404s (including unmatched routes from `notFound`). Cosmetic; does not affect the weather lookup path.
- **note** — `globals` resolves as a transitive dependency of `eslint` but is not declared explicitly in `devDependencies`. Consider pinning it to avoid a future resolution failure.

## Summary

Implementation satisfies all 7 acceptance criteria and is fully compliant with ADRs 001–004. One warning-level gap: the 404 test is missing a `body.type` assertion.
