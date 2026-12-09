import os
import shutil
import tempfile
from pathlib import Path

from crosstalk.database import init_db
from crosstalk.monitoring import alerts, quarantine
from crosstalk.storage import cases
from demo_canary import run_canary

# Ash's collusion scenario lives in demo_collusion.py; run without it if it isn't added yet.
try:
    from demo_collusion import run_collusion
except ImportError:
    run_collusion = None

# One throwaway folder for the whole demo, so the real database and logs stay clean.
work = Path(tempfile.gettempdir()) / "crosstalk_demo"
shutil.rmtree(work, ignore_errors=True)
work.mkdir()
os.environ["CROSSTALK_DB_PATH"] = str(work / "demo.db")
init_db()
cases.CASES_DIR = work / "cases"
cases.COUNTER = work / "cases" / "next_id.txt"
alerts.ALERTS_LOG = work / "alerts.jsonl"
quarantine.QUARANTINE_FILE = work / "quarantine.json"
quarantine.QUARANTINE_LOG = work / "quarantine.jsonl"

#Run each scenario:
results = {} # Empty dictionary that collects one result per scenario

print()
if run_collusion is None: # If Ash's file isnt found, it says so and records "not added yet." otherwise calls his function.
    print("--- Collusion scenario: not added yet (demo_collusion.py) ---")
    results["collusion"] = "not added yet"
else:
    results["collusion"] = "PASS" if run_collusion() else "FAIL" # Calls run_collusion(), returning True or False, turning it into either Pass or Fail.
print()
results["canary"] = "PASS" if run_canary() else "FAIL"


print()
print("--- Summary ---")
for scenario, result in results.items():
    print(f" {scenario}: {result}")
print("Alerts sent:", alerts.ALERTS_LOG)