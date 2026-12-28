"""Read-only OpenAQ v3 and Open-Meteo adapters with explicit provenance."""

from datetime import datetime, timezone

import requests
from flask import current_app

OPENAQ_ROOT = "https://api.openaq.org/v3"
OPEN_METEO_ROOT = "https://api.open-meteo.com/v1/forecast"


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
        output.append({"parameter": name, "value": numeric, "observed_at": parsed.astimezone(timezone.utc).replace(tzinfo=None)})
    return output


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
