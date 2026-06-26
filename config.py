import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"
UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-in-production")
    MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017/community_hero")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    UPLOAD_FOLDER = str(UPLOAD_FOLDER)
    MAX_CONTENT_LENGTH = MAX_CONTENT_LENGTH

    ISSUE_CATEGORIES = [
        "Pothole",
        "Garbage",
        "Water Leakage",
        "Broken Streetlight",
        "Damaged Road",
        "Fallen Tree",
        "Other",
    ]

    DEPARTMENT_MAP = {
        "Pothole": "Roads Department",
        "Garbage": "Sanitation",
        "Water Leakage": "Water Authority",
        "Broken Streetlight": "Electrical",
        "Damaged Road": "Roads Department",
        "Fallen Tree": "Parks & Forestry",
        "Other": "General Services",
    }

    STATUS_FLOW = [
        "Reported",
        "AI Validated",
        "Community Verified",
        "Assigned",
        "In Progress",
        "Resolved",
        "Citizen Confirmed",
    ]

    POINTS = {
        "report": 10,
        "verify": 5,
        "confirm_resolution": 5,
        "accurate_report": 20,
    }
