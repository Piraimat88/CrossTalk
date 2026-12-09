import tempfile
import time
from pathlib import Path

from crosstalk.decoys.canaries import plant_canary
from crosstalk.detection.canary_detector import handle_event
from crosstalk.monitoring import MonitoringEngine

shared = Path(tempfile.gettempdir()) / "canary_shared"
engine = MonitoringEngine(shared, on_event=handle_event)
engine.start()

canary = plant_canary(shared)
print("planted:", canary)
time.sleep(5)

print("--- normal file ---")
(Path(shared) / "normal.txt").write_text("hello")
time.sleep(2)

print("--- touching the canary ---")
canary.write_text("edited by an agent")
time.sleep(2)

engine.stop()