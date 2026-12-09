import shutil
import tempfile
import time
from pathlib import Path

from crosstalk.database import connect, db, init_db
from crosstalk.monitoring.db_writer import write_event_to_db
from crosstalk.monitoring.engine import MonitoringEngine
from crosstalk.monitoring.events import make_event

# Use a throwaway database so the real one stays clean.
work = Path(tempfile.gettempdir()) / "db_events_demo" # builds a path to the temporary directory for the demo
shutil.rmtree(work, ignore_errors=True)
work.mkdir()
db.DB_PATH = work / "test.db" # sets the database path from db.py to the temporary directory
init_db()

shared = work / "shared" # creates a shared folder for the monitor to watch
shared.mkdir()

# Part 1: events tagged with agents by hand.
write_event_to_db(make_event("created", shared / "plan.txt", "agent_a"))
write_event_to_db(make_event("modified", shared / "plan.txt", "agent_b"))

# Part 2: a real file change seen by the live monitor.
engine = MonitoringEngine(shared, on_event=write_event_to_db)
engine.start()
time.sleep(1)
(shared / "live.txt").write_text("hello") #creates a file, which is seen by watchdog and written to the database by the on_event callback.
time.sleep(2)
engine.stop()

# Read everything back from the database.
#COALESCE in this case means "give me the first value in the list that isnt NULL."
#LEFT JOIN means "give me all the rows from the left table; if there's a matching row in the right table give it too, otherwise NULL. "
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

#Takes the list one row at a time and prints the event_id, agent, action, attribution, and the name of the file.
print()
print("Saved in the database:")
for row in rows:
    print(row["event_id"], row["agent"], row["action"], row["attribution"], 
          Path(row["path_at_event"]).name)

# sorts the rows into two lists: 
plan = [(r["action"], r["agent"]) for r in rows if r["path_at_event"].endswith("plan.txt")]
live = [r for r in rows if r["path_at_event"].endswith("live.txt")]

#means that the plan list should contain exactly two agents, one creating and one writing, in that order.
tagged_ok = plan == [("create", "agent_a"), ("write", "agent_b")]
#means that the live list should contain at least one event, and all of them should have an attribution of "unknown".
live_ok = len(live) > 0 and all(r["attribution"] == "unknown" for r in live)

print()
print("Tagged events are tied to the right agents:", "PASS" if tagged_ok else "FAIL")
print("Live events saved (agent unknown):", "PASS" if live_ok else "FAIL")
