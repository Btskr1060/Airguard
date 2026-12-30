"""Export OpenAQ monitoring locations within Tamil Nadu's approximate bounds.

The OpenAQ API key and locations URL are loaded from the project .env and are never printed.
"""

from datetime import datetime, timezone
import csv
from pathlib import Path
import sys
import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
OUTFILE = ROOT / "database" / "tamil_nadu_locations.csv"
FIELDS = ["provider", "location_id", "location_name", "locality", "state", "latitude",
          "longitude", "source_url", "retrieved_at_utc", "filter_method"]
# Broad bounding box for discovery, not an official administrative boundary.
TN_BOUNDS = {"south": 8.0, "north": 13.7, "west": 76.0, "east": 80.6}
TIMEOUT = 25


def sanitized_url(url):
    parts = urlsplit(url)
    safe_query = [(key, "[REDACTED]" if any(word in key.casefold() for word in ("key", "token", "secret")) else value)
                  for key, value in parse_qsl(parts.query, keep_blank_values=True)]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(safe_query), ""))


def inside_tamil_nadu(lat, lon):
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return False
    return TN_BOUNDS["south"] <= lat <= TN_BOUNDS["north"] and TN_BOUNDS["west"] <= lon <= TN_BOUNDS["east"]


def value_at(record, names):
    for name in names:
        value = record.get(name)
        if value not in (None, ""):
            return value
    return None


def location_row(item, source_url, retrieved_at):
    coords = item.get("coordinates") or item.get("location")
    if not isinstance(coords, dict):
        coords = {}
    lat = value_at(item, ["latitude", "lat"]) or value_at(coords, ["latitude", "lat"])
    lon = value_at(item, ["longitude", "lon", "lng"]) or value_at(coords, ["longitude", "lon", "lng"])
    if not inside_tamil_nadu(lat, lon):
        return None
    method = "approximate coordinate bounds"
    name = value_at(item, ["name", "station_name", "station", "location_name", "title"]) or "Unnamed monitoring location"
    locality = value_at(item, ["locality", "city", "district", "town"]) or ""
    identifier = value_at(item, ["id", "location_id", "station_id", "code"]) or ""
    return {"provider": "OpenAQ", "location_id": str(identifier), "location_name": str(name),
            "locality": str(locality), "state": "Tamil Nadu (approximate bounds)",
            "latitude": lat if lat is not None else "", "longitude": lon if lon is not None else "",
            "source_url": source_url, "retrieved_at_utc": retrieved_at, "filter_method": method}


def json_records(payload):
    """Read the OpenAQ v3 results list."""
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if not isinstance(payload, dict):
        return []
    records = payload.get("results", [])
    return [item for item in records if isinstance(item, dict)] if isinstance(records, list) else []


def fetch_openaq(session, api_key, endpoint, retrieved_at):
    if not api_key:
        raise ValueError("Set AIRGUARD_OPENAQ_API_KEY in .env before running.")
    rows, seen = [], set()
    for page in range(1, 201):
        response = session.get(endpoint, headers={"X-API-Key": api_key},
                               params={"countries_id": 9, "limit": 100, "page": page}, timeout=TIMEOUT)
        response.raise_for_status()
        payload = response.json()
        records = json_records(payload)
        if not records:
            break
        for item in records:
            row = location_row(item, sanitized_url(endpoint), retrieved_at)
            if row and row["location_id"] and row["location_id"] not in seen:
                rows.append(row)
                seen.add(row["location_id"])
        if len(records) < 100:
            break
    return rows


def main():
    openaq_url = os.getenv("AIRGUARD_OPENAQ_LOCATIONS_URL", "https://api.openaq.org/v3/locations").strip()
    retrieved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with requests.Session() as session:
        rows = fetch_openaq(session, os.getenv("AIRGUARD_OPENAQ_API_KEY", "").strip(), openaq_url, retrieved_at)
    unique = {}
    for row in rows:
        key = (row["provider"], row["location_id"], row["location_name"], row["latitude"], row["longitude"])
        unique[key] = row
    OUTFILE.parent.mkdir(parents=True, exist_ok=True)
    with OUTFILE.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(unique.values())
    print(f"Wrote {len(unique)} Tamil Nadu location rows to {OUTFILE}")
    print("Tamil Nadu selection uses an approximate coordinate box; border stations may need review.")


if __name__ == "__main__":
    try:
        main()
    except requests.RequestException:
        print("Location export failed: provider request error. Check the API URLs, credentials, and network.", file=sys.stderr)
        raise SystemExit(1)
    except ValueError as exc:
        print(f"Location export failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
