from pathlib import Path
from typing import Any

from crosstalk.detection.filename_scorer import FLAG_THRESHOLD, score_filename
from crosstalk.detection.records import log_detection, make_detection


def check_filename(event: dict[str, Any], threshold: int=FLAG_THRESHOLD) -> dict[str, Any] | None:
    """Return a detection if the file name looks suspicious, else None."""
    file_name = Path(event["file_path"]).name
    score = score_filename(file_name)
    if score <= threshold:
        return None


    return make_detection(
        "filename",
        event['file_path'],
        agents=[event.get("agent_id")],
        read_time=event["timestamp"],
        details={"file_name": file_name, "score": score},
    )

def handle_event(event, threshold=FLAG_THRESHOLD):
    """Check one event; print and log an alert if the name is flagged."""
    alert = check_filename(event, threshold)
    if alert is not None:
        details = alert["details"]
        print(f"ALERT: {details['file_name']} scored {details['score']} (agents: {alert['agents']})")
        log_detection(alert)
