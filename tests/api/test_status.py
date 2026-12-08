# Checks /api/status, which the UI's monitoring badge uses.

from fastapi.testclient import TestClient

from crosstalk.api.main import app
from crosstalk.database import connect, record_event


def latest_event_at(client):
    response = client.get("/api/status")
    assert response.status_code == 200
    assert set(response.json()) == {"latest_event_at"}
    return response.json()["latest_event_at"]


def test_status_without_events(temp_db):
    assert latest_event_at(TestClient(app)) is None


def test_status_gives_the_newest_event_time(temp_db):
    client = TestClient(app)
    conn = connect()
    # Saved out of order: the newest time counts, not the last row written.
    for timestamp in ("2026-12-01T10:00:05+00:00", "2026-12-01T10:00:00+00:00"):
        record_event(
            conn,
            {"timestamp": timestamp, "event_type": "created", "file_path": "shared_storage/a.txt"},
        )
    conn.close()
    assert latest_event_at(client) == "2026-12-01T10:00:05.000Z"
