"""Central configuration for LightTrack – Smart Streetlight Reporting System."""

import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def compute_initials(full_name: str) -> str:
    """Compute up to two uppercase initials from a full name."""
    parts = [part for part in full_name.strip().split() if part]
    if not parts:
        return "SS"
    if len(parts) == 1:
        return parts[0][:2].upper()
    return f"{parts[0][0]}{parts[-1][0]}".upper()


class Config:
    APP_NAME = "LightTrack – Smart Streetlight Reporting System"
    APP_SHORT_NAME = "LightTrack"

    # Central Administrator Identity Configuration
    # Change ADMIN_NAME here to update the default admin display name across the app.
    ADMIN_NAME = os.environ.get("LIGHTTRACK_ADMIN_NAME", "Shivmani Santosh")
    ADMIN_INITIALS = compute_initials(ADMIN_NAME)
    ADMIN_USERNAME = os.environ.get("LIGHTTRACK_ADMIN_USERNAME", "shivmani.santosh")
    ADMIN_EMAIL = os.environ.get("LIGHTTRACK_ADMIN_EMAIL", "admin@lighttrack.gov")
    ADMIN_DEFAULT_PASSWORD = os.environ.get("LIGHTTRACK_ADMIN_PASSWORD", "Admin@123")
    ADMIN_ROLE = "Municipal Lighting Administrator"

    # Security & Sessions
    SECRET_KEY = os.environ.get(
        "LIGHTTRACK_SECRET_KEY",
        "dev-only-change-me",
    )
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("RENDER", "").lower() == "true"

    # Database & Uploads
    DATA_DIR = os.environ.get("LIGHTTRACK_DATA_DIR", BASE_DIR)
    DATABASE_PATH = os.environ.get("LIGHTTRACK_DATABASE_PATH", os.path.join(DATA_DIR, "lighttrack.db"))
    UPLOAD_FOLDER = os.environ.get(
        "LIGHTTRACK_UPLOAD_FOLDER",
        os.path.join(DATA_DIR, "uploads", "complaints") if DATA_DIR != BASE_DIR
        else os.path.join(BASE_DIR, "static", "uploads", "complaints"),
    )
    SEED_SAMPLE_DATA = os.environ.get("LIGHTTRACK_SEED_SAMPLE_DATA", "true").lower() in {"1", "true", "yes"}
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB max photo upload

    # Domain Constants
    FAULT_CATEGORIES = [
        "Streetlight Not Working",
        "Flickering Light",
        "Damaged Streetlight Pole",
        "Broken Wiring",
        "Other",
    ]
    COMPLAINT_STATUSES = [
        "Submitted",
        "Under Review",
        "Assigned",
        "In Progress",
        "Resolved",
        "Rejected",
    ]
    DEFAULT_MAP_CENTER = {"lat": 19.0760, "lng": 72.8777}
