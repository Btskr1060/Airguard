"""AirGuard forecast helpers for the supplied Random Forest and optional linear model."""

from datetime import datetime, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor

MODEL_FEATURES = ["latitude", "longitude", "hour", "day", "month", "dayofweek"]
MODEL_SKLEARN_VERSION = "1.6.1"
MODEL_PATH = Path(__file__).resolve().parent / "models" / "airguard_model.pkl"


class ModelArtifactError(RuntimeError):
    """The saved model is missing or does not match the expected feature contract."""


def future_hours(future_weather):
    weather = sorted(future_weather, key=lambda row: row["observed_at"])
    start = datetime.utcnow().replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    weather = [row for row in weather if row["observed_at"] >= start and all(row.get(key) is not None for key in
               ("temperature_c", "relative_humidity_pct", "wind_speed_10m_kmh"))][:24]
    if len(weather) < 24:
        raise ValueError("Open-Meteo did not return 24 future hourly weather rows for this location.")
    return weather


def make_model_features(weather, latitude, longitude):
    """Build the saved model's exact six named calendar and location features."""
    stamp = weather["observed_at"]
    return {
        "latitude": float(latitude),
        "longitude": float(longitude),
        "hour": stamp.hour,
        "day": stamp.day,
        "month": stamp.month,
        "dayofweek": stamp.weekday(),
    }


def load_saved_random_forest(model_path=MODEL_PATH):
    """Load the trusted project artifact after checking its recorded runtime contract."""
    model_path = Path(model_path)
    if not model_path.is_file():
        raise ModelArtifactError(f"Trained Random Forest file is missing: {model_path}")
    if sklearn.__version__ != MODEL_SKLEARN_VERSION:
        raise ModelArtifactError(
            f"This model was saved with scikit-learn {MODEL_SKLEARN_VERSION}; "
            f"the active runtime is {sklearn.__version__}. Use the pinned project requirements."
        )
    try:
        model = joblib.load(model_path)
    except Exception as exc:
        raise ModelArtifactError(
            "The trained Random Forest file could not be loaded. Check its source and Python package versions."
        ) from exc
    if not isinstance(model, RandomForestRegressor):
        raise ModelArtifactError("The saved artifact is not a scikit-learn RandomForestRegressor.")
    actual_features = list(getattr(model, "feature_names_in_", []))
    if actual_features and actual_features != MODEL_FEATURES:
        raise ModelArtifactError(f"Model feature mismatch. Expected: {', '.join(MODEL_FEATURES)}")
    if getattr(model, "n_features_in_", None) != len(MODEL_FEATURES):
        raise ModelArtifactError("Saved model does not have the expected six input features.")
    return model


def predict_model_features(feature_rows, model_path=MODEL_PATH):
    """Predict from rows already arranged in the model's six-feature contract."""
    if not feature_rows:
        return []
    model = load_saved_random_forest(model_path)
    frame = pd.DataFrame(feature_rows, columns=MODEL_FEATURES)
    return [float(value) for value in np.maximum(0.0, model.predict(frame))]


def predict_with_saved_random_forest(future_weather, latitude, longitude, model_path=MODEL_PATH):
    """Load the trusted project model and predict the next 24 hourly PM2.5 values.

    Pickle-based joblib files can execute code while loading. Only load the model
    supplied for this project or another model from a source you trust.
    """
    weather = future_hours(future_weather)
    features = [make_model_features(row, latitude, longitude) for row in weather]
    values = predict_model_features(features, model_path)
    return [{"model_used": "Random Forest (trained artifact)", "prediction_for": row["observed_at"],
             "predicted_pm25": float(value)} for row, value in zip(weather, values)]


def _linear_features(stamp, previous, temperature, humidity, wind_speed):
    return [float(previous[-1]), float(np.mean(previous[-6:])), stamp.hour, stamp.timetuple().tm_yday,
            float(temperature), float(humidity), float(wind_speed)]


def predict_with_linear_regression(history, future_weather):
    """Train a separate linear baseline from local history when enough rows exist."""
    usable = [row for row in history if all(row.get(key) is not None for key in
              ("pm25", "temperature", "humidity", "wind_speed"))]
    usable.sort(key=lambda row: row["recorded_at"])
    if len(usable) < 50:
        raise ValueError("Linear Regression needs at least 50 historical hourly readings with weather values.")
    names = ["pm25_lag1", "pm25_mean6", "hour", "day_of_year", "temperature", "humidity", "wind_speed"]
    xs, ys = [], []
    for i in range(6, len(usable)):
        row = usable[i]
        previous = [float(item["pm25"]) for item in usable[:i]]
        xs.append(_linear_features(row["recorded_at"], previous, row["temperature"], row["humidity"], row["wind_speed"]))
        ys.append(float(row["pm25"]))
    model = LinearRegression().fit(pd.DataFrame(xs, columns=names), ys)
    weather = future_hours(future_weather)
    previous = [float(row["pm25"]) for row in usable[-24:]]
    output = []
    for row in weather:
        features = _linear_features(row["observed_at"], previous, row["temperature_c"],
                                    row["relative_humidity_pct"], row["wind_speed_10m_kmh"])
        value = max(0.0, float(model.predict(pd.DataFrame([features], columns=names))[0]))
        output.append({"model_used": "Linear Regression", "prediction_for": row["observed_at"], "predicted_pm25": value})
        previous.append(value)
    return output


def advisory(value):
    if value >= 75:
        return "Higher estimated PM2.5: consider reducing prolonged outdoor exertion and check local health guidance."
    if value >= 35:
        return "Moderate estimated PM2.5: people sensitive to pollution may prefer lighter outdoor activity."
    return "Lower estimated PM2.5 in this model output. Local conditions can differ from the forecast."
