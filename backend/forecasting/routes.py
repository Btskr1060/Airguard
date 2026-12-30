"""On-demand model training, forecast storage, and forecast display."""

from flask import Blueprint, flash, redirect, request, session

from backend.data.providers import ProviderError, fetch_open_meteo_weather
from backend.db import get_connection

forecast_bp = Blueprint("forecast", __name__, url_prefix="/forecast")


@forecast_bp.route("/", methods=["GET", "POST"])
def index():
    if not session.get("user_id"):
        return redirect("/login")
    if request.method == "POST":
        conn = get_connection()
        try:
            selected = request.form.get("location", "").strip()
            if selected:
                history = conn.execute(
                    """SELECT recorded_at, pm25, temperature, humidity, wind_speed, source FROM air_quality_data
                       WHERE location = %s AND recorded_at <= CURRENT_TIMESTAMP AND source NOT ILIKE 'sample%%'
                       ORDER BY recorded_at DESC LIMIT 5000""", (selected,),
                ).fetchall()
                history.reverse()
                coords = conn.execute(
                    "SELECT latitude, longitude FROM air_quality_data WHERE location = %s AND latitude IS NOT NULL AND longitude IS NOT NULL ORDER BY recorded_at DESC LIMIT 1",
                    (selected,),
                ).fetchone()
                if not coords:
                    flash("This location has no stored coordinates for the Open-Meteo weather forecast.", "warning")
                else:
                    try:
                        from ml.forecast import (ModelArtifactError,
                                                 predict_with_linear_regression,
                                                 predict_with_saved_random_forest)
                        future_weather = fetch_open_meteo_weather(coords["latitude"], coords["longitude"])
                        predictions = predict_with_saved_random_forest(
                            future_weather, coords["latitude"], coords["longitude"])
                        try:
                            predictions.extend(predict_with_linear_regression(history, future_weather))
                        except ValueError as exc:
                            flash(f"Saved Random Forest completed; {exc}", "info")
                        for item in predictions:
                            conn.execute(
                                "INSERT INTO predictions (location, model_used, predicted_pm25, prediction_for) VALUES (%s, %s, %s, %s)",
                                (selected, item["model_used"], item["predicted_pm25"], item["prediction_for"]),
                            )
                        conn.commit()
                        flash("Saved Random Forest forecasts were generated for the next 24 hours.", "success")
                    except ImportError as exc:
                        flash(f"Forecast model dependencies are blocked or missing: {exc}", "warning")
                    except (ValueError, ProviderError, ModelArtifactError) as exc:
                        flash(str(exc), "warning")
        finally:
            conn.close()
    return redirect("/forecast-view")
