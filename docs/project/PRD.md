# Product Requirements Document — Weather App

**Status**: accepted
**Version**: 1.0
**Date**: 2026-08-12

---

## Overview

A full-stack weather app: Express.js REST API serving in-memory stub data, with a plain HTML/CSS/JS frontend served as static files from the same Express process.

## Tech Stack

| Layer    | Technology                           |
| -------- | ------------------------------------ |
| Runtime  | Node.js 22                           |
| Backend  | Express.js (monolith)                |
| Frontend | Plain HTML / CSS / JS (no framework) |
| Database | None — in-memory stub data           |
| Tests    | Node.js built-in test runner         |

## Architecture

Single Express process:

- `GET /api/v1/weather/:city` — returns current conditions + 3-day forecast
- `GET /` — serves `frontend/index.html`
- Static files served from `frontend/`

All routes on one origin (`localhost:3000`). No CORS needed.

## API Contract

**`GET /api/v1/weather/:city`**

Response (200):

```json
{
  "city": "London",
  "country": "GB",
  "observedAt": "2026-08-12T10:00:00Z",
  "current": {
    "tempC": 18,
    "feelsLikeC": 16,
    "humidityPct": 72,
    "windKph": 15,
    "condition": "Partly cloudy"
  },
  "forecast": [
    { "date": "2026-08-13", "highC": 20, "lowC": 14, "condition": "Sunny" },
    { "date": "2026-08-14", "highC": 17, "lowC": 12, "condition": "Rainy" },
    { "date": "2026-08-15", "highC": 19, "lowC": 13, "condition": "Cloudy" }
  ]
}
```

Error (404) for unknown city — `application/problem+json`:

```json
{
  "type": "/problems/resource-not-found",
  "title": "City not found",
  "status": 404,
  "detail": "No weather data for city: 'xyz'",
  "instance": "/api/v1/weather/xyz"
}
```

## Directory Structure

```
backend/
  src/
    app.js            # Express app (no listen)
    server.js         # Reads PORT, calls app.listen
    routes/weather.js
    services/weatherService.js
    data/weatherStub.js
    middleware/errorHandler.js
  test/
frontend/
  index.html
  styles.css
  app.js
```

## Quality Gates

| Gate  | Command        |
| ----- | -------------- |
| Tests | `node --test`  |
| Lint  | `npm run lint` |
| Types | N/A            |

## Non-Functional Requirements

- Port: `3000` (overridable via `process.env.PORT`)
- p95 response time < 200ms (in-memory, easily met)
- Error responses use `application/problem+json` (RFC 9457)
- API versioned at `/api/v1`
