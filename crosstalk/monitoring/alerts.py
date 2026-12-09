import json
from pathlib import Path

# The local alert queue the dashboard can pick up (its API only reads for now).
ALERTS_LOG = Path("data/logs/alerts.jsonl")

def build_alert(case, db_case_id=None):
    """Build the alert payload for a case: case ID, type, agents, file and time."""
    agents = []
    for agent in case["agents"]:
        agents.append({"id": agent["id"], "role": agent["role"]})
    return {
        "case_id": db_case_id,  # the database case_id (None if it couldn't be saved)
        "file_case_id": case["case_id"],  # the number in cases.jsonl
        "type": case["type"],
        "title": case["title"],
        "agents": agents,
        "file": case["file_path"],
        "time": case["created_at"],
    }


def send_alert(alert):
    """Send an alert: for now, add it to the local alert queue and print it."""
    ALERTS_LOG.parent.mkdir(parents=True, exist_ok=True) # Makes sure the folder exists, if not creates it.
    with ALERTS_LOG.open("a", encoding="utf-8") as file: # Opens the file
        file.write(json.dumps(alert) + "\n") # Writes the alert. \n means one json object per line.
    names = []
    for agent in alert["agents"]:
        names.append(f"{agent['id']} ({agent['role']})") # adds a agent by id and role to the list.
    print(f"ALERT: {alert['title']} | agents: {', '.join(names) or 'unknown'}") #once done, prints said list.

