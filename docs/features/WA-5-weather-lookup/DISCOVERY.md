# Discovery: WA-5 — Weather Lookup (Full-Stack)

**Date:** 2026-08-14
**Feature:** WA-5
**Author:** spec-discovery

---

## Summary

All five ACs are satisfied by the live codebase (WA-3 shipped). Discovery focuses on implicit behaviors and gaps between the FRD and the actual implementation. Three open questions from RESEARCH.md are resolved below.

---

## Requirements Discovered

These are implemented behaviors not captured by the five FRD acceptance criteria.

| #     | Requirement                                                                                                                                             | Source                            |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------- |
| RD-01 | `GET /api/weather/:city` returns 400 (RFC 9457 `application/problem+json`) when the city name fails `/^[a-zA-Z\s'-]{1,64}$/`                            | `routes/weather.js` L5–11         |
| RD-02 | Full response shape includes `country`, `observedAt`, `current.feelsLikeC`, `current.windKph`, and a 3-item `forecast` array — beyond the AC-01 minimum | `weatherStub.js`                  |
| RD-03 | Frontend renders six current-weather fields: `condition`, `tempC`, `feelsLikeC`, `humidityPct`, `windKph`, and `city + country` (display name)          | `frontend/app.js` L17–28          |
| RD-04 | Frontend disables the submit button during the in-flight fetch; re-enables it in `finally`                                                              | `frontend/app.js` L11, L39        |
| RD-05 | Frontend catches network errors (`catch` block) and shows "Network error — please try again"                                                            | `frontend/app.js` L35–38          |
| RD-06 | Frontend displays RFC 9457 `detail` field for non-2xx responses (falls back to `title`, then "Unknown error")                                           | `frontend/app.js` L32             |
| RD-07 | A `notFound` catch-all middleware returns 404 `application/problem+json` for any unmatched route — not just `/api/weather/:city`                        | `middleware/errorHandler.js` L1–6 |
| RD-08 | Server port is configurable via `process.env.PORT`; defaults to 3000                                                                                    | `backend/src/server.js`           |
| RD-09 | `x-powered-by` response header is suppressed (`app.disable("x-powered-by")`)                                                                            | `backend/src/app.js` L7           |

---

## Decisions Made

| #      | Question                                                                                               | Decision                                                                                                                  | Rationale                                                                                                                                                                                                                                          |
| ------ | ------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| DEC-01 | Schema: flat `temperature/description/humidity` vs nested `current.tempC/condition/humidityPct`        | **Nested schema is canonical.** AC-01 is updated in FRD to match.                                                         | Frontend, tests, and stub all use nested shape; WA-3 develop review passed against it. Changing the live shape would break existing tests and the frontend.                                                                                        |
| DEC-02 | Should AC-06 (frontend fetch on submit) and AC-07 (RFC 9457 error display) from WA-3 be added to WA-5? | **No. Capture as RD-03 and RD-06 in discovery; do not promote to AC.**                                                    | WA-5 ACs are scoped to describe observable contracts testable via supertest. Frontend behavior is covered by AC-04 (HTML page served) and verified by manual inspection. Adding new ACs would require retrofitting tests for already-shipped code. |
| DEC-03 | Should the 400 validation path (RD-01) be a separate AC?                                               | **No. Treat as implementation detail, not a new AC.**                                                                     | The 400 path is a defensive guard on an inner-system boundary. Its behavior is implicitly required by AC-03 (error handling) and ADR-001. A targeted test assertion in AC-05 is sufficient.                                                        |
| DEC-04 | Should `forecast` rendering be in scope for the frontend?                                              | **No. `forecast` is out of scope for UI display.**                                                                        | FRD explicitly excludes "Multi-day forecasts" from scope. The stub includes the array for data completeness; the frontend ignores it. Tests asserting `forecast.length === 3` verify stub shape, not a UI requirement.                             |
| DEC-05 | Is the missing `body.type` assertion in the 404 test (WA-3 review warning) a gap WA-5 must close?      | **Yes, as a spec note. The spec should assert `type === "/problems/resource-not-found"` in AC-03 verification criteria.** | ADR-001 requires the full RFC 9457 shape. The `type` field is normative in RFC 9457. The WA-3 review flagged this as a warning-level gap; WA-5 spec is the right place to close it.                                                                |

---

## Assumptions Recorded

| #      | Assumption                                                                                                                                                                                                   | Confidence | Impact if wrong                                                      |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------- | -------------------------------------------------------------------- |
| ASM-01 | Stub data is a static snapshot. `observedAt` timestamps are hardcoded strings; no live data generation is needed or expected.                                                                                | High       | Low — scope note in FRD explicitly limits to stub                    |
| ASM-02 | `express.static("frontend")` resolves relative to the process working directory, which is always the project root.                                                                                           | High       | Low — all launch paths (`npm start`, tests) set cwd to project root  |
| ASM-03 | The `forecast` array in the stub is implementation-complete: exactly 3 items per city, no gaps. Tests that assert `forecast.length === 3` will remain stable.                                                | High       | Low — Map is frozen; no mutation path exists                         |
| ASM-04 | City name lookup is always lowercase-normalized. Mixed-case input (e.g., `London`, `TOKYO`) resolves correctly because `raw.trim().toLowerCase()` is applied before the Map lookup.                          | High       | Low — confirmed by mixed-case test (`GET /api/weather/London` → 200) |
| ASM-05 | No concurrent access or state mutation is possible against the stub. The frozen Map is module-level; each supertest call reads the same immutable data. Test isolation is guaranteed without setup/teardown. | High       | Low — `Object.freeze(new Map(...))` prevents mutation                |
