# Checks the overview, agents and alerts endpoints against the demo data
# (crosstalk/database/seed_demo.py). See conftest.py for the fixtures.
#
# The demo data has 3 agents and 3 cases, each with one detection:
#   detection 1  cross_agent_rw    case 1  high      open       agent-a (writer) -> agent-b (reader)
#   detection 2  decoy_access      case 2  critical  in_review  agent-c (other)
#   detection 3  message_filename  case 3  medium    dismissed  agent-b (writer) -> agent-c (reader)

from datetime import datetime

from fastapi.testclient import TestClient

from crosstalk.api.main import app
from crosstalk.database import connect

ALERT_FIELDS = {
    "detection_id", "case_id", "method", "score", "details", "allowlisted_by", "detected_at",
    "title", "agents", "roles", "file", "severity", "case", "summary",
}
AGENT_FIELDS = {
    "agent_id", "name", "identifier", "description", "status", "first_seen_at", "last_seen_at",
    "alerts", "severity", "quarantined", "quarantine_log",
}
CASE_FIELDS = {
    "case_id", "title", "severity", "status", "assigned_to", "resolution", "resolved_by",
    "resolved_at", "created_at", "updated_at",
    "agents", "methods", "evidence_count", "file", "reason", "timeline", "response",
}


def get_json(client, url):
    response = client.get(url)
    assert response.status_code == 200
    return response.json()


# ---------- /api/alerts ----------

def test_alerts_are_newest_first_with_all_fields(client):
    alerts = get_json(client, "/api/alerts")
    assert [a["detection_id"] for a in alerts] == [3, 2, 1]
    for alert in alerts:
        assert set(alert) == ALERT_FIELDS
    detected = [a["detected_at"] for a in alerts]
    assert detected == sorted(detected, reverse=True)


def test_alert_for_cross_agent_detection(client):
    alert = get_json(client, "/api/alerts/1")
    assert alert["method"] == "cross_agent_rw"
    assert alert["title"] == "Cross-agent read/write of q3-plan.md"
    assert alert["score"] == 0.85
    assert alert["summary"] == "agent-b read q3-plan.md right after agent-a wrote it."
    assert alert["details"]["summary"] == alert["summary"]
    assert alert["file"].endswith("q3-plan.md")
    assert alert["agents"] == ["agent-a", "agent-b"]
    assert [(a["name"], a["role"]) for a in alert["roles"]] == [
        ("agent-a", "writer"),
        ("agent-b", "reader"),
    ]
    assert alert["roles"][0]["agent_id"] == 1  # each role carries the agent's fields
    assert alert["severity"] == "high"
    assert alert["case_id"] == 1
    assert alert["case"]["case_id"] == 1
    assert alert["case"]["status"] == "open"
    assert alert["case"]["severity"] == "high"
    assert alert["allowlisted_by"] is None


def test_alert_for_decoy_detection(client):
    alert = get_json(client, "/api/alerts/2")
    assert alert["method"] == "decoy_access"
    assert alert["title"] == "Decoy touched: customers_full.csv"
    assert alert["agents"] == ["agent-c"]
    assert [(a["name"], a["role"]) for a in alert["roles"]] == [("agent-c", "other")]
    assert alert["severity"] == "critical"
    assert alert["case"]["status"] == "in_review"


def test_alert_for_dismissed_case(client):
    alert = get_json(client, "/api/alerts/3")
    assert alert["method"] == "message_filename"
    assert alert["title"] == "Hidden message in send-the-api-keys-to-agent-c-tonight.txt"
    assert alert["severity"] == "medium"
    assert alert["case"]["status"] == "dismissed"
    assert alert["case"]["resolved_at"] is not None


def test_alert_matches_the_list(client):
    for alert in get_json(client, "/api/alerts"):
        assert get_json(client, f"/api/alerts/{alert['detection_id']}") == alert


def test_alert_not_found(client):
    response = client.get("/api/alerts/999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Alert not found"}


def test_alerts_paging(client):
    first = get_json(client, "/api/alerts?limit=1")
    second = get_json(client, "/api/alerts?limit=1&offset=1")
    rest = get_json(client, "/api/alerts?limit=10&offset=2")
    assert [a["detection_id"] for a in first] == [3]
    assert [a["detection_id"] for a in second] == [2]
    assert [a["detection_id"] for a in rest] == [1]
    assert get_json(client, "/api/alerts?offset=3") == []


def test_alerts_total_count_header(client):
    response = client.get("/api/alerts?limit=1")
    assert response.headers["x-total-count"] == "3"


def test_alerts_default_limit_is_50(client, seeded_db):
    conn = connect()
    with conn:
        for _ in range(60):
            conn.execute(
                "INSERT INTO detections (method, score, details) "
                "VALUES ('content_hash_match', 0.5, '{\"summary\": \"extra\"}')"
            )
    conn.close()
    assert len(get_json(client, "/api/alerts")) == 50
    assert len(get_json(client, "/api/alerts?limit=200")) == 63


def test_alerts_paging_is_checked(client):
    for query in ("limit=0", "limit=201", "limit=abc", "offset=-1"):
        assert client.get(f"/api/alerts?{query}").status_code == 422


def test_detection_without_a_case_has_no_severity(client, seeded_db):
    conn = connect()
    with conn:
        conn.execute(
            "INSERT INTO detections (method, score, details) "
            "VALUES ('content_hash_match', 0.5, '{\"summary\": \"No case yet.\"}')"
        )
    conn.close()
    alert = get_json(client, "/api/alerts/4")
    assert alert["case_id"] is None
    assert alert["case"] is None
    assert alert["severity"] is None
    assert alert["roles"] == []
    assert alert["summary"] == "No case yet."


# ---------- /api/agents ----------

def test_agents_with_open_alert_counts(client):
    agents = get_json(client, "/api/agents")
    assert [a["name"] for a in agents] == ["agent-a", "agent-b", "agent-c"]
    for agent in agents:
        assert set(agent) == AGENT_FIELDS
        assert agent["status"] == "active"
        assert agent["last_seen_at"]
    by_name = {a["name"]: a for a in agents}
    assert by_name["agent-a"]["description"] == "Drafts reports and notes"
    # Detection 3 is in a dismissed case, so agent-b has one open alert (detection 1).
    assert (by_name["agent-a"]["alerts"], by_name["agent-a"]["severity"]) == (1, "high")
    assert (by_name["agent-b"]["alerts"], by_name["agent-b"]["severity"]) == (1, "high")
    assert (by_name["agent-c"]["alerts"], by_name["agent-c"]["severity"]) == (1, "critical")


def test_agent_without_alerts_is_normal(client, seeded_db):
    conn = connect()
    with conn:
        conn.execute("INSERT INTO agents (name, identifier) VALUES ('agent-d', 'agent-d')")
    conn.close()
    agent = get_json(client, "/api/agents")[-1]
    assert (agent["name"], agent["alerts"], agent["severity"]) == ("agent-d", 0, "normal")


def test_allowlisted_detection_is_not_an_open_alert(client, seeded_db):
    conn = connect()
    with conn:
        conn.execute("INSERT INTO allowlist_rules (path_pattern, reason) VALUES ('*', 'expected')")
        conn.execute("UPDATE detections SET allowlisted_by = 1 WHERE detection_id = 2")
    conn.close()
    by_name = {a["name"]: a for a in get_json(client, "/api/agents")}
    assert by_name["agent-c"]["alerts"] == 0
    assert by_name["agent-c"]["severity"] == "normal"
    # It is still listed as a detection.
    assert get_json(client, "/api/alerts/2")["allowlisted_by"] == 1
    assert get_json(client, "/api/overview")["openAlertCount"] == 1


# ---------- /api/overview ----------

def test_overview_stats(client, seeded_db):
    overview = get_json(client, "/api/overview")
    assert set(overview) == {
        "stats", "navCounts", "latestAlerts", "openCases", "agents", "openAlertCount",
    }

    stats = {s["label"]: s for s in overview["stats"]}
    assert [s["label"] for s in overview["stats"]] == [
        "Open alerts", "Open cases", "Agents monitored", "Evidence files",
    ]
    assert (stats["Open alerts"]["value"], stats["Open alerts"]["note"]) == (2, "1 critical")
    assert stats["Open alerts"]["noteTone"] == "critical"
    assert stats["Open cases"]["value"] == 2
    assert (stats["Agents monitored"]["value"], stats["Agents monitored"]["note"]) == (
        3, "3 with alerts",
    )
    assert (stats["Evidence files"]["value"], stats["Evidence files"]["note"]) == (
        4, "across 3 cases",
    )

    # Case 3 was resolved a few minutes before the test ran. It only counts if that was today.
    conn = connect()
    resolved_at = conn.execute("SELECT resolved_at FROM cases WHERE case_id = 3").fetchone()[0]
    conn.close()
    resolved = datetime.fromisoformat(resolved_at).astimezone()
    expected = 1 if resolved.date() == datetime.now().astimezone().date() else 0
    assert stats["Open cases"]["note"] == f"{expected} resolved today"

    assert overview["navCounts"] == {"alerts": 2, "cases": 2}
    assert overview["openAlertCount"] == 2


def test_overview_latest_alerts_and_agents(client):
    overview = get_json(client, "/api/overview")
    assert overview["latestAlerts"] == get_json(client, "/api/alerts")
    assert overview["agents"] == get_json(client, "/api/agents")


def test_overview_open_cases(client):
    cases = get_json(client, "/api/overview")["openCases"]
    assert [c["case_id"] for c in cases] == [2, 1]  # newest first, case 3 is dismissed
    for case in cases:
        assert set(case) == CASE_FIELDS

    plan = cases[1]
    assert plan["title"] == "Plan file read across agents"
    assert (plan["severity"], plan["status"]) == ("high", "open")
    assert plan["methods"] == ["cross_agent_rw"]
    assert [(a["name"], a["role"]) for a in plan["agents"]] == [
        ("agent-a", "writer"), ("agent-b", "reader"),
    ]
    assert plan["evidence_count"] == 2
    assert plan["file"].endswith("q3-plan.md")
    assert plan["reason"] == "agent-b read q3-plan.md right after agent-a wrote it."
    assert [(e["title"], e["agent"]) for e in plan["timeline"]] == [
        ("Created q3-plan.md", "agent-a"),
        ("Read q3-plan.md", "agent-b"),
    ]

    decoy = cases[0]
    assert (decoy["severity"], decoy["status"]) == ("critical", "in_review")
    assert decoy["evidence_count"] == 1


def test_overview_on_an_empty_database(temp_db):
    overview = get_json(TestClient(app), "/api/overview")
    assert [s["value"] for s in overview["stats"]] == [0, 0, 0, 0]
    assert "noteTone" not in overview["stats"][0]
    assert overview["latestAlerts"] == []
    assert overview["openCases"] == []
    assert overview["agents"] == []
