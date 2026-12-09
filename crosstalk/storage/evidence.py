import hashlib
import json
import shutil
from pathlib import Path
from typing import Any

from crosstalk.detection.provenance import normalize

EVIDENCE_RECORD = "evidence.json"


def related_events(
    detection: dict[str, Any], events_log: str | Path
) -> list[dict[str, Any]]:
    """Find events that produced a detection in the events log."""
    times = {detection["read_time"], detection["write_time"]} - {None}
    found = []
    with open(events_log, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            event = normalize(json.loads(line))
            if (
                event
                and event["file_path"] == detection["file_path"]
                and event["timestamp"] in times
            ):
                found.append(event)
    return found


def save_events(case: dict[str, Any], events: list[dict[str, Any]]) -> Path:
    """Write related events into the case's evidence folder."""
    folder = Path(case["evidence_path"])
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "events.json"
    path.write_text(json.dumps(events, indent=2), encoding="utf-8")
    return path


def save_file_copy(case: dict[str, Any], shared_root: str | Path) -> Path | None:
    """Copy the file behind the detection into the case's evidence folder; none if the file is not found."""
    original = Path(shared_root) / case["file_path"]
    if not original.is_file():
        return None
    folder = Path(case["evidence_path"])
    folder.mkdir(parents=True, exist_ok=True)
    return Path(shutil.copy2(original, folder / original.name))


def sha256_of(path: Path) -> str:
    """Return the SHA256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(64 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def write_evidence_record(case: dict[str, Any], files: list[tuple[str, Path]], note: str) -> dict[str, Any]:
    """Write evidence.json; one entry for each file, as per a row of the evidence table."""
    record = {
        "case_id": case["case_id"],
        "files": [
            {"kind": kind, "path": str(path.resolve()), "sha256": sha256_of(path), "size_bytes": path.stat().st_size}
            for kind, path in files
        ],
        "note": note,
    }
    folder = Path(case["evidence_path"])
    folder.mkdir(parents=True, exist_ok=True)
    (folder / EVIDENCE_RECORD).write_text(json.dumps(record, indent=2), encoding="utf-8")
    return record


def collect_evidence(case: dict[str, Any], events_log: str | Path, shared_root: str | Path) -> dict[str, Any]:
    """Save a case's events and file copy, and record with their hashes."""
    files = [("log", save_events(case, related_events(case["detection"], events_log)))]
    copy = save_file_copy(case, shared_root)
    if copy is not None:
        files.append(("file_copy", copy))
    note = "file copied" if copy else "file not found when the case was created"
    return write_evidence_record(case, files, note)


