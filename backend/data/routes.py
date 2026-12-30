"""Timestamped data views and administrator-triggered provider refresh."""

from flask import Blueprint, abort, current_app, flash, redirect, request, session, url_for
import csv
from datetime import datetime, timezone
import io
import math

from backend.data.providers import ProviderError, fetch_openaq_history, fetch_open_meteo_archive
from backend.db import DatabaseError, get_connection

data_bp = Blueprint("data", __name__, url_prefix="/data")


@data_bp.post("/import-cpcb-csv")
def import_cpcb_csv():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    if session.get("role") != "admin":
        abort(403)
    upload = request.files.get("file")
    if not upload or not (upload.filename or "").lower().endswith(".csv"):
        flash("Choose a CPCB CSV export.", "danger")
        return redirect(url_for("data.locations"))
    try:
        text = io.TextIOWrapper(upload.stream, encoding="utf-8-sig", newline="")
        reader = csv.DictReader(text)
        required = {"location", "pm25", "recorded_at"}
        if not reader.fieldnames or not required.issubset({name.strip().lower() for name in reader.fieldnames}):
            raise ValueError("Required CSV columns: location, pm25, recorded_at. Optional: pm10, temperature, humidity, wind_speed, latitude, longitude.")
        count = 0
        conn = get_connection()
        try:
            for row in reader:
                if count >= 10000:
                    raise ValueError("This import is limited to 10,000 rows.")
                item = {str(k).strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k}
                recorded_at = item.get("recorded_at")
                if not recorded_at:
                    raise ValueError("Every row needs a recorded_at timestamp.")
                stamp = datetime.fromisoformat(recorded_at.replace("Z", "+00:00"))
                if stamp.tzinfo:
                    stamp = stamp.astimezone(timezone.utc).replace(tzinfo=None)
                pm25 = float(item["pm25"])
                if not math.isfinite(pm25) or pm25 < 0 or not item.get("location") or len(item["location"]) > 100:
                    raise ValueError("Each row needs a location and nonnegative PM2.5 value.")
                def optional_number(key):
                    raw = item.get(key, "")
                    if not raw:
                        return None
                    number = float(raw)
                    if not math.isfinite(number):
                        raise ValueError(f"{key} must be a finite number.")
                    return number
                lat, lon = optional_number("latitude"), optional_number("longitude")
                if (lat is None) != (lon is None) or (lat is not None and not (-90 <= lat <= 90 and -180 <= lon <= 180)):
                    raise ValueError("Latitude and longitude must both be blank or valid coordinate values.")
                pm10, temp, humidity, wind = optional_number("pm10"), optional_number("temperature"), optional_number("humidity"), optional_number("wind_speed")
                if (pm10 is not None and pm10 < 0) or (humidity is not None and not 0 <= humidity <= 100) or (wind is not None and wind < 0):
                    raise ValueError("PM10 and wind speed must be nonnegative; humidity must be 0 to 100.")
                conn.execute(
                    """INSERT INTO air_quality_data (location, pm25, pm10, temperature, humidity, wind_speed, source, recorded_at, latitude, longitude)
                       VALUES (%s,%s,%s,%s,%s,%s,'CPCB CSV',%s,%s,%s)
                       ON CONFLICT (location, source, recorded_at) DO UPDATE SET pm25=EXCLUDED.pm25, pm10=EXCLUDED.pm10,
                       temperature=EXCLUDED.temperature, humidity=EXCLUDED.humidity, wind_speed=EXCLUDED.wind_speed,
                       latitude=EXCLUDED.latitude, longitude=EXCLUDED.longitude""",
                    (item["location"], pm25, pm10, temp, humidity, wind, stamp, lat, lon),
                )
                count += 1
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    except (ValueError, KeyError, TypeError, OverflowError, UnicodeDecodeError, csv.Error, DatabaseError) as exc:
        flash(f"CSV import stopped: {exc}", "danger")
        return redirect(url_for("data.locations"))
    flash(f"Imported {count} CPCB CSV rows with source and timestamps retained.", "success")
    return redirect(url_for("data.locations"))


@data_bp.get("/")
def locations():
    if not session.get("user_id"):
        return redirect("/login")
    return redirect("/data-view")


@data_bp.post("/refresh")
def refresh():
    if not session.get("user_id"):
        return redirect(url_for("auth.login"))
    if session.get("role") != "admin":
        abort(403)
    ids = [part.strip() for part in current_app.config.get("OPENAQ_LOCATIONS", "").split(",") if part.strip()]
    if not ids:
        flash("Set AIRGUARD_OPENAQ_LOCATIONS to comma-separated OpenAQ location IDs in .env.", "warning")
        return redirect(url_for("data.locations"))

    conn = get_connection()
    count = 0
    try:
        for raw_id in ids:
            if not raw_id.isdigit():
                continue
            location_id = int(raw_id)
            payload = fetch_openaq_history(location_id)
            rows = payload["rows"]
            if not rows:
                continue
            weather = {}
            if payload["latitude"] is not None and payload["longitude"] is not None:
                weather = fetch_open_meteo_archive(payload["latitude"], payload["longitude"],
                                                   rows[0]["recorded_at"], rows[-1]["recorded_at"])
            for row in rows:
                wx = weather.get(row["recorded_at"], {})
                source_name = "OpenAQ + Open-Meteo"
                conn.execute(
                    """INSERT INTO air_quality_data
                    (location, pm25, pm10, temperature, humidity, wind_speed, source, recorded_at, latitude, longitude)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (location, source, recorded_at) DO UPDATE SET
                      pm25 = EXCLUDED.pm25, pm10 = EXCLUDED.pm10, temperature = EXCLUDED.temperature,
                      humidity = EXCLUDED.humidity, wind_speed = EXCLUDED.wind_speed,
                      latitude = EXCLUDED.latitude, longitude = EXCLUDED.longitude""",
                    (payload["location"], row["pm25"], row.get("pm10"), wx.get("temperature"),
                     wx.get("humidity"), wx.get("wind_speed"), source_name, row["recorded_at"], payload["latitude"], payload["longitude"]),
                )
                count += 1
        conn.commit()
    except ProviderError as exc:
        conn.rollback()
        flash(str(exc), "warning")
        return redirect(url_for("data.locations"))
    finally:
        conn.close()
    flash(f"Refresh finished. {count} hourly OpenAQ records were processed with matching historical Open-Meteo weather where available.", "success")
    return redirect(url_for("data.locations"))
