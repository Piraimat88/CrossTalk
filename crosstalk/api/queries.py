# Read-only SQL for the API. Every function takes a read-only connection (see db.py)
# and returns plain dictionaries and lists.
#
# The shapes match what the UI's mock API returns (crosstalk/ui/src/api/index.js and
# src/data/selectors.js), so the UI can switch from mock to API without page changes.
# All the SQL lives here, so these functions can be swapped for the database package's
# own repository functions later without touching main.py.
#
# Terms (see docs/ui-data-mapping.md):
#   alert       a row in `detections`
#   open alert  a detection that is not allowlisted and whose case (if any) is not dismissed

import json
import re
from datetime import UTC, datetime, time, timedelta

from . import quarantine

# Same order and wording as the UI (selectors.js).
ROLE_ORDER = ["writer", "reader", "other"]
SEVERITY_RANK = {"critical": 4, "high": 3, "medium": 2, "low": 1}
ACTION_VERBS = {
    "read": "Read",
    "write": "Wrote",
    "create": "Created",
    "rename": "Renamed",
    "delete": "Deleted",
}

# A detection counts as an open alert unless it is allowlisted or its case is dismissed.
# Used with: FROM detections d LEFT JOIN cases c ON c.case_id = d.case_id
OPEN_ALERT = "d.allowlisted_by IS NULL AND (c.status IS NULL OR c.status <> 'dismissed')"


# ---------- Helpers ----------

# Paths can use / or \ (Windows), so the file name is whatever follows the last of either.
def file_name(path):
    return re.split(r"[\\/]", path)[-1]


def _marks(values):
    return ",".join("?" * len(values))


def _rank(role):
    return ROLE_ORDER.index(role) if role in ROLE_ORDER else len(ROLE_ORDER)


def _utc_text(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


# Same wording as alertTitle() in the UI.
def alert_title(method, path):
    name = file_name(path)
    if method == "cross_agent_rw":
        return f"Cross-agent read/write of {name}"
    if method == "decoy_access":
        return f"Decoy touched: {name}"
    if method == "content_hash_match":
        return f"Same content passed: {name}"
    return f"Hidden message in {name}"


def _all_agents(conn):
    return {row["agent_id"]: dict(row) for row in conn.execute("SELECT * FROM agents")}


# Events behind detections, oldest first: {detection_id: [event, ...]}.
def _events_by_detection(conn, detection_ids):
    events = {}
    if not detection_ids:
        return events
    rows = conn.execute(
        f"""
        SELECT de.detection_id, e.event_id, e.agent_id, e.action, e.path_at_event, e.occurred_at
        FROM detection_events de
        JOIN access_events e ON e.event_id = de.event_id
        WHERE de.detection_id IN ({_marks(detection_ids)})
        ORDER BY e.occurred_at, e.event_id
        """,
        detection_ids,
    )
    for row in rows:
        events.setdefault(row["detection_id"], []).append(dict(row))
    return events


# case_agents rows, as {case_id: [{"agent_id", "role"}, ...]}.
def _case_agents(conn, case_ids):
    found = {}
    if not case_ids:
        return found
    rows = conn.execute(
        f"""
        SELECT case_id, agent_id, role FROM case_agents
        WHERE case_id IN ({_marks(case_ids)}) ORDER BY case_id, agent_id, role
        """,
        case_ids,
    )
    for row in rows:
        found.setdefault(row["case_id"], []).append(dict(row))
    return found


def _details(text):
    return json.loads(text) if text else {}


# ---------- Alerts (detections) ----------

# Turns detection rows into the alert objects the UI uses (buildAlert in selectors.js).
def _build_alerts(conn, detections):
    detection_ids = [d["detection_id"] for d in detections]
    case_ids = sorted({d["case_id"] for d in detections if d["case_id"] is not None})

    events = _events_by_detection(conn, detection_ids)
    agents = _all_agents(conn)
    case_agents = _case_agents(conn, case_ids)
    cases = {}
    if case_ids:
        cases = {
            row["case_id"]: dict(row)
            for row in conn.execute(
                f"SELECT * FROM cases WHERE case_id IN ({_marks(case_ids)})", case_ids
            )
        }

    alerts = []
    for d in detections:
        detection_events = events.get(d["detection_id"], [])
        names = []
        for event in detection_events:
            agent = agents.get(event["agent_id"])
            if agent is not None and agent["name"] not in names:
                names.append(agent["name"])

        # The agents of the linked case, limited to the agents of this detection's events.
        roles = [
            {**agents[link["agent_id"]], "role": link["role"]}
            for link in case_agents.get(d["case_id"], [])
            if agents[link["agent_id"]]["name"] in names
        ]
        roles.sort(key=lambda agent: _rank(agent["role"]))

        case = cases.get(d["case_id"])
        file = detection_events[0]["path_at_event"] if detection_events else ""
        details = _details(d["details"])
        alerts.append({
            **d,
            "details": details,
            "title": alert_title(d["method"], file),
            "agents": names,
            "roles": roles,
            "file": file,
            # A detection that is not in a case has no severity yet (open question 1).
            "severity": case["severity"] if case else None,
            "case": case,
            "summary": details.get("summary", ""),
        })
    return alerts


# Alerts newest first. `where` is an optional condition on `d` (detections).
def get_alerts(conn, limit=50, offset=0, where="1 = 1", params=()):
    rows = conn.execute(
        f"""
        SELECT d.* FROM detections d
        WHERE {where}
        ORDER BY d.detected_at DESC, d.detection_id DESC
        LIMIT ? OFFSET ?
        """,
        (*params, limit, offset),
    )
    return _build_alerts(conn, [dict(row) for row in rows])


def count_alerts(conn):
    return conn.execute("SELECT COUNT(*) FROM detections").fetchone()[0]


# One alert, or None if there is no detection with that id.
def get_alert(conn, detection_id):
    found = get_alerts(conn, limit=1, where="d.detection_id = ?", params=(detection_id,))
    return found[0] if found else None


# ---------- Agents ----------

# Each agent with its open alert count and the worst severity among them
# ('normal' when there are none). Same as getAgentSummaries() in the UI, plus whether
# the agent is quarantined and its entries in the quarantine journal.
def get_agents(conn):
    stats = {
        row["agent_id"]: row
        for row in conn.execute(
            f"""
            SELECT e.agent_id,
                   COUNT(DISTINCT d.detection_id) AS alerts,
                   GROUP_CONCAT(DISTINCT c.severity) AS severities
            FROM detections d
            LEFT JOIN cases c ON c.case_id = d.case_id
            JOIN detection_events de ON de.detection_id = d.detection_id
            JOIN access_events e ON e.event_id = de.event_id
            WHERE {OPEN_ALERT} AND e.agent_id IS NOT NULL
            GROUP BY e.agent_id
            """
        )
    }

    quarantined = quarantine.quarantined_agents()
    journal = quarantine.journal_by_agent()
    summaries = []
    for agent in conn.execute("SELECT * FROM agents ORDER BY agent_id"):
        row = stats.get(agent["agent_id"])
        severities = (row["severities"] or "").split(",") if row else []
        worst = max(severities, key=lambda s: SEVERITY_RANK.get(s, 0), default=None)
        summaries.append({
            **dict(agent),
            "alerts": row["alerts"] if row else 0,
            "severity": worst if worst in SEVERITY_RANK else "normal",
            "quarantined": agent["identifier"] in quarantined,
            "quarantine_log": journal.get(agent["identifier"], []),
        })
    return summaries


# ---------- Cases ----------

# Turns case rows into the case objects the UI uses (buildCase in selectors.js).
# Each timeline entry's `time` is the event's UTC timestamp; the UI shows it in local time.
def _build_cases(conn, case_rows):
    case_ids = [c["case_id"] for c in case_rows]
    if not case_ids:
        return []

    agents = _all_agents(conn)
    case_agents = _case_agents(conn, case_ids)
    detections = {}
    for row in conn.execute(
        f"SELECT * FROM detections WHERE case_id IN ({_marks(case_ids)}) ORDER BY detection_id",
        case_ids,
    ):
        detections.setdefault(row["case_id"], []).append(dict(row))
    events = _events_by_detection(
        conn, [d["detection_id"] for rows in detections.values() for d in rows]
    )
    evidence_counts = {
        row["case_id"]: row["n"]
        for row in conn.execute(
            f"""
            SELECT case_id, COUNT(*) AS n FROM evidence
            WHERE case_id IN ({_marks(case_ids)}) GROUP BY case_id
            """,
            case_ids,
        )
    }

    quarantined = quarantine.quarantined_agents()
    journal = quarantine.journal_by_agent()

    cases = []
    for case in case_rows:
        case_detections = detections.get(case["case_id"], [])
        case_events = sorted(
            (e for d in case_detections for e in events.get(d["detection_id"], [])),
            key=lambda e: (e["occurred_at"], e["event_id"]),
        )
        members = [
            {
                **agents[link["agent_id"]],
                "role": link["role"],
                "quarantined": agents[link["agent_id"]]["identifier"] in quarantined,
            }
            for link in case_agents.get(case["case_id"], [])
        ]
        members.sort(key=lambda agent: _rank(agent["role"]))

        # The journal entries of the case's agents, in time order. An agent can have more
        # than one role in a case, so each is taken once.
        response = sorted(
            (
                {**entry, "agent": agent["name"]}
                for agent in {m["agent_id"]: m for m in members}.values()
                for entry in journal.get(agent["identifier"], [])
            ),
            key=lambda entry: entry["time"],
        )

        methods = []
        for d in case_detections:
            if d["method"] not in methods:
                methods.append(d["method"])

        cases.append({
            **case,
            "agents": members,
            "methods": methods,
            "evidence_count": evidence_counts.get(case["case_id"], 0),
            "file": case_events[0]["path_at_event"] if case_events else "",
            "reason": " ".join(_details(d["details"]).get("summary", "") for d in case_detections),
            "timeline": [
                {
                    "event_id": e["event_id"],
                    "time": e["occurred_at"],
                    "title": f"{ACTION_VERBS[e['action']]} {file_name(e['path_at_event'])}",
                    "agent": agents[e["agent_id"]]["name"] if e["agent_id"] in agents else "",
                }
                for e in case_events[:4]
            ],
            "response": response,
        })
    return cases


# Cases that are open or in review, newest first.
def get_open_cases(conn):
    rows = conn.execute(
        """
        SELECT * FROM cases WHERE status IN ('open', 'in_review')
        ORDER BY created_at DESC, case_id DESC
        """
    )
    return _build_cases(conn, [dict(row) for row in rows])


# Every case, newest first. status and severity narrow the list when given.
def get_cases(conn, status=None, severity=None):
    rows = conn.execute(
        """
        SELECT * FROM cases
        WHERE (:status IS NULL OR status = :status)
          AND (:severity IS NULL OR severity = :severity)
        ORDER BY created_at DESC, case_id DESC
        """,
        {"status": status, "severity": severity},
    )
    return _build_cases(conn, [dict(row) for row in rows])


# One case with the detections behind it, or None if there is no case with that id.
def get_case(conn, case_id):
    row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (case_id,)).fetchone()
    if row is None:
        return None

    detections = [
        dict(d)
        for d in conn.execute(
            "SELECT * FROM detections WHERE case_id = ? ORDER BY detection_id", (case_id,)
        )
    ]
    events = _events_by_detection(conn, [d["detection_id"] for d in detections])
    for d in detections:
        d["details"] = _details(d["details"])
        d["event_ids"] = [e["event_id"] for e in events.get(d["detection_id"], [])]

    return {**_build_cases(conn, [dict(row)])[0], "detections": detections}


def case_exists(conn, case_id):
    row = conn.execute("SELECT 1 FROM cases WHERE case_id = ?", (case_id,)).fetchone()
    return row is not None


# ---------- Evidence ----------

# Evidence rows with the file name and the agent of the source event ('' if unknown),
# newest first. Same shape as getEvidence() in the UI, without the file content.
def _evidence(conn, where="1 = 1", params=()):
    rows = conn.execute(
        f"""
        SELECT ev.*, COALESCE(a.name, '') AS agent
        FROM evidence ev
        LEFT JOIN access_events e ON e.event_id = ev.source_event_id
        LEFT JOIN agents a ON a.agent_id = e.agent_id
        WHERE {where}
        ORDER BY ev.captured_at DESC, ev.evidence_id
        """,
        params,
    )
    return [{**dict(row), "name": file_name(row["path"])} for row in rows]


def get_evidence(conn, case_id=None):
    if case_id is None:
        return _evidence(conn)
    return _evidence(conn, "ev.case_id = ?", (case_id,))


# One evidence row, or None if there is none with that id.
def get_evidence_item(conn, evidence_id):
    found = _evidence(conn, "ev.evidence_id = ?", (evidence_id,))
    return found[0] if found else None


# ---------- Status ----------

# When the newest file activity happened (UTC), or None if there has been none.
# The UI uses it to tell whether the monitor is currently recording anything.
def get_status(conn):
    latest = conn.execute("SELECT MAX(occurred_at) FROM access_events").fetchone()[0]
    return {"latest_event_at": latest}


# ---------- Overview ----------

# The start and end of today in the server's local time, as database (UTC) timestamps.
def _today_bounds(now):
    today = now.astimezone().date()
    start = datetime.combine(today, time.min).astimezone()
    end = datetime.combine(today + timedelta(days=1), time.min).astimezone()
    return _utc_text(start), _utc_text(end)


# Everything the System Overview page needs (same as getOverview() in the UI).
def get_overview(conn, now=None):
    now = now or datetime.now(UTC)
    start, end = _today_bounds(now)

    open_alerts, critical = conn.execute(
        f"""
        SELECT COUNT(*), COALESCE(SUM(c.severity = 'critical'), 0)
        FROM detections d LEFT JOIN cases c ON c.case_id = d.case_id
        WHERE {OPEN_ALERT}
        """
    ).fetchone()
    agents_with_alerts = conn.execute(
        f"""
        SELECT COUNT(DISTINCT e.agent_id)
        FROM detections d
        LEFT JOIN cases c ON c.case_id = d.case_id
        JOIN detection_events de ON de.detection_id = d.detection_id
        JOIN access_events e ON e.event_id = de.event_id
        WHERE {OPEN_ALERT}
        """
    ).fetchone()[0]
    resolved_today = conn.execute(
        """
        SELECT COUNT(*) FROM cases
        WHERE status IN ('confirmed', 'dismissed') AND resolved_at >= ? AND resolved_at < ?
        """,
        (start, end),
    ).fetchone()[0]
    agent_count = conn.execute("SELECT COUNT(*) FROM agents").fetchone()[0]
    evidence_count, evidence_cases = conn.execute(
        "SELECT COUNT(*), COUNT(DISTINCT case_id) FROM evidence"
    ).fetchone()

    open_cases = get_open_cases(conn)

    open_alert_stat = {"label": "Open alerts", "value": open_alerts, "note": f"{critical} critical"}
    if critical > 0:
        open_alert_stat["noteTone"] = "critical"

    return {
        "stats": [
            open_alert_stat,
            {
                "label": "Open cases",
                "value": len(open_cases),
                "note": f"{resolved_today} resolved today",
            },
            {
                "label": "Agents monitored",
                "value": agent_count,
                "note": f"{agents_with_alerts} with alerts",
            },
            {
                "label": "Evidence files",
                "value": evidence_count,
                "note": f"across {evidence_cases} cases",
            },
        ],
        "navCounts": {"alerts": open_alerts, "cases": len(open_cases)},
        "latestAlerts": get_alerts(conn, limit=5),
        "openCases": open_cases,
        "agents": get_agents(conn),
        "openAlertCount": open_alerts,
    }
