# Tasks: WA-5 — Weather Lookup

**Feature:** WA-5  
**Generated:** 2026-08-14  
**Total Tasks:** 1

## Task List

| ID  | Title                               | Description                                                                                                            | Depends On | AC-IDs       | Estimate | Tracker Key |
| --- | ----------------------------------- | ---------------------------------------------------------------------------------------------------------------------- | ---------- | ------------ | -------- | ----------- |
| T-1 | Add body.type assertion to 404 test | Add `assert.equal(res.body.type, "/problems/resource-not-found")` to the 404 test case in backend/test/weather.test.js | —          | AC-03, AC-05 | 0.5h     | WA-14       |

## AC-ID Coverage

| AC-ID | Covered By                             | Status        |
| ----- | -------------------------------------- | ------------- |
| AC-01 | Already passing — no task needed       | Pass          |
| AC-02 | Already passing — no task needed       | Pass          |
| AC-03 | T-1                                    | Pending → T-1 |
| AC-04 | Already passing — no task needed       | Pass          |
| AC-05 | T-1 (all tests must pass after change) | Pass          |

## Dependencies

None — single independent task.

## Notes

WA-5 re-specifies the WA-3 implementation. The only gap is the missing `body.type` assertion in the 404 test (AC-03). No production code changes required — only a test addition.
