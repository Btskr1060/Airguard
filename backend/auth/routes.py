"""Citizen registration and role-aware login/logout routes."""

import re

from flask import Blueprint, flash, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from backend.db import UniqueViolation, get_connection

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or len(name) > 100:
            flash("Enter a name with 1 to 100 characters.", "danger")
        elif not EMAIL_RE.fullmatch(email) or len(email) > 100:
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
            except UniqueViolation:
                conn.rollback()
                flash("An account with that email already exists.", "danger")
            finally:
                conn.close()
    return redirect("/register")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = get_connection()
        try:
            cursor = conn.cursor()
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
    return redirect("/login")


@auth_bp.post("/logout")
def logout():
    session.clear()
    flash("You have signed out.", "success")
    return redirect(url_for("auth.login"))
