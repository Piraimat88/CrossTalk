import sqlite3

from crosstalk.decoys.registry import DEFAULT_REGISTRY_PATH, load_registry
from crosstalk.detection.canary_detector import check_event
from crosstalk.detection.filename_detector import check_filename
from crosstalk.detection.records import log_detection
from crosstalk.storage.cases import create_case, save_case

from .alerts import build_alert, send_alert
from .case_writer import write_case_to_db
from .db_writer import write_event_to_db

# What can go wrong when saving: the database is missing, locked or broken (sqlite3.Error),
# Its folder can't be reached (OSError), or a value is rejected (ValueError).
DB_ERRORS = (sqlite3.Error, OSError, ValueError)


def handle_event(event, registry_path=DEFAULT_REGISTRY_PATH):
    """Save one event, run the detectors on it, and open a case for each detection.
    A database error is printed and skipped, so monitoring keeps running.
    The JSON Lines logs are always written, so nothing is lost.
    """

    # 1. Save the event. Keep its old id so a case can point back to it.
    event_ids = []
    try:
        event_ids.append(write_event_to_db(event))
    except DB_ERRORS as error:
        print(f"WARNING: event not saved to the database: {error}")
        print("(event is still in data/logs/events.jsonl)")

    # 2. run the detectors.
    detections = []
    canary = check_event(event, load_registry(registry_path))
    if canary is not None:
        detections.append(canary)
    # Only check names when a file is created so that one new file gives one case, not two.
    if event["event_type"] == "created":
        name = check_filename(event)
        if name is not None:
            detections.append(name)

    # 3. Log each detection, make a case, and save the case.
    for detection in detections:
        log_detection(detection)
        case = create_case(detection)
        save_case(case)
        print(f"CASE {case['case_id']}: {case['title']}")
        db_case_id = None
        try:
            db_case_id = write_case_to_db(case, event_ids)
        except DB_ERRORS as error:
            print(f"WARNING: case {case['case_id']} not saved to the database: {error}")
            print("(the case is still in data/cases/cases.jsonl)")

        # 4. Send an alert for the case (sent even if the database save failed).
        send_alert(build_alert(case, db_case_id))