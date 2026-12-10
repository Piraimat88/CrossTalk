# Checks the cases and evidence endpoints against the demo data. See conftest.py for the
# fixtures and test_endpoints.py for what the demo data contains.
#
# Evidence in the demo data:
#   1  case 1  log             events.log
#   2  case 1  file_copy       q3-plan.md
#   3  case 2  activity_trace  agent-c-activity.jsonl
#   4  case 3  manifest        manifest.json

import hashlib
from pathlib import Path

import pytest

from crosstalk.api import evidence
from crosstalk.database import connect

# The fields getCases() and getCase() give the UI.
CASE_FIELDS = {
    "case_id", "title", "severity", "status", "assigned_to", "resolution", "resolved_by",
    "resolved_at", "created_at", "updated_at",
    "agents", "methods", "evidence_count", "file", "reason", "timeline", "response",
}
CASE_AGENT_FIELDS = {
    "agent_id", "name", "identifier", "description", "status", "first_seen_at", "last_seen_at",
    "role", "quarantined",
}
DETECTION_FIELDS = {
    "detection_id", "case_id", "method", "score", "details", "allowlisted_by", "detected_at",
    "event_ids",
}
# The fields getEvidenceList() gives the UI, plus hash_ok.
EVIDENCE_FIELDS = {
    "evidence_id", "case_id", "kind", "path", "sha256", "size_bytes", "source_event_id",
    "captured_at", "name", "agent", "hash_ok",
}


def get_json(client, url):
    response = client.get(url)
    assert response.status_code == 200
    return response.json()


def stored_path(evidence_id):
    conn = connect()
    path = conn.execute(
        "SELECT path FROM evidence WHERE evidence_id = ?", (evidence_id,)
    ).fetchone()[0]
    conn.close()
    return Path(path)


def set_stored_path(evidence_id, path):
    conn = connect()
    with conn:
        conn.execute(
            "UPDATE evidence SET path = ? WHERE evidence_id = ?", (str(path), evidence_id)
        )
    conn.close()


def hash_flags(client):
    return {e["evidence_id"]: e["hash_ok"] for e in get_json(client, "/api/evidence")}


# ---------- /api/cases ----------

def test_cases_are_newest_first_with_all_fields(client):
    cases = get_json(client, "/api/cases")
    created = [c["created_at"] for c in cases]
    assert created == sorted(created, reverse=True)
    assert {c["case_id"] for c in cases} == {1, 2, 3}  # closed cases are listed too
    for case in cases:
        assert set(case) == CASE_FIELDS
        for agent in case["agents"]:
            assert set(agent) == CASE_AGENT_FIELDS
        for entry in case["timeline"]:
            assert set(entry) == {"event_id", "time", "title", "agent"}


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("status=open", {1}),
        ("status=in_review", {2}),
        ("status=dismissed", {3}),
        ("status=confirmed", set()),
        ("severity=high", {1}),
        ("severity=critical", {2}),
        ("severity=low", set()),
        ("status=open&severity=high", {1}),
        ("status=open&severity=critical", set()),
        ("status=&severity=", {1, 2, 3}),
    ],
)
def test_cases_filters(client, query, expected):
    assert {c["case_id"] for c in get_json(client, f"/api/cases?{query}")} == expected


def test_cases_unknown_filter_value_is_rejected(client):
    assert client.get("/api/cases?status=closed").status_code == 422
    assert client.get("/api/cases?severity=urgent").status_code == 422


def test_case_detail(client):
    case = get_json(client, "/api/cases/1")
    assert set(case) == CASE_FIELDS | {"detections"}
    assert [(a["name"], a["role"]) for a in case["agents"]] == [
        ("agent-a", "writer"), ("agent-b", "reader"),
    ]
    assert case["evidence_count"] == 2

    [detection] = case["detections"]
    assert set(detection) == DETECTION_FIELDS
    assert detection["method"] == "cross_agent_rw"
    assert detection["details"]["summary"] == case["reason"]
    # The timeline is the events linked to the detection, oldest first.
    assert [e["event_id"] for e in case["timeline"]] == detection["event_ids"]
    assert [(e["title"], e["agent"]) for e in case["timeline"]] == [
        ("Created q3-plan.md", "agent-a"), ("Read q3-plan.md", "agent-b"),
    ]


def test_case_detail_matches_the_list(client):
    for case in get_json(client, "/api/cases"):
        detail = get_json(client, f"/api/cases/{case['case_id']}")
        del detail["detections"]
        assert detail == case


def test_case_not_found(client):
    for url in ("/api/cases/999", "/api/cases/999/evidence"):
        response = client.get(url)
        assert response.status_code == 404
        assert response.json() == {"detail": "Case not found"}


# ---------- Evidence lists ----------

def test_evidence_list(client):
    items = get_json(client, "/api/evidence")
    assert len(items) == 4
    captured = [e["captured_at"] for e in items]
    assert captured == sorted(captured, reverse=True)
    for item in items:
        assert set(item) == EVIDENCE_FIELDS
        assert item["hash_ok"] is True

    by_name = {e["name"]: e for e in items}
    assert by_name["q3-plan.md"]["agent"] == "agent-a"
    assert by_name["events.log"]["agent"] == "agent-b"


def test_evidence_for_one_case(client):
    items = get_json(client, "/api/cases/1/evidence")
    assert [e["name"] for e in items] == ["events.log", "q3-plan.md"]
    assert all(set(e) == EVIDENCE_FIELDS for e in items)


def test_case_without_evidence_gives_an_empty_list(client):
    conn = connect()
    with conn:
        conn.execute("DELETE FROM evidence WHERE case_id = 2")
    conn.close()
    assert get_json(client, "/api/cases/2/evidence") == []


# ---------- /api/evidence/{id}/content ----------

def test_content_is_the_file_text(client):
    response = client.get("/api/evidence/2/content")
    assert response.status_code == 200
    data = stored_path(2).read_bytes()
    assert response.content == data
    assert response.headers["content-type"].startswith("text/plain")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-evidence-size"] == str(len(data))
    assert response.headers["x-evidence-hash-ok"] == "true"
    assert response.headers["x-evidence-truncated"] == "false"


def test_content_headers_are_readable_by_the_ui(client):
    response = client.get("/api/evidence/2/content", headers={"Origin": "http://localhost:5173"})
    exposed = response.headers["access-control-expose-headers"]
    for name in ("X-Evidence-Size", "X-Evidence-Hash-Ok", "X-Evidence-Truncated"):
        assert name in exposed


def test_content_unknown_id(client):
    response = client.get("/api/evidence/999/content")
    assert response.status_code == 404
    assert response.json() == {"detail": "Evidence not found"}


def test_tampered_file_has_hash_ok_false(client):
    stored_path(2).write_text("changed after capture", encoding="utf-8")

    assert hash_flags(client) == {1: True, 2: False, 3: True, 4: True}
    case_items = get_json(client, "/api/cases/1/evidence")
    assert {e["name"]: e["hash_ok"] for e in case_items} == {
        "events.log": True, "q3-plan.md": False,
    }

    # The changed file can still be looked at.
    response = client.get("/api/evidence/2/content")
    assert response.status_code == 200
    assert response.text == "changed after capture"
    assert response.headers["x-evidence-hash-ok"] == "false"


def test_missing_file(client):
    stored_path(2).unlink()

    assert hash_flags(client)[2] is False
    response = client.get("/api/evidence/2/content")
    assert response.status_code == 404
    assert response.json() == {"detail": "Evidence file is missing on disk: q3-plan.md"}


@pytest.mark.parametrize("through_dots", [False, True])
def test_path_outside_the_evidence_folder(client, tmp_path, through_dots):
    secret = tmp_path / "secret.txt"
    secret.write_bytes(b"not evidence")
    path = tmp_path / "evidence" / ".." / "secret.txt" if through_dots else secret
    set_stored_path(2, path)
    # Even a matching hash must not make an outside file count or be served.
    conn = connect()
    with conn:
        conn.execute(
            "UPDATE evidence SET sha256 = ? WHERE evidence_id = 2",
            (hashlib.sha256(b"not evidence").hexdigest(),),
        )
    conn.close()

    response = client.get("/api/evidence/2/content")
    assert response.status_code == 403
    assert "not evidence" not in response.text
    assert hash_flags(client)[2] is False


def test_folder_with_a_similar_name_is_outside(client, tmp_path):
    other = tmp_path / "evidence-other"
    other.mkdir()
    (other / "file.txt").write_text("x", encoding="utf-8")
    set_stored_path(2, other / "file.txt")
    assert client.get("/api/evidence/2/content").status_code == 403


def test_large_file_is_truncated(client, monkeypatch):
    monkeypatch.setattr(evidence, "PREVIEW_LIMIT", 5)
    data = "abcd€ and much more".encode()  # the limit falls inside the € character
    stored_path(2).write_bytes(data)

    response = client.get("/api/evidence/2/content")
    assert response.status_code == 200
    assert response.text == f"abcd\n\n[Preview truncated: first 5 of {len(data)} bytes shown]"
    assert response.headers["x-evidence-truncated"] == "true"
    assert response.headers["x-evidence-size"] == str(len(data))


def test_hash_covers_the_whole_file_not_only_the_preview(client, monkeypatch):
    monkeypatch.setattr(evidence, "PREVIEW_LIMIT", 5)
    path = stored_path(2)
    path.write_bytes(path.read_bytes() + b" appended")
    assert client.get("/api/evidence/2/content").headers["x-evidence-hash-ok"] == "false"
