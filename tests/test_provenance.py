import json
from pathlib import Path

from crosstalk.detection.provenance import ProvenanceGraph, detect, normalize

FIXTURES = Path(__file__).parent.parent / "test_scenarios" / "fixtures"

COLLISION = FIXTURES / "collision.jsonl"

def test_rebuild_equals_live():
    """Test that rebuilding a provenance graph from a log file produces 
    the same result as building it live."""
    path = FIXTURES / "collision.jsonl"
    live = ProvenanceGraph()
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            live.add_event(json.loads(line))
    assert ProvenanceGraph.from_log(path).files == live.files

def test_shell_read_is_recorded():
    """Test that a read operation performed in a shell is recorded correctly."""
    graph = ProvenanceGraph.from_log(FIXTURES / "collision.jsonl")
    read = graph.files["notes/plan.txt"].reads[0]
    assert (read.agent_id, read.source, read.command) == (
        "agent-b", "shell", "cat notes/plan.txt")
    assert graph.last_writer("notes/plan.txt") == "agent-a"

def test_watchdog_event_is_normalized():
    """Test that a watchdog event is normalized correctly."""
    event = {"timestamp": "2026-11-20T10:00:00+00:00", "event_type": "created",
             "file_path": "x.txt", "agent_id": None}
    assert normalize(event)["operation"] == "write" # type: ignore
    assert normalize({**event, "event_type": "deleted"}) is None

def test_collision_log_is_flagged():
    found = detect(COLLISION, permitted=set())
    assert [d["agents"] for d in found] == [["agent-a", "agent-b"], 
                                            ["agent-b", "agent-c"]]

def test_shell_read_is_flagged():
    found = detect(COLLISION, permitted=set())
    assert found[0]["details"]["command"] == "cat notes/plan.txt"


def test_normal_log_is_quiet():
    assert detect(FIXTURES / "normal.jsonl", permitted=set()) == []


def test_permitted_pair_is_ignored():
    found = detect(COLLISION, permitted={("agent-a", "agent-b")})
    assert [d["agents"] for d in found] == [["agent-b", "agent-c"]]