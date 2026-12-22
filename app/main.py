import base64
import secrets
from collections import OrderedDict
from threading import Lock
from time import monotonic
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from . import config, sheets_service as db
from .chatbot import generate
from .models import Chat, ChatResult, Knowledge, Update

app = FastAPI(title="Leadflow", docs_url=None, redoc_url=None)
static = config.ROOT / "static"
app.mount("/static", StaticFiles(directory=static), name="static")
history = OrderedDict()
guard = Lock()
stripes = [Lock() for _ in range(64)]


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.url.path != "/health":
        if config.PASSWORD:
            auth = "Basic " + base64.b64encode(f"admin:{config.PASSWORD}".encode()).decode()
            if not secrets.compare_digest(request.headers.get("authorization", "").encode(), auth.encode()):
                return Response(status_code=401, headers={"WWW-Authenticate": 'Basic realm="Leadflow"'})
        elif request.url.hostname not in {"localhost", "127.0.0.1", "::1"} or (
            request.client and request.client.host not in {"localhost", "127.0.0.1", "::1"}
        ):
            return Response("Configure DASHBOARD_PASSWORD", 403)
        if request.method not in {"GET", "HEAD"} and request.headers.get("x-leadflow") != "1":
            return Response(status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; object-src 'none'"
    return response


@app.get("/")
def dashboard():
    return FileResponse(static / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


def knowledge():
    with db.lock:
        return Knowledge.model_validate_json((config.DATA / "business_knowledge.json").read_bytes())


@app.get("/api/setup")
def setup():
    return dict(live=config.live(), checks=config.checks(), knowledge=knowledge())


@app.put("/api/knowledge")
def edit(body: Knowledge):
    with db.lock:
        path = config.DATA / "business_knowledge.json"
        temp = path.with_suffix(".tmp")
        temp.write_text(body.model_dump_json(indent=2), encoding="utf8")
        temp.replace(path)
    return body


@app.post("/api/chat")
def chat(body: Chat) -> ChatResult:
    uid = body.session_id or uuid4()
    with stripes[uid.int % len(stripes)]:
        with guard:
            while history and (next(iter(history.values()))[0] < monotonic() - 3600 or len(history) > 1000):
                history.popitem(last=False)
            if body.session_id and uid not in history:
                raise HTTPException(409, "Session expired. Start a new chat.")
            lines = history.get(uid, (0, []))[1] + [body.message]
        if len(lines) > 40:
            raise HTTPException(409, "Conversation limit reached. Start a new chat.")
        lead, fallback = generate(knowledge(), lines)
        source = ""
        if lead.phone or lead.email:
            source = db.save(str(uid), lead)["source"]
        with guard:
            history[uid] = monotonic(), lines
            history.move_to_end(uid)
        return ChatResult(**lead.model_dump(), session_id=uid, source=source, fallback=fallback)


@app.get("/api/leads")
def leads():
    return db.rows()


@app.patch("/api/leads/{uid}")
def update(uid: str, body: Update):
    try:
        return db.save(uid, status=body.status)
    except KeyError:
        raise HTTPException(404, "Unknown lead")


@app.post("/api/samples")
def samples():
    with db.lock:
        records = db.rows()
        ids = {r["id"] for r in records}
        db.write(records + [r for r in db.rows(True) if r["id"] not in ids])
    return db.rows()


@app.post("/api/retry")
def retry():
    if config.live():
        for row in db.rows():
            if row["source"] == "Pending":
                db.sync(row["id"])
    return db.rows()


@app.get("/api/export")
def export():
    return Response("\ufeff" + db.serialize(db.rows(), export=True), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=leads.csv"})
