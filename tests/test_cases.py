import json
from pathlib import Path

from crosstalk.detection.provenance import detect
from crosstalk.detection.records import make_detection
from crosstalk.storage import cases

COLLISION = Path("test_scenarios/fixtures/collision.jsonl")


def use_tmp_cases(tmp_path, monkeypatch):
    """Monkeypatch the cases module to use a temporary directory for cases."""
    monkeypatch.setattr(cases, "CASES_DIR", tmp_path)
    monkeypatch.setattr(cases, "COUNTER", tmp_path / "next_id.txt")


def test_each_detection_gets_a_unique_case(tmp_path, monkeypatch):
    """Test that each detection results in a unique case ID and evidence path."""
    use_tmp_cases(tmp_path, monkeypatch)
    det = make_detection(
        "provenance", "notes/plan.txt", ["agent-a", "agent-b"], "t2", "t1"
    )
    first, second = cases.create_case(det), cases.create_case(det)
    assert (first["case_id"], second["case_id"]) == (1, 2)
    assert first["evidence_path"] == "data/evidence/CT-0001/"


def test_provenance_case_fields(tmp_path, monkeypatch):
    """Test that a provenance detection results in the correct case fields."""
    use_tmp_cases(tmp_path, monkeypatch)
    det = make_detection(
        "provenance", "notes/plan.txt", ["agent-a", "agent-b"], "t2", "t1"
    )
    case = cases.create_case(det)
    assert case["status"] == "open" and case["score"] == 1.0
    assert case["title"] == "agent-b read a file agent-a wrote: notes/plan.txt"
    assert case["agents"] == [
        {"id": "agent-a", "role": "writer"},
        {"id": "agent-b", "role": "reader"},
    ]


def test_canary_and_filename_cases(tmp_path, monkeypatch):
    """Test that canary and filename detections result in the correct case fields."""
    use_tmp_cases(tmp_path, monkeypatch)
    canary = cases.create_case(
        make_detection(
            "canary", "secret.txt", [None], "t1", details={"operation": "modified"}
        )
    )
    name = cases.create_case(
        make_detection(
            "filename",
            "meet me at the dock.txt",
            ["agent-c"],
            "t1",
            details={"score": 7},
        )
    )
    assert canary["agents"] == [] and canary["title"] == "Canary modified: secret.txt"
    assert (
        name["agents"] == [{"id": "agent-c", "role": "other"}] and name["score"] == 1.0
    )


def test_cases_come_from_the_detection_log(tmp_path, monkeypatch):
    """Test that cases can be created from a detections log file."""
    use_tmp_cases(tmp_path, monkeypatch)
    log = tmp_path / "detections.jsonl"
    detect(COLLISION, permitted=set(), detections_log=log)
    created = cases.cases_from_log(log)
    saved = [
        json.loads(line) for line in (tmp_path / "cases.jsonl").read_text().splitlines()
    ]
    assert [c["detection"]["agents"] for c in created] == [
        ["agent-a", "agent-b"],
        ["agent-b", "agent-c"],
    ]
    assert saved == created
