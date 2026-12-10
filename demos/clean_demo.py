"""Reset everything the demos create, so the next run starts fresh.

Run from anywhere inside the repo: python3 demos.clean_demo.py
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

# Work from the repo root, so the relative paths below always point to the right place.
repo_root = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], text=True).strip()
os.chdir(repo_root)

# Old versions of the try scripts used /tmp; current ones use the system temp folder.
temp_dirs = {tempfile.gettempdir(), "/tmp"}

for temp_dir in temp_dirs:
    # Temp folders the demos write into.
    for folder in ("canary_shared", "filename_demo"):
        shutil.rmtree(Path(temp_dir) / folder, ignore_errors=True)
    # Separate registry used by try_canary.py.
    (Path(temp_dir) / "canary_registry_test.json").unlink(missing_ok=True)

# Repo files the demos create.
for file in ("data/canary_registry.json", "data/logs/events.jsonl", "shared_storage/demo.txt"):
    Path(file).unlink(missing_ok=True)

print("clean, ready for demo")
