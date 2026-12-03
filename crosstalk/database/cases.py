# Matteo Piraino
# 991677520
# CrossTalk cases.
# Opens cases when a detector finds something suspicious, and moves each
# case through review: open -> in_review -> confirmed or dismissed.

import json

from .access_events import _to_utc_text

# The status a case can move to from each status. Confirmed and dismissed
# cases are final. The database enforces the same rule (trg_cases_status_flow).
NEXT_STATUS = {
    "open": {"in_review"},
    "in_review": {"confirmed", "dismissed"},
    "confirmed": set(),
    "dismissed": set(),
}


# Opens a new case and returns its case_id.
#   title        Short summary shown in the case list.
#   severity     'low', 'medium', 'high' or 'critical'.
#   method       The detector that raised it, e.g. 'cross_agent_rw'.
#   score        The detector's confidence, from 0.0 to 1.0.
#   agents       The agents involved, as (agent_id, role) pairs,
#                e.g. [(1, "writer"), (2, "reader")].
#   resource_id  The file the agents used, if known.
#   details      Any extra information from the detector, as a dictionary.
#   event_ids    The access events that triggered the case.
def open_case(conn, title, severity, method, score, agents,
              resource_id=None, details=None, event_ids=()):
    details = dict(details or {})
    if resource_id is not None:
        details["resource_id"] = resource_id
    now = _to_utc_text(None)

    with conn:
        case_id = conn.execute(
            "INSERT INTO cases (title, severity, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (title, severity, now, now),
        ).lastrowid

        detection_id = conn.execute(
            """
            INSERT INTO detections (case_id, method, score, details, detected_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (case_id, method, score, json.dumps(details), now),
        ).lastrowid

        conn.executemany(
            "INSERT OR IGNORE INTO detection_events (detection_id, event_id) VALUES (?, ?)",
            [(detection_id, event_id) for event_id in event_ids],
        )

        conn.executemany(
            "INSERT OR IGNORE INTO case_agents (case_id, agent_id, role) VALUES (?, ?, ?)",
            [(case_id, agent_id, role) for agent_id, role in agents],
        )

    return case_id


# Moves a case to a new status.
# Confirming or dismissing a case also records when it was resolved, who
# resolved it (user_id) and why (resolution).
def set_status(conn, case_id, new_status, user_id=None, resolution=None):
    row = conn.execute("SELECT status FROM cases WHERE case_id = ?", (case_id,)).fetchone()
    if row is None:
        raise ValueError(f"Case {case_id} does not exist")

    current = row["status"]
    if new_status not in NEXT_STATUS.get(current, set()):
        raise ValueError(f"Case {case_id} cannot move from {current} to {new_status}")

    with conn:
        if new_status in ("confirmed", "dismissed"):
            conn.execute(
                """
                UPDATE cases
                SET status = ?, resolved_at = ?, resolved_by = ?, resolution = ?
                WHERE case_id = ?
                """,
                (new_status, _to_utc_text(None), user_id, resolution, case_id),
            )
        else:
            conn.execute(
                "UPDATE cases SET status = ? WHERE case_id = ?", (new_status, case_id)
            )


# Returns one case as a dictionary, with the agents involved and the
# detections behind it, or None if the case does not exist.
def get_case(conn, case_id):
    row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
    if row is None:
        return None

    case = dict(row)
    case["agents"] = [
        dict(agent) for agent in conn.execute(
            """
            SELECT a.agent_id, a.name, ca.role
            FROM case_agents ca
            JOIN agents a ON a.agent_id = ca.agent_id
            WHERE ca.case_id = ?
            ORDER BY a.name, ca.role
            """,
            (case_id,),
        )
    ]
    case["detections"] = []
    for detection in conn.execute(
        "SELECT * FROM detections WHERE case_id = ? ORDER BY detected_at", (case_id,)
    ):
        detection = dict(detection)
        detection["details"] = json.loads(detection["details"]) if detection["details"] else {}
        detection["event_ids"] = [
            link["event_id"] for link in conn.execute(
                "SELECT event_id FROM detection_events WHERE detection_id = ? ORDER BY event_id",
                (detection["detection_id"],),
            )
        ]
        case["detections"].append(detection)
    return case
