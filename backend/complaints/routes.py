"""Citizen submission and admin-managed complaint tracking."""

from pathlib import Path
import math
from uuid import uuid4

from flask import Blueprint, abort, current_app, flash, redirect, request, send_from_directory, session, url_for
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.utils import secure_filename

from backend.db import get_connection

complaints_bp = Blueprint("complaints", __name__, url_prefix="/complaints")
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
VALID_STATUSES = {"Pending", "In Progress", "Resolved"}
VALID_TYPES = {"Vehicle emissions", "Industrial smoke", "Construction dust", "Open waste burning", "Other"}


def _signed_in():
    return bool(session.get("user_id"))


@complaints_bp.route("/", methods=["GET", "POST"])
def index():
    if not _signed_in():
        return redirect("/login")

    if request.method == "POST":
        category = request.form.get("complaint_type", "").strip()
        description = request.form.get("description", "").strip()
        location = request.form.get("location", "").strip()
        lat_text, lon_text = request.form.get("latitude", "").strip(), request.form.get("longitude", "").strip()
        if category not in VALID_TYPES or not description or len(description) > 5000 or not location or len(location) > 150:
            flash("Choose a complaint type and enter a location and description (up to 5,000 characters).", "danger")
            return redirect(url_for("complaints.index"))
        try:
            latitude = float(lat_text) if lat_text else None
            longitude = float(lon_text) if lon_text else None
            if (latitude is None) != (longitude is None):
                raise ValueError
            if latitude is not None and not (math.isfinite(latitude) and math.isfinite(longitude)
                                             and -90 <= latitude <= 90 and -180 <= longitude <= 180):
                raise ValueError
        except ValueError:
            flash("Enter a valid latitude and longitude, or leave both blank.", "danger")
            return redirect(url_for("complaints.index"))

        saved_path = None
        upload = request.files.get("photo")
        if upload and upload.filename:
            safe_name = secure_filename(upload.filename)
            suffix = safe_name.rsplit(".", 1)[-1].lower() if "." in safe_name else ""
            if suffix not in ALLOWED_EXTENSIONS:
                flash("Upload a JPG, PNG, or WebP image.", "danger")
                return redirect(url_for("complaints.index"))
            suffix = "jpg" if suffix in {"jpg", "jpeg"} else suffix
            filename = f"{uuid4().hex}.{suffix}"
            destination = Path(current_app.config["UPLOAD_FOLDER"]) / filename
            try:
                image = Image.open(upload.stream)
                image.verify()
                upload.stream.seek(0)
                image = ImageOps.exif_transpose(Image.open(upload.stream))
                image.thumbnail((3000, 3000))
                if suffix in {"jpg", "jpeg"}:
                    image.convert("RGB").save(destination, format="JPEG", quality=88, optimize=True)
                elif suffix == "png":
                    image.save(destination, format="PNG", optimize=True)
                else:
                    image.save(destination, format="WEBP", quality=88, method=6)
            except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
                flash("The uploaded file is not a valid supported image.", "danger")
                return redirect(url_for("complaints.index"))
            saved_path = filename

        conn = get_connection()
        try:
            conn.execute(
                """INSERT INTO complaints (user_id, complaint_type, description, location, latitude, longitude, photo_path)
                   VALUES (%s, %s, %s, %s, %s, %s, %s)""",
                (session["user_id"], category, description, location, latitude, longitude, saved_path),
            )
            conn.commit()
            flash("Complaint recorded in AirGuard. This does not send it to an authority.", "success")
        finally:
            conn.close()
        return redirect(url_for("complaints.index"))

    return redirect("/complaints-view")


@complaints_bp.post("/<int:complaint_id>/update")
def update(complaint_id: int):
    if not _signed_in():
        return redirect(url_for("auth.login"))
    if session.get("role") != "admin":
        abort(403)
    status = request.form.get("status", "")
    action = request.form.get("action_taken", "").strip()
    if status not in VALID_STATUSES or len(action) > 5000:
        flash("Choose a valid status and keep the action note under 5,000 characters.", "danger")
        return redirect(url_for("complaints.index"))
    conn = get_connection()
    try:
        result = conn.execute(
            "UPDATE complaints SET status = %s, action_taken = %s, updated_at = CURRENT_TIMESTAMP WHERE complaint_id = %s",
            (status, action or None, complaint_id),
        )
        conn.commit()
        if result.rowcount == 0:
            flash("Complaint not found.", "warning")
        else:
            flash("Complaint status and action note updated.", "success")
    finally:
        conn.close()
    return redirect(url_for("complaints.index"))


@complaints_bp.get("/photo/<filename>")
def photo(filename: str):
    if not _signed_in():
        return redirect(url_for("auth.login"))
    conn = get_connection()
    try:
        row = conn.execute("SELECT user_id FROM complaints WHERE photo_path = %s", (filename,)).fetchone()
    finally:
        conn.close()
    if not row or (session.get("role") != "admin" and row["user_id"] != session.get("user_id")):
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], filename, as_attachment=False)
