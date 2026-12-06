import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from crosstalk.detection.canary_detector import check_event
from crosstalk.detection.provenance import detect
from crosstalk.detection.records import log_detection, make_detection
from crosstalk.monitoring.events import make_event

COLLISION = Path("test_scenarios/fixtures/collision.jsonl")
KEYS = {"type", "agents", "file_path", "read_time", "write_time", "details"}

def test_write_details_are_optional():
    """Test that a detection can be created without write_time or details."""
    d = make_detection("canary", "notes/x.txt", agents=[None], read_time="t1")
    assert set(d) == KEYS
    assert d["write_time"] is None and d["agents"] == []

def test_log_detection_writes_its_own_file(tmp_path):
    """Test that log_detection creates a file and writes a detection to it."""
    out = tmp_path / "detections.jsonl"
    log_detection(make_detection("canary", "x.txt", agents=["agent-a"], read_time="t1"), out)
    assert json.loads(out.read_text())["type"] == "canary"

def test_canary_uses_detection_format(tmp_path):
    """Test that a canary alert is formatted like a detection."""
    canary = tmp_path / "secret.txt"
    planted = datetime.now(UTC) - timedelta(minutes=1)
    registry = [{"path": str(canary.resolve()), "created": planted.isoformat()}]
    alert = check_event(make_event("modified", canary), registry)
    assert alert is not None
    assert set(alert) == KEYS
    assert alert["type"] == "canary" and alert["write_time"] is None

def test_provenance_detections_are_logged(tmp_path):
    """Test that provenance detections are logged to a file when requested."""
    out = tmp_path / "detections.jsonl"
    found = detect(COLLISION, permitted=set(), detections_log=out)
    logged = [json.loads(line) for line in out.read_text().splitlines()]
    assert logged == found and all(set(d) == KEYS for d in logged)
