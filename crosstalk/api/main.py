# CrossTalk API server for the Analyst Interface (the React UI in crosstalk/ui).
# Start it from the project root with:
#     python -m uvicorn crosstalk.api.main:app --port 8000
#
# Every endpoint only reads. The SQL is in queries.py, the evidence files in evidence.py,
# the quarantine list and journal in quarantine.py.

import sqlite3
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

from . import evidence, queries
from .db import get_db

# A read-only connection for the request (see db.py).
Db = Annotated[sqlite3.Connection, Depends(get_db)]

# The address of the UI's dev server (Vite).
UI_ORIGINS = ["http://localhost:5173"]

app = FastAPI(title="CrossTalk API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=UI_ORIGINS,
    allow_methods=["GET"],
    allow_headers=["*"],
    expose_headers=[
        "X-Total-Count",
        "X-Evidence-Size",
        "X-Evidence-Hash-Ok",
        "X-Evidence-Truncated",
    ],
)


@app.get("/api/health")
def health():
    return {"status": "ok"}


# Time of the newest file activity, for the UI's monitoring badge.
@app.get("/api/status")
def status(conn: Db):
    return queries.get_status(conn)


# The System Overview page: stats cards, latest alerts, open cases and agents.
@app.get("/api/overview")
def overview(conn: Db):
    return queries.get_overview(conn)


# Every agent with its status, description, last_seen_at, open alert count and quarantine journal.
@app.get("/api/agents")
def agents(conn: Db):
    return queries.get_agents(conn)


# Detections (alerts), newest first. The X-Total-Count header is the number of detections
# in all, so the UI can page through them.
@app.get("/api/alerts")
def alerts(
    response: Response,
    conn: Db,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    response.headers["X-Total-Count"] = str(queries.count_alerts(conn))
    return queries.get_alerts(conn, limit=limit, offset=offset)


@app.get("/api/alerts/{detection_id}")
def alert(detection_id: int, conn: Db):
    found = queries.get_alert(conn, detection_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return found


# An empty value (?status=) means no filter, like leaving it out.
StatusFilter = Literal["", "open", "in_review", "confirmed", "dismissed"]
SeverityFilter = Literal["", "low", "medium", "high", "critical"]


# Cases, newest first, each with agents and roles, timeline, evidence_count and response
# (the quarantine journal entries of its agents).
@app.get("/api/cases")
def cases(conn: Db, status: StatusFilter = "", severity: SeverityFilter = ""):
    return queries.get_cases(conn, status=status or None, severity=severity or None)


# One case, the same fields as in the list plus its detections.
@app.get("/api/cases/{case_id}")
def case(case_id: int, conn: Db):
    found = queries.get_case(conn, case_id)
    if found is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return found


# Evidence metadata, each with hash_ok: the file on disk still matches its recorded SHA-256.
def _with_hash_check(items):
    return [{**item, "hash_ok": evidence.hash_ok(item["path"], item["sha256"])} for item in items]


@app.get("/api/cases/{case_id}/evidence")
def case_evidence(case_id: int, conn: Db):
    if not queries.case_exists(conn, case_id):
        raise HTTPException(status_code=404, detail="Case not found")
    return _with_hash_check(queries.get_evidence(conn, case_id))


@app.get("/api/evidence")
def all_evidence(conn: Db):
    return _with_hash_check(queries.get_evidence(conn))


# The file's text for preview. The body is the text itself; the headers say how big the
# file is now, whether it still matches its SHA-256, and whether the text was cut short.
@app.get("/api/evidence/{evidence_id}/content", response_class=PlainTextResponse)
def evidence_content(evidence_id: int, conn: Db):
    item = queries.get_evidence_item(conn, evidence_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Evidence not found")

    path = evidence.resolve_inside(item["path"])
    if path is None:
        raise HTTPException(status_code=403, detail="Evidence file is outside the evidence folder")
    try:
        sha256, size, head = evidence.read_file(path, keep=evidence.PREVIEW_LIMIT)
    except FileNotFoundError:
        detail = f"Evidence file is missing on disk: {item['name']}"
        raise HTTPException(status_code=404, detail=detail) from None
    except OSError:
        detail = f"Evidence file cannot be read: {item['name']}"
        raise HTTPException(status_code=404, detail=detail) from None

    return PlainTextResponse(
        evidence.preview_text(head, size),
        headers={
            "X-Evidence-Size": str(size),
            "X-Evidence-Hash-Ok": "true" if sha256 == item["sha256"].lower() else "false",
            "X-Evidence-Truncated": "true" if size > len(head) else "false",
            # Evidence is written by agents: the browser must treat it as text only.
            "X-Content-Type-Options": "nosniff",
        },
    )
