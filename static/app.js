const $ = (id) => document.getElementById(id);
const limits = window.DASHBOARD_LIMITS || {};
let chart;
let lastReadingId = null;

$("today").textContent = new Date().toLocaleDateString(undefined, {weekday:"short", month:"short", day:"numeric", year:"numeric"});

function statusFor(value, limit, unit) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "No sensor value";
  return Number(value) > Number(limit) ? `Above configured limit (${limit}${unit})` : "Within configured limit";
}

function setConnection(connected, seconds) {
  const label = connected ? "Vehicle connected" : "Vehicle offline";
  $("connectionText").textContent = label;
  $("sideConnection").textContent = connected ? "Sending sensor data" : "No recent data";
  document.querySelector(".live-dot").style.background = connected ? "#36a889" : "#d89b45";
  document.querySelector(".pulse").style.background = connected ? "#36a889" : "#d89b45";
  if (connected && seconds !== undefined) {
    $("lastUpdated").textContent = `Last report ${Math.max(0, Math.round(seconds))} seconds ago`;
  } else {
    $("lastUpdated").textContent = "No readings received recently";
  }
}

function updateReading(data) {
  if (!data) return;
  const r = data.reading;
  $("temperature").textContent = Number(r.temperature).toFixed(1);
  $("humidity").textContent = Number(r.humidity).toFixed(1);
  $("airQuality").textContent = Number(r.air_quality).toLocaleString();
  $("airUnit").textContent = r.air_quality_unit || "raw";
  $("temperatureStatus").textContent = statusFor(r.temperature, limits.temperature, "°C");
  $("humidityStatus").textContent = statusFor(r.humidity, limits.humidity, "%");
  $("airStatus").textContent = r.air_quality_label || statusFor(r.air_quality, limits.airQuality, "");
  const alerts = [];
  if (Number(r.temperature) > Number(limits.temperature)) alerts.push(`Temperature is above ${limits.temperature} °C`);
  if (Number(r.humidity) > Number(limits.humidity)) alerts.push(`Humidity is above ${limits.humidity}%`);
  if (Number(r.air_quality) > Number(limits.airQuality)) alerts.push(`Air-quality reading is above ${limits.airQuality}`);
  $("alertBanner").hidden = alerts.length === 0;
  $("alertText").textContent = alerts.join(" · ");
  setConnection(data.connected, data.seconds_since_update);
  lastReadingId = r.id;
}

function updateChart(readings) {
  const labels = readings.map(r => new Date(r.timestamp).toLocaleTimeString([], {hour:"2-digit", minute:"2-digit"}));
  const temp = readings.map(r => r.temperature);
  const humidity = readings.map(r => r.humidity);
  if (!chart) {
    chart = new Chart($("historyChart"), {
      type: "line",
      data: { labels, datasets: [
        {label:"Temperature (°C)", data:temp, borderColor:"#ed8a48", backgroundColor:"#ed8a4818", tension:.35, pointRadius:2, fill:true},
        {label:"Humidity (%)", data:humidity, borderColor:"#4e91d8", backgroundColor:"#4e91d818", tension:.35, pointRadius:2, fill:true}
      ]},
      options: {responsive:true, maintainAspectRatio:false, interaction:{mode:"index",intersect:false},
        plugins:{legend:{display:false}},
        scales:{x:{grid:{display:false},ticks:{maxTicksLimit:8,color:"#93a0b1",font:{size:9}}},
          y:{grid:{color:"#edf0f4"},ticks:{color:"#93a0b1",font:{size:9}}}}
      }
    });
  } else {
    chart.data.labels = labels;
    chart.data.datasets[0].data = temp;
    chart.data.datasets[1].data = humidity;
    chart.update("none");
  }
}

async function refresh() {
  try {
    const [latestResponse, historyResponse] = await Promise.all([
      fetch("/api/latest", {cache:"no-store"}),
      fetch("/api/readings?limit=100", {cache:"no-store"})
    ]);
    if (!latestResponse.ok || !historyResponse.ok) throw new Error("Server request failed");
    const latest = await latestResponse.json();
    const history = await historyResponse.json();
    if (latest.reading) updateReading(latest);
    else setConnection(false);
    updateChart(history.readings || []);
  } catch (err) {
    $("connectionText").textContent = "Server unavailable";
    $("sideConnection").textContent = "Cannot reach server";
    document.querySelector(".live-dot").style.background = "#d45b5b";
    document.querySelector(".pulse").style.background = "#d45b5b";
  }
}

$("reportRange").addEventListener("change", (e) => {
  $("downloadReport").href = `/api/report.csv?hours=${encodeURIComponent(e.target.value)}`;
});
refresh();
setInterval(refresh, 5000);
