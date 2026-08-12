import { Router } from "express";
import { weatherData } from "../data/weatherStub.js";

const router = Router();
const CITY_RE = /^[a-zA-Z\s'-]{1,64}$/;

router.get("/api/weather/:city", (req, res, next) => {
  const raw = req.params.city;
  if (!CITY_RE.test(raw)) {
    const err = Object.assign(new Error("Invalid city name"), { status: 400 });
    return next(err);
  }
  const city = raw.trim().toLowerCase();
  const record = weatherData.get(city);
  if (!record) {
    const err = Object.assign(new Error(`No weather data for city: '${raw}'`), {
      status: 404,
      instance: req.path,
    });
    return next(err);
  }
  res.json(record);
});

export default router;
