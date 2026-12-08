from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from crosstalk.decoys.registry import DEFAULT_REGISTRY_PATH, load_registry
from crosstalk.detection.records import log_detection, make_detection

# Window after planting in which events are ignored.
PLANTING_GRACE = timedelta(seconds=3)


def find_canary(file_path, registry):
    """Return the registry record for file_path, or None if it isn't a canary."""
    wanted = str(Path(file_path).resolve())
    for record in registry:
        if record["path"] == wanted:
            return record
    return None


def check_event(event: dict[str, Any],
                 registry: list[dict[str, str]]) -> dict[str, Any] | None:
    """Return a canary alert event if this event touches a canary, else None."""
    record = find_canary(event["file_path"], registry)
    if record is None:
        return None

    event_time = datetime.fromisoformat(event["timestamp"])
    planted_time = datetime.fromisoformat(record["created"])
    if event_time <= planted_time + PLANTING_GRACE:
        return None

    return make_detection(
        "canary",
        record["path"],
        agents=[event.get("agent_id")],
        read_time=event["timestamp"],
        details={"operation": event["event_type"], "planted": record["created"]},
    )


def handle_event(event: dict[str, Any], registry_path: str | Path = DEFAULT_REGISTRY_PATH) -> None:
    """Check one event against the registry; print and log an alert if it fires."""
    registry = load_registry(Path(registry_path))
    alert = check_event(event, registry)
    if alert is not None:
        print(f"ALERT: {alert['agents']} {alert['details']['operation']} {alert['file_path']}")
        log_detection(alert)