"""Append AirGuard Random Forest estimates to PM2.5 rows in a CSV.

Run from the project root with:
    python scripts/predict_csv.py

The model artifact uses pickle-based joblib serialization. Load only the project
artifact supplied by a source you trust.
"""

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

DEFAULT_INPUT = PROJECT_ROOT / "ml" / "data" / "air_quality_input.csv"
DEFAULT_OUTPUT = PROJECT_ROOT / "ml" / "data" / "airguard_model_predictions.csv"
MODEL_PATH = PROJECT_ROOT / "ml" / "models" / "airguard_model.pkl"
MODEL_FEATURES = ["latitude", "longitude", "hour", "day", "month", "dayofweek"]
TIMESTAMP_FORMAT = "%d-%m-%Y %H:%M:%S"


def parse_float(value, field_name, row_number):
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"CSV row {row_number}: {field_name} must be numeric; got {value!r}.") from exc
    if number != number or number in (float("inf"), float("-inf")):
        raise ValueError(f"CSV row {row_number}: {field_name} must be finite.")
    return number


def prediction_row(row, row_number):
    stamp = datetime.strptime(row["last_update"].strip(), TIMESTAMP_FORMAT)
    features = {
        "latitude": parse_float(row["latitude"], "latitude", row_number),
        "longitude": parse_float(row["longitude"], "longitude", row_number),
        "hour": stamp.hour,
        "day": stamp.day,
        "month": stamp.month,
        "dayofweek": stamp.weekday(),
    }
    return features


def run(input_path=DEFAULT_INPUT, output_path=DEFAULT_OUTPUT, model_path=MODEL_PATH):
    input_path, output_path = Path(input_path), Path(output_path)
    with input_path.open("r", encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        required = {"state", "last_update", "latitude", "longitude", "pollutant_id", "pollutant_avg"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Input CSV is missing required columns: {', '.join(sorted(missing))}")
        rows = list(reader)
        fieldnames = list(reader.fieldnames or [])

    selected = [(index, row) for index, row in enumerate(rows, start=2)
                if row["pollutant_id"].strip().upper() == "PM2.5"]
    features = [prediction_row(row, row_number) for row_number, row in selected]
    # Delay imports so CSV parsing can be checked even before ML packages are installed.
    from ml.forecast import predict_model_features

    predictions = predict_model_features(features, model_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_fields = fieldnames + ["actual_pm25_avg", "predicted_pm25_avg", "prediction_status"]
    with output_path.open("w", encoding="utf-8", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=output_fields)
        writer.writeheader()
        for (_, row), predicted in zip(selected, predictions):
            output = dict(row)
            actual = row["pollutant_avg"].strip()
            output["actual_pm25_avg"] = actual if actual.upper() not in {"", "NA", "N/A", "NULL"} else ""
            output["predicted_pm25_avg"] = f"{predicted:.6f}"
            output["prediction_status"] = "prediction generated; target missing" if not output["actual_pm25_avg"] else "prediction generated"
            writer.writerow(output)

    print(f"Input rows: {len(rows)}")
    print(f"PM2.5 rows predicted: {len(predictions)}")
    print(f"Tamil Nadu PM2.5 rows: {sum(row['state'].strip().lower() == 'tamil nadu' for _, row in selected)}")
    print(f"Feature order: {', '.join(MODEL_FEATURES)}")
    print(f"Output: {output_path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="source air-quality CSV")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="CSV path for predictions")
    parser.add_argument("--model", type=Path, default=MODEL_PATH, help="trusted model artifact path")
    args = parser.parse_args()
    try:
        run(args.input, args.output, args.model)
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        parser.exit(1, f"error: {exc}\n")


if __name__ == "__main__":
    main()
