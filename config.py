"""Configuration for EduPredict AI."""

import os
import secrets
from datetime import timedelta


class Config:
    """Base application configuration."""

    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "sqlite:///edupredict.db",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "").lower() in ("1", "true", "yes")
    FEEDBACK_LLM_API_URL = os.environ.get("FEEDBACK_LLM_API_URL")
    FEEDBACK_LLM_API_KEY = os.environ.get("FEEDBACK_LLM_API_KEY")
    FEEDBACK_LLM_MODEL = os.environ.get("FEEDBACK_LLM_MODEL", "gpt-4o-mini")
    ATTENDANCE_WARNING_THRESHOLD = float(os.environ.get("ATTENDANCE_WARNING_THRESHOLD", "75"))
    INTERVIEW_LLM_API_URL = os.environ.get("INTERVIEW_LLM_API_URL")
    INTERVIEW_LLM_API_KEY = os.environ.get("INTERVIEW_LLM_API_KEY")
    INTERVIEW_LLM_MODEL = os.environ.get("INTERVIEW_LLM_MODEL", "gpt-4o-mini")
    COACH_LLM_API_URL = os.environ.get("COACH_LLM_API_URL")
    COACH_LLM_API_KEY = os.environ.get("COACH_LLM_API_KEY")
    COACH_LLM_MODEL = os.environ.get("COACH_LLM_MODEL", "gpt-4o-mini")
    ASSIGNMENT_LLM_API_URL = os.environ.get("ASSIGNMENT_LLM_API_URL")
    ASSIGNMENT_LLM_API_KEY = os.environ.get("ASSIGNMENT_LLM_API_KEY")
    ASSIGNMENT_LLM_MODEL = os.environ.get("ASSIGNMENT_LLM_MODEL", "gpt-4o-mini")
    ASSIGNMENT_UPLOAD_FOLDER = os.environ.get(
        "ASSIGNMENT_UPLOAD_FOLDER",
        os.path.join(os.path.dirname(__file__), "data", "submissions"),
    )
    PDF_QUIZ_LLM_API_URL = os.environ.get("PDF_QUIZ_LLM_API_URL")
    PDF_QUIZ_LLM_API_KEY = os.environ.get("PDF_QUIZ_LLM_API_KEY")
    PDF_QUIZ_LLM_MODEL = os.environ.get("PDF_QUIZ_LLM_MODEL", "gpt-4o-mini")
    PDF_QUIZ_FOLDER = os.environ.get(
        "PDF_QUIZ_FOLDER",
        os.path.join(os.path.dirname(__file__), "data", "pdf_quizzes"),
    )
    QUESTION_PAPER_LLM_API_URL = os.environ.get("QUESTION_PAPER_LLM_API_URL")
    QUESTION_PAPER_LLM_API_KEY = os.environ.get("QUESTION_PAPER_LLM_API_KEY")
    QUESTION_PAPER_LLM_MODEL = os.environ.get("QUESTION_PAPER_LLM_MODEL", "gpt-4o-mini")
