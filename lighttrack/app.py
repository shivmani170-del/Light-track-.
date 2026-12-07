"""LightTrack – Smart Streetlight Fault Reporting & Management System."""

import csv
import io
import os
import re
import uuid
from datetime import datetime
from functools import wraps

from flask import (
    Flask,
    Response,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask import send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from config import Config
from db import close_db, execute_write, query_all, query_one
from init_db import init_database

app = Flask(__name__)
app.config.from_object(Config)
app.teardown_appcontext(close_db)


@app.get("/media/<path:filename>")
def uploaded_media(filename: str):
    """Serve complaint photos from the configured writable data directory."""
    return send_from_directory(Config.UPLOAD_FOLDER, filename)


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS


def is_valid_image_bytes(stream) -> bool:
    """Validate basic magic bytes for PNG, JPEG, and WEBP images."""
    pos = stream.tell()
    header = stream.read(16)
    stream.seek(pos)
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return True
    if header.startswith(b"\xff\xd8\xff"):
        return True
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return True
    return False


def get_configured_admin() -> dict:
    """Fetch the primary administrator record from DB, synced with Config display identity."""
    admin = query_one("SELECT id, full_name, username, email, role, initials, last_login FROM administrators ORDER BY id ASC LIMIT 1")
    if admin:
        admin["full_name"] = Config.ADMIN_NAME
        admin["initials"] = Config.ADMIN_INITIALS
        admin["role"] = Config.ADMIN_ROLE
        return admin
    return {
        "id": None,
        "full_name": Config.ADMIN_NAME,
        "username": Config.get_admin_username(),
        "email": Config.ADMIN_EMAIL,
        "role": Config.ADMIN_ROLE,
        "initials": Config.ADMIN_INITIALS,
        "last_login": None,
    }


@app.context_processor
def inject_global_context():
    return {
        "admin_identity": get_configured_admin(),
        "app_name": Config.APP_NAME,
    }


@app.errorhandler(RequestEntityTooLarge)
def handle_file_too_large(_error):
    if request.path.startswith("/api/"):
        return jsonify({"error": "Uploaded file exceeds the 5 MB size limit."}), 413
    flash("Uploaded file exceeds the 5 MB size limit.", "danger")
    return redirect(request.referrer or url_for("report_fault"))


@app.get("/healthz")
def health_check():
    return {"status": "ok"}, 200


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin_id"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            flash("Please sign in to access the Admin Dashboard.", "warning")
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)

    return wrapper


def generate_complaint_code() -> str:
    """Generate a unique readable complaint code such as LT-2026-1011."""
    year = datetime.now().year
    row = query_one("SELECT MAX(id) AS max_id FROM complaints")
    next_seq = 1001 + (row["max_id"] or 0)
    code = f"LT-{year}-{next_seq}"
    while query_one("SELECT id FROM complaints WHERE complaint_code = ?", (code,)):
        next_seq += 1
        code = f"LT-{year}-{next_seq}"
    return code


def compute_stats() -> dict:
    rows = query_all("SELECT status, COUNT(*) AS cnt FROM complaints GROUP BY status")
    counts = {r["status"]: r["cnt"] for r in rows}
    total = sum(counts.values())
    resolved = counts.get("Resolved", 0)
    rejected = counts.get("Rejected", 0)
    pending = counts.get("Submitted", 0) + counts.get("Under Review", 0)
    in_progress = counts.get("Assigned", 0) + counts.get("In Progress", 0)
    return {
        "total": total,
        "resolved": resolved,
        "rejected": rejected,
        "pending": pending,
        "in_progress": in_progress,
        "open_total": pending + in_progress,
    }


# ---------------------------------------------------------------------------
# Citizen Portal Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    stats = compute_stats()
    recent_complaints = query_all(
        """
        SELECT complaint_code, category, area_name, description, photo_path,
               latitude, longitude, status, created_at
        FROM complaints
        ORDER BY datetime(created_at) DESC, id DESC
        LIMIT 6
        """
    )
    map_complaints = query_all(
        """
        SELECT complaint_code, category, area_name, latitude, longitude, status
        FROM complaints
        ORDER BY id DESC
        """
    )
    return render_template(
        "index.html",
        stats=stats,
        recent_complaints=recent_complaints,
        map_complaints=map_complaints,
        default_center=Config.DEFAULT_MAP_CENTER,
    )


@app.route("/report")
def report_fault():
    return render_template(
        "report.html",
        categories=Config.FAULT_CATEGORIES,
        default_center=Config.DEFAULT_MAP_CENTER,
    )


@app.route("/api/complaints", methods=["POST"])
def api_create_complaint():
    full_name = (request.form.get("full_name") or "").strip()
    mobile_number = (request.form.get("mobile_number") or "").strip()
    area_name = (request.form.get("area_name") or "").strip()
    category = (request.form.get("category") or "").strip()
    description = (request.form.get("description") or "").strip()
    lat_raw = request.form.get("latitude")
    lng_raw = request.form.get("longitude")
    photo = request.files.get("photo")

    if len(full_name) < 2 or len(full_name) > 100:
        return jsonify({"error": "Full name must be between 2 and 100 characters."}), 400
    digits_only = re.sub(r"\D", "", mobile_number)
    if len(digits_only) < 8 or len(digits_only) > 15:
        return jsonify({"error": "Please provide a valid mobile number (8-15 digits)."}), 400
    if len(area_name) < 3 or len(area_name) > 150:
        return jsonify({"error": "Street / Area name must be between 3 and 150 characters."}), 400
    if category not in Config.FAULT_CATEGORIES:
        return jsonify({"error": "Invalid fault category selected."}), 400
    if len(description) < 10 or len(description) > 1000:
        return jsonify({"error": "Description must be between 10 and 1000 characters."}), 400

    try:
        latitude = float(lat_raw)
        longitude = float(lng_raw)
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({"error": "Valid GPS latitude and longitude are required."}), 400

    if not photo or not photo.filename:
        return jsonify({"error": "A photograph of the faulty streetlight is required."}), 400
    if not allowed_file(photo.filename) or not is_valid_image_bytes(photo.stream):
        return jsonify({"error": "Unsupported image file. Allowed formats: PNG, JPG, JPEG, WEBP."}), 400

    ext = photo.filename.rsplit(".", 1)[1].lower()
    safe_name = f"{uuid.uuid4().hex}_{secure_filename(photo.filename.rsplit('.', 1)[0])[:32]}.{ext}"
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    save_path = os.path.join(Config.UPLOAD_FOLDER, safe_name)
    photo.save(save_path)
    relative_photo_path = f"uploads/complaints/{safe_name}"

    timestamp = now_str()
    user = query_one("SELECT id FROM users WHERE mobile_number = ?", (mobile_number,))
    if user:
        user_id = user["id"]
    else:
        user_id = execute_write(
            "INSERT INTO users (full_name, mobile_number, created_at) VALUES (?, ?, ?)",
            (full_name, mobile_number, timestamp),
        )

    priority = "Urgent" if category in ("Broken Wiring", "Damaged Streetlight Pole") else "Normal"
    complaint_code = generate_complaint_code()
    complaint_id = execute_write(
        """
        INSERT INTO complaints (
            complaint_code, user_id, reporter_name, mobile_number,
            area_name, category, description, photo_path,
            latitude, longitude, status, priority, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Submitted', ?, ?, ?)
        """,
        (
            complaint_code,
            user_id,
            full_name,
            mobile_number,
            area_name,
            category,
            description,
            relative_photo_path,
            latitude,
            longitude,
            priority,
            timestamp,
            timestamp,
        ),
    )

    execute_write(
        """
        INSERT INTO complaint_status_history (complaint_id, status, remarks, updated_by, created_at)
        VALUES (?, 'Submitted', ?, ?, ?)
        """,
        (
            complaint_id,
            "Citizen submitted streetlight fault report with GPS coordinates and photograph.",
            full_name,
            timestamp,
        ),
    )

    admin = get_configured_admin()
    execute_write(
        """
        INSERT INTO notifications (
            complaint_id, complaint_code, title, message,
            recipient_type, recipient_name, notification_type, is_read, created_at
        ) VALUES (?, ?, ?, ?, 'admin', ?, ?, 0, ?)
        """,
        (
            complaint_id,
            complaint_code,
            "New Streetlight Fault Reported",
            f"Citizen {full_name} reported '{category}' at {area_name} ({complaint_code}). Routed to {admin['full_name']}.",
            admin["full_name"],
            "danger" if priority == "Urgent" else "info",
            timestamp,
        ),
    )

    created = query_one("SELECT * FROM complaints WHERE id = ?", (complaint_id,))
    return jsonify({"message": "Complaint registered successfully.", "complaint": created}), 201


@app.route("/track")
def track_complaint():
    code = (request.args.get("id") or "").strip().upper()
    if code:
        return redirect(url_for("track_complaint_by_id", complaint_code=code))
    sample_codes = query_all(
        "SELECT complaint_code, status FROM complaints ORDER BY id ASC LIMIT 5"
    )
    return render_template("track.html", complaint=None, history=[], searched_code="", sample_codes=sample_codes)


@app.route("/track/<complaint_code>")
def track_complaint_by_id(complaint_code: str):
    code = complaint_code.strip().upper()
    complaint = query_one(
        """
        SELECT c.*, ms.full_name AS staff_name, ms.phone AS staff_phone,
               ms.specialty AS staff_specialty, ms.assigned_zone AS staff_zone
        FROM complaints c
        LEFT JOIN maintenance_staff ms ON c.assigned_staff_id = ms.id
        WHERE UPPER(c.complaint_code) = ?
        """,
        (code,),
    )
    history = []
    if complaint:
        history = query_all(
            """
            SELECT status, remarks, updated_by, created_at
            FROM complaint_status_history
            WHERE complaint_id = ?
            ORDER BY id ASC
            """,
            (complaint["id"],),
        )
    sample_codes = query_all(
        "SELECT complaint_code, status FROM complaints ORDER BY id ASC LIMIT 5"
    )
    return render_template(
        "track.html",
        complaint=complaint,
        history=history,
        searched_code=code,
        sample_codes=sample_codes,
    )


@app.route("/api/notifications")
def api_public_notifications():
    limit = min(int(request.args.get("limit", 8)), 20)
    notifications = query_all(
        """
        SELECT id, complaint_code, title, message, notification_type, is_read, created_at
        FROM notifications
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    )
    unread_row = query_one("SELECT COUNT(*) AS cnt FROM notifications WHERE is_read = 0")
    return jsonify({"notifications": notifications, "unread_count": unread_row["cnt"] if unread_row else 0})


# ---------------------------------------------------------------------------
# Admin Authentication & Dashboard Routes
# ---------------------------------------------------------------------------

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("admin_id"):
        return redirect(url_for("admin_dashboard"))

    error = None
    if request.method == "POST":
        identifier = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        admin = query_one(
            "SELECT * FROM administrators WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?)",
            (identifier, identifier),
        )
        if admin and check_password_hash(admin["password_hash"], password):
            session["admin_id"] = admin["id"]
            session["admin_name"] = Config.ADMIN_NAME
            execute_write("UPDATE administrators SET last_login = ? WHERE id = ?", (now_str(), admin["id"]))
            flash(f"Welcome back, {Config.ADMIN_NAME}!", "success")
            return redirect(url_for("admin_dashboard"))
        error = "Invalid username/email or password."

    return render_template("admin_login.html", error=error)


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    flash("Signed out of LightTrack Admin Dashboard.", "info")
    return redirect(url_for("admin_login"))


@app.route("/admin")
@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    admin = get_configured_admin()
    return render_template(
        "admin_dashboard.html",
        admin=admin,
        statuses=Config.COMPLAINT_STATUSES,
        default_center=Config.DEFAULT_MAP_CENTER,
    )


@app.route("/api/admin/complaints")
@admin_required
def api_admin_list_complaints():
    complaints = query_all(
        """
        SELECT c.*, ms.full_name AS staff_name, ms.phone AS staff_phone, ms.assigned_zone AS staff_zone
        FROM complaints c
        LEFT JOIN maintenance_staff ms ON c.assigned_staff_id = ms.id
        ORDER BY datetime(c.created_at) DESC, c.id DESC
        """
    )
    return jsonify({"complaints": complaints})


@app.route("/api/admin/complaints/<int:complaint_id>", methods=["PUT"])
@admin_required
def api_admin_update_complaint(complaint_id: int):
    existing = query_one("SELECT * FROM complaints WHERE id = ?", (complaint_id,))
    if not existing:
        return jsonify({"error": "Complaint not found."}), 404

    payload = request.get_json(silent=True) or {}
    new_status = (payload.get("status") or existing["status"]).strip()
    if new_status not in Config.COMPLAINT_STATUSES:
        return jsonify({"error": "Invalid complaint status."}), 400

    staff_raw = payload.get("assigned_staff_id")
    staff_id = int(staff_raw) if staff_raw not in (None, "", "null") else None
    staff_member = None
    if staff_id is not None:
        staff_member = query_one("SELECT id, full_name FROM maintenance_staff WHERE id = ?", (staff_id,))
        if not staff_member:
            return jsonify({"error": "Selected maintenance staff member does not exist."}), 400

    eta_date = (payload.get("expected_resolution_date") or "").strip() or None
    remarks = (payload.get("admin_remarks") or "").strip()[:1000]
    timestamp = now_str()
    admin = get_configured_admin()

    execute_write(
        """
        UPDATE complaints
        SET status = ?, assigned_staff_id = ?, expected_resolution_date = ?,
            admin_remarks = ?, updated_at = ?
        WHERE id = ?
        """,
        (new_status, staff_id, eta_date, remarks, timestamp, complaint_id),
    )

    history_note = remarks or f"Updated by {admin['full_name']}."
    if staff_member and existing["assigned_staff_id"] != staff_id:
        history_note = f"Assigned to {staff_member['full_name']}. {history_note}".strip()

    execute_write(
        """
        INSERT INTO complaint_status_history (complaint_id, status, remarks, updated_by, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (complaint_id, new_status, history_note, admin["full_name"], timestamp),
    )

    # Create targeted notifications for status change / staff assignment / resolution
    if staff_member and existing["assigned_staff_id"] != staff_id:
        execute_write(
            """
            INSERT INTO notifications (
                complaint_id, complaint_code, title, message,
                recipient_type, recipient_name, notification_type, is_read, created_at
            ) VALUES (?, ?, ?, ?, 'admin', ?, 'info', 0, ?)
            """,
            (
                complaint_id,
                existing["complaint_code"],
                "Maintenance Team Assigned",
                f"{admin['full_name']} assigned {existing['complaint_code']} ({existing['area_name']}) to {staff_member['full_name']}.",
                admin["full_name"],
                timestamp,
            ),
        )

    if new_status != existing["status"]:
        ntype = "success" if new_status == "Resolved" else ("danger" if new_status == "Rejected" else "warning")
        title = "Complaint Resolved" if new_status == "Resolved" else f"Status Changed to {new_status}"
        execute_write(
            """
            INSERT INTO notifications (
                complaint_id, complaint_code, title, message,
                recipient_type, recipient_name, notification_type, is_read, created_at
            ) VALUES (?, ?, ?, ?, 'admin', ?, ?, 0, ?)
            """,
            (
                complaint_id,
                existing["complaint_code"],
                title,
                f"{admin['full_name']} updated {existing['complaint_code']} from {existing['status']} to {new_status}.",
                admin["full_name"],
                ntype,
                timestamp,
            ),
        )

    updated = query_one(
        """
        SELECT c.*, ms.full_name AS staff_name
        FROM complaints c
        LEFT JOIN maintenance_staff ms ON c.assigned_staff_id = ms.id
        WHERE c.id = ?
        """,
        (complaint_id,),
    )
    return jsonify({"message": "Complaint updated successfully.", "complaint": updated})


@app.route("/api/admin/complaints/<int:complaint_id>", methods=["DELETE"])
@admin_required
def api_admin_delete_complaint(complaint_id: int):
    existing = query_one("SELECT * FROM complaints WHERE id = ?", (complaint_id,))
    if not existing:
        return jsonify({"error": "Complaint not found."}), 404

    photo_path = existing.get("photo_path") or ""
    execute_write("DELETE FROM complaints WHERE id = ?", (complaint_id,))

    if photo_path and not os.path.basename(photo_path).startswith("sample_"):
        abs_path = os.path.join(Config.UPLOAD_FOLDER, os.path.basename(photo_path))
        if os.path.exists(abs_path):
            try:
                os.remove(abs_path)
            except OSError:
                pass

    return jsonify({"message": f"Complaint {existing['complaint_code']} deleted."})


@app.route("/admin/export-csv")
@admin_required
def admin_export_csv():
    search = (request.args.get("search") or "").strip().lower()
    status = (request.args.get("status") or "").strip()
    area = (request.args.get("area") or "").strip()
    date_from = (request.args.get("date_from") or "").strip()
    date_to = (request.args.get("date_to") or "").strip()

    rows = query_all(
        """
        SELECT c.complaint_code, c.reporter_name, c.mobile_number, c.area_name,
               c.category, c.description, c.latitude, c.longitude,
               c.status, c.priority, COALESCE(ms.full_name, 'Unassigned') AS assigned_staff,
               COALESCE(c.expected_resolution_date, '') AS expected_resolution_date,
               COALESCE(c.admin_remarks, '') AS admin_remarks,
               c.created_at, c.updated_at
        FROM complaints c
        LEFT JOIN maintenance_staff ms ON c.assigned_staff_id = ms.id
        ORDER BY datetime(c.created_at) DESC
        """
    )

    filtered = []
    for r in rows:
        if search:
            hay = f"{r['complaint_code']} {r['reporter_name']} {r['area_name']} {r['category']}".lower()
            if search not in hay:
                continue
        if status and r["status"] != status:
            continue
        if area and r["area_name"] != area:
            continue
        cdate = (r["created_at"] or "")[:10]
        if date_from and cdate < date_from:
            continue
        if date_to and cdate > date_to:
            continue
        filtered.append(r)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Complaint ID",
        "Citizen Name",
        "Mobile Number",
        "Street / Area",
        "Category",
        "Description",
        "Latitude",
        "Longitude",
        "Status",
        "Priority",
        "Assigned Staff",
        "Expected Resolution Date",
        "Admin Remarks",
        "Submitted At",
        "Last Updated",
    ])
    for r in filtered:
        writer.writerow([
            r["complaint_code"],
            r["reporter_name"],
            r["mobile_number"],
            r["area_name"],
            r["category"],
            r["description"],
            r["latitude"],
            r["longitude"],
            r["status"],
            r["priority"],
            r["assigned_staff"],
            r["expected_resolution_date"],
            r["admin_remarks"],
            r["created_at"],
            r["updated_at"],
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=lighttrack_complaints_report.csv"},
    )


@app.route("/api/admin/analytics")
@admin_required
def api_admin_analytics():
    summary = compute_stats()

    over_time_rows = query_all(
        """
        SELECT substr(created_at, 1, 10) AS day, COUNT(*) AS cnt
        FROM complaints
        GROUP BY substr(created_at, 1, 10)
        ORDER BY day ASC
        """
    )
    by_area_rows = query_all(
        """
        SELECT area_name,
               COUNT(*) AS total_count,
               SUM(CASE WHEN status = 'Resolved' THEN 1 ELSE 0 END) AS resolved_count,
               SUM(CASE WHEN status NOT IN ('Resolved', 'Rejected') THEN 1 ELSE 0 END) AS active_count
        FROM complaints
        GROUP BY area_name
        ORDER BY total_count DESC
        """
    )
    by_cat_rows = query_all(
        """
        SELECT category, COUNT(*) AS cnt
        FROM complaints
        GROUP BY category
        ORDER BY cnt DESC
        """
    )

    return jsonify(
        {
            "summary": summary,
            "over_time": {
                "labels": [r["day"] for r in over_time_rows],
                "values": [r["cnt"] for r in over_time_rows],
            },
            "by_area": {
                "labels": [r["area_name"] for r in by_area_rows],
                "values": [r["total_count"] for r in by_area_rows],
            },
            "by_category": {
                "labels": [r["category"] for r in by_cat_rows],
                "values": [r["cnt"] for r in by_cat_rows],
            },
            "area_hotspots": by_area_rows,
        }
    )


@app.route("/api/admin/staff", methods=["GET"])
@admin_required
def api_admin_list_staff():
    staff = query_all("SELECT * FROM maintenance_staff ORDER BY id ASC")
    return jsonify({"staff": staff})


@app.route("/api/admin/staff", methods=["POST"])
@admin_required
def api_admin_add_staff():
    payload = request.get_json(silent=True) or {}
    full_name = (payload.get("full_name") or "").strip()
    phone = (payload.get("phone") or "").strip()
    email = (payload.get("email") or "").strip()
    specialty = (payload.get("specialty") or "").strip()
    assigned_zone = (payload.get("assigned_zone") or "").strip()

    if not all([full_name, phone, email, specialty, assigned_zone]):
        return jsonify({"error": "All staff fields are required."}), 400

    row = query_one("SELECT MAX(id) AS max_id FROM maintenance_staff")
    staff_code = f"STF-{101 + (row['max_id'] or 0)}"
    staff_id = execute_write(
        """
        INSERT INTO maintenance_staff (
            staff_code, full_name, phone, email, specialty, assigned_zone, status, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, 'Available', ?)
        """,
        (staff_code, full_name, phone, email, specialty, assigned_zone, now_str()),
    )
    created = query_one("SELECT * FROM maintenance_staff WHERE id = ?", (staff_id,))
    return jsonify({"message": "Staff member added.", "staff": created}), 201


@app.route("/api/admin/staff/<int:staff_id>", methods=["PUT"])
@admin_required
def api_admin_update_staff(staff_id: int):
    payload = request.get_json(silent=True) or {}
    status = (payload.get("status") or "").strip()
    if status not in ("Available", "On Duty", "Off Duty"):
        return jsonify({"error": "Invalid staff status."}), 400
    execute_write("UPDATE maintenance_staff SET status = ? WHERE id = ?", (status, staff_id))
    return jsonify({"message": "Staff status updated."})


@app.route("/api/admin/notifications")
@admin_required
def api_admin_notifications():
    notifications = query_all("SELECT * FROM notifications ORDER BY id DESC LIMIT 40")
    unread_row = query_one("SELECT COUNT(*) AS cnt FROM notifications WHERE is_read = 0")
    return jsonify({"notifications": notifications, "unread_count": unread_row["cnt"] if unread_row else 0})


@app.route("/api/admin/notifications/<int:notif_id>/read", methods=["POST"])
@admin_required
def api_admin_mark_notif_read(notif_id: int):
    execute_write("UPDATE notifications SET is_read = 1 WHERE id = ?", (notif_id,))
    return jsonify({"message": "Notification marked read."})


@app.route("/api/admin/notifications/read-all", methods=["POST"])
@admin_required
def api_admin_mark_all_read():
    execute_write("UPDATE notifications SET is_read = 1")
    return jsonify({"message": "All notifications marked read."})


@app.route("/api/admin/change-password", methods=["POST"])
@admin_required
def api_admin_change_password():
    payload = request.get_json(silent=True) or {}
    current_pw = payload.get("current_password") or ""
    new_pw = payload.get("new_password") or ""
    if len(new_pw) < 6:
        return jsonify({"error": "New password must be at least 6 characters long."}), 400

    admin = query_one("SELECT * FROM administrators WHERE id = ?", (session["admin_id"],))
    if not admin or not check_password_hash(admin["password_hash"], current_pw):
        return jsonify({"error": "Current password is incorrect."}), 400

    execute_write(
        "UPDATE administrators SET password_hash = ? WHERE id = ?",
        (generate_password_hash(new_pw), admin["id"]),
    )
    return jsonify({"message": "Password updated successfully."})


# Ensure database tables and initial seed exist on startup without overwriting existing admin name
init_database(seed=Config.SEED_SAMPLE_DATA)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")), debug=False)
