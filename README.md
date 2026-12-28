# AirGuard 2.0

Sensor-free air quality monitoring, forecasting, health guidance, and citizen complaint tracking.

## Stage 1: project structure and database

This first stage creates the application folders and a MySQL schema matching the supplied database design document. It creates the database and its four specified tables without inserting invented pollution readings.

### Project layout

```text
AirGuard/
├── app.py
├── config.py
├── requirements.txt
├── .env.example
├── database/
│   └── schema.sql
├── backend/
│   ├── __init__.py
│   ├── auth/
│   ├── data/
│   ├── forecasting/
│   └── complaints/
├── frontend/
│   ├── static/css/
│   ├── static/js/
│   └── templates/
├── ml/
│   ├── data/
│   └── models/
├── uploads/                 # complaint photos; keep private
└── tests/
```

### Create the database

Install MySQL 8+, then run the script from a MySQL client:

```bash
mysql -u root -p < database/schema.sql
```

The schema creates the `airguard` database and the four specified tables: `users`, `air_quality_data`, `predictions`, and `complaints`. `complaints.user_id` references `users.user_id`.

### Data integrity notes

- `air_quality_data.source` identifies where each value came from. Use an explicit source value such as `Sample - not live` for fixtures.
- Forecast records store model name, generation time, and target time.
- Complaints are tracked inside AirGuard. The schema does not imply that a complaint is sent to an authority.
- Do not use the sample rows as live or official measurements.

Next stage: implement registration and login with password hashing, validation, and role checks.

## Stage 2: authentication

Citizen registration and login are now implemented against the documented `users` table. Passwords are stored using Werkzeug's password hash helpers, SQL uses parameters, sessions are cleared on login/logout, and forms have CSRF protection. Registration always creates a citizen account; it cannot grant administrator access.

To create the database, open the project `.env` file, replace `PASTE_YOUR_MYSQL_PASSWORD_HERE` with your local MySQL password, and replace the secret key placeholder with a long random value. Then run:

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python database/setup_database.py
```

The database setup script reads `AIRGUARD_DB_HOST`, `AIRGUARD_DB_PORT`, `AIRGUARD_DB_USER`, and `AIRGUARD_DB_PASSWORD` from `.env`, then executes `database/schema.sql`. The `.env` file is ignored by Git. Keep your password in that local file and do not paste it into chat.

To start the current app after the schema is installed:

```bash
python app.py
```

Open `http://127.0.0.1:5000`. Use the registration page to create the first citizen. Demo identities in the schema have no password and are not login accounts. For deployment, set `AIRGUARD_COOKIE_SECURE=1` behind HTTPS and use a production WSGI server.
