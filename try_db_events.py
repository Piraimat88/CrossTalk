import shutil
import tempfile
import time
from pathlib import Path

from crosstalk.database import connect, db, init_db
from crosstalk.monitoring.db_writer import write_event_to_db
from crosstalk.monitoring.engine import MonitoringEngine
from crosstalk.monitoring.events import make_event

# Use a throwaway database so the real one stays clean.
work = Path(tempfile.gettempdir()) / "db_events_demo"
shutil.rmtree(work, ignore_errors=True)
work.mkdir()
db.DB_PATH = work / "test.db"
init_db()

shared = work / "shared"
shared.mkdir()

# Part 1: events tagged with agents by hand.
write_event_to_db(make_event("created", shared / "plan.txt", "agent_a"))
write_event_to_db(make_event("modified", shared / "plan.txt", "agent_b"))

# Part 2: a real file change seen by the live monitor.
engine = MonitoringEngine(shared, on_event=write_event_to_db)
engine.start()
time.sleep(1)
(shared / "live.txt").write_text("hello")
time.sleep(2)
engine.stop()

# Read everything back from the database.
conn = connect()
rows = conn.execute(
    """
    SELECT e.event_id, COALESCE(a.name, '(none)') AS agent,
        e.action, e.attribution, e.path_at_event
           
    FROM access_events e

    LEFT JOIN agents a ON e.agent_id = a.agent_id
    ORDER BY e.event_id
    """
).fetchall()
conn.close()

print()
print("Saved in the database:")
for row in rows:
    print(row["event_id"], row["agent"], row["action"], row["attribution"], 
          Path(row["path_at_event"]).name)

plan = [(r["action"], r["agent"]) for r in rows if r["path_at_event"].endswith("plan.txt")]
live = [r for r in rows if r["path_at_event"].endswith("live.txt")]

tagged_ok = plan == [("create", "agent_a"), ("write", "agent_b")]
live_ok = len(live) > 0 and all(r["attribution"] == "unknown" for r in live)

print()
print("Tagged events are tied to the right agents:", "PASS" if tagged_ok else "FAIL")
print("Live events saved (agent unknown):", "PASS" if live_ok else "FAIL")

