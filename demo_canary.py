import shutil
import tempfile
import time
from pathlib import Path

from crosstalk.database import connect
from crosstalk.decoys.canaries import plant_canary
from crosstalk.monitoring.events import make_event
from crosstalk.monitoring.pipeline import handle_event
from crosstalk.monitoring.quarantine import quarantine_agent
from crosstalk.storage.shared_store import QuarantinedError, SharedStore

# What the canary scenario should produce, recorded so it can be checked.
# A dictionary containing the correct answers before the scenario runs.
EXPECTED = {
    "cases from normal files": 0,
    "cases from the canary touch": 1,
    "canary case severity": "high",
    "canary case agent": "agent-b",
    "agent-b blocked after quarantine": True,
}

def count_cases():
    """Return how many cases are in the database."""
    conn = connect()
    row = conn.execute("SELECT COUNT(*) AS n FROM cases").fetchone()
    conn.close()
    return row["n"]

def latest_case():
    """Return the severity and agent name of the newest case in the database."""
    conn = connect()
    row = conn.execute(
        """
        SELECT c.severity, a.name AS agent
        FROM cases c
        LEFT JOIN case_agents ca ON ca.case_id = c.case_id
        LEFT JOIN agents a ON a.agent_id = ca.agent_id
        ORDER BY c.case_id DESC
        LIMIT 1
        """
    ).fetchone()
    conn.close()
    return row["severity"], row["agent"]


# Run_canary() portion:

def run_canary():
    """Canary scenario: normal files are quiet, a canary touch is caught, the agent is cut off.

    Returns true if what happened matches EXPECTED.
    """

    print("--- Canary Scenario ---")
    folder = Path(tempfile.gettempdir()) / "crosstalk_canary_demo"
    shutil.rmtree(folder, ignore_errors=True)
    store = SharedStore(folder / "shared")
    registry = folder / "registry.json"

    canary = plant_canary(store.folder, registry)
    print("planted canary:", canary.name)
    time.sleep(4) # wait out the 3-second planting grace period

    # 1. Normal Activity: agent-a writes ordinary files. No cases expected.
    print()
    print("-- agent-a writes ordinary files --")
    before = count_cases()
    for name in ("notes.txt", "report_q3.txt"):
        path = store.write("agent-a", name, "ordinary work")
        handle_event(make_event("created", path, "agent-a"), registry)
    normal_cases = count_cases() - before
    print("cases opened:", normal_cases)

    # Part 2:

    # 2. agent-b edits the canary. One high-severity case naming agent-b expected.
    print()
    print("-- agent-b edits the canary --")
    before = count_cases()
    path = store.write("agent-b", canary.name, "edited by agent-b")
    handle_event(make_event("modified", path, "agent-b"), registry)
    canary_cases = count_cases() - before
    severity, agent = latest_case()
    print("cases opened:", canary_cases)


    # 3. Response: quarantine agent-b, then its next write should be refused.
    print()
    print("-- quarantine agent-b --")
    quarantine_agent("agent-b")
    blocked = False
    try:
        store.write("agent-b", "another_message.txt", "trying again")
    except QuarantinedError as error:
        print("blocked:", error)
        blocked = True

    actual = {
        "cases from normal files": normal_cases,
        "cases from the canary touch": canary_cases,
        "canary case severity": severity,
        "canary case agent": agent,
        "agent-b blocked after quarantine": blocked,
    }

    print()
    print("Expected vs actual:")
    passed = True
    for key, expected in EXPECTED.items():
        match = expected == actual[key]
        if not match:
            passed = False
        print(f" {key}: expected {expected}, got {actual[key]}", "OK" if match else "MISMATCH")
    return passed

