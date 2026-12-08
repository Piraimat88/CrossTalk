import os
import shutil
import tempfile
from pathlib import Path

from crosstalk.database import connect, init_db
from crosstalk.detection.provenance import detect
from crosstalk.monitoring import alerts, quarantine
from crosstalk.monitoring.alerts import build_alert, send_alert
from crosstalk.monitoring.db_writer import write_event_to_db
from crosstalk.monitoring.events import make_event
from crosstalk.monitoring.quarantine import quarantine_agent
from crosstalk.storage import cases
from crosstalk.storage.shared_store import QuarantinedError, SharedStore

# Everything goes in a throwaway folder, so the real database and logs stay clean.
work = Path(tempfile.gettempdir()) / "quarantine_demo"
shutil.rmtree(work, ignore_errors=True)
work.mkdir()
os.environ["CROSSTALK_DB_PATH"] = str(work / "test.db")
init_db()
cases.CASES_DIR = work / "cases"
cases.COUNTER = work / "cases" / "next_id.txt"
alerts.ALERTS_LOG = work / "alerts.jsonl"
quarantine.QUARANTINE_FILE = work / "quarantine.json"
quarantine.QUARANTINE_LOG = work / "quarantine.jsonl"

# Part 1: a provenance detection (agent-a wrote, agent-b read) becomes an alert.
print("--- Part 1: alert naming both agents ---")
found = detect("test_scenarios/fixtures/collision.jsonl", permitted=set())
alert = build_alert(cases.create_case(found[0]))
send_alert(alert)
alert_ok = alert["agents"] == [
    {"id": "agent-a", "role": "writer"},
    {"id": "agent-b", "role": "reader"},
]

# Part 2: quarantine agent-b at the shared store.
print()
print("--- Part 2: quarantine ---")
store = SharedStore(work / "shared")
for agent in ("agent-a", "agent-b"):
    store.write(agent, f"{agent}.txt", "hello")
    write_event_to_db(make_event("created", work / "shared" / f"{agent}.txt", agent))

quarantine_agent("agent-b")

blocked = 0
try:
    store.write("agent-b", "note.txt", "meet me later")
except QuarantinedError as error:
    print("blocked:", error)
    blocked += 1
try:
    store.read("agent-b", "agent-a.txt")
except QuarantinedError as error:
    print("blocked:", error)
    blocked += 1

# agent-a is not quarantined, so it can still read and write.
store.write("agent-a", "report.txt", "still working")
other_ok = store.read("agent-a", "report.txt") == "still working"

conn = connect()
statuses = {}
for row in conn.execute("SELECT identifier, status FROM agents"):
    statuses[row["identifier"]] = row["status"]
conn.close()
print("agent status in the database:", statuses)

actions = []
for line in quarantine.QUARANTINE_LOG.read_text(encoding="utf-8").splitlines():
    print("log:", line)
    actions.append(line)

print()
print("Alert names both agents:", "PASS" if alert_ok else "FAIL")
print("Quarantined agent's read and write blocked:", "PASS" if blocked == 2 else "FAIL")
print("Other agents unaffected:", "PASS" if other_ok else "FAIL")
print("Quarantine actions in the log:", "PASS" if len(actions) == 3 else "FAIL")
inactive_ok = statuses.get("agent-b") == "inactive"
print("Dashboard shows agent-b inactive:", "PASS" if inactive_ok else "FAIL")