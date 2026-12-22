import shutil
from unittest.mock import MagicMock

import httpx
import pytest
from fastapi.testclient import TestClient

from app import chatbot, config, sheets_service as db
from app.main import app, history, knowledge


@pytest.fixture
def client(tmp_path, monkeypatch):
    for name in ("business_knowledge.json", "sample_leads.csv"):
        shutil.copy(config.DATA / name, tmp_path)
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(config, "KEY", "")
    monkeypatch.setattr(config, "PASSWORD", "")
    history.clear()
    with TestClient(app, base_url="http://localhost", client=("127.0.0.1", 8000),
                    headers={"X-Leadflow": "1"}) as c:
        yield c


def test_routes(client):
    for url in ["/", "/health", "/api/setup", "/static/app.js", "/static/styles.css"]:
        assert client.get(url).status_code == 200
    assert not client.get("/api/setup").json()["live"]
    assert client.get("/data/leads_backup.csv").status_code == 404
    assert client.post("/api/chat", json={"message": " "}).status_code == 422


def test_demo(client):
    def send(text):
        return client.post("/api/chat", json={"message": text}).json()
    assert "$500" in send("What are your prices?")["reply"]
    assert "40%" in send("How do payments work?")["reply"]
    assert send("I need a website")["score"] == "Warm"
    assert send("hello")["score"] == "Cold"
    assert not db.rows()


def test_multiturn(client):
    first = client.post("/api/chat", json={"message":
        "I need a website, my name is Ali and phone is +92 300 1234567"}).json()
    assert first["name"] == "Ali" and first["phone"] == "+92 300 1234567"
    uid = first["session_id"]
    second = client.post("/api/chat", json={"message":
        "ali@example.com, budget $2,000 next month", "session_id": uid}).json()
    assert second["score"] == "Hot"
    assert second["timeline"] == "next month" and second["budget"] == "$2,000"
    row, = db.rows()
    assert row["email"] == "ali@example.com" and row["service"] == "Web design"
    assert row["source"] == "Local CSV"
    assert (config.DATA / "leads_backup.csv").exists()
    client.patch("/api/leads/" + uid, json={"status": "Converted"})
    assert client.get("/api/leads").json()[0]["status"] == "Converted"
    assert "ali@example.com" in client.get("/api/export").text


def test_samples_and_editor(client):
    for _ in range(2):
        assert len(client.post("/api/samples").json()) == 5
    assert all(r["source"] == "Sample" for r in db.rows())
    data = knowledge().model_dump()
    data["name"] = "Example Studio"
    assert client.put("/api/knowledge", json=data).status_code == 200
    assert knowledge().name == data["name"]


def test_retry_and_recovery(client, monkeypatch):
    monkeypatch.setattr(config, "live", lambda: True)
    monkeypatch.setattr(chatbot, "OpenAI", MagicMock(side_effect=TimeoutError))
    monkeypatch.setattr(db.time, "sleep", lambda _: None)
    push = MagicMock(side_effect=TimeoutError)
    monkeypatch.setattr(db, "push", push)
    data = client.post("/api/chat", json={"message": "website a@example.com"}).json()
    assert data["fallback"] and data["source"] == "Pending"
    assert push.call_count == 3 and db.rows()[0]["email"] == "a@example.com"
    push.side_effect = None
    assert client.post("/api/retry").json()[0]["source"] == "Google Sheets"


def test_live_contract(client, monkeypatch):
    monkeypatch.setattr(config, "live", lambda: True)
    ai, google = MagicMock(), MagicMock()
    monkeypatch.setattr(chatbot, "OpenAI", ai)
    monkeypatch.setattr(db.gspread, "service_account", google)
    sheet = google.return_value.open_by_key.return_value.sheet1
    sheet.row_values.return_value = []
    sheet.col_values.return_value = ["id"]
    message = "I want an app. sam@example.com"
    parsed = chatbot.demo(knowledge(), [message])
    parsed.reply = "Model response"
    parse = ai.return_value.__enter__.return_value.chat.completions.parse
    parse.return_value.choices = [MagicMock()]
    parse.return_value.choices[0].message.parsed = parsed
    data = client.post("/api/chat", json={"message": message}).json()
    assert data["reply"] == "Model response" and not data["fallback"]
    sheet.append_row.assert_called_once()
    sheet.col_values.return_value.append(data["session_id"])
    client.patch("/api/leads/" + data["session_id"], json={"status": "Contacted"})
    assert sheet.update.call_args.kwargs["range_name"] == "A2"
    sheet.append_row.assert_called_once()


def test_auth(client, monkeypatch):
    monkeypatch.setattr(config, "PASSWORD", "testpass")
    assert client.get("/api/leads").status_code == 401
    assert client.get("/api/leads", auth=("admin", "testpass")).status_code == 200
    assert client.get("/health").status_code == 200


def test_no_date_as_phone(client):
    data = client.post("/api/chat", json={"message": "I need a website by 2027-02-01"}).json()
    assert data["timeline"] == "2027-02-01"
    assert not data["phone"] and not db.rows()


def test_sdk_structured_response(client, monkeypatch):
    original = chatbot.OpenAI
    monkeypatch.setattr(config, "live", lambda: True)
    monkeypatch.setattr(config, "KEY", "local-test")
    lines = ["How much is a website?"]
    expected = chatbot.demo(knowledge(), lines)
    expected.reply = "A structured response"

    def respond(request):
        return httpx.Response(200, json={
            "id": "chatcmpl-test", "object": "chat.completion", "created": 1,
            "model": config.MODEL, "choices": [{
                "index": 0, "finish_reason": "stop",
                "message": {"role": "assistant", "content": expected.model_dump_json()}
            }]
        })

    def offline(**options):
        return original(http_client=httpx.Client(transport=httpx.MockTransport(respond)), **options)

    monkeypatch.setattr(chatbot, "OpenAI", offline)
    assert chatbot.generate(knowledge(), lines) == (expected, False)
