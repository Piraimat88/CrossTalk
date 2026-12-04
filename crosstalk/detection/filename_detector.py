from pathlib import Path

from crosstalk.detection.filename_scorer import FLAG_THRESHOLD, score_filename
from crosstalk.monitoring.events import make_event
from crosstalk.monitoring.logger import log_event


def check_filename(event, threshold=FLAG_THRESHOLD):
    """Return an alert event if the file name looks suspicious, else None."""
    file_name = Path(event["file_path"]).name
    score = score_filename(file_name)
    if score <= threshold:
        return None


    alert = make_event("filename_alert", event["file_path"], event["agent_id"])
    alert["file_name"] = file_name
    alert["score"] = score
    return alert

def handle_event(event, threshold=FLAG_THRESHOLD):
    """Check one event; print and log an alert if the name is flagged."""
    alert = check_filename(event, threshold)
    if alert is not None:
        print(f"ALERT: {alert['file_name']} scored {alert['score']} (agent: {alert['agent_id']})")
        log_event(alert)
