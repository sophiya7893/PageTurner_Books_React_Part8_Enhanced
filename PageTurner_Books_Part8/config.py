import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


class Config:
    SECRET_KEY = os.environ.get(
        "SECRET_KEY",
        "change-this-secret-key"
    )

    DATABASE = str(
        BASE_DIR / "pageturner.db"
    )

    UPLOAD_FOLDER = str(
        BASE_DIR / "static" / "images"
    )

    # ---------------------------------------------------------
    # EMAIL / GMAIL SMTP
    # ---------------------------------------------------------

    MAIL_SERVER = os.environ.get(
        "MAIL_SERVER",
        "smtp.gmail.com"
    )

    MAIL_PORT = int(
        os.environ.get("MAIL_PORT", "587")
    )

    MAIL_USERNAME = os.environ.get(
        "MAIL_USERNAME",
        ""
    )

    MAIL_APP_PASSWORD = os.environ.get(
        "MAIL_APP_PASSWORD",
        ""
    )

    MAIL_USE_TLS = True

    # Email OTP expires after 5 minutes.
    EMAIL_OTP_EXPIRY_MINUTES = 5

    # Allow request to reach our own
    # 1 MB image validation.
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024

    ALLOWED_IMAGE_EXTENSIONS = {
        "jpg",
        "jpeg",
        "png",
        "webp",
    }

    MAX_IMAGE_SIZE = 1024 * 1024