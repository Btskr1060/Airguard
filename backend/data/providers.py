"""Read-only OpenAQ v3 and Open-Meteo adapters with explicit provenance."""

from datetime import datetime, timedelta, timezone
import math

import requests
from flask import current_app

OPENAQ_ROOT = "https://api.openaq.org/v3"
OPEN_METEO_ROOT = "https://api.open-meteo.com/v1/forecast"
OPEN_METEO_ARCHIVE_ROOT = "https://archive-api.open-meteo.com/v1/archive"


class ProviderError(RuntimeError):
    pass


def fetch_openaq_latest(location_id: int) -> list[dict]:
    """Return parsed latest measurements for one configured OpenAQ location."""
    api_key = current_app.config.get("OPENAQ_API_KEY")
    if not api_key:
        raise ProviderError("OpenAQ is not configured. Add an API key and location ID in .env.")
    try:
        response = requests.get(
            f"{OPENAQ_ROOT}/locations/{int(location_id)}/latest",
            headers={"X-API-Key": api_key}, timeout=20,
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise ProviderError("OpenAQ request failed. Check connectivity, key, and location ID.") from exc

    output = []
    for item in payload.get("results", []):
        param = item.get("parameter", {})
        name = (param.get("name") or "").lower()
        if name not in {"pm25", "pm10", "no2", "o3"}:
            continue
        dt = item.get("datetime", {})
        stamp = dt.get("utc") if isinstance(dt, dict) else dt
        value = item.get("value")
        try:
            parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            numeric = float(value)
        except (AttributeError, TypeError, ValueError):
            continue
        if not math.isfinite(numeric) or numeric < 0:
            continue
        output.append({"parameter": name, "value": numeric, "observed_at": parsed.astimezone(timezone.utc).replace(tzinfo=None)})
    return output


def fetch_openaq_history(location_id: int, days: int = 30) -> dict:
    """Fetch hourly PM2.5/PM10 readings and coordinates for a configured location."""
    api_key = current_app.config.get("OPENAQ_API_KEY")
    if not api_key:
        raise ProviderError("OpenAQ is not configured. Add an API key in .env.")
    headers = {"X-API-Key": api_key}
    try:
        loc_response = requests.get(f"{OPENAQ_ROOT}/locations/{int(location_id)}", headers=headers, timeout=20)
        loc_response.raise_for_status()
        loc = (loc_response.json().get("results") or [{}])[0]
        sensors_response = requests.get(f"{OPENAQ_ROOT}/locations/{int(location_id)}/sensors", headers=headers,
                                        params={"limit": 100}, timeout=20)
        sensors_response.raise_for_status()
        sensors = sensors_response.json().get("results", [])
    except (requests.RequestException, ValueError, IndexError) as exc:
        raise ProviderError("OpenAQ location lookup failed. Check the API key and location ID.") from exc

    start = (datetime.now(timezone.utc) - timedelta(days=max(1, min(days, 90)))).isoformat().replace("+00:00", "Z")
    end = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    grouped = {}
    for sensor in sensors:
        parameter = ((sensor.get("parameter") or {}).get("name") or "").lower()
        if parameter not in {"pm25", "pm10"}:
            continue
        sensor_id = sensor.get("id")
        try:
            response = requests.get(
                f"{OPENAQ_ROOT}/sensors/{int(sensor_id)}/measurements/hourly",
                headers=headers, params={"datetime_from": start, "datetime_to": end, "limit": 1000, "page": 1}, timeout=30,
            )
            response.raise_for_status()
            measurements = response.json().get("results", [])
        except (requests.RequestException, ValueError, TypeError) as exc:
            raise ProviderError("OpenAQ historical measurement request failed.") from exc
        for item in measurements:
            stamp_obj = item.get("datetimeFrom") or item.get("datetime") or {}
            stamp = stamp_obj.get("utc") if isinstance(stamp_obj, dict) else stamp_obj
            try:
                parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(timezone.utc).replace(tzinfo=None)
                value = float(item["value"])
            except (AttributeError, KeyError, TypeError, ValueError):
                continue
            if not math.isfinite(value) or value < 0:
                continue
            grouped.setdefault(parsed, {})[parameter] = value

    coords = loc.get("coordinates") or {}
    return {"location": loc.get("name") or f"OpenAQ location {location_id}",
            "latitude": coords.get("latitude"), "longitude": coords.get("longitude"),
            "rows": [{"recorded_at": stamp, **values} for stamp, values in sorted(grouped.items()) if "pm25" in values]}


def fetch_open_meteo_weather(latitude: float, longitude: float) -> list[dict]:
    """Fetch hourly weather for a coordinate (temperature, humidity, wind, rain)."""
    params = {
        "latitude": latitude, "longitude": longitude,
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m,precipitation",
        "forecast_days": 2, "timezone": "UTC",
    }
    try:
        response = requests.get(OPEN_METEO_ROOT, params=params, timeout=20)
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise ProviderError("Open-Meteo request failed. Try again later.") from exc
    hourly = payload.get("hourly", {})
    times = hourly.get("time", [])
    fields = {
        "temperature_c": hourly.get("temperature_2m", []),
        "relative_humidity_pct": hourly.get("relative_humidity_2m", []),
        "wind_speed_10m_kmh": hourly.get("wind_speed_10m", []),
        "precipitation_mm": hourly.get("precipitation", []),
    }
    rows = []
    for i, stamp in enumerate(times):
        try:
            parsed = datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc).replace(tzinfo=None)
        except ValueError:
            continue
        row = {"observed_at": parsed}
        for field, values in fields.items():
            row[field] = values[i] if i < len(values) else None
        rows.append(row)
    return rows


def fetch_open_meteo_archive(latitude: float, longitude: float, start_date, end_date) -> dict:
    """Return available historical hourly weather indexed by UTC naive timestamp."""
    params = {
        "latitude": latitude, "longitude": longitude,
        "start_date": start_date.strftime("%Y-%m-%d"), "end_date": end_date.strftime("%Y-%m-%d"),
        "hourly": "temperature_2m,relative_humidity_2m,wind_speed_10m",
        "timezone": "UTC",
    }
    try:
        response = requests.get(OPEN_METEO_ARCHIVE_ROOT, params=params, timeout=30)
        response.raise_for_status()
        hourly = response.json().get("hourly", {})
    except (requests.RequestException, ValueError) as exc:
        raise ProviderError("Open-Meteo historical weather request failed.") from exc
    indexed = {}
    times = hourly.get("time", [])
    columns = {"temperature": hourly.get("temperature_2m", []),
               "humidity": hourly.get("relative_humidity_2m", []),
               "wind_speed": hourly.get("wind_speed_10m", [])}
    for i, stamp in enumerate(times):
        try:
            dt = datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc).replace(tzinfo=None)
        except ValueError:
            continue
        indexed[dt] = {name: values[i] if i < len(values) else None for name, values in columns.items()}
    return indexed
