"""Citizen registration and role-aware login/logout routes."""

import re

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from backend.db import get_connection

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or len(name) > 120:
            flash("Enter a name with 1 to 120 characters.", "danger")
        elif not EMAIL_RE.fullmatch(email) or len(email) > 254:
            flash("Enter a valid email address.", "danger")
        elif len(password) < 10 or len(password) > 128:
            flash("Use a password between 10 and 128 characters.", "danger")
        else:
            conn = get_connection()
            try:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, 'citizen')",
                    (name, email, generate_password_hash(password)),
                )
                conn.commit()
                flash("Account created. You can sign in now.", "success")
                return redirect(url_for("auth.login"))
            except Exception as exc:
                conn.rollback()
                # Only duplicate email is shown as a user input problem; other errors propagate.
                if getattr(exc, "errno", None) == 1062:
                    flash("An account with that email already exists.", "danger")
                else:
                    raise
            finally:
                conn.close()
    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = get_connection()
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute(
                "SELECT user_id, name, email, password, role FROM users WHERE email = %s",
                (email,),
            )
            user = cursor.fetchone()
        finally:
            conn.close()
        if user and check_password_hash(user["password"], password):
            session.clear()
            session.permanent = True
            session.update(user_id=user["user_id"], full_name=user["name"], role=user["role"])
            return redirect(url_for("dashboard"))
        flash("Email or password was not recognized.", "danger")
    return render_template("login.html")


@auth_bp.post("/logout")
def logout():
    session.clear()
    flash("You have signed out.", "success")
    return redirect(url_for("auth.login"))
