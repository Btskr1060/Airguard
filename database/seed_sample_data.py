"""Optional synthetic UI fixture; never used as a live reading or model training data."""

from datetime import datetime, timedelta
import math
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def main() -> int:
    if os.getenv("AIRGUARD_CONFIRM_SAMPLE_DATA") != "YES":
        print("To opt in, set AIRGUARD_CONFIRM_SAMPLE_DATA=YES in this command's environment and run again.")
        return 2
    now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
    config = {
        "host": os.getenv("AIRGUARD_DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("AIRGUARD_DB_PORT", "5432")),
        "dbname": os.getenv("AIRGUARD_DB_NAME", "airguard"),
        "user": os.getenv("AIRGUARD_DB_USER", "postgres"),
        "password": os.getenv("AIRGUARD_DB_PASSWORD", ""),
    }
    try:
        with psycopg.connect(**config) as conn:
            cur = conn.cursor()
            for i in range(72):
                stamp = now - timedelta(hours=71 - i)
                pm25 = round(28 + 18 * math.sin(i / 8) + (i % 7) * 1.3, 2)
                cur.execute(
                    """INSERT INTO air_quality_data
                    (location, pm25, pm10, temperature, humidity, wind_speed, source, recorded_at, latitude, longitude)
                    VALUES ('Sample Test Site', %s, %s, %s, %s, %s, 'Sample - not live', %s, 28.6139, 77.2090)
                    ON CONFLICT (location, source, recorded_at) DO UPDATE SET pm25=EXCLUDED.pm25, pm10=EXCLUDED.pm10,
                    temperature=EXCLUDED.temperature, humidity=EXCLUDED.humidity, wind_speed=EXCLUDED.wind_speed""",
                    (pm25, round(pm25 * 1.7, 2), round(25 + 4 * math.sin(i / 12), 2),
                     round(55 + 10 * math.cos(i / 10), 2), round(7 + 2 * math.sin(i / 5), 2), stamp),
                )
            conn.commit()
            cur.close()
    except psycopg.Error as exc:
        print(f"Sample data setup failed: {exc}")
        return 1
    print("Inserted 72 clearly labeled 'Sample - not live' rows. Forecast training excludes these rows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
