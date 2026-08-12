export const weatherData = Object.freeze(
  new Map([
    [
      "london",
      {
        city: "London",
        country: "GB",
        observedAt: "2026-08-12T10:00:00Z",
        current: {
          tempC: 18,
          feelsLikeC: 16,
          humidityPct: 72,
          windKph: 15,
          condition: "Partly cloudy",
        },
        forecast: [
          { date: "2026-08-13", highC: 20, lowC: 14, condition: "Sunny" },
          { date: "2026-08-14", highC: 17, lowC: 12, condition: "Rainy" },
          { date: "2026-08-15", highC: 19, lowC: 13, condition: "Cloudy" },
        ],
      },
    ],
    [
      "miami",
      {
        city: "Miami",
        country: "US",
        observedAt: "2026-08-12T14:00:00Z",
        current: {
          tempC: 31,
          feelsLikeC: 36,
          humidityPct: 85,
          windKph: 20,
          condition: "Sunny",
        },
        forecast: [
          {
            date: "2026-08-13",
            highC: 33,
            lowC: 27,
            condition: "Partly cloudy",
          },
          {
            date: "2026-08-14",
            highC: 30,
            lowC: 26,
            condition: "Thunderstorms",
          },
          { date: "2026-08-15", highC: 32, lowC: 27, condition: "Sunny" },
        ],
      },
    ],
    [
      "tokyo",
      {
        city: "Tokyo",
        country: "JP",
        observedAt: "2026-08-12T19:00:00Z",
        current: {
          tempC: 28,
          feelsLikeC: 32,
          humidityPct: 78,
          windKph: 12,
          condition: "Humid and cloudy",
        },
        forecast: [
          { date: "2026-08-13", highC: 30, lowC: 24, condition: "Cloudy" },
          { date: "2026-08-14", highC: 27, lowC: 23, condition: "Rainy" },
          {
            date: "2026-08-15",
            highC: 29,
            lowC: 24,
            condition: "Partly cloudy",
          },
        ],
      },
    ],
  ]),
);
