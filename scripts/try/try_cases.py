import os
import shutil
import tempfile
import time
from pathlib import Path

from crosstalk.database import connect, init_db
from crosstalk.decoys.canaries import plant_canary
from crosstalk.monitoring.engine import MonitoringEngine
from crosstalk.monitoring.events import make_event
from crosstalk.monitoring.pipeline import handle_event
from crosstalk.storage import cases

# Everything goes in a throwaway folder, so the real database and cases stay clean.
work = Path(tempfile.gettempdir()) / "cases_demo"
shutil.rmtree(work, ignore_errors=True)
work.mkdir()
os.environ["CROSSTALK_DB_PATH"] = str(work / "test.db")  # database used by connect()
init_db()
cases.CASES_DIR = work / "cases"  # where Ash's cases.jsonl is written
cases.COUNTER = work / "cases" / "next_id.txt"

shared = work / "shared"
registry = work / "registry.json"
canary = plant_canary(shared, registry)
print("planted canary:", canary.name)


def on_event(event):
    """Pass each event to the pipeline, using this demo's canary registry."""
    handle_event(event, registry)


# Wait out the canary's 3-second planting grace period.
time.sleep(4)

# Part 1: events tagged with agents by hand (Watchdog can't tell agents apart).
print()
print("--- Part 1: working database ---")
on_event(make_event("modified", canary, "agent_b"))
on_event(make_event("created", shared / "meet me at noon, bring the files.txt", "agent_c"))

conn = connect()
rows = conn.execute(
    """
    SELECT c.case_id, c.severity, d.method, a.name AS agent, ca.role
    FROM cases c
    JOIN detections d ON d.case_id = c.case_id
    LEFT JOIN case_agents ca ON ca.case_id = c.case_id
    LEFT JOIN agents a ON a.agent_id = ca.agent_id
    ORDER BY c.case_id
    """
).fetchall()
conn.close()

print("Cases in the database:")
saved = []
for row in rows:
    print(" ", row["case_id"], row["severity"], row["method"], row["agent"], row["role"])
    saved.append((row["method"], row["agent"], row["role"]))

cases_ok = saved == [
    ("decoy_access", "agent_b", "other"),
    ("message_filename", "agent_c", "other"),
]

# Part 2: break the database on purpose (its folder doesn't exist), then keep monitoring.
print()
print("--- Part 2: database unavailable ---")
os.environ["CROSSTALK_DB_PATH"] = str(work / "missing" / "test.db")
events_log = Path("data/logs/events.jsonl")
lines_before = 0  # the events log may not exist yet (demos/clean_demo.py deletes it)
if events_log.exists():
    lines_before = len(events_log.read_text(encoding="utf-8").splitlines())

engine = MonitoringEngine(shared, on_event=on_event)
engine.start()
time.sleep(1)
canary.write_text("edited while the database is down")
time.sleep(1)
(shared / "after.txt").write_text("written after the failures")
time.sleep(2)
engine.stop()

new_lines = events_log.read_text(encoding="utf-8").splitlines()[lines_before:]
seen_after = False
for line in new_lines:
    if "after.txt" in line:
        seen_after = True

case_lines = (cases.CASES_DIR / "cases.jsonl").read_text(encoding="utf-8").splitlines()

print()
print("Cases tied to the right agents:", "PASS" if cases_ok else "FAIL")
print("Monitoring kept running after DB errors:", "PASS" if seen_after else "FAIL")
print("Case still saved to cases.jsonl:", "PASS" if len(case_lines) >= 3 else "FAIL")