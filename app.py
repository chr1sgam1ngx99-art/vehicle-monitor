import os
import csv
import io
from datetime import datetime, timezone, timedelta

from flask import Flask, jsonify, render_template, request, Response
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import desc

app = Flask(__name__)

database_url = os.environ.get("DATABASE_URL", "sqlite:///vehicle_monitor.db")
if database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql://", 1)

app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

DEVICE_API_KEY = os.environ.get("DEVICE_API_KEY", "change-this-device-key")
TEMP_LIMIT = float(os.environ.get("TEMP_LIMIT_C", "40"))
HUMIDITY_LIMIT = float(os.environ.get("HUMIDITY_LIMIT_PERCENT", "80"))
AIR_QUALITY_LIMIT = float(os.environ.get("AIR_QUALITY_LIMIT", "1000"))

class Reading(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    received_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    device_time = db.Column(db.String(64))
    temperature = db.Column(db.Float)
    humidity = db.Column(db.Float)
    air_quality = db.Column(db.Float)
    air_quality_unit = db.Column(db.String(24), default="raw")
    air_quality_label = db.Column(db.String(40))
    vehicle_id = db.Column(db.String(80), default="vehicle-1")

with app.app_context():
    db.create_all()

def utc_now():
    return datetime.now(timezone.utc)

def serialize_reading(r):
    return {
        "id": r.id,
        "timestamp": r.received_at.isoformat(),
        "device_time": r.device_time,
        "temperature": r.temperature,
        "humidity": r.humidity,
        "air_quality": r.air_quality,
        "air_quality_unit": r.air_quality_unit,
        "air_quality_label": r.air_quality_label,
        "vehicle_id": r.vehicle_id,
    }

def device_authorized():
    supplied = request.headers.get("X-API-Key", "")
    return bool(DEVICE_API_KEY) and supplied == DEVICE_API_KEY

@app.get("/")
def dashboard():
    return render_template(
        "index.html",
        temp_limit=TEMP_LIMIT,
        humidity_limit=HUMIDITY_LIMIT,
        air_limit=AIR_QUALITY_LIMIT,
    )

@app.get("/api/health")
def health():
    return jsonify({"ok": True, "service": "Vehicle Monitor API"})

@app.post("/api/readings")
def receive_reading():
    if not device_authorized():
        return jsonify({"ok": False, "error": "Unauthorized device"}), 401

    data = request.get_json(silent=True) or {}
    try:
        temperature = float(data["temperature"])
        humidity = float(data["humidity"])
        air_quality = float(data["air_quality"])
    except (KeyError, TypeError, ValueError):
        return jsonify({
            "ok": False,
            "error": "Send numeric temperature, humidity, and air_quality fields."
        }), 400

    if not (-50 <= temperature <= 150):
        return jsonify({"ok": False, "error": "Temperature is outside accepted range."}), 400
    if not (0 <= humidity <= 100):
        return jsonify({"ok": False, "error": "Humidity must be between 0 and 100."}), 400

    reading = Reading(
        received_at=utc_now(),
        device_time=str(data.get("device_time", ""))[:64],
        temperature=temperature,
        humidity=humidity,
        air_quality=air_quality,
        air_quality_unit=str(data.get("air_quality_unit", "raw"))[:24],
        air_quality_label=str(data.get("air_quality_label", ""))[:40],
        vehicle_id=str(data.get("vehicle_id", "vehicle-1"))[:80],
    )
    db.session.add(reading)
    db.session.commit()
    return jsonify({"ok": True, "message": "Reading saved", "reading_id": reading.id}), 201

@app.get("/api/readings")
def readings():
    try:
        limit = min(max(int(request.args.get("limit", 100)), 1), 1000)
    except ValueError:
        limit = 100
    rows = Reading.query.order_by(desc(Reading.received_at)).limit(limit).all()
    return jsonify({"ok": True, "readings": [serialize_reading(r) for r in reversed(rows)]})

@app.get("/api/latest")
def latest():
    r = Reading.query.order_by(desc(Reading.received_at)).first()
    if not r:
        return jsonify({"ok": True, "connected": False, "reading": None})
    age = (utc_now() - r.received_at).total_seconds()
    return jsonify({
        "ok": True,
        "connected": age <= 90,
        "seconds_since_update": round(age, 1),
        "reading": serialize_reading(r),
        "limits": {
            "temperature": TEMP_LIMIT,
            "humidity": HUMIDITY_LIMIT,
            "air_quality": AIR_QUALITY_LIMIT,
        }
    })

@app.get("/api/report.csv")
def report_csv():
    try:
        hours = min(max(int(request.args.get("hours", 24)), 1), 24 * 365)
    except ValueError:
        hours = 24
    since = utc_now() - timedelta(hours=hours)
    rows = Reading.query.filter(Reading.received_at >= since).order_by(Reading.received_at.asc()).all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Received at (UTC)", "Device time", "Vehicle ID",
        "Temperature (C)", "Humidity (%)", "Air quality",
        "Air quality unit", "Air quality label"
    ])
    for r in rows:
        writer.writerow([
            r.received_at.isoformat(), r.device_time, r.vehicle_id,
            r.temperature, r.humidity, r.air_quality,
            r.air_quality_unit, r.air_quality_label
        ])
    filename = f"vehicle-report-last-{hours}-hours.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
