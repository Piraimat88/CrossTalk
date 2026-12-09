from crosstalk.database import connect, record_event


def write_event_to_db(event):
    conn = connect()
    try:
        return record_event(conn, event)
    finally:
        conn.close()