---
revision: 2
date: 2026-08-14
status: approved
---

# Feature Requirements Document

## Feature: Weather Lookup — Full-Stack

**Feature ID:** WA-5
**Status:** Approved

## Problem Statement

Users need a simple web interface to look up current weather conditions by city name; the backend serves stub data so no external API dependency is required.

> **WA-5 scope note**: This feature re-specifies the implementation shipped in WA-3. All five ACs are satisfied by the live codebase. Spec work resolves the schema gap described in AC-01 below.

## Goals

1. Serve weather lookups for three cities (london, miami, tokyo) from an in-memory stub — no external API calls.
2. Return structured JSON on success; RFC 9457 `application/problem+json` on error.
3. Serve a minimal HTML frontend from the same Express process.
4. Expose a `/health` probe returning `{ "status": "ok" }`.
5. Ship a passing test suite using `node --test` + supertest.

## Solution

A full-stack Node.js application with:

- Express.js REST API backend serving weather data from an in-memory stub
- Simple HTML frontend that calls the API and displays results
- Health check endpoint for production readiness
- Node.js built-in test runner tests

## Acceptance Criteria

| ID    | Criterion                                                                                                                                                                                   | Verification | Status  |
| ----- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------ | ------- |
| AC-01 | Returns JSON with a `current` object containing `tempC`, `condition`, and `humidityPct`, plus a top-level `city` field, for GET /api/weather/:city with a valid city (london, miami, tokyo) | Unit test    | Pass    |
| AC-02 | Returns `{ "status": "ok" }` with HTTP 200 for GET /health when the server is running                                                                                                       | Unit test    | Pass    |
| AC-03 | Returns HTTP 404 as `application/problem+json` with `type === "/problems/resource-not-found"` for GET /api/weather/:city with an unknown city (ADR-001)                                     | Unit test    | Pending |
| AC-04 | Serves an HTML page with a city input field and a results display area for GET /                                                                                                            | Manual test  | Pass    |
| AC-05 | All tests pass when run with `npm test`, covering: weather API responses (current.* shape), 404 for unknown cities, and health check                                                        | Unit test    | Pass    |

> **AC-01 schema note**: The original FRD named flat fields `temperature`, `description`, `humidity`. The live codebase and all tests use a nested shape: `current.tempC`, `current.condition`, `current.humidityPct`. This is the canonical shape per DEC-01 (DISCOVERY.md).

> **AC-03 modification note**: Adds `type === "/problems/resource-not-found"` assertion to close the ADR-001 gap flagged in WA-3 review (DEC-05, DISCOVERY.md). Status reset to Pending — the `type` field assertion has not been verified against the live test suite.

## Out of Scope

- Real weather API integration (use mock/stub data only)
- CSS styling beyond basic functionality
- User authentication or authorization
- Database persistence
- Multi-day forecasts or historical data (stub includes a `forecast` array; it is not required to be surfaced in the UI)
- Weather alerts or notifications
- Additional cities beyond london, miami, tokyo
- API versioning (ADR-002: path is unversioned `/api/weather/:city`)
- Separate backend and frontend processes (ADR-003: one Express process serves both)

## AC Changelog

| Revision | AC-ID               | Change   | Reason                                                            |
| -------- | ------------------- | -------- | ----------------------------------------------------------------- |
| 2        | AC-03               | Modified | Added `type` field assertion per ADR-001 / DEC-05 (DISCOVERY.md)  |
| 2        | AC-01               | Modified | Schema corrected: flat fields → nested `current.*` shape (DEC-01) |
| 2        | AC-01..AC-05        | Modified | Converted from GWT narrative format to canonical table format     |
| 1        | AC-01 through AC-05 | Added    | Initial draft                                                     |

## Open Questions

| #   | Question                                                                                                                                                                           | Blocking | Priority | Status |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------- | -------- | ------ |
| Q-1 | Does the existing WA-3 test suite include an assertion on `body.type === "/problems/resource-not-found"` for the 404 case? If not, the develop phase must add it to satisfy AC-03. | No       | Med      | Open   |

## Revision History

| Revision | Date       | Author      | Summary                                                            |
| -------- | ---------- | ----------- | ------------------------------------------------------------------ |
| 2        | 2026-08-14 | AI-assisted | Schema fix (AC-01), type assertion (AC-03), canonical table format |
| 1        | 2026-08-14 | AI-assisted | Initial draft seeded from WA-3 implementation                      |
