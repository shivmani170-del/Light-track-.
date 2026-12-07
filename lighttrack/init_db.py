"""Database schema creation and sample data seeding for LightTrack."""

import os
import struct
import zlib
from datetime import datetime, timedelta

from config import Config
from db import get_db_connection


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    mobile_number TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS administrators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    username TEXT NOT NULL UNIQUE,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL,
    initials TEXT NOT NULL,
    last_login TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS maintenance_staff (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    staff_code TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    email TEXT NOT NULL,
    specialty TEXT NOT NULL,
    assigned_zone TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Available',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_code TEXT NOT NULL UNIQUE,
    user_id INTEGER NOT NULL,
    reporter_name TEXT NOT NULL,
    mobile_number TEXT NOT NULL,
    area_name TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    photo_path TEXT,
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'Submitted',
    priority TEXT NOT NULL DEFAULT 'Normal',
    assigned_staff_id INTEGER,
    expected_resolution_date TEXT,
    admin_remarks TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
    FOREIGN KEY (assigned_staff_id) REFERENCES maintenance_staff (id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS complaint_status_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id INTEGER NOT NULL,
    status TEXT NOT NULL,
    remarks TEXT,
    updated_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (complaint_id) REFERENCES complaints (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id INTEGER,
    complaint_code TEXT,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    recipient_type TEXT NOT NULL DEFAULT 'admin',
    recipient_name TEXT NOT NULL,
    notification_type TEXT NOT NULL DEFAULT 'info',
    is_read INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (complaint_id) REFERENCES complaints (id) ON DELETE CASCADE
);
"""


def _write_sample_png(filepath: str, theme: str = "night_outage") -> None:
    """Generate a crisp, valid PNG image illustrating a streetlight fault scenario."""
    if os.path.exists(filepath):
        return

    width, height = 480, 300
    themes = {
        "night_outage": ((15, 23, 42), (30, 41, 59), (100, 116, 139), False),
        "flicker": ((20, 33, 61), (37, 99, 235), (255, 201, 40), True),
        "pole_damage": ((28, 37, 54), (71, 85, 105), (240, 68, 56), False),
        "wiring": ((17, 24, 39), (55, 65, 81), (255, 201, 40), True),
        "resolved": ((15, 38, 58), (20, 184, 166), (255, 224, 102), True),
    }
    sky_top, sky_bottom, glow_color, lamp_lit = themes.get(theme, themes["night_outage"])

    rows = []
    pole_x = 240 if theme != "pole_damage" else 255
    for y in range(height):
        t = y / max(height - 1, 1)
        bg_r = int(sky_top[0] * (1 - t) + sky_bottom[0] * t)
        bg_g = int(sky_top[1] * (1 - t) + sky_bottom[1] * t)
        bg_b = int(sky_top[2] * (1 - t) + sky_bottom[2] * t)

        row = bytearray([0])  # filter type 0
        for x in range(width):
            r, g, b = bg_r, bg_g, bg_b

            # Road at bottom
            if y > 225:
                r, g, b = 30, 36, 48
                if 235 < y < 242 and (x // 35) % 2 == 0:
                    r, g, b = 226, 232, 240
            elif y > 218:
                r, g, b = 71, 85, 105

            # Distant buildings silhouette
            if 135 < y <= 218 and ((x // 45) % 3 == 0) and (x % 45 < 34):
                r, g, b = 22, 30, 46

            # Pole (tilted if pole_damage)
            lean = int((225 - y) * 0.14) if theme == "pole_damage" else 0
            px = pole_x + lean
            if 70 <= y <= 225 and abs(x - px) <= 4:
                r, g, b = 148, 163, 184

            # Lamp arm
            if 68 <= y <= 74 and (px - 4 <= x <= px + 54):
                r, g, b = 148, 163, 184

            # Lamp head
            lamp_cx, lamp_cy = px + 52, 78
            if abs(x - lamp_cx) <= 14 and abs(y - lamp_cy) <= 6:
                r, g, b = (255, 225, 120) if lamp_lit else (75, 85, 99)

            # Light cone / fault halo
            dx = x - lamp_cx
            dy = y - (lamp_cy + 6)
            if lamp_lit and 0 <= dy <= 145 and abs(dx) <= 16 + dy * 0.65:
                dist = (dx * dx + (dy * 0.65) ** 2) ** 0.5
                alpha = max(0.0, 1.0 - dist / 120.0) * 0.55
                r = min(255, int(r * (1 - alpha) + glow_color[0] * alpha))
                g = min(255, int(g * (1 - alpha) + glow_color[1] * alpha))
                b = min(255, int(b * (1 - alpha) + glow_color[2] * alpha))
            elif not lamp_lit and ((dx * dx + (y - lamp_cy) ** 2) <= 225):
                alpha = 0.25
                r = min(255, int(r * (1 - alpha) + glow_color[0] * alpha))
                g = min(255, int(g * (1 - alpha) + glow_color[1] * alpha))
                b = min(255, int(b * (1 - alpha) + glow_color[2] * alpha))

            # Hanging wire detail for wiring theme
            if theme == "wiring" and 74 <= y <= 148 and abs(x - (px + 28 + int(6 * ((y - 74) / 30)))) <= 1:
                r, g, b = 240, 68, 56

            row.extend((r, g, b))
        rows.append(bytes(row))

    raw_data = b"".join(rows)

    def _chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack("!I", len(data))
            + tag
            + data
            + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw_data, level=6))
        + _chunk(b"IEND", b"")
    )
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "wb") as f:
        f.write(png_bytes)


def init_database(seed: bool = True, db_path: str | None = None) -> None:
    """Create tables if missing and seed initial admin + sample records once."""
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    conn = get_db_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
        conn.commit()

        now = datetime.now()
        fmt = "%Y-%m-%d %H:%M:%S"

        # Seed default administrator if missing, or migrate legacy username to configured one.
        # Never overwrite password_hash when the configured username already matches.
        admin_username = Config.get_admin_username()
        admin_password_hash = Config.get_admin_password_hash()
        admin_row = conn.execute(
            "SELECT id, username FROM administrators ORDER BY id ASC LIMIT 1"
        ).fetchone()
        if admin_row is None:
            conn.execute(
                """
                INSERT INTO administrators (
                    full_name, username, email, password_hash, role, initials, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    Config.ADMIN_NAME,
                    admin_username,
                    Config.ADMIN_EMAIL,
                    admin_password_hash,
                    Config.ADMIN_ROLE,
                    Config.ADMIN_INITIALS,
                    now.strftime(fmt),
                ),
            )
            conn.commit()
        elif admin_row["username"] != admin_username:
            conn.execute(
                "UPDATE administrators SET username = ?, password_hash = ? WHERE id = ?",
                (admin_username, admin_password_hash, admin_row["id"]),
            )
            conn.commit()

        if not seed:
            return

        staff_count = conn.execute("SELECT COUNT(*) FROM maintenance_staff").fetchone()[0]
        if staff_count == 0:
            staff_records = [
                ("STF-101", "Rohan Kulkarni", "9820112233", "rohan.k@lighttrack.gov", "High-Mast & LED Fixtures", "MG Road & Central Ward", "On Duty"),
                ("STF-102", "Ananya Deshmukh", "9820445566", "ananya.d@lighttrack.gov", "Underground Cabling & Faults", "Station Road & East Zone", "Available"),
                ("STF-103", "Vikram Rathore", "9820778899", "vikram.r@lighttrack.gov", "Pole Structural Repair", "Lakeview Avenue & West Zone", "On Duty"),
                ("STF-104", "Meera Krishnan", "9820334455", "meera.k@lighttrack.gov", "Smart Sensor & Relay Control", "Tech Park & North Sector", "Available"),
                ("STF-105", "Arjun Patil", "9820667788", "arjun.p@lighttrack.gov", "Emergency Wiring & Grid", "Harbor Link & South Zone", "Available"),
            ]
            for idx, (code, name, phone, email, spec, zone, st) in enumerate(staff_records):
                conn.execute(
                    """
                    INSERT INTO maintenance_staff (
                        staff_code, full_name, phone, email, specialty, assigned_zone, status, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (code, name, phone, email, spec, zone, st, (now - timedelta(days=30 - idx)).strftime(fmt)),
                )
            conn.commit()

        complaint_count = conn.execute("SELECT COUNT(*) FROM complaints").fetchone()[0]
        if complaint_count == 0:
            # Generate sample streetlight fault PNGs
            sample_images = {
                "sample_outage_1.png": "night_outage",
                "sample_flicker_2.png": "flicker",
                "sample_pole_3.png": "pole_damage",
                "sample_wiring_4.png": "wiring",
                "sample_resolved_5.png": "resolved",
            }
            for filename, theme in sample_images.items():
                _write_sample_png(os.path.join(Config.UPLOAD_FOLDER, filename), theme)

            # Seed sample citizen users
            citizens = [
                ("Aarav Sharma", "9876543210"),
                ("Kavya Menon", "9819223344"),
                ("Siddharth Joshi", "9765432109"),
                ("Neha Verma", "9920118877"),
                ("Pranav Iyer", "9845001122"),
                ("Divya Kapoor", "9833445566"),
            ]
            user_ids = {}
            for idx, (cname, mobile) in enumerate(citizens):
                cur = conn.execute(
                    "INSERT INTO users (full_name, mobile_number, created_at) VALUES (?, ?, ?)",
                    (cname, mobile, (now - timedelta(days=12 - idx)).strftime(fmt)),
                )
                user_ids[cname] = cur.lastrowid
            conn.commit()

            staff_rows = conn.execute("SELECT id, full_name FROM maintenance_staff ORDER BY id").fetchall()
            staff_map = {row["full_name"]: row["id"] for row in staff_rows}

            sample_complaints = [
                {
                    "code": "LT-2026-1001",
                    "reporter": "Aarav Sharma",
                    "mobile": "9876543210",
                    "area": "MG Road, Central Ward",
                    "category": "Streetlight Not Working",
                    "desc": "Three consecutive LED streetlight poles near the central bus shelter have been completely dark for two nights, reducing pedestrian visibility.",
                    "photo": "uploads/complaints/sample_outage_1.png",
                    "lat": 19.0762,
                    "lng": 72.8774,
                    "status": "In Progress",
                    "priority": "High",
                    "staff": "Rohan Kulkarni",
                    "eta_days": 1,
                    "remarks": "Replacement LED driver modules dispatched with field team.",
                    "days_ago": 1,
                },
                {
                    "code": "LT-2026-1002",
                    "reporter": "Kavya Menon",
                    "mobile": "9819223344",
                    "area": "Station Road, East Zone",
                    "category": "Flickering Light",
                    "desc": "Pole #SR-14 flashes continuously every few seconds near the railway footbridge, causing glare for evening commuters.",
                    "photo": "uploads/complaints/sample_flicker_2.png",
                    "lat": 19.0825,
                    "lng": 72.8891,
                    "status": "Assigned",
                    "priority": "Normal",
                    "staff": "Ananya Deshmukh",
                    "eta_days": 2,
                    "remarks": "Assigned to East Zone cabling team for ballast and relay check.",
                    "days_ago": 2,
                },
                {
                    "code": "LT-2026-1003",
                    "reporter": "Siddharth Joshi",
                    "mobile": "9765432109",
                    "area": "Lakeview Avenue, West Zone",
                    "category": "Damaged Streetlight Pole",
                    "desc": "Base flange of streetlight pole near Gate 2 is bent after a delivery truck scraped the curb. Needs structural reinforcement.",
                    "photo": "uploads/complaints/sample_pole_3.png",
                    "lat": 19.0694,
                    "lng": 72.8632,
                    "status": "Under Review",
                    "priority": "Urgent",
                    "staff": None,
                    "eta_days": 2,
                    "remarks": "Structural inspection scheduled by municipal safety desk.",
                    "days_ago": 0,
                },
                {
                    "code": "LT-2026-1004",
                    "reporter": "Neha Verma",
                    "mobile": "9920118877",
                    "area": "Tech Park Phase 2, North Sector",
                    "category": "Broken Wiring",
                    "desc": "Junction box cover is missing and insulated wiring is hanging loose about 6 feet above the footpath.",
                    "photo": "uploads/complaints/sample_wiring_4.png",
                    "lat": 19.0942,
                    "lng": 72.8725,
                    "status": "Submitted",
                    "priority": "Urgent",
                    "staff": None,
                    "eta_days": None,
                    "remarks": "Awaiting initial triage.",
                    "days_ago": 0,
                },
                {
                    "code": "LT-2026-1005",
                    "reporter": "Pranav Iyer",
                    "mobile": "9845001122",
                    "area": "MG Road, Central Ward",
                    "category": "Streetlight Not Working",
                    "desc": "Corner intersection lamp outside City Library stays off after midnight timer cycle.",
                    "photo": "uploads/complaints/sample_resolved_5.png",
                    "lat": 19.0748,
                    "lng": 72.8798,
                    "status": "Resolved",
                    "priority": "Normal",
                    "staff": "Rohan Kulkarni",
                    "eta_days": -1,
                    "remarks": "Faulty photocell timer replaced and illumination verified at 100%.",
                    "days_ago": 5,
                },
                {
                    "code": "LT-2026-1006",
                    "reporter": "Divya Kapoor",
                    "mobile": "9833445566",
                    "area": "Harbor Link Road, South Zone",
                    "category": "Streetlight Not Working",
                    "desc": "Stretch of four streetlights along the pedestrian promenade is unlit near Pier 3.",
                    "photo": "uploads/complaints/sample_outage_1.png",
                    "lat": 19.0581,
                    "lng": 72.8819,
                    "status": "Resolved",
                    "priority": "High",
                    "staff": "Arjun Patil",
                    "eta_days": -2,
                    "remarks": "Feeder breaker reset and underground splice sealed.",
                    "days_ago": 7,
                },
                {
                    "code": "LT-2026-1007",
                    "reporter": "Aarav Sharma",
                    "mobile": "9876543210",
                    "area": "MG Road, Central Ward",
                    "category": "Flickering Light",
                    "desc": "Amber glow and intermittent flickering reported outside Central Market Gate.",
                    "photo": "uploads/complaints/sample_flicker_2.png",
                    "lat": 19.0775,
                    "lng": 72.8755,
                    "status": "Resolved",
                    "priority": "Normal",
                    "staff": "Meera Krishnan",
                    "eta_days": -3,
                    "remarks": "Smart controller firmware recalibrated and fixture tested.",
                    "days_ago": 9,
                },
                {
                    "code": "LT-2026-1008",
                    "reporter": "Kavya Menon",
                    "mobile": "9819223344",
                    "area": "Station Road, East Zone",
                    "category": "Other",
                    "desc": "Tree branches are obstructing the streetlight luminaire beam over the zebra crossing.",
                    "photo": "uploads/complaints/sample_outage_1.png",
                    "lat": 19.0804,
                    "lng": 72.8915,
                    "status": "Rejected",
                    "priority": "Normal",
                    "staff": None,
                    "eta_days": None,
                    "remarks": "Forwarded to Municipal Parks & Arboriculture Department as luminaire hardware is functional.",
                    "days_ago": 4,
                },
                {
                    "code": "LT-2026-1009",
                    "reporter": "Siddharth Joshi",
                    "mobile": "9765432109",
                    "area": "Lakeview Avenue, West Zone",
                    "category": "Broken Wiring",
                    "desc": "Exposed conduit near lakeside jogging track lamppost #LV-08.",
                    "photo": "uploads/complaints/sample_wiring_4.png",
                    "lat": 19.0715,
                    "lng": 72.8608,
                    "status": "In Progress",
                    "priority": "High",
                    "staff": "Vikram Rathore",
                    "eta_days": 1,
                    "remarks": "Protective PVC sleeve and weatherproof junction cap being installed.",
                    "days_ago": 3,
                },
                {
                    "code": "LT-2026-1010",
                    "reporter": "Neha Verma",
                    "mobile": "9920118877",
                    "area": "Tech Park Phase 2, North Sector",
                    "category": "Streetlight Not Working",
                    "desc": "Smart dimming pole #TP-22 stays at 0% brightness despite evening schedule.",
                    "photo": "uploads/complaints/sample_resolved_5.png",
                    "lat": 19.0910,
                    "lng": 72.8758,
                    "status": "Resolved",
                    "priority": "Normal",
                    "staff": "Meera Krishnan",
                    "eta_days": -1,
                    "remarks": "LoRaWAN lighting node rebooted and restored to dusk-to-dawn profile.",
                    "days_ago": 6,
                },
            ]

            for item in sample_complaints:
                created_dt = now - timedelta(days=item["days_ago"], hours=3)
                updated_dt = created_dt + timedelta(hours=4)
                eta_str = (
                    (now + timedelta(days=item["eta_days"])).strftime("%Y-%m-%d")
                    if item["eta_days"] is not None
                    else None
                )
                staff_id = staff_map.get(item["staff"]) if item["staff"] else None
                cur = conn.execute(
                    """
                    INSERT INTO complaints (
                        complaint_code, user_id, reporter_name, mobile_number,
                        area_name, category, description, photo_path,
                        latitude, longitude, status, priority, assigned_staff_id,
                        expected_resolution_date, admin_remarks, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["code"],
                        user_ids[item["reporter"]],
                        item["reporter"],
                        item["mobile"],
                        item["area"],
                        item["category"],
                        item["desc"],
                        item["photo"],
                        item["lat"],
                        item["lng"],
                        item["status"],
                        item["priority"],
                        staff_id,
                        eta_str,
                        item["remarks"],
                        created_dt.strftime(fmt),
                        updated_dt.strftime(fmt),
                    ),
                )
                cid = cur.lastrowid

                # Build realistic status timeline history
                trail = ["Submitted"]
                if item["status"] == "Under Review":
                    trail.append("Under Review")
                elif item["status"] == "Assigned":
                    trail.extend(["Under Review", "Assigned"])
                elif item["status"] == "In Progress":
                    trail.extend(["Under Review", "Assigned", "In Progress"])
                elif item["status"] == "Resolved":
                    trail.extend(["Under Review", "Assigned", "In Progress", "Resolved"])
                elif item["status"] == "Rejected":
                    trail.extend(["Under Review", "Rejected"])

                for step_idx, st in enumerate(trail):
                    step_time = (created_dt + timedelta(hours=step_idx * 3)).strftime(fmt)
                    actor = item["reporter"] if st == "Submitted" else Config.ADMIN_NAME
                    note = {
                        "Submitted": "Citizen submitted fault report with GPS coordinates and photo evidence.",
                        "Under Review": f"Reviewed by {Config.ADMIN_NAME} for severity and zone routing.",
                        "Assigned": f"Assigned to {item['staff']} for field inspection." if item["staff"] else "Assigned to maintenance unit.",
                        "In Progress": "Field maintenance team is actively repairing the streetlight fault.",
                        "Resolved": item["remarks"],
                        "Rejected": item["remarks"],
                    }[st]
                    conn.execute(
                        """
                        INSERT INTO complaint_status_history (
                            complaint_id, status, remarks, updated_by, created_at
                        ) VALUES (?, ?, ?, ?, ?)
                        """,
                        (cid, st, note, actor, step_time),
                    )

            # Seed realistic notifications referencing configured Admin Name
            recent_notifs = [
                (
                    4,
                    "LT-2026-1004",
                    "Urgent Fault Reported",
                    f"New Broken Wiring report LT-2026-1004 in Tech Park Phase 2 awaits review by {Config.ADMIN_NAME}.",
                    "admin",
                    Config.ADMIN_NAME,
                    "danger",
                    0,
                    (now - timedelta(minutes=25)).strftime(fmt),
                ),
                (
                    3,
                    "LT-2026-1003",
                    "Status Updated to Under Review",
                    f"{Config.ADMIN_NAME} marked Damaged Pole report LT-2026-1003 as Under Review.",
                    "admin",
                    Config.ADMIN_NAME,
                    "warning",
                    0,
                    (now - timedelta(hours=1)).strftime(fmt),
                ),
                (
                    2,
                    "LT-2026-1002",
                    "Maintenance Team Assigned",
                    f"{Config.ADMIN_NAME} assigned LT-2026-1002 (Station Road) to Ananya Deshmukh.",
                    "admin",
                    Config.ADMIN_NAME,
                    "info",
                    0,
                    (now - timedelta(hours=3)).strftime(fmt),
                ),
                (
                    5,
                    "LT-2026-1005",
                    "Complaint Resolved",
                    f"LT-2026-1005 on MG Road was verified and closed as Resolved by {Config.ADMIN_NAME}.",
                    "citizen",
                    "Pranav Iyer",
                    "success",
                    1,
                    (now - timedelta(days=1)).strftime(fmt),
                ),
            ]
            for cid, ccode, title, msg, rtype, rname, ntype, read_flag, cts in recent_notifs:
                conn.execute(
                    """
                    INSERT INTO notifications (
                        complaint_id, complaint_code, title, message,
                        recipient_type, recipient_name, notification_type, is_read, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (cid, ccode, title, msg, rtype, rname, ntype, read_flag, cts),
                )
            conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    init_database(seed=True)
    print(f"Database initialized at {Config.DATABASE_PATH} with admin '{Config.ADMIN_NAME}'.")
