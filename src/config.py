import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")

    SHORTLIST_THRESHOLD: int = int(os.getenv("SHORTLIST_THRESHOLD", "75"))
    MANUAL_REVIEW_THRESHOLD: int = int(os.getenv("MANUAL_REVIEW_THRESHOLD", "50"))

    SMTP_HOST: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    RECRUITER_EMAIL: str = os.getenv("RECRUITER_EMAIL", "")

    DB_PATH: str = os.getenv("DB_PATH", "screening_system.db")


settings = Settings()