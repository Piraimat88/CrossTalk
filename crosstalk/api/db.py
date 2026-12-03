# Read-only database connection for the API.
# The API only reads. Writing is done by the monitoring and detection code, so the
# connection is opened with mode=ro and SQLite itself refuses any write.

import sqlite3

from crosstalk.database import db_path


# Opens a read-only connection to the database that connect() would use
# (CROSSTALK_DB_PATH, or data/db/crossTalk.db). It never creates the file: if the
# database does not exist yet, this raises sqlite3.OperationalError.
# Same settings as crosstalk.database.connect(): Row results, foreign keys on, 5s busy timeout.
def connect_readonly():
    uri = db_path().resolve().as_uri() + "?mode=ro"
    # FastAPI may run a request's dependency and its endpoint in different threads. Each
    # request has its own connection and uses it one step at a time, so this is safe.
    conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


# FastAPI dependency: one read-only connection per request, closed afterwards.
# Use it in an endpoint with:  conn: sqlite3.Connection = Depends(get_db)
def get_db():
    conn = connect_readonly()
    try:
        yield conn
    finally:
        conn.close()
