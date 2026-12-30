"""JSON API endpoints for the AirGuard React + Vite frontend."""

import csv
from datetime import datetime, timezone
import io
import math
from pathlib import Path
import re
from uuid import uuid4

from flask import Blueprint, current_app, jsonify, request, session
from flask_wtf.csrf import generate_csrf
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from backend.complaints.routes import ALLOWED_EXTENSIONS, VALID_STATUSES, VALID_TYPES
from backend.data.providers import (
    ProviderError,
    fetch_open_meteo_archive,
    fetch_open_meteo_weather,
    fetch_openaq_history,
)
from backend.db import DatabaseError, UniqueViolation, get_connection

api_bp = Blueprint("api", __name__, url_prefix="/api")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def _serialize_value(value):
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def _serialize_row(row):
    if row is None:
        return None
    return {key: _serialize_value(val) for key, val in dict(row).items()}


def _current_user():
    if not session.get("user_id"):
        return None
    return {
        "user_id": session.get("user_id"),
        "full_name": session.get("full_name"),
        "role": session.get("role"),
    }


def _require_auth():
    user = _current_user()
    if not user:
        return None, (jsonify({"error": "Authentication required."}), 401)
    return user, None


def _require_admin():
    user, err = _require_auth()
    if err:
        return None, err
    if user["role"] != "admin":
        return None, (jsonify({"error": "Administrator access required."}), 403)
    return user, None


@api_bp.get("/csrf")
def csrf_token():
    return jsonify({"csrfToken": generate_csrf()})


@api_bp.get("/me")
def me():
    user = _current_user()
    return jsonify({"authenticated": bool(user), "user": user})


@api_bp.post("/auth/register")
def auth_register():
    payload = request.get_json(silent=True) or {}
    name = str(payload.get("full_name", "")).strip()
    email = str(payload.get("email", "")).strip().lower()
    password = str(payload.get("password", ""))
    if not name or len(name) > 100:
        return jsonify({"error": "Enter a name with 1 to 100 characters."}), 400
    if not EMAIL_RE.fullmatch(email) or len(email) > 100:
        return jsonify({"error": "Enter a valid email address."}), 400
    if len(password) < 10 or len(password) > 128:
        return jsonify({"error": "Use a password between 10 and 128 characters."}), 400

    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, 'citizen')",
            (name, email, generate_password_hash(password)),
        )
        conn.commit()
    except UniqueViolation:
        conn.rollback()
        return jsonify({"error": "An account with that email already exists."}), 409
    finally:
        conn.close()
    return jsonify({"message": "Account created. You can sign in now."}), 201


@api_bp.post("/auth/login")
def auth_login():
    payload = request.get_json(silent=True) or {}
    email = str(payload.get("email", "")).strip().lower()
    password = str(payload.get("password", ""))
    conn = get_connection()
    try:
        user = conn.execute(
            "SELECT user_id, name, email, password, role FROM users WHERE email = %s",
            (email,),
        ).fetchone()
    finally:
        conn.close()
    if user and check_password_hash(user["password"], password):
        session.clear()
        session.permanent = True
        session.update(user_id=user["user_id"], full_name=user["name"], role=user["role"])
        return jsonify({"user": _current_user(), "message": "Signed in."})
    return jsonify({"error": "Email or password was not recognized."}), 401


@api_bp.post("/auth/logout")
def auth_logout():
    session.clear()
    return jsonify({"message": "You have signed out."})


@api_bp.get("/dashboard")
def dashboard():
    user, err = _require_auth()
    if err:
        return err
    conn = get_connection()
    try:
        latest = conn.execute(
            """SELECT DISTINCT ON (location) location, pm25, pm10, source, recorded_at
               FROM air_quality_data ORDER BY location, recorded_at DESC LIMIT 20"""
        ).fetchall()
    finally:
        conn.close()
    return jsonify({"user": user, "latest": [_serialize_row(row) for row in latest]})


@api_bp.get("/data")
def data_locations():
    user, err = _require_auth()
    if err:
        return err
    selected = request.args.get("location", "").strip()
    conn = get_connection()
    try:
        locations = conn.execute(
            "SELECT DISTINCT location FROM air_quality_data ORDER BY location"
        ).fetchall()
        location_names = [row["location"] for row in locations]
        if not selected and location_names:
            selected = location_names[0]
        history = conn.execute(
            """SELECT location, pm25, pm10, temperature, humidity, wind_speed, source,
                      recorded_at, latitude, longitude
               FROM air_quality_data WHERE location = %s ORDER BY recorded_at DESC LIMIT 500""",
            (selected,),
        ).fetchall() if selected else []
        points = conn.execute(
            """SELECT DISTINCT ON (location) location, pm25, source, recorded_at, latitude, longitude
               FROM air_quality_data WHERE latitude IS NOT NULL AND longitude IS NOT NULL
               ORDER BY location, recorded_at DESC"""
        ).fetchall()
    finally:
        conn.close()
    serialized_history = [_serialize_row(row) for row in history]
    return jsonify({
        "locations": location_names,
        "selected": selected,
        "history": serialized_history,
        "chart_rows": list(reversed(serialized_history)),
        "points": [_serialize_row(row) for row in points],
        "is_admin": user["role"] == "admin",
    })


@api_bp.post("/data/import-cpcb-csv")
def data_import_cpcb_csv():
    _, err = _require_admin()
    if err:
        return err
    upload = request.files.get("file")
    if not upload or not (upload.filename or "").lower().endswith(".csv"):
        return jsonify({"error": "Choose a CPCB CSV export."}), 400
    try:
        text = io.TextIOWrapper(upload.stream, encoding="utf-8-sig", newline="")
        reader = csv.DictReader(text)
        required = {"location", "pm25", "recorded_at"}
        if not reader.fieldnames or not required.issubset({name.strip().lower() for name in reader.fieldnames}):
            raise ValueError(
                "Required CSV columns: location, pm25, recorded_at. "
                "Optional: pm10, temperature, humidity, wind_speed, latitude, longitude."
            )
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
                pm10 = optional_number("pm10")
                temp = optional_number("temperature")
                humidity = optional_number("humidity")
                wind = optional_number("wind_speed")
                if (pm10 is not None and pm10 < 0) or (humidity is not None and not 0 <= humidity <= 100) or (wind is not None and wind < 0):
                    raise ValueError("PM10 and wind speed must be nonnegative; humidity must be 0 to 100.")
                conn.execute(
                    """INSERT INTO air_quality_data
                       (location, pm25, pm10, temperature, humidity, wind_speed, source, recorded_at, latitude, longitude)
                       VALUES (%s,%s,%s,%s,%s,%s,'CPCB CSV',%s,%s,%s)
                       ON CONFLICT (location, source, recorded_at) DO UPDATE SET
                         pm25=EXCLUDED.pm25, pm10=EXCLUDED.pm10, temperature=EXCLUDED.temperature,
                         humidity=EXCLUDED.humidity, wind_speed=EXCLUDED.wind_speed,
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
        return jsonify({"error": f"CSV import stopped: {exc}"}), 400
    return jsonify({"count": count, "message": f"Imported {count} CPCB CSV rows with source and timestamps retained."})


@api_bp.post("/data/refresh")
def data_refresh():
    _, err = _require_admin()
    if err:
        return err
    ids = [part.strip() for part in current_app.config.get("OPENAQ_LOCATIONS", "").split(",") if part.strip()]
    if not ids:
        return jsonify({"error": "Set AIRGUARD_OPENAQ_LOCATIONS to comma-separated OpenAQ location IDs in .env."}), 400

    conn = get_connection()
    count = 0
    try:
        for raw_id in ids:
            if not raw_id.isdigit():
                continue
            payload = fetch_openaq_history(int(raw_id))
            rows = payload["rows"]
            if not rows:
                continue
            weather = {}
            if payload["latitude"] is not None and payload["longitude"] is not None:
                weather = fetch_open_meteo_archive(
                    payload["latitude"], payload["longitude"],
                    rows[0]["recorded_at"], rows[-1]["recorded_at"],
                )
            for row in rows:
                wx = weather.get(row["recorded_at"], {})
                conn.execute(
                    """INSERT INTO air_quality_data
                       (location, pm25, pm10, temperature, humidity, wind_speed, source, recorded_at, latitude, longitude)
                       VALUES (%s,%s,%s,%s,%s,%s,'OpenAQ + Open-Meteo',%s,%s,%s)
                       ON CONFLICT (location, source, recorded_at) DO UPDATE SET
                         pm25=EXCLUDED.pm25, pm10=EXCLUDED.pm10, temperature=EXCLUDED.temperature,
                         humidity=EXCLUDED.humidity, wind_speed=EXCLUDED.wind_speed,
                         latitude=EXCLUDED.latitude, longitude=EXCLUDED.longitude""",
                    (
                        payload["location"], row["pm25"], row.get("pm10"), wx.get("temperature"),
                        wx.get("humidity"), wx.get("wind_speed"), row["recorded_at"],
                        payload["latitude"], payload["longitude"],
                    ),
                )
                count += 1
        conn.commit()
    except ProviderError as exc:
        conn.rollback()
        return jsonify({"error": str(exc)}), 502
    finally:
        conn.close()
    return jsonify({
        "count": count,
        "message": f"Refresh finished. {count} hourly OpenAQ records were processed with matching historical Open-Meteo weather where available.",
    })


def _advisory_text(value):
    try:
        from ml.forecast import advisory
        return advisory(value)
    except ImportError:
        if value >= 75:
            return "Higher estimated PM2.5: consider reducing prolonged outdoor exertion and check local health guidance."
        if value >= 35:
            return "Moderate estimated PM2.5: people sensitive to pollution may prefer lighter outdoor activity."
        return "Lower estimated PM2.5 in this model output. Local conditions can differ from the forecast."


def _forecast_payload(conn, selected: str, messages=None):
    locations = conn.execute("SELECT DISTINCT location FROM air_quality_data ORDER BY location").fetchall()
    location_names = [row["location"] for row in locations]
    if not selected and location_names:
        selected = location_names[0]
    forecasts = conn.execute(
        """SELECT model_used, predicted_pm25, prediction_for, generated_at FROM predictions
           WHERE location = %s AND generated_at = (SELECT MAX(generated_at) FROM predictions WHERE location = %s)
           ORDER BY model_used, prediction_for""",
        (selected, selected),
    ).fetchall() if selected else []
    linear = [_serialize_row(row) for row in forecasts if row["model_used"] == "Linear Regression"]
    forest = [_serialize_row(row) for row in forecasts if row["model_used"].startswith("Random Forest")]
    linear_peak = max((row["predicted_pm25"] for row in linear), default=None)
    forest_peak = max((row["predicted_pm25"] for row in forest), default=None)
    return {
        "locations": location_names,
        "selected": selected,
        "linear": linear,
        "forest": forest,
        "linear_peak": linear_peak,
        "linear_advisory": _advisory_text(linear_peak) if linear_peak is not None else None,
        "forest_peak": forest_peak,
        "forest_advisory": _advisory_text(forest_peak) if forest_peak is not None else None,
        "messages": messages or [],
    }


@api_bp.get("/forecast")
def forecast_get():
    _, err = _require_auth()
    if err:
        return err
    selected = request.args.get("location", "").strip()
    conn = get_connection()
    try:
        payload = _forecast_payload(conn, selected)
    finally:
        conn.close()
    return jsonify(payload)


@api_bp.post("/forecast")
def forecast_generate():
    _, err = _require_auth()
    if err:
        return err
    body = request.get_json(silent=True) or {}
    selected = str(body.get("location", "")).strip()
    if not selected:
        return jsonify({"error": "Select a location first."}), 400
    messages = []
    conn = get_connection()
    try:
        history = conn.execute(
            """SELECT recorded_at, pm25, temperature, humidity, wind_speed, source FROM air_quality_data
               WHERE location = %s AND recorded_at <= CURRENT_TIMESTAMP AND source NOT ILIKE 'sample%%'
               ORDER BY recorded_at DESC LIMIT 5000""",
            (selected,),
        ).fetchall()
        history.reverse()
        coords = conn.execute(
            """SELECT latitude, longitude FROM air_quality_data
               WHERE location = %s AND latitude IS NOT NULL AND longitude IS NOT NULL
               ORDER BY recorded_at DESC LIMIT 1""",
            (selected,),
        ).fetchone()
        if not coords:
            messages.append({"category": "warning", "text": "This location has no stored coordinates for the Open-Meteo weather forecast."})
        else:
            try:
                from ml.forecast import (
                    ModelArtifactError,
                    predict_with_linear_regression,
                    predict_with_saved_random_forest,
                )
                future_weather = fetch_open_meteo_weather(coords["latitude"], coords["longitude"])
                predictions = predict_with_saved_random_forest(future_weather, coords["latitude"], coords["longitude"])
                try:
                    predictions.extend(predict_with_linear_regression(history, future_weather))
                except ValueError as exc:
                    messages.append({"category": "info", "text": f"Saved Random Forest completed; {exc}"})
                for item in predictions:
                    conn.execute(
                        "INSERT INTO predictions (location, model_used, predicted_pm25, prediction_for) VALUES (%s, %s, %s, %s)",
                        (selected, item["model_used"], item["predicted_pm25"], item["prediction_for"]),
                    )
                conn.commit()
                messages.append({"category": "success", "text": "Saved Random Forest forecasts were generated for the next 24 hours."})
            except ImportError as exc:
                messages.append({"category": "warning", "text": f"Forecast model dependencies are blocked or missing: {exc}"})
            except (ValueError, ProviderError) as exc:
                messages.append({"category": "warning", "text": str(exc)})
            except RuntimeError as exc:
                messages.append({"category": "warning", "text": str(exc)})
        payload = _forecast_payload(conn, selected, messages=messages)
    finally:
        conn.close()
    return jsonify(payload)


@api_bp.get("/complaints")
def complaints_list():
    user, err = _require_auth()
    if err:
        return err
    conn = get_connection()
    try:
        if user["role"] == "admin":
            rows = conn.execute(
                """SELECT c.*, u.name AS citizen_name, u.email AS citizen_email
                   FROM complaints c JOIN users u USING (user_id)
                   ORDER BY c.submitted_at DESC LIMIT 300"""
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM complaints WHERE user_id = %s ORDER BY submitted_at DESC LIMIT 100",
                (user["user_id"],),
            ).fetchall()
    finally:
        conn.close()
    complaints = [_serialize_row(row) for row in rows]
    map_points = [
        {
            "complaint_id": c["complaint_id"],
            "location": c["location"],
            "status": c["status"],
            "latitude": c["latitude"],
            "longitude": c["longitude"],
        }
        for c in complaints
        if c["latitude"] is not None and c["longitude"] is not None
    ]
    return jsonify({
        "complaints": complaints,
        "map_points": map_points,
        "is_admin": user["role"] == "admin",
        "complaint_types": sorted(VALID_TYPES),
    })


@api_bp.post("/complaints")
def complaints_create():
    user, err = _require_auth()
    if err:
        return err
    category = request.form.get("complaint_type", "").strip()
    description = request.form.get("description", "").strip()
    location = request.form.get("location", "").strip()
    lat_text = request.form.get("latitude", "").strip()
    lon_text = request.form.get("longitude", "").strip()
    if category not in VALID_TYPES or not description or len(description) > 5000 or not location or len(location) > 150:
        return jsonify({"error": "Choose a complaint type and enter a location and description (up to 5,000 characters)."}), 400
    try:
        latitude = float(lat_text) if lat_text else None
        longitude = float(lon_text) if lon_text else None
        if (latitude is None) != (longitude is None):
            raise ValueError
        if latitude is not None and not (
            math.isfinite(latitude) and math.isfinite(longitude)
            and -90 <= latitude <= 90 and -180 <= longitude <= 180
        ):
            raise ValueError
    except ValueError:
        return jsonify({"error": "Enter a valid latitude and longitude, or leave both blank."}), 400

    saved_path = None
    upload = request.files.get("photo")
    if upload and upload.filename:
        safe_name = secure_filename(upload.filename)
        suffix = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
        if suffix not in ALLOWED_EXTENSIONS:
            return jsonify({"error": "Upload a JPG, PNG, or WebP image."}), 400
        suffix = "jpg" if suffix in {"jpg", "jpeg"} else suffix
        filename = f"{uuid4().hex}.{suffix}"
        destination = Path(current_app.config["UPLOAD_FOLDER"]) / filename
        try:
            image = Image.open(upload.stream)
            image.verify()
            upload.stream.seek(0)
            image = ImageOps.exif_transpose(Image.open(upload.stream))
            image.thumbnail((3000, 3000))
            if suffix == "jpg":
                image.convert("RGB").save(destination, format="JPEG", quality=88, optimize=True)
            elif suffix == "png":
                image.save(destination, format="PNG", optimize=True)
            else:
                image.save(destination, format="WEBP", quality=88, method=6)
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            return jsonify({"error": "The uploaded file is not a valid supported image."}), 400
        saved_path = filename

    conn = get_connection()
    try:
        conn.execute(
            """INSERT INTO complaints (user_id, complaint_type, description, location, latitude, longitude, photo_path)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (user["user_id"], category, description, location, latitude, longitude, saved_path),
        )
        conn.commit()
    finally:
        conn.close()
    return jsonify({"message": "Complaint recorded in AirGuard. This does not send it to an authority."}), 201


@api_bp.post("/complaints/<int:complaint_id>/update")
def complaints_update(complaint_id: int):
    _, err = _require_admin()
    if err:
        return err
    payload = request.get_json(silent=True) or {}
    status = str(payload.get("status", ""))
    action = str(payload.get("action_taken", "")).strip()
    if status not in VALID_STATUSES or len(action) > 5000:
        return jsonify({"error": "Choose a valid status and keep the action note under 5,000 characters."}), 400
    conn = get_connection()
    try:
        result = conn.execute(
            "UPDATE complaints SET status = %s, action_taken = %s, updated_at = CURRENT_TIMESTAMP WHERE complaint_id = %s",
            (status, action or None, complaint_id),
        )
        conn.commit()
        if result.rowcount == 0:
            return jsonify({"error": "Complaint not found."}), 404
    finally:
        conn.close()
    return jsonify({"message": "Complaint status and action note updated."})
