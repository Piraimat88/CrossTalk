import json
from pathlib import Path
from typing import Any

DETECTIONS_LOG = "data/logs/detections.jsonl"

def make_detection(detection_type: str, 
                   file_path: str | Path, 
                   agents: list[str | None], 
                   read_time: str, 
                   write_time: str | None = None, 
                   details: dict[str, Any] | None = None) -> dict[str, Any]:
    """Create a detection dictionary."""
    return {
        "type": detection_type, # "provenance" / "canary" / "filename"
        "agents": [a for a in agents if a is not None],
        "file_path": str(file_path),
        "read_time": read_time,
        "write_time": write_time,
        "details": details or {},
    }

def log_detection(detection: dict[str, Any], log_path: str | Path = DETECTIONS_LOG) -> None:
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(detection) + "\n")