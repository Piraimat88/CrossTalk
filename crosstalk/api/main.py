# CrossTalk API server for the Analyst Interface (the React UI in crosstalk/ui).
# Start it from the project root with:
#     python -m uvicorn crosstalk.api.main:app --port 8000
#
# Every endpoint only reads. The SQL is in queries.py.

import sqlite3
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware

from . import queries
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
    expose_headers=["X-Total-Count"],
)


@app.get("/api/health")
def health():
    return {"status": "ok"}


# The System Overview page: stats cards, latest alerts, open cases and agents.
@app.get("/api/overview")
def overview(conn: Db):
    return queries.get_overview(conn)


# Every agent with its status, description, last_seen_at and open alert count.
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
