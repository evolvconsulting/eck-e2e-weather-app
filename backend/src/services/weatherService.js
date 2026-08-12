import { weatherData } from "../data/weatherStub.js";

export function getWeather(city) {
  return weatherData.get(city) ?? null;
}
