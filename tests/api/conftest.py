import pytest
from fastapi.testclient import TestClient

from crosstalk.api import quarantine
from crosstalk.api.main import app
from crosstalk.database import connect, init_db, seed_demo


# No test reads the real quarantine files in data/.
@pytest.fixture(autouse=True)
def quarantine_files(tmp_path, monkeypatch):
    monkeypatch.setattr(quarantine, "QUARANTINE_FILE", tmp_path / "quarantine.json")
    monkeypatch.setattr(quarantine, "QUARANTINE_LOG", tmp_path / "quarantine.jsonl")


# A new database in a temporary folder, empty: used instead of data/db/crossTalk.db.
@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setenv("CROSSTALK_DB_PATH", str(path))
    init_db()
    return path


# The same database filled with the demo data (3 agents, 16 events, 3 cases, 4 evidence files).
# The evidence files go to the temporary folder, not to data/evidence/.
@pytest.fixture
def seeded_db(temp_db, tmp_path, monkeypatch):
    monkeypatch.setattr(seed_demo, "EVIDENCE_DIR", tmp_path / "evidence")
    monkeypatch.setenv("CROSSTALK_EVIDENCE_DIR", str(tmp_path / "evidence"))
    conn = connect()
    try:
        seed_demo.seed(conn)
    finally:
        conn.close()
    return temp_db


@pytest.fixture
def client(seeded_db):
    return TestClient(app)
