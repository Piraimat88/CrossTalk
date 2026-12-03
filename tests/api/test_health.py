import sqlite3

import pytest
from fastapi.testclient import TestClient

from crosstalk.api.db import connect_readonly, get_db
from crosstalk.api.main import app
from crosstalk.database import connect, db_path, init_db


# A new database in a temporary folder, used instead of data/db/crossTalk.db.
@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setenv("CROSSTALK_DB_PATH", str(path))
    init_db()
    return path


@pytest.fixture
def client(temp_db):
    return TestClient(app)


def test_db_path_reads_environment(temp_db):
    assert db_path() == temp_db


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_cors_allows_ui_origin(client):
    response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_cors_ignores_other_origins(client):
    response = client.get("/api/health", headers={"Origin": "http://example.com"})
    assert "access-control-allow-origin" not in response.headers


def test_api_connection_cannot_write(temp_db):
    conn = connect_readonly()
    try:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute("INSERT INTO agents (name, identifier) VALUES ('x', 'x')")
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute("CREATE TABLE extra (id INTEGER)")
    finally:
        conn.close()


def test_api_connection_reads_what_others_wrote(temp_db):
    writer = connect()
    with writer:
        writer.execute("INSERT INTO agents (name, identifier) VALUES ('agent-a', 'agent-a')")
    writer.close()

    conn = connect_readonly()
    try:
        assert conn.execute("SELECT name FROM agents").fetchone()["name"] == "agent-a"
    finally:
        conn.close()


def test_get_db_gives_read_only_connection_and_closes_it(temp_db):
    dependency = get_db()
    conn = next(dependency)
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        conn.execute("DELETE FROM agents")
    dependency.close()
    with pytest.raises(sqlite3.ProgrammingError):
        conn.execute("SELECT 1")


def test_api_connection_does_not_create_missing_database(tmp_path, monkeypatch):
    missing = tmp_path / "missing.db"
    monkeypatch.setenv("CROSSTALK_DB_PATH", str(missing))
    with pytest.raises(sqlite3.OperationalError):
        connect_readonly()
    assert not missing.exists()
