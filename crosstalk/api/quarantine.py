# Reads the quarantine list and journal for the API. Both are only read, never changed:
# crosstalk/monitoring/quarantine.py is what writes them.

import json

from crosstalk.database.db import PROJECT_ROOT

# Absolute, so the API reads the same files wherever it is started from.
QUARANTINE_FILE = PROJECT_ROOT / "data" / "quarantine.json"
QUARANTINE_LOG = PROJECT_ROOT / "data" / "logs" / "quarantine.jsonl"

ACTIONS = ("quarantine", "blocked")


# The identifiers of the quarantined agents. This list is what the shared store checks.
# Empty if the file is missing or cannot be read (for example, while it is being written).
def quarantined_agents():
    try:
        found = json.loads(QUARANTINE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    if not isinstance(found, list):
        return set()
    return {item for item in found if isinstance(item, str)}


# One line of the journal as an entry for the UI, or None if the line is not one.
def _entry(line):
    try:
        record = json.loads(line)
        details = record.get("details") or {}
        entry = {
            "time": record["timestamp"],
            "action": record["action"],
            "agent": record["agent_id"],
            # Only a blocked entry has these two.
            "operation": details.get("operation"),
            "file": details.get("file"),
        }
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    text = (entry["time"], entry["agent"])
    if entry["action"] not in ACTIONS or not all(isinstance(value, str) for value in text):
        return None
    return entry


# The journal, oldest first: {agent identifier: [entry, ...]}. Lines that cannot be
# understood (for example, one still being written) are left out.
def journal_by_agent():
    try:
        lines = QUARANTINE_LOG.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return {}
    entries = sorted(filter(None, map(_entry, lines)), key=lambda e: e["time"])
    found = {}
    for entry in entries:
        found.setdefault(entry["agent"], []).append(entry)
    return found
