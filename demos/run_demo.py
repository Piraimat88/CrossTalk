# The one command that runs the whole CrossTalk demo (Issue #65).
# Run from the repo root: python3 demos.run_demo.py
# Sets up a throwaway database and folders once, runs each scenario, then prints a summary.

# Standard library tools: environment settings, deleting folders, the temp folder, paths.
import os
import shutil
import tempfile
from pathlib import Path

from crosstalk.database import init_db  # creates the database tables
from crosstalk.monitoring import alerts, quarantine  # whole modules, so their paths can be changed
from crosstalk.storage import cases  # Ash's cases module, same reason
from demos.demo_canary import run_canary  # my canary scenario (demos/demo_canary.py)

# Ash's collusion scenario lives in demos/demo_collusion.py
from demos.demo_collusion import run_collusion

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