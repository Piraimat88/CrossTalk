# Matteo Piraino
# 991677520
# CrossTalk database module.
# Creates the database from schema.sql and opens connections to it.

import os
import sqlite3
from pathlib import Path

# schema.sql sits next to this file. By default the database file is stored in the
# project's data/db folder, which .gitignore already keeps out of git.
# Set the CROSSTALK_DB_PATH environment variable to use a different file.
FOLDER = Path(__file__).resolve().parent
PROJECT_ROOT = FOLDER.parent.parent
SCHEMA_PATH = FOLDER / "schema.sql"
DB_PATH = PROJECT_ROOT / "data" / "db" / "crossTalk.db"


# Returns the database file to use: CROSSTALK_DB_PATH if it is set, otherwise DB_PATH.
# Read every time (not once at import), so tests can point it at a temporary file.
def db_path():
    return Path(os.environ.get("CROSSTALK_DB_PATH") or DB_PATH)


# Opens a connection to the database.
# Foreign keys must be switched on for every connection, and busy_timeout
# waits up to 5 seconds instead of failing when the database is in use.
def connect():
    conn = sqlite3.connect(db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


# Creates the tables by running schema.sql.
# Safe to run more than once: existing tables and data are left alone.
def init_db():
    db_path().parent.mkdir(parents=True, exist_ok=True)
    conn = connect()
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.close()
    print("Database ready:", db_path())


# Running this file directly creates the database.
if __name__ == "__main__":
    init_db()
