# AirGuard 2.0

Sensor-free air quality monitoring, forecasting, health guidance, and citizen complaint tracking.

## PostgreSQL database setup

This project now uses PostgreSQL. The schema follows the supplied database design and creates four tables: `users`, `air_quality_data`, `predictions`, and `complaints`. The setup script creates the `airguard` database if needed, then applies `database/schema.sql`. It does not insert invented air readings.

1. Install and start PostgreSQL.
2. Edit the project `.env` file. Enter your local PostgreSQL password at `AIRGUARD_DB_PASSWORD` and replace the secret key placeholder with a long random value.
3. Create and activate a virtual environment, then install requirements and set up the database:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python database/setup_database.py
```

The script uses PostgreSQL on `127.0.0.1:5432` by default and connects as the configured user (default `postgres`). The `.env` file is ignored by Git. Keep the database password there; do not paste it into chat or commit it.

To enable OpenAQ refresh, set `AIRGUARD_OPENAQ_API_KEY` and comma-separated numeric `AIRGUARD_OPENAQ_LOCATIONS` values in `.env`. OpenAQ's API key is required. An administrator can then refresh the last 30 days of hourly readings from the Monitoring page. Matching historical weather fields are fetched from Open-Meteo when available.

There is no general CPCB credential or endpoint configured in this project. For CPCB data, an administrator can import a provider export as CSV using the column names in `database/cpcb_import_template.csv`; imported rows are labeled `CPCB CSV`. The application does not claim to pull directly from CPCB unless an authorized endpoint is configured in a future integration.

For an explicitly synthetic dashboard fixture, set `AIRGUARD_CONFIRM_SAMPLE_DATA=YES` in the current terminal and run `python database/seed_sample_data.py`. It inserts 72 rows labeled `Sample - not live`; forecast training excludes them. The script is never run by database setup.

## Export Tamil Nadu monitoring locations

Fill `AIRGUARD_OPENAQ_API_KEY` in `.env`, then run:

```powershell
python scripts/export_tamil_nadu_locations.py
```

The script writes OpenAQ locations to `database/tamil_nadu_locations.csv`. It filters using a broad Tamil Nadu coordinate box, which is approximate and may include stations near state borders. It does not print the API key or store it in the CSV. Your existing CPCB CSV remains separate.

## Run the application

```powershell
python app.py
```

Open `http://127.0.0.1:5000`, create a citizen account, and sign in. Citizen registration cannot create an administrator account. To provision an administrator, run `python database/create_admin.py`; enter the credentials in the local terminal prompt. The password is not echoed or stored in plaintext.

## Project layout

```text
AirGuard/
├── app.py
├── config.py
├── requirements.txt
├── database/                 # PostgreSQL schema and setup script
├── backend/auth/             # Registration and login
├── backend/data/             # Provider adapters
├── backend/forecasting/      # Forecast generation
├── backend/complaints/       # Citizen/admin complaint routes
├── frontend/templates/       # Flask/Jinja pages
├── frontend/static/          # CSS and JavaScript
├── ml/                       # Model utilities and artifacts
├── uploads/                  # Complaint photos; private local storage
└── tests/
```

## Data handling

- Data sources and observation times must be shown with every reading.
- Synthetic fixtures must have a source such as `Sample - not live`; they are not current or official measurements.
- Missing provider data should be displayed as unavailable, not replaced with a fabricated value.
- Citizen complaints are stored and tracked inside this app. They are not automatically sent to government authorities.
- Forecasts are estimates. Health guidance is general and should not be presented as medical advice.

## Included features

- Citizen registration and login use Werkzeug password hashes and CSRF-protected forms. Use `python database/create_admin.py` to provision an administrator from the local terminal; it prompts for the password without echoing it.
- Monitoring shows timestamped source data, a PM2.5 chart, and a map for records with coordinates.
- Admins can refresh OpenAQ hourly readings and matching Open-Meteo historical weather or import CPCB CSV exports.
- The forecast page uses the supplied trained Random Forest and trains a Linear Regression comparison from stored history. The Random Forest uses coordinates and calendar fields derived from each of the 24 forecast timestamps; Linear Regression additionally needs enough complete historical rows.
- Citizens can submit complaints with a description, location, coordinates, and optional image. Admins can update status and record remarks. Complaints stay inside AirGuard and are not automatically sent to authorities.
- The complaint map shows only reports with user-supplied coordinates.

The active supplied Random Forest artifact is `ml/models/airguard_model.pkl`, saved with scikit-learn 1.6.1. Its exact input columns are `latitude`, `longitude`, `hour`, `day`, `month`, and `dayofweek`. The forecast page checks this feature contract and the scikit-learn version before prediction. The earlier `airguard_rf_model.pkl` artifact is retained but is no longer used by the forecast page. Both are joblib/pickle-based files; only load model files from a trusted source.

To append model estimates to the supplied air-quality CSV, run this from the project root after installing the pinned requirements:

```powershell
python scripts/predict_csv.py
```

The script reads `ml/data/air_quality_input.csv`, predicts rows where `pollutant_id` is `PM2.5`, and writes `ml/data/airguard_model_predictions.csv`. `actual_pm25_avg` is copied from the source `pollutant_avg` column; `NA` values remain blank while a prediction is still produced. This target mapping is an assumption because the model artifact does not record a target name. Use `--input`, `--output`, or `--model` to provide alternate paths.

## Checks

After installing the application requirements, run the forecast unit checks with:

```powershell
python -m unittest discover -s tests -v
```

These checks use in-memory synthetic rows only. They do not insert data into PostgreSQL or show synthetic readings in the app. To run the CSV inference workflow, use `python scripts/predict_csv.py` as described above.
