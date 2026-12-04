

import time

from crosstalk.monitoring import MonitoringEngine

engine = MonitoringEngine()
engine.start()
print(f"Watching {engine.shared_dir}. Press Ctrl+C to stop.")

try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    engine.stop()