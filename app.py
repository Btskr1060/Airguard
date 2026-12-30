"""AirGuard Flask application factory, JSON API, and Vite SPA hosting."""

from pathlib import Path

from flask import Flask, jsonify, redirect, request, send_from_directory, url_for
from flask_wtf.csrf import CSRFError, CSRFProtect

from backend.api import api_bp
from backend.auth.routes import auth_bp
from backend.complaints.routes import complaints_bp
from backend.data.routes import data_bp
from backend.forecasting.routes import forecast_bp
from backend.db import DatabaseUnavailable

BASE_DIR = Path(__file__).resolve().parent
SPA_DIST = BASE_DIR / "frontend" / "dist"


def create_app() -> Flask:
    app = Flask(__name__, static_folder=None)
    app.config.from_object("config.Config")
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)
    CSRFProtect(app)
    app.register_blueprint(api_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(complaints_bp)
    app.register_blueprint(data_bp)
    app.register_blueprint(forecast_bp)

    def spa_available() -> bool:
        return (SPA_DIST / "index.html").is_file()

    def serve_spa():
        if not spa_available():
            return jsonify({"error": "Frontend build not found. Run 'npm run build --prefix frontend'."}), 503
        return send_from_directory(SPA_DIST, "index.html")

    @app.get("/health")
    def health_check():
        return {"status": "ok", "service": "AirGuard 2.0", "frontend": "vite-react" if spa_available() else "missing-build"}

    @app.get("/assets/<path:filename>")
    def spa_assets(filename: str):
        return send_from_directory(SPA_DIST / "assets", filename)

    @app.get("/")
    def index():
        return serve_spa()

    @app.get("/login")
    @app.get("/register")
    def spa_auth_routes():
        return serve_spa()

    @app.get("/dashboard")
    def dashboard():
        return serve_spa()

    @app.get("/app/<path:_subpath>")
    @app.get("/data-view")
    @app.get("/forecast-view")
    @app.get("/complaints-view")
    def spa_fallback(_subpath: str = ""):
        return serve_spa()

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        return jsonify({"error": error.description or "Invalid or missing CSRF token."}), 400

    @app.errorhandler(DatabaseUnavailable)
    def database_unavailable(_error):
        msg = "The database is unavailable. Check your .env settings and make sure PostgreSQL is running."
        return jsonify({"error": msg}), 503

    return app


if __name__ == "__main__":
    create_app().run()
