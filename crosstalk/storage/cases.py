import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from crosstalk.detection.filename_scorer import POINTS
from crosstalk.detection.records import DETECTIONS_LOG

CASES_DIR = Path("data/cases")
COUNTER = CASES_DIR / "next_id.txt"
EVIDENCE_DIR = Path("data/evidence")


def next_case_id() -> int:
    """Return a new case ID and increment the counter."""
    CASES_DIR.mkdir(parents=True, exist_ok=True)
    n = int(COUNTER.read_text()) if COUNTER.exists() else 1
    COUNTER.write_text(str(n + 1))
    return n


def display_id(case_id: int) -> str:
    """Return a string representation of a case ID."""
    return f"CT-{case_id:04d}"


def agent_roles(detection: dict[str, Any]) -> list[dict[str, str]]:
    """Provenance agents are [writer, reader]; others are just listed as "other"."""
    if detection["type"] == "provenance":
        writer, reader = detection["agents"]
        return [{"id": writer, "role": "writer"}, {"id": reader, "role": "reader"}]
    return [{"id": agent, "role": "other"} for agent in detection["agents"]]


def case_title(detection: dict[str, Any]) -> str:
    """Return a human-readable title for a case based on the detection."""
    kind, file = detection["type"], detection["file_path"]
    match kind:
        case "provenance":
            writer, reader = detection["agents"]
            return f"{reader} read a file {writer} wrote: {file}"
        case "canary":
            return f"Canary {detection['details'].get('operation', 'accessed')}: {file}"
        case "filename":
            return f"Message-like file name: {file}"
    return f"{kind} detection: {file}"


def detection_score(detection: dict[str, Any]) -> float:
    """Return a score for the detection, between 0 and 1.
    - Provenance and canary detections are scored as 1.0.
    - Filename detections are scored based on the message score."""
    if detection["type"] == "filename":
        return min(detection["details"]["score"] / sum(POINTS.values()), 1.0)
    return 1.0


def create_case(detection: dict[str, Any]) -> dict[str, Any]:
    """Create a case dictionary from a detection, with a new case ID and title."""
    case_id = next_case_id()
    return {
        "case_id": case_id,
        "title": case_title(detection),
        "status": "open",
        "type": detection["type"],  # "provenance" / "canary" / "filename"
        "agents": agent_roles(detection),
        "file_path": detection["file_path"],
        "score": detection_score(detection),
        "created_at": datetime.now(UTC).isoformat(),
        "evidence_path": f"{(EVIDENCE_DIR / display_id(case_id)).as_posix()}/",
        "detection": detection,
    }


def save_case(case: dict[str, Any]) -> None:
    """Save a case to the cases.jsonl file."""
    with (CASES_DIR / "cases.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(case) + "\n")


def cases_from_log(detections_log: str | Path = DETECTIONS_LOG) -> list[dict[str, Any]]:
    """Create cases from a detections log file and save them to cases.jsonl."""
    created = []
    with open(detections_log, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                case = create_case(json.loads(line))
                save_case(case)
                created.append(case)
    return created
