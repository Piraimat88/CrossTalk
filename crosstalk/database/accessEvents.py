# Matteo Piraino
# 991677520
# CrossTalk access events.
# Saves the file activity reported by the monitoring engine into the
# access_events table, creating the agent and resource rows when needed.
#
# Events use the same dictionary the monitor already builds with
# make_event() in crosstalk/monitoring/events.py:
#   {"timestamp": "...", "event_type": "created", "file_path": "...", "agent_id": "..."}
# These optional keys can also be added:
#   old_path, content_hash, size_bytes, attribution

import hashlib
from datetime import UTC, datetime
from pathlib import Path

# The monitor's event names, translated to the actions the database allows.
ACTIONS = {
    "created": "create",
    "modified": "write",
    "deleted": "delete",
    "moved": "rename",
    "opened": "read",
    "accessed": "read",
    "create": "create",
    "write": "write",
    "delete": "delete",
    "rename": "rename",
    "read": "read",
}


# Saves one event and returns its new event_id.
def record_event(conn, event):
    with conn:
        return _save_event(conn, event)


# Saves many events in a single transaction and returns their event_ids.
# Much faster than saving them one by one when lots of activity arrives at
# once, and if any event is invalid none of the batch is saved.
def record_events(conn, events):
    with conn:
        return [_save_event(conn, event) for event in events]


# Returns the SHA-256 hash and size of a file, or (None, None) if the file
# can no longer be read (for example because it was already deleted).
# The file is only read, never changed.
def file_fingerprint(path):
    try:
        data = Path(path).read_bytes()
    except OSError:
        return None, None
    return hashlib.sha256(data).hexdigest(), len(data)


# Returns the full, absolute form of a path, e.g. C:\...\shared_storage\note.txt.
# Every table stores paths this way (the same as the decoy registry), so the
# same file always matches no matter how its path was written.
def full_path(path):
    return str(Path(path).resolve())


# Does the work for record_event() and record_events(). It does not commit,
# so the caller decides whether this is one event or part of a batch.
def _save_event(conn, event):
    action = ACTIONS.get(event["event_type"])
    if action is None:
        raise ValueError(f"Unknown event type: {event['event_type']!r}")

    path = full_path(event["file_path"])
    old_path = full_path(event["old_path"]) if event.get("old_path") else None
    occurred_at = _to_utc_text(event.get("timestamp"))

    # Events from an unidentified agent are kept, marked as 'unknown'.
    agent_id = _get_or_create_agent(conn, event.get("agent_id"), occurred_at)
    if agent_id is None:
        attribution = "unknown"
    else:
        attribution = event.get("attribution", "known")

    resource_id = _find_resource(conn, path, action, old_path, agent_id, occurred_at)

    cursor = conn.execute(
        """
        INSERT INTO access_events
            (agent_id, resource_id, action, path_at_event, old_path,
             content_hash, size_bytes, attribution, occurred_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (agent_id, resource_id, action, path, old_path,
         event.get("content_hash"), event.get("size_bytes"), attribution, occurred_at),
    )

    # A deleted file keeps its row, marked with the time it was deleted.
    if action == "delete":
        conn.execute(
            "UPDATE shared_resources SET deleted_at = ? WHERE resource_id = ?",
            (occurred_at, resource_id),
        )

    return cursor.lastrowid


# Returns the agent_id for an agent identifier, adding the agent the first
# time it is seen and updating last_seen_at every time after that.
# Returns None when the agent is unknown.
def _get_or_create_agent(conn, identifier, seen_at):
    if not identifier:
        return None

    row = conn.execute(
        "SELECT agent_id FROM agents WHERE identifier = ?", (identifier,)
    ).fetchone()

    if row is None:
        cursor = conn.execute(
            "INSERT INTO agents (name, identifier, first_seen_at, last_seen_at) VALUES (?, ?, ?, ?)",
            (identifier, identifier, seen_at, seen_at),
        )
        return cursor.lastrowid

    conn.execute(
        "UPDATE agents SET last_seen_at = ? WHERE agent_id = ?", (seen_at, row["agent_id"])
    )
    return row["agent_id"]


# Returns the resource_id of the file an event is about.
# For a rename, the existing file row is moved to its new path so all of its
# history stays together. Otherwise the file still in place at that path is
# used, or a new row is added if CrossTalk has not seen the file before.
def _find_resource(conn, path, action, old_path, agent_id, occurred_at):
    if action == "rename":
        moved = _live_resource(conn, old_path)
        if moved is not None:
            # If the rename replaces a file already at the new path, that
            # file counts as deleted.
            conn.execute(
                "UPDATE shared_resources SET deleted_at = ? WHERE path = ? AND deleted_at IS NULL",
                (occurred_at, path),
            )
            conn.execute(
                "UPDATE shared_resources SET path = ? WHERE resource_id = ?", (path, moved)
            )
            return moved

    existing = _live_resource(conn, path)
    if existing is not None:
        return existing

    cursor = conn.execute(
        "INSERT INTO shared_resources (path, created_by, created_at) VALUES (?, ?, ?)",
        (path, agent_id if action == "create" else None, occurred_at),
    )
    return cursor.lastrowid


# Returns the resource_id of the file currently at a path, or None.
def _live_resource(conn, path):
    row = conn.execute(
        "SELECT resource_id FROM shared_resources WHERE path = ? AND deleted_at IS NULL",
        (path,),
    ).fetchone()
    return None if row is None else row["resource_id"]


# Converts a timestamp to the format used everywhere in the database,
# e.g. 2026-12-02T14:03:22.123Z, so events sort correctly by time.
# Uses the current time if no timestamp is given. Also used by cases.py.
def _to_utc_text(timestamp):
    if timestamp is None:
        moment = datetime.now(UTC)
    elif isinstance(timestamp, datetime):
        moment = timestamp
    else:
        moment = datetime.fromisoformat(timestamp)

    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)

    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
