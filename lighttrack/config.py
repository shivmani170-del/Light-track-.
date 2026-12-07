"""Central configuration for LightTrack – Smart Streetlight Reporting System."""

import os

from werkzeug.security import generate_password_hash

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
    ADMIN_USERNAME = os.environ.get("LIGHTTRACK_ADMIN_USERNAME", "Fig")
    ADMIN_EMAIL = os.environ.get("LIGHTTRACK_ADMIN_EMAIL", "admin@lighttrack.gov")
    # Pre-hashed fallback credential for local setup; override in production via env vars.
    _DEFAULT_ADMIN_PASSWORD_HASH = (
        "scrypt:32768:8:1$RlO5VRN4aE3bJy1L$"
        "a320e57a9b64d6e63089086d78b41b90f2eab0f3683ac4800d52dc5a01b1f470"
        "b46667b6f4ca0408d34c91a5c7aae3dd9db3007cf506c8307a9885d6ec62b1db"
    )
    ADMIN_ROLE = "Municipal Lighting Administrator"

    @classmethod
    def get_admin_username(cls) -> str:
        """Return configured admin username from environment or default."""
        return os.environ.get("LIGHTTRACK_ADMIN_USERNAME", cls.ADMIN_USERNAME)

    @classmethod
    def get_admin_password_hash(cls) -> str:
        """Return hashed admin password from environment or pre-hashed default."""
        env_hash = os.environ.get("LIGHTTRACK_ADMIN_PASSWORD_HASH", "").strip()
        if env_hash:
            return env_hash
        env_password = os.environ.get("LIGHTTRACK_ADMIN_PASSWORD")
        if env_password:
            return generate_password_hash(env_password)
        return cls._DEFAULT_ADMIN_PASSWORD_HASH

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
