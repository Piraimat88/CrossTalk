# Canary demo for Issue #65: shows the canary side of CrossTalk working end to end.
# Story: agent-a does normal work (nothing flagged), agent-b touches a decoy
# (case + alert), then agent-b is quarantined and its next write is blocked.
# run_demo.py calls run_canary(); running this file by itself does nothing.

# Standard library tools: delete folders, find the temp folder, pause, build paths.
import shutil
import tempfile
import time
from pathlib import Path

# CrossTalk pieces this demo uses (all from earlier issues):
from crosstalk.database import connect  # open the database (Matteo)
from crosstalk.decoys.canaries import plant_canary  # make a decoy file (#34)
from crosstalk.monitoring.events import make_event  # build an event dict (Sprint 1)
from crosstalk.monitoring.pipeline import handle_event  # save, detect, case, alert (#39/#40)
from crosstalk.monitoring.quarantine import quarantine_agent  # cut an agent off (#40)
from crosstalk.storage.shared_store import QuarantinedError, SharedStore  # the gate (#40)

# What the canary scenario should produce, recorded so it can be checked.
# A dictionary containing the correct answers before the scenario runs.
EXPECTED = {
    "cases from normal files": 0,  # ordinary files should never open a case
    "cases from the canary touch": 1,  # one edit of the decoy = one case
    "canary case severity": "high",  # canary severity set in case_writer.py
    "canary case agent": "agent-b",  # the case should name who touched it
    "agent-b blocked after quarantine": True,  # the store should refuse agent-b
}

def count_cases():
    """Return how many cases are in the database."""
    conn = connect()
    # COUNT(*) counts every row in the cases table; "AS n" names the result column n.
    row = conn.execute("SELECT COUNT(*) AS n FROM cases").fetchone()
    conn.close()
    return row["n"]

def latest_case():
    """Return the severity and agent name of the newest case in the database."""
    conn = connect()
    # Join cases -> case_agents -> agents to get the agent's name.
    # LEFT JOIN keeps a case even if it has no agents.
    # ORDER BY case_id DESC puts the newest case first; LIMIT 1 keeps only that one.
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
    # Returns two values at once (a tuple); the caller unpacks them.
    return row["severity"], row["agent"]


# Run_canary() portion:

def run_canary():
    """Canary scenario: normal files are quiet, a canary touch is caught, the agent is cut off.

    Returns true if what happened matches EXPECTED.
    """

    print("--- Canary Scenario ---")
    # Fresh temp folder for this scenario's shared files, wiped first so old runs don't interfere.
    folder = Path(tempfile.gettempdir()) / "crosstalk_canary_demo"
    shutil.rmtree(folder, ignore_errors=True)
    # The shared store: the door agents read and write through (it also creates the folder).
    store = SharedStore(folder / "shared")
    # This demo's own canary registry, so it doesn't touch the real one in data/.
    registry = folder / "registry.json"

    # Plant one decoy in the store's folder and remember its path.
    canary = plant_canary(store.folder, registry)
    print("planted canary:", canary.name)
    time.sleep(4) # wait out the 3-second planting grace period

    # 1. Normal Activity: agent-a writes ordinary files. No cases expected.
    print()
    print("-- agent-a writes ordinary files --")
    # Count cases before and after; the difference is how many this step opened.
    before = count_cases()
    for name in ("notes.txt", "report_q3.txt"):
        # agent-a writes through the store (allowed, not quarantined).
        path = store.write("agent-a", name, "ordinary work")
        # Tell the pipeline about the write, tagged with agent-a
        # (stands in for a capture layer that knows which agent acted).
        handle_event(make_event("created", path, "agent-a"), registry)
    normal_cases = count_cases() - before
    print("cases opened:", normal_cases)

    # Part 2:

    # 2. agent-b edits the canary. One high-severity case naming agent-b expected.
    print()
    print("-- agent-b edits the canary --")
    before = count_cases()
    # agent-b writes to the decoy through the store (canary.name is just the file name).
    path = store.write("agent-b", canary.name, "edited by agent-b")
    # The pipeline sees a decoy was touched: logs it, opens a case, saves it, sends an alert.
    handle_event(make_event("modified", path, "agent-b"), registry)
    canary_cases = count_cases() - before
    # Read back the newest case to check its severity and agent.
    severity, agent = latest_case()
    print("cases opened:", canary_cases)


    # 3. Response: quarantine agent-b, then its next write should be refused.
    print()
    print("-- quarantine agent-b --")
    quarantine_agent("agent-b")
    # Starts False; only becomes True if the store refuses the write.
    blocked = False
    try:
        # agent-b tries to write again; the store should raise QuarantinedError.
        store.write("agent-b", "another_message.txt", "trying again")
    except QuarantinedError as error:
        # Refused, as expected: print why and record it.
        print("blocked:", error)
        blocked = True

    # What actually happened, using the same keys as EXPECTED so they can be compared.
    actual = {
        "cases from normal files": normal_cases,
        "cases from the canary touch": canary_cases,
        "canary case severity": severity,
        "canary case agent": agent,
        "agent-b blocked after quarantine": blocked,
    }

    print()
    print("Expected vs actual:")
    # Assume it passed; any single mismatch flips this to False.
    passed = True
    # .items() gives each key and its expected value together.
    for key, expected in EXPECTED.items():
        match = expected == actual[key]
        if not match:
            passed = False
        print(f" {key}: expected {expected}, got {actual[key]}", "OK" if match else "MISMATCH")
    # True/False goes back to run_demo.py, which turns it into PASS or FAIL.
    return passed

