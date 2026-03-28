import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./college_ai.db")

    # ── Exotel Configuration ────────────────────────────────────────────
    EXOTEL_ACCOUNT_SID: str = os.getenv("EXOTEL_ACCOUNT_SID", "")
    EXOTEL_API_KEY: str = os.getenv("EXOTEL_API_KEY", "")
    EXOTEL_API_TOKEN: str = os.getenv("EXOTEL_API_TOKEN", "")
    EXOTEL_VIRTUAL_NUMBER: str = os.getenv("EXOTEL_VIRTUAL_NUMBER", "")
    EXOTEL_VALIDATE_SIGNATURE: bool = (
        os.getenv("EXOTEL_VALIDATE_SIGNATURE", "False").lower() == "true"
    )

    # ── Google Cloud Configuration ──────────────────────────────────────
    GOOGLE_CLOUD_CREDENTIALS_PATH: str = os.getenv("GOOGLE_CLOUD_CREDENTIALS_PATH", "")
    GOOGLE_CLOUD_PROJECT_ID: str = os.getenv("GOOGLE_CLOUD_PROJECT_ID", "")

    # ── Application Settings ────────────────────────────────────────────
    BASE_URL: str = os.getenv("BASE_URL", "http://localhost:8000")
    DEBUG: bool = os.getenv("DEBUG", "True").lower() == "true"
    ADMIN_API_KEY: str = os.getenv("ADMIN_API_KEY", "")

    # ── College Information ─────────────────────────────────────────────
    COLLEGE_NAME: str = os.getenv("COLLEGE_NAME", "ABC College")
    COLLEGE_PHONE: str = os.getenv("COLLEGE_PHONE", "+1234567890")
    OFFICE_HOURS: str = os.getenv("OFFICE_HOURS", "9 AM to 5 PM, Monday to Saturday")

    # ── Language Settings ───────────────────────────────────────────────
    DEFAULT_LANGUAGE: str = os.getenv("DEFAULT_LANGUAGE", "en-US")
    SUPPORTED_LANGUAGES: list = ["en-US", "hi-IN", "mr-IN"]


settings = Settings()
