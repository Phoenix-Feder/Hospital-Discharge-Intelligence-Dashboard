"""
Configuration settings for the Hospital Discharge Process Analytics Dashboard.
"""

import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Base Flask configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    OUTPUT_FOLDER = os.path.join(BASE_DIR, "outputs")
    ALLOWED_EXTENSIONS = {"xlsx", "xls"}
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50 MB upload limit

    # Minimum number of cases required for a doctor to be included
    # in doctor-level ranking analysis (avoids statistically noisy results).
    MIN_DOCTOR_CASES = 5

    # Session / cache file lifetime (hours) before cached uploads are purged.
    CACHE_EXPIRY_HOURS = 12
