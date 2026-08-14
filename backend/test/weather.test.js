import { test, describe } from "node:test";
import assert from "node:assert/strict";
import request from "supertest";
import app from "../src/app.js";

describe("Health endpoint", () => {
  test("GET /health returns 200 ok", async () => {
    // Arrange + Act
    const res = await request(app).get("/health");

    // Assert
    assert.equal(res.status, 200);
    assert.deepEqual(res.body, { status: "ok" });
  });
});

describe("Weather endpoint", () => {
  test("GET /api/weather/london returns 200 with correct shape", async () => {
    // Arrange + Act
    const res = await request(app).get("/api/weather/london");

    // Assert
    assert.equal(res.status, 200);
    assert.equal(res.body.city, "London");
    assert.ok(res.body.current, "current object present");
    assert.equal(res.body.forecast.length, 3);
  });

  test("GET /api/weather/London (mixed case) returns 200", async () => {
    // Arrange + Act
    const res = await request(app).get("/api/weather/London");

    // Assert
    assert.equal(res.status, 200);
  });

  test("GET /api/weather/miami returns 200 with city Miami", async () => {
    // Arrange + Act
    const res = await request(app).get("/api/weather/miami");

    // Assert
    assert.equal(res.status, 200);
    assert.equal(res.body.city, "Miami");
  });

  test("GET /api/weather/tokyo returns 200 with city Tokyo", async () => {
    // Arrange + Act
    const res = await request(app).get("/api/weather/tokyo");

    // Assert
    assert.equal(res.status, 200);
    assert.equal(res.body.city, "Tokyo");
  });

  test("GET /api/weather/atlantis returns 404 problem+json", async () => {
    // Arrange + Act
    const res = await request(app).get("/api/weather/atlantis");

    // Assert
    assert.equal(res.status, 404);
    assert.ok(
      res.headers["content-type"].includes("application/problem+json"),
      "content-type must include application/problem+json",
    );
    assert.equal(res.body.status, 404);
    assert.equal(res.body.type, "/problems/resource-not-found");
    assert.ok(res.body.detail, "detail is non-empty");
  });
});
