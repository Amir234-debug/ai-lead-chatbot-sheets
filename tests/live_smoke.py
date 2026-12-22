"""Explicit live check. Run python -m tests.live_smoke with the local server running."""
import sys
from uuid import uuid4

import gspread
import httpx

from app import config, sheets_service as storage


def verify():
    missing = [key for key, present in config.checks().items() if not present]
    if missing:
        sys.exit("Missing: " + ", ".join(missing))
    auth = ("admin", config.PASSWORD) if config.PASSWORD else None
    with httpx.Client(base_url="http://127.0.0.1:8000/api/", auth=auth, trust_env=False,
                      timeout=180, headers={"X-Leadflow": "1"}) as client:
        if not client.get("setup").raise_for_status().json()["live"]:
            sys.exit("Server still in demo mode. Restart with the configured environment.")
        google = gspread.service_account(filename=str(config.CREDENTIALS),
                                         scopes=["https://www.googleapis.com/auth/spreadsheets"])
        google.set_timeout(12)
        sheet = google.open_by_key(config.SHEET).sheet1
        if sheet.row_values(1) not in ([], storage.COLUMNS):
            sys.exit("Unexpected first worksheet header. Use a dedicated sheet.")
        email = f"live-test-{uuid4().hex[:8]}@example.com"
        uid = None
        for message in [
            "What are your website prices?",
            f"My name is Nora Test. I need a website for my bakery. Email me at {email}.",
            "I am ready to start. My budget is $2,400. I need delivery in 4 weeks. My phone is +1 202 555 0146."
        ]:
            result = client.post("chat", json={"session_id": uid, "message": message}).raise_for_status().json()
            if result["fallback"]:
                sys.exit("OpenAI fallback detected. Live response not verified.")
            uid = result["session_id"]
            print("OpenAI response received:", result["score"], result["source"])
            if not result["source"]:
                if message.startswith("What"):
                    continue
                sys.exit("No lead was captured.")
            if result["source"] != "Google Sheets":
                sys.exit("Lead saved locally. Google Sheets sync pending.")
            ids = sheet.col_values(1)
            if ids.count(uid) != 1:
                sys.exit("Expected one matching row in Google Sheets.")
            remote = dict(zip(storage.COLUMNS, sheet.row_values(ids.index(uid) + 1)))
            local, = [r for r in storage.rows() if r["id"] == uid]
            dashboard, = [r for r in client.get("leads").raise_for_status().json() if r["id"] == uid]
            if remote != local or local != dashboard or local["email"] != email:
                sys.exit("Google Sheets, CSV or dashboard data mismatch.")
        if local["score"] != "Hot" or local["name"] != "Nora Test" or not all(
            local[k] for k in ["phone", "budget", "timeline", "service", "summary"]
        ):
            sys.exit("Review extracted fields or score.")
        print("PASS: one matching Hot lead in Sheets, CSV and dashboard.", email)


if __name__ == "__main__":
    verify()
