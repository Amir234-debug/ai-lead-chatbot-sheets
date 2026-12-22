import csv
import io
import threading
import time
from datetime import datetime, timezone

import gspread

from . import config

COLUMNS = "id timestamp name phone email service budget timeline summary score status source synced_at".split()
lock = threading.RLock()
sync_lock = threading.Lock()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def rows(sample=False):
    path = config.DATA / ("sample_leads.csv" if sample else "leads_backup.csv")
    with lock:
        if not path.exists():
            return []
        with path.open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))


def serialize(records, export=False):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=COLUMNS)
    writer.writeheader()
    for row in records:
        if export:
            row = {k: "'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v
                   for k, v in row.items()}
        writer.writerow(row)
    return stream.getvalue()


def write(records):
    path = config.DATA / "leads_backup.csv"
    temp = path.with_suffix(".csv.tmp")
    temp.write_text(serialize(records), encoding="utf8", newline="")
    temp.replace(path)


def push(row):
    client = gspread.service_account(filename=str(config.CREDENTIALS),
                                     scopes=["https://www.googleapis.com/auth/spreadsheets"])
    client.set_timeout(8)
    sheet = client.open_by_key(config.SHEET).sheet1
    header = sheet.row_values(1)
    if header and header != COLUMNS:
        raise ValueError("Unexpected spreadsheet header")
    if not header:
        sheet.update(values=[COLUMNS], range_name="A1", raw=True)
    ids = sheet.col_values(1)
    values = [[row[k] for k in COLUMNS]]
    if row["id"] in ids:
        sheet.update(values=values, range_name=f'A{ids.index(row["id"]) + 1}', raw=True)
    else:
        sheet.append_row(values[0], value_input_option="RAW")


def sync(uid):
    with sync_lock:
        original = next(r for r in rows() if r["id"] == uid)
        if original["source"] != "Pending":
            return original
        target = dict(original, source="Google Sheets", synced_at=now())
        for attempt in range(3):
            try:
                push(target)
                break
            except Exception:
                if attempt == 2:
                    return original
                time.sleep(2 ** attempt)
        with lock:
            records = rows()
            current = next(r for r in records if r["id"] == uid)
            if current == original:
                current.update(target)
                write(records)
            return current


def save(uid, lead=None, status=None):
    with lock:
        records = rows()
        row = next((r for r in records if r["id"] == uid), None)
        if row is None:
            if not lead:
                raise KeyError(uid)
            row = dict(id=uid, timestamp=now(), status="New", synced_at="")
            records.insert(0, row)
        if lead:
            row.update(lead.model_dump(exclude={"reply"}))
        if status:
            row["status"] = status
        if row.get("source") != "Sample":
            row["source"] = "Pending" if config.live() else "Local CSV"
        write(records)
    return sync(uid) if row["source"] == "Pending" else row
