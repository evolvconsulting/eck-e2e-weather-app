document
  .getElementById("weather-form")
  .addEventListener("submit", async (e) => {
    e.preventDefault();
    const city = document.getElementById("city-input").value.trim();
    if (!city) return;
    const btn = document.getElementById("submit-btn");
    const errorMsg = document.getElementById("error-msg");
    const results = document.getElementById("results");
    btn.disabled = true;
    errorMsg.hidden = true;
    results.hidden = true;
    try {
      const res = await fetch(`/api/weather/${encodeURIComponent(city)}`);
      if (res.ok) {
        const data = await res.json();
        document.getElementById("result-city").textContent =
          `${data.city}, ${data.country}`;
        document.getElementById("result-condition").textContent =
          data.current.condition;
        document.getElementById("result-temp").textContent =
          `Temperature: ${data.current.tempC}°C`;
        document.getElementById("result-feels").textContent =
          `Feels like: ${data.current.feelsLikeC}°C`;
        document.getElementById("result-humidity").textContent =
          `Humidity: ${data.current.humidityPct}%`;
        document.getElementById("result-wind").textContent =
          `Wind: ${data.current.windKph} kph`;
        results.hidden = false;
      } else {
        const err = await res.json();
        errorMsg.textContent = err.detail ?? err.title ?? "Unknown error";
        errorMsg.hidden = false;
      }
    } catch {
      errorMsg.textContent = "Network error — please try again";
      errorMsg.hidden = false;
    } finally {
      btn.disabled = false;
    }
  });
