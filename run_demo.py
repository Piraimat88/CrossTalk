# The one command that runs the whole CrossTalk demo (Issue #65).
# Run from the repo root: python3 run_demo.py   (Windows: python run_demo.py)
# Sets up a throwaway database and folders once, runs each scenario, then prints a summary.

# Standard library tools: environment settings, deleting folders, the temp folder, paths.
import os
import shutil
import tempfile
from pathlib import Path

from crosstalk.database import init_db  # creates the database tables
from crosstalk.monitoring import alerts, quarantine  # whole modules, so their paths can be changed
from crosstalk.storage import cases  # Ash's cases module, same reason
from demo_canary import run_canary  # my canary scenario (demo_canary.py, repo root)

# Ash's collusion scenario lives in demo_collusion.py; run without it if it isn't added yet.
try:
    from demo_collusion import run_collusion
except ImportError:
    # File not there yet: None means "not available", checked further down.
    run_collusion = None

# One throwaway folder for the whole demo, so the real database and logs stay clean.
work = Path(tempfile.gettempdir()) / "crosstalk_demo"
# Wipe any previous run, then make the folder fresh.
shutil.rmtree(work, ignore_errors=True)
work.mkdir()
# Point the database at a temp file; connect() reads this setting every time it opens.
os.environ["CROSSTALK_DB_PATH"] = str(work / "demo.db")
# Create the tables in that temp database.
init_db()
# Redirect every file the scenarios write into the temp folder too:
cases.CASES_DIR = work / "cases"  # Ash's cases.jsonl
cases.COUNTER = work / "cases" / "next_id.txt"  # Ash's case number counter
cases.EVIDENCE_DIR = work / "evidence"  # Ash's evidence directory
alerts.ALERTS_LOG = work / "alerts.jsonl"  # the alert queue (#40)
quarantine.QUARANTINE_FILE = work / "quarantine.json"  # the quarantine list (#40)
quarantine.QUARANTINE_LOG = work / "quarantine.jsonl"  # the quarantine log (#40)

#Run each scenario:
results = {} # Empty dictionary that collects one result per scenario

print()
if run_collusion is None: # If Ash's file isnt found, it says so and records "not added yet." otherwise calls his function.
    print("--- Collusion scenario: not added yet (demo_collusion.py) ---")
    results["collusion"] = "not added yet"
else:
    results["collusion"] = "PASS" if run_collusion() else "FAIL" # Calls run_collusion(), returning True or False, turning it into either Pass or Fail.
print()
# My canary scenario: True/False from run_canary() becomes PASS or FAIL.
results["canary"] = "PASS" if run_canary() else "FAIL"


# Print one line per scenario, then where the alerts were saved.
print()
print("--- Summary ---")
# .items() gives each scenario name and its result together.
for scenario, result in results.items():
    print(f" {scenario}: {result}")
print("Alerts sent:", alerts.ALERTS_LOG)