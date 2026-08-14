# Research: WA-5 — Weather Lookup (Full-Stack)

**Date:** 2026-08-14
**Feature:** WA-5
**Researcher:** spec-research

---

## Domain

A city-name weather lookup over a stub data store. No external API calls. The interaction model is: user types a city → frontend fetches `/api/weather/:city` → Express looks up a frozen Map → returns JSON or RFC 9457 problem+json.

Key domain constraints from the FRD:

- Three known cities: london, miami, tokyo (case-insensitive)
- Response shape per AC-01: `city`, `temperature`, `description`, `humidity`
- 404 on unknown cities; 200 with JSON on known cities
- Health probe at `/health` returning `{ "status": "ok" }`

---

## Prior Art

### WA-3 (identical feature, fully shipped)

WA-3 has the same FRD text and the same 5 ACs. It passed develop review (verdict: PASS, 2026-08-12). Its implementation is the current codebase.

| File                                     | Role                                                        |
| ---------------------------------------- | ----------------------------------------------------------- |
| `backend/src/app.js`                     | Express app; serves static `frontend/` and mounts routers   |
| `backend/src/routes/weather.js`          | `GET /api/weather/:city` with `CITY_RE` input guard         |
| `backend/src/routes/health.js`           | `GET /health` → `{ status: "ok" }`                          |
| `backend/src/middleware/errorHandler.js` | RFC 9457 `application/problem+json` for 400 and 404         |
| `backend/src/data/weatherStub.js`        | Frozen Map; keys: london, miami, tokyo                      |
| `frontend/index.html`                    | Input `#city-input`, results `#results`, error `#error-msg` |
| `frontend/app.js`                        | `fetch` on form submit; renders `current.*` fields          |
| `backend/test/weather.test.js`           | 6 supertest tests; all pass                                 |

ADRs established by WA-3 and still in force:

- **ADR-001**: RFC 9457 `application/problem+json` for all errors
- **ADR-002**: API path `/api/weather/:city` (unversioned)
- **ADR-003**: One Express process serves API + static
- **ADR-004**: ESM (`"type": "module"`) throughout

### Schema gap between FRD and implementation

AC-01 names flat fields `temperature`, `description`, and `humidity`. The live stub delivers a nested structure:

```
current.tempC        // not "temperature"
current.condition    // not "description"
current.humidityPct  // not "humidity"
```

The frontend (`app.js`) and tests both use the nested schema. The WA-3 develop review passed against the nested schema. WA-5 spec work must resolve whether AC-01 should be updated to match the live schema, or whether the live schema must be changed to match AC-01.

---

## Feasibility

All five ACs are already satisfied by the live codebase. WA-5 is a re-specification of shipped work.

| AC                         | Status in codebase                                           |
| -------------------------- | ------------------------------------------------------------ |
| AC-01 Weather API endpoint | Implemented; schema differs from FRD wording (see gap above) |
| AC-02 Health check         | Implemented; exact match                                     |
| AC-03 Error handling       | Implemented; RFC 9457 404 response                           |
| AC-04 HTML frontend        | Implemented; `#city-input` + `#results` present              |
| AC-05 Test suite passes    | Implemented; 6 tests, all pass                               |

Risk: low. No new infrastructure is needed. The only open question is the schema alignment.

---

## Codebase Context

- **Runtime**: Node.js 22, ESM, Express 4.x
- **Test runner**: `node --test` (built-in) + supertest
- **Lint**: ESLint 9 flat config
- **No database**: stub data is a frozen in-memory Map
- **Frontend**: vanilla HTML + JS, no build step; served as static files by Express
- **Port**: `process.env.PORT || 3000`
- **Input validation**: city names validated with `/^[a-zA-Z\s'-]{1,64}$/`; invalid input returns 400

The `weatherStub.js` Map is richer than AC-01 requires: each record includes `country`, `observedAt`, a `current` object (tempC, feelsLikeC, humidityPct, windKph, condition), and a 3-day `forecast` array. This richer shape is what the frontend renders and what WA-3 tests assert.

---

## Open Questions for Spec

1. **Schema alignment**: Should AC-01 be updated to use the implemented nested schema (`current.tempC`, `current.condition`, `current.humidityPct`) rather than flat `temperature` / `description` / `humidity`?
2. **Scope delta**: WA-3 shipped AC-06 (frontend fetch on submit) and AC-07 (RFC 9457 error display). WA-5's FRD omits these. Should they be added for completeness, or are they out of scope?
3. **City coverage**: The FRD lists three cities. The stub already covers them. No expansion is needed unless new cities are in scope.
