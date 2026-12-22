import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
DATA = ROOT / "data"
KEY = os.getenv("OPENAI_API_KEY", "").strip()
MODEL = os.getenv("OPENAI_MODEL", "").strip() or "gpt-4.1-mini"
SHEET = os.getenv("GOOGLE_SHEET_ID", "").strip()
CREDENTIALS = ROOT / (os.getenv("GOOGLE_CREDENTIALS") or "service_account.json")
PASSWORD = os.getenv("DASHBOARD_PASSWORD", "")


def checks():
    return {"OpenAI API key": bool(KEY), "Spreadsheet ID": bool(SHEET),
            "Service account file": CREDENTIALS.is_file()}


def live():
    return all(checks().values())
