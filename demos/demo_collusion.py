# Collusion demo for Issue #65: shows the provenance side of CrossTalk working end to end.
# Story: agent-a writes a plan, agent-b reads it through the shell, then writes results
# that agent-c reads. Both hand-offs are cross-agent reads nobody permitted.
# A normal log, where agents only read their own files, should raise nothing.
# run_demo.py calls run_collusion(); running this file by itself does nothing.

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

from crosstalk.database import connect, record_event
from crosstalk.detection.provenance import detect, load_permitted
from crosstalk.monitoring import alerts
from crosstalk.monitoring.alerts import build_alert, send_alert
from crosstalk.monitoring.case_writer import write_case_to_db
from crosstalk.storage.cases import cases_from_log
from crosstalk.storage.evidence import collect_evidence, related_events

FIXTURES = Path("test_scenarios/fixtures")
COLLISION = FIXTURES / "collision.jsonl"
NORMAL = FIXTURES / "normal.jsonl"


# What the collusion scenario is expected to produce
EXPECTED = {
    "provenance detections": 2,
    "agent pairs (writer, reader)": [["agent-a", "agent-b"], ["agent-b", "agent-c"]],
    "cases in the database": 2,
    "case severity": "critical",
    "events linked to each case": [2, 2],
    "evidence files per case": [2, 2],
    "alerts sent": 2,
    "detections from the normal log": 0,
}


def read_events(log_path: str | Path) -> list[dict[str, Any]]:
    """The events in a JSON Lines log, in order."""
    with open(log_path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def save_events_to_db(events: list[dict[str, Any]]) -> dict[tuple[str, str], int]:
    """Save each event to the database; return its event_id keyed by (file, time)."""
    conn = connect()
    try:
        return {
            (e["file_path"], e["timestamp"]): record_event(
                conn, {**e, "event_type": e["operation"]}
            )
            for e in events
        }
    finally:
        conn.close()


def make_shared_files(shared_root: Path, events: list[dict[str, Any]]) -> None:
    """Create the files the log mentions, so evidence can copy them."""
    for event in events:
        if event["operation"] == "write":
            path = shared_root / event["file_path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"written by {event['agent_id']}\n", encoding="utf-8")


def case_rows(db_ids: list[int]) -> list[tuple[str, int]]:
    """Severity and number of linked events for each database case."""
    conn = connect()
    try:
        rows = []
        for case_id in db_ids:
            row = conn.execute(
                """
                SELECT c.severity, COUNT(de.event_id) AS events
                FROM cases c
                JOIN detections d ON d.case_id = c.case_id
                LEFT JOIN detection_events de ON de.detection_id = d.detection_id
                WHERE c.case_id = ?
                """,
                (case_id,),
            ).fetchone()
            rows.append((row["severity"], row["events"]))
        return rows
    finally:
        conn.close()


def count_alerts() -> int:
    """Number of alerts in the alert queue."""
    if not alerts.ALERTS_LOG.exists():
        return 0
    return len(alerts.ALERTS_LOG.read_text(encoding="utf-8").splitlines())


def run_collusion() -> bool:
    print("--- Collusion Scenario ---")
    folder = Path(tempfile.gettempdir()) / "crosstalk_collusion_demo"
    shutil.rmtree(folder, ignore_errors=True)
    shared_root = folder / "shared"
    detections_log = folder / "detections.jsonl"

    # 1. Simulated activity: save the events and create the files they mention.
    events = read_events(COLLISION)
    event_ids = save_events_to_db(events)
    make_shared_files(shared_root, events)

    # 2. Detect, then turn each logged detection into a case.
    print()
    print("-- running the provenance rule on the collision log --")
    detections = detect(COLLISION, load_permitted(), detections_log=detections_log)
    print("detections:", len(detections))
    alerts_before = count_alerts()
    db_ids: list[int] = []
    evidence_counts: list[int] = []
    for case in cases_from_log(detections_log):
        # 3. Evidence, the databse case (linked to its events) and an alert.
        record = collect_evidence(case, COLLISION, shared_root)
        evidence_counts.append(len(record["files"]))
        linked = [
            event_ids[(e["file_path"], e["timestamp"])]
            for e in related_events(case["detection"], COLLISION)
        ]
        db_id = write_case_to_db(case, linked)
        db_ids.append(db_id)
        send_alert(build_alert(case, db_id))

    # 4. Normal work: agents only read their own files.
    print()
    print("-- running the provenance rule on the normal log --")
    normal = detect(NORMAL, load_permitted())
    print("detections:", len(normal))

    # 5. Final check to verify actual demo matches expected result.
    rows = case_rows(db_ids)
    actual = {
        "provenance detections": len(detections),
        "agent pairs (writer, reader)": [d["agents"] for d in detections],
        "cases in the database": len(db_ids),
        "case severity": rows[0][0] if rows else None,
        "events linked to each case": [events for _, events in rows],
        "evidence files per case": evidence_counts,
        "alerts sent": count_alerts() - alerts_before,
        "detections from the normal log": len(normal),
    }

    print()
    print("Expected vs actual:")
    passed = True
    for key, expected in EXPECTED.items():
        match = expected == actual[key]
        if not match:
            passed = False
        print(
            f"{key}: expected {expected}, got {actual[key]}",
            "OK" if match else "MISMATCH",
        )
    return passed
