import tempfile
import time
from pathlib import Path

from crosstalk.decoys.canaries import plant_canary
from crosstalk.decoys.registry import load_registry
from crosstalk.detection.canary_detector import check_event
from crosstalk.monitoring.events import make_event

shared = Path(tempfile.gettempdir()) / "canary_shared"
registry_file = Path(tempfile.gettempdir()) / "canary_registry_test.json"

canary = plant_canary(shared, registry_file)
registry = load_registry(registry_file)

#builds a made-up "created" event for the canary path and checks it. 
print("1 planting:", check_event(make_event("created", canary), registry))

#checks an event for a file that isnt a canary, with / joining a folder and a file name.
print("2 normal:", check_event(make_event("modified", shared / "other.txt", "agent_a"), registry))

#pauses for 4 seconds to skip 3 sec grace period
time.sleep(4)

#An event where agent_b modifies the canary. returns the alert dictionary.
print("3 touch:", check_event(make_event("modified", canary, "agent_b"), registry))

