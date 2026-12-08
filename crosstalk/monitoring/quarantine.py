import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

#imports Matteo's database function to open the database.
from crosstalk.database import connect

# The list of quarantined agents, and the log of every quarantine action.
QUARANTINE_FILE = Path("data/quarantine.json")
QUARANTINE_LOG = Path("data/logs/quarantine.jsonl")

def load_quarantined():
    """Return the list of quarantined agent IDs (empty if there are none.)"""
    if not QUARANTINE_FILE.exists():
        return []
    return json.loads(QUARANTINE_FILE.read_text(encoding="utf-8"))

def is_quarantined(agent_id):
    """Return True if agent is quarantined."""
    return agent_id in load_quarantined()

def log_quarantine_action(action, agent_id, details=None):
    """Add one line to the quarantine log, e.g. a quarantine or a blocked write."""
    record = {
        "timestamp": datetime.now(UTC).isoformat(),
        "action": action,
        "agent_id": agent_id,
        "details": details or {},
    }
    QUARANTINE_LOG.parent.mkdir(parents=True, exist_ok=True)
    with QUARANTINE_LOG.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record) + "\n")

def mark_inactive(agent_id):
    """Set the agent's status to 'inactive' in the database (What the dashboard shows) once the agent is quarantined."""
    conn = connect()
    try:
        with conn:
            conn.execute("UPDATE agents SET status = 'inactive' WHERE identifier = ?", (agent_id,))
    finally:
        conn.close()

def quarantine_agent(agent_id):
    """Cut off from the shared store, log it, and mark it inactive in the database."""
    quarantined = load_quarantined()    #1. adds the agent to the quarantine list (if not already on it)
    if agent_id not in quarantined:
        quarantined.append(agent_id)
        QUARANTINE_FILE.parent.mkdir(parents=True, exist_ok=True) 
        QUARANTINE_FILE.write_text(json.dumps(quarantined, indent=2), encoding="utf-8")
    log_quarantine_action("quarantine", agent_id) # 2. Logs the action
    print(f"QUARANTINED: {agent_id}") # 3. Prints the action


    # Show it on the dashboard. If the database is down, the quarantine still holds.
    try:
        mark_inactive(agent_id)     # 4. Marks the agent inactive in the database.
    except (sqlite3.Error, OSError) as error:
        print(f"WARNING: {agent_id} not marked inactive in the database: {error}")

