from crosstalk.database import connect, open_case

# Ash's case types, translated to the detection methods the database allows.
# Essentially acts as a bridge between the detection system and the database.
METHODS = {
    "provenance": "cross_agent_rw",
    "canary": "decoy_access",
    "filename": "message_filename",
}

# Ash's case severities, translated to the detection severities the database allows.
SEVERITIES ={
    "provenance": "critical",
    "canary": "high",
    "filename": "medium",
}


def find_agent_id(conn, name):
    """Return the database agent_id for the given agent name, or None if not found."""
    row = conn.execute("SELECT agent_id FROM agents WHERE identifier = ?", (name,)).fetchone()
    if row is None:
        return None
    return row["agent_id"]

def write_case_to_db(case, event_ids=()):
    """Save one case from create_case() to the database and returns it's database case_id."""
    conn = connect()
    try:
        agents = []
        not_in_db = []
        for agent in case["agents"]:
            agent_id = find_agent_id(conn, agent["id"])
            if agent_id is None:
                not_in_db.append(agent["id"])
            else:
                agents.append((agent_id, agent["role"]))

        # Each line takes a value from Ash's case and gives it a name that the database understands. 
        # The details dictionary is stored in the database as a JSON blob.
        details = {
            "summary": case["title"],
            "file": case["file_path"],
            "evidence_path": case["evidence_path"],
            "file_case_id": case["case_id"],
            "agents_not_in_db": not_in_db,
        }

        # Calls the function from cases.py, and passes the necessary values to create a new case in the database.
        # The function returns the database case_id of the newly created case.

        return open_case(
            conn,
            title=case["title"],
            severity=SEVERITIES[case["type"]],
            method=METHODS[case["type"]],
            score=case["score"],
            agents=agents,
            details=details,
            event_ids=event_ids,
        )

    finally:
        conn.close()