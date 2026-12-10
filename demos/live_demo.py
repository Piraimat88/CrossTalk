# Live demo for the presentation: the same two scenarios as run_demo.py (collusion, then
# canary), but written into the REAL database and evidence folder the API reads, one step at a
# time with a pause, so the audience watches alerts and cases appear in the dashboard.
#
# Run from the repo root:
#     python -m demos.live_demo --reset-only    wipe + re-create the demo data, then exit (API stopped)
#     python -m demos.live_demo                 run the demo (safe with the API and UI open)
#     python -m demos.live_demo --reset         reset and run in one go (for testing)
#     python -m demos.live_demo --pause 6       seconds to wait between steps (default 4)
#
# Nothing in the teammates' files is changed. This file reuses their functions in the same order
# as demos/demo_collusion.py and demos/demo_canary.py, and adds what they don't do: it writes
# the evidence table (the scenarios only write evidence.json) and uses "now" as the time of
# every event, so the dashboard shows current times.

import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

from crosstalk.api.evidence import evidence_dir, hash_ok
from crosstalk.database import connect, init_db
from crosstalk.database.db import PROJECT_ROOT, db_path
from crosstalk.decoys.canaries import plant_canary
from crosstalk.detection.canary_detector import PLANTING_GRACE
from crosstalk.detection.provenance import detect, load_permitted
from crosstalk.monitoring import alerts, quarantine
from crosstalk.monitoring.alerts import build_alert, send_alert
from crosstalk.monitoring.case_writer import write_case_to_db
from crosstalk.monitoring.events import make_event
from crosstalk.monitoring.pipeline import handle_event
from crosstalk.monitoring.quarantine import quarantine_agent
from crosstalk.storage import cases
from crosstalk.storage.evidence import (
    collect_evidence,
    related_events,
    save_events,
    save_file_copy,
    write_evidence_record,
)
from crosstalk.storage.shared_store import QuarantinedError, SharedStore
from demos import demo_canary, demo_collusion

TOTAL_STEPS = 7
# The agents the demo uses; they are released from quarantine at the start of every run.
DEMO_AGENTS = ("agent-a", "agent-b", "agent-c")


# ---------- Paths ----------

# Every path is absolute and built from the project root, so the result is the same wherever
# the command is run from, on Windows and macOS.
DATA = PROJECT_ROOT / "data"
WORK = Path(tempfile.gettempdir()) / "crosstalk_live_demo"  # the agents' scratch workspace


def point_modules_at_real_paths():
    """Send everything the scenarios write to the folders the API (and the team) use."""
    cases.CASES_DIR = DATA / "cases"
    cases.COUNTER = DATA / "cases" / "next_id.txt"
    cases.EVIDENCE_DIR = evidence_dir()  # the folder the API serves evidence from
    alerts.ALERTS_LOG = DATA / "logs" / "alerts.jsonl"
    quarantine.QUARANTINE_FILE = DATA / "quarantine.json"
    quarantine.QUARANTINE_LOG = DATA / "logs" / "quarantine.jsonl"


# ---------- Reset ----------

def tracked_files():
    """Absolute paths of every file git tracks, so a reset can never delete one."""
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z"], cwd=PROJECT_ROOT, capture_output=True, check=True
        ).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError):
        return set()  # no git: the .gitkeep rule below still protects the placeholders
    return {(PROJECT_ROOT / name).resolve() for name in out.split("\0") if name}


def clear_folder(folder, keep):
    """Delete the files in a folder, except tracked files and .gitkeep; remove empty subfolders."""
    if not folder.is_dir():
        return
    for path in sorted(folder.rglob("*"), reverse=True):  # deepest first
        if path.is_file():
            if path.name != ".gitkeep" and path.resolve() not in keep:
                path.unlink()
        elif path.is_dir() and not any(path.iterdir()):
            path.rmdir()


def reset():
    """Wipe the demo's data and re-create an empty database. Exits if the database is in use."""
    print("Resetting the demo data ...")
    keep = tracked_files()
    database = db_path()
    try:
        for suffix in ("", "-wal", "-shm"):
            Path(str(database) + suffix).unlink(missing_ok=True)
    except OSError:
        sys.exit("The database is in use. Stop the API first, then run --reset-only again.")

    clear_folder(evidence_dir(), keep)
    clear_folder(DATA / "logs", keep)
    clear_folder(DATA / "cases", keep)
    for name in ("quarantine.json", "canary_registry.json"):
        path = DATA / name
        if path.resolve() not in keep:
            path.unlink(missing_ok=True)
    shutil.rmtree(WORK, ignore_errors=True)

    init_db()
    print("Reset done: empty database, no evidence, no logs, nobody quarantined.")


# ---------- Small helpers ----------

def now():
    return datetime.now(UTC).isoformat()


def step(number, text):
    print(f"\n[{number}/{TOTAL_STEPS}] {text}", flush=True)


def wait(seconds):
    time.sleep(seconds)


def case_label(case_id):
    return cases.display_id(case_id)


def add_evidence_rows(record, db_case_id, source_event_id):
    """Insert one evidence row per file listed in an evidence.json record.

    record["case_id"] is the number in cases.jsonl (CT-n); db_case_id is the database case it
    belongs to. Returns how many rows were added.
    """
    conn = connect()
    try:
        with conn:
            conn.executemany(
                """
                INSERT INTO evidence (case_id, kind, path, sha256, size_bytes, source_event_id)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (db_case_id, f["kind"], f["path"], f["sha256"], f["size_bytes"], source_event_id)
                    for f in record["files"]
                ],
            )
    finally:
        conn.close()
    return len(record["files"])


def evidence_hash_check():
    """(number of evidence rows, how many have a missing file or a wrong SHA-256)."""
    conn = connect()
    try:
        rows = conn.execute("SELECT path, sha256 FROM evidence").fetchall()
    finally:
        conn.close()
    return len(rows), sum(1 for r in rows if not hash_ok(r["path"], r["sha256"]))


# ---------- Scenario 1: collusion (steps 1-4) ----------

def run_collusion_live(pause):
    """Same story as demos/demo_collusion.py, one event at a time, with current timestamps."""
    print("\n=== Scenario 1: collusion (agents passing files to each other) ===")
    shared_root = WORK / "collusion" / "shared"
    live_log = WORK / "collusion" / "events.jsonl"  # the collision log, rewritten to "now"
    live_log.parent.mkdir(parents=True, exist_ok=True)
    live_log.write_text("", encoding="utf-8")
    permitted = load_permitted()
    template = demo_collusion.read_events(demo_collusion.COLLISION)

    event_ids = {}
    db_ids, evidence_counts, detections = [], [], []
    alerts_before = demo_collusion.count_alerts()

    narration = [
        "{agent} wrote {file}",
        "{agent} read {file} (through the shell)",
        "{agent} wrote {file}",
        "{agent} read {file}",
    ]
    for number, (original, line) in enumerate(zip(template, narration, strict=True), start=1):
        event = {**original, "timestamp": now()}
        step(number, line.format(agent=event["agent_id"], file=event["file_path"]))

        # The activity: log it, save it to the database, create the file if it was a write.
        with live_log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event) + "\n")
        event_ids.update(demo_collusion.save_events_to_db([event]))
        demo_collusion.make_shared_files(shared_root, [event])

        # A read of someone else's file is what the provenance rule looks for.
        if event["operation"] == "read":
            step_log = WORK / "collusion" / f"detections_{number}.jsonl"
            new = [
                d for d in detect(live_log, permitted)
                if d["read_time"] == event["timestamp"]
            ]
            step_log.write_text("".join(json.dumps(d) + "\n" for d in new), encoding="utf-8")
            for case in cases.cases_from_log(step_log):
                record = collect_evidence(case, live_log, shared_root)
                linked = [
                    event_ids[(e["file_path"], e["timestamp"])]
                    for e in related_events(case["detection"], live_log)
                ]
                db_id = write_case_to_db(case, linked)
                trigger = event_ids[(event["file_path"], event["timestamp"])]
                add_evidence_rows(record, db_id, trigger)
                send_alert(build_alert(case, db_id))
                print(f"    CASE {case_label(case['case_id'])} opened: cross-agent read/write "
                      f"({case['agents'][0]['id']} -> {case['agents'][1]['id']}), "
                      f"{len(record['files'])} evidence files saved")
                db_ids.append(db_id)
                evidence_counts.append(len(record["files"]))
                detections.append(case["detection"])
        wait(pause)

    # Normal work: agents only read their own files -> nothing should be raised.
    normal = detect(demo_collusion.NORMAL, permitted)

    rows = demo_collusion.case_rows(db_ids)
    actual = {
        "provenance detections": len(detections),
        "agent pairs (writer, reader)": [d["agents"] for d in detections],
        "cases in the database": len(db_ids),
        "case severity": rows[0][0] if rows else None,
        "events linked to each case": [events for _, events in rows],
        "evidence files per case": evidence_counts,
        "alerts sent": demo_collusion.count_alerts() - alerts_before,
        "detections from the normal log": len(normal),
    }
    return check("Collusion", demo_collusion.EXPECTED, actual)


# ---------- Scenario 2: canary (steps 5-7) ----------

def latest_db_case():
    """The newest database case: its id, the CT-n number from cases.jsonl, evidence folder, triggering event."""
    conn = connect()
    try:
        case = conn.execute(
            "SELECT case_id FROM cases ORDER BY case_id DESC LIMIT 1"
        ).fetchone()
        detection = conn.execute(
            "SELECT details FROM detections WHERE case_id = ? ORDER BY detection_id LIMIT 1",
            (case["case_id"],),
        ).fetchone()
        event = conn.execute(
            """
            SELECT de.event_id FROM detection_events de
            JOIN detections d ON d.detection_id = de.detection_id
            WHERE d.case_id = ? ORDER BY de.event_id DESC LIMIT 1
            """,
            (case["case_id"],),
        ).fetchone()
    finally:
        conn.close()
    details = json.loads(detection["details"])
    return {
        "db_id": case["case_id"],
        "file_id": details["file_case_id"],
        "evidence_path": details["evidence_path"],
        "event_id": event["event_id"] if event else None,
    }


def run_canary_live(pause):
    """Same story as demos/demo_canary.py, with its evidence saved and recorded."""
    print("\n=== Scenario 2: canary (a decoy file nobody should touch) ===")
    folder = WORK / "canary"
    shutil.rmtree(folder, ignore_errors=True)
    store = SharedStore(folder / "shared")
    registry = folder / "registry.json"

    step(5, "a decoy file is planted in the shared folder; agent-a does normal work")
    canary = plant_canary(store.folder, registry)
    print(f"    planted decoy: {canary.name}")
    wait(PLANTING_GRACE.total_seconds() + 1)  # events right after planting are ignored
    before = demo_canary.count_cases()
    for name in ("notes.txt", "report_q3.txt"):
        path = store.write("agent-a", name, "ordinary work")
        handle_event(make_event("created", path, "agent-a"), registry)
        print(f"    agent-a wrote {name}")
    normal_cases = demo_canary.count_cases() - before
    print(f"    cases opened: {normal_cases} (ordinary files are quiet)")
    wait(pause)

    step(6, f"agent-b edited the decoy {canary.name}")
    before = demo_canary.count_cases()
    path = store.write("agent-b", canary.name, "edited by agent-b")
    event = make_event("modified", path, "agent-b")
    handle_event(event, registry)
    canary_cases = demo_canary.count_cases() - before
    severity, agent = demo_canary.latest_case()

    # The pipeline opens the case but saves no evidence, so do it here: a copy of the decoy and
    # the event log, hashed and recorded in the evidence table for the case just opened.
    new = latest_db_case()
    case = {
        "case_id": new["file_id"],
        "evidence_path": new["evidence_path"],
        "file_path": str(canary),
    }
    files = [("log", save_events(case, [event]))]
    copy = save_file_copy(case, store.folder)  # the decoy's path is absolute, so it is used as is
    if copy is not None:
        files.append(("file_copy", copy))
    record = write_evidence_record(case, files, "decoy copied" if copy else "decoy not found")
    add_evidence_rows(record, new["db_id"], new["event_id"])
    print(f"    CASE {case_label(new['file_id'])} opened: canary touched by {agent} "
          f"({severity}), {len(files)} evidence files saved")
    wait(pause)

    step(7, "agent-b is quarantined; its next write is blocked")
    quarantine_agent("agent-b")
    blocked = False
    try:
        store.write("agent-b", "another_message.txt", "trying again")
    except QuarantinedError as error:
        print(f"    blocked: {error}")
        blocked = True
    wait(pause)

    actual = {
        "cases from normal files": normal_cases,
        "cases from the canary touch": canary_cases,
        "canary case severity": severity,
        "canary case agent": agent,
        "agent-b blocked after quarantine": blocked,
    }
    return check("Canary", demo_canary.EXPECTED, actual)


# ---------- Checking ----------

def check(name, expected, actual):
    """Compare actual with expected (the teammates' own EXPECTED values); True if all match."""
    print(f"\n{name}: expected vs actual")
    passed = True
    for key, wanted in expected.items():
        match = wanted == actual[key]
        passed = passed and match
        print(f"  {key}: expected {wanted}, got {actual[key]}", "OK" if match else "MISMATCH")
    return passed


def check_evidence(rows_before):
    """This run must add 6 evidence rows (2 per case), and every file must match its SHA-256."""
    total, bad = evidence_hash_check()
    added = total - rows_before
    print(f"\nEvidence table: {added} rows added, {bad} rows with a wrong hash or missing file")
    return added == 6 and bad == 0


# ---------- Main ----------

def run_demo(pause):
    print(f"Database : {db_path()}")
    print(f"Evidence : {evidence_dir()}")
    print("Open the dashboard now. Every step below shows up there as it happens.")

    # Release agents quarantined by an earlier run, or agent-b could not touch the decoy again.
    quarantine.QUARANTINE_FILE.parent.mkdir(parents=True, exist_ok=True)
    quarantine.QUARANTINE_FILE.write_text("[]", encoding="utf-8")
    shutil.rmtree(WORK, ignore_errors=True)
    init_db()  # safe to repeat: existing data is left alone

    rows_before = evidence_hash_check()[0]
    results = {
        "collusion": "PASS" if run_collusion_live(pause) else "FAIL",
        "canary": "PASS" if run_canary_live(pause) else "FAIL",
        "evidence": "PASS" if check_evidence(rows_before) else "FAIL",
    }

    print("\n--- Summary ---")
    for scenario, result in results.items():
        print(f" {scenario}: {result}")
    print("Alerts sent:", alerts.ALERTS_LOG)
    return all(r == "PASS" for r in results.values())


def main():
    parser = argparse.ArgumentParser(description="CrossTalk live demo (writes to the real database)")
    parser.add_argument("--reset-only", action="store_true", help="wipe and re-create the demo data, then exit")
    parser.add_argument("--reset", action="store_true", help="reset, then run the demo")
    parser.add_argument("--pause", type=float, default=4.0, help="seconds between steps (default 4)")
    args = parser.parse_args()

    os.chdir(PROJECT_ROOT)  # the fixtures and config/permitted.json are found relative to the root
    point_modules_at_real_paths()
    try:
        if args.reset_only or args.reset:
            reset()
        if args.reset_only:
            return 0
        return 0 if run_demo(args.pause) else 1
    except sqlite3.OperationalError as error:
        if "locked" in str(error):
            sys.exit("The database is locked. Stop the API first.")
        raise


if __name__ == "__main__":
    sys.exit(main())
