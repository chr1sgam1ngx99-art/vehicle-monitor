# Vehicle Monitor Website

A cloud-ready Flask dashboard for a Raspberry Pi Pico 2 W robotic vehicle. The Pico sends JSON sensor readings over the phone's mobile hotspot to this hosted server. The website does not require the vehicle to be connected to your laptop.

## Included
- Live temperature, humidity and air-quality dashboard
- Vehicle online/offline indicator (90-second freshness window)
- Recent measurement chart
- Timestamped database records
- CSV report export
- Configurable alert thresholds
- Protected device-ingest endpoint using an API key

## Data format expected from the Pico

Send an HTTP POST to:

`https://YOUR-SERVICE.onrender.com/api/readings`

Headers:
- `Content-Type: application/json`
- `X-API-Key: YOUR_DEVICE_API_KEY`

JSON body:
```json
{
  "vehicle_id": "vehicle-1",
  "temperature": 26.4,
  "humidity": 58.2,
  "air_quality": 420,
  "air_quality_unit": "ppm",
  "air_quality_label": "Good",
  "device_time": "2026-12-06 10:30:00"
}
```

The Pico code is not included, as requested. The endpoint is ready for it to send these fields.

## Deploy to Render

1. Create a GitHub repository and upload the contents of this folder.
2. Create a Render account and choose **New + → Blueprint**.
3. Connect the GitHub repository. Render will read `render.yaml` and create the Flask web service and PostgreSQL database.
4. Wait for deployment. Open the generated `https://...onrender.com` address to view the dashboard.
5. In Render, open the web service's **Environment** settings and copy the generated `DEVICE_API_KEY`. Keep it private. This is the key the Pico must send in its `X-API-Key` header.
6. The vehicle's Pico connects to your phone's hotspot and posts readings to the public HTTPS endpoint. Your laptop does not need to be connected.

## Important
- Replace the generated device key only through the hosting provider's environment settings. Do not put it in website JavaScript or publish it.
- The default alert thresholds are 40 °C, 80% humidity and 1000 for air quality. Change `TEMP_LIMIT_C`, `HUMIDITY_LIMIT_PERCENT`, and `AIR_QUALITY_LIMIT` in Render Environment to suit your sensor and project.
- The air-quality value is displayed as received. Its interpretation depends on the sensor model and calibration; the website does not assume that a raw sensor value is a calibrated AQI or ppm value.
- `render.yaml` provisions PostgreSQL so readings persist independently of the web server process.
- A free hosting tier may put the service to sleep when idle. The first page load or first device request after inactivity may take longer. Check the hosting plan's current limits before relying on it for a live demonstration.
- Test the `/api/health` URL after deployment. It should return `{"ok":true,"service":"Vehicle Monitor API"}`.
