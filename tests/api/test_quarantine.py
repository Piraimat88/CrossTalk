# Checks what the API says about quarantine. The files are written by the real code in
# crosstalk/monitoring and crosstalk/storage, into a temporary folder.

import json

import pytest

from crosstalk.api import quarantine as api_quarantine
from crosstalk.monitoring import quarantine
from crosstalk.storage.shared_store import QuarantinedError, SharedStore


@pytest.fixture(autouse=True)
def same_files(monkeypatch):
    monkeypatch.setattr(quarantine, "QUARANTINE_FILE", api_quarantine.QUARANTINE_FILE)
    monkeypatch.setattr(quarantine, "QUARANTINE_LOG", api_quarantine.QUARANTINE_LOG)


def agents_by_name(client):
    return {a["name"]: a for a in client.get("/api/agents").json()}


def test_nothing_quarantined_without_the_files(client):
    for agent in agents_by_name(client).values():
        assert agent["quarantined"] is False
        assert agent["quarantine_log"] == []
    for case in client.get("/api/cases").json():
        assert case["response"] == []


def test_quarantine_and_blocked_write_are_shown(client, tmp_path):
    quarantine.quarantine_agent("agent-b")
    with pytest.raises(QuarantinedError):
        SharedStore(tmp_path / "shared").write("agent-b", "note.txt", "hello")

    agents = agents_by_name(client)
    assert agents["agent-b"]["quarantined"] is True
    assert agents["agent-b"]["status"] == "inactive"
    assert agents["agent-a"]["quarantined"] is False

    log = agents["agent-b"]["quarantine_log"]
    assert [(e["action"], e["operation"], e["file"]) for e in log] == [
        ("quarantine", None, None),
        ("blocked", "write", "note.txt"),
    ]

    # Cases 1 and 3 involve agent-b, case 2 does not.
    cases = {c["case_id"]: c for c in client.get("/api/cases").json()}
    assert cases[1]["response"] == log
    assert cases[3]["response"] == log
    assert cases[2]["response"] == []
    assert {a["name"]: a["quarantined"] for a in cases[1]["agents"]} == {
        "agent-a": False,
        "agent-b": True,
    }
    assert client.get("/api/cases/1").json()["response"] == log


def test_case_response_is_in_time_order_across_agents(client):
    lines = [
        {"timestamp": f"2026-12-09T10:00:0{second}+00:00", "action": "quarantine", "agent_id": a}
        for second, a in ((3, "agent-a"), (1, "agent-b"), (2, "agent-a"))
    ]
    api_quarantine.QUARANTINE_LOG.write_text(
        "".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8"
    )
    response = client.get("/api/cases/1").json()["response"]
    assert [e["agent"] for e in response] == ["agent-b", "agent-a", "agent-a"]


def test_released_agent_is_not_quarantined_but_keeps_its_history(client):
    quarantine.quarantine_agent("agent-b")
    api_quarantine.QUARANTINE_FILE.write_text("[]", encoding="utf-8")
    agent = agents_by_name(client)["agent-b"]
    assert agent["quarantined"] is False
    assert len(agent["quarantine_log"]) == 1


def test_broken_files_are_ignored(client):
    api_quarantine.QUARANTINE_FILE.write_text('["agent-b', encoding="utf-8")
    good = {"timestamp": "2026-12-09T10:00:00+00:00", "action": "quarantine", "agent_id": "agent-b"}
    api_quarantine.QUARANTINE_LOG.write_text(
        'not json\n[]\n{"action": "blocked"}\n' + json.dumps(good) + '\n{"timest',
        encoding="utf-8",
    )
    agent = agents_by_name(client)["agent-b"]
    assert agent["quarantined"] is False
    assert [e["action"] for e in agent["quarantine_log"]] == ["quarantine"]
