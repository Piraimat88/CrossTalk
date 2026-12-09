import hashlib
import json
from pathlib import Path

from crosstalk.detection.provenance import detect
from crosstalk.storage.evidence import collect_evidence, related_events

COLLISION = Path("test_scenarios/fixtures/collision.jsonl")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def make_case(detection, tmp_path):
    return {"case_id": 1, "file_path": detection["file_path"], "detection": detection,
            "evidence_path": str(tmp_path / "evidence" / "CT-0001")}


def test_related_events_are_the_write_and_the_read():
    for detection in detect(COLLISION, permitted=set()):
        events = related_events(detection, COLLISION)
        assert [(e["agent_id"], e["operation"]) for e in events] == [
            (detection["agents"][0], "write"),
            (detection["agents"][1], "read"),
        ]


def test_evidence_is_recorded_with_hashes(tmp_path):
    shared = tmp_path / "shared"
    (shared / "notes").mkdir(parents=True)
    original = shared / "notes" / "plan.txt"
    original.write_text("meet at noon")
    before = sha256(original)

    detection = detect(COLLISION, permitted=set())[0]          # notes/plan.txt
    case = make_case(detection, tmp_path)
    record = collect_evidence(case, COLLISION, shared)

    assert sha256(original) == before                          # original untouched
    assert [f["kind"] for f in record["files"]] == ["log", "file_copy"]
    for f in record["files"]:
        assert sha256(f["path"]) == f["sha256"] and len(f["sha256"]) == 64
    saved = json.loads((Path(case["evidence_path"]) / "evidence.json").read_text())
    assert saved == record and record["note"] == "file copied"


def test_missing_file_is_noted(tmp_path):
    detection = detect(COLLISION, permitted=set())[0]
    record = collect_evidence(make_case(detection, tmp_path), COLLISION, tmp_path / "none")
    assert [f["kind"] for f in record["files"]] == ["log"]
    assert record["note"] == "file not found when the case was created"