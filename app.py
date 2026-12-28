"""AirGuard Flask entry point; routes are added in later development stages."""

from flask import Flask, redirect, render_template, session, url_for
from flask_wtf.csrf import CSRFProtect

from backend.auth.routes import auth_bp
from backend.db import DatabaseUnavailable


def create_app() -> Flask:
    app = Flask(__name__, template_folder="frontend/templates", static_folder="frontend/static")
    app.config.from_object("config.Config")
    CSRFProtect(app)
    app.register_blueprint(auth_bp)

    @app.get("/health")
    def health_check():
        return {"status": "ok", "service": "AirGuard 2.0"}

    @app.get("/")
    def index():
        if session.get("user_id"):
            return redirect(url_for("dashboard"))
        return redirect(url_for("auth.login"))

    @app.get("/dashboard")
    def dashboard():
        if not session.get("user_id"):
            return redirect(url_for("auth.login"))
        return render_template("dashboard.html", user=session)

    @app.errorhandler(DatabaseUnavailable)
    def database_unavailable(_error):
        return render_template("error.html", message="The database is unavailable. Check your .env settings and make sure MySQL is running."), 503

    return app


if __name__ == "__main__":
    create_app().run()
