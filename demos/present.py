# The whole presentation from one terminal. Run from the repo root, with the venv active:
#     python -m demos.present
#
# It resets the demo data, starts the API and the UI, opens the browser, waits for Enter, runs
# the live demo (demos/live_demo.py) in this terminal, and keeps the servers up until Ctrl+C.
#
#     --pause N      seconds between demo steps (default 4)
#     --no-browser   don't open the browser
#     --no-reset     start the servers on the data that is already there
#     --seed         fallback: load the made-up seed_demo data instead of running the live demo

import argparse
import importlib.util
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

# Only the standard library is imported here, so the checks below can explain a wrong or
# incomplete setup before anything from the project (and its packages) is loaded.
ROOT = Path(__file__).resolve().parent.parent
UI_DIR = ROOT / "crosstalk" / "ui"
LOG_DIR = ROOT / "data" / "logs"  # gitignored
API_LOG = LOG_DIR / "present_api.log"
UI_LOG = LOG_DIR / "present_ui.log"

API_PORT = 8000
UI_PORT = 5173
API_URL = f"http://localhost:{API_PORT}/api/status"
UI_URL = f"http://localhost:{UI_PORT}"
START_TIMEOUT = 60  # seconds
WINDOWS = os.name == "nt"


class StartError(Exception):
    """A server did not start, or stopped while it was needed."""


# ---------- Checks ----------

def npm_command():
    return shutil.which("npm.cmd" if WINDOWS else "npm")


def check_setup():
    """Exit with the command that fixes it if something is missing."""
    if Path.cwd().resolve() != ROOT:
        sys.exit(f'Run this from the repo root:\n    cd "{ROOT}"')
    if sys.prefix == sys.base_prefix:
        activate = r".venv\Scripts\Activate.ps1" if WINDOWS else "source .venv/bin/activate"
        sys.exit(f"The virtual environment is not active. Run:\n    {activate}")
    if any(importlib.util.find_spec(name) is None for name in ("fastapi", "uvicorn", "watchdog")):
        sys.exit("Python packages are missing. Run:\n    python -m pip install -r requirements-dev.txt")
    if npm_command() is None:
        sys.exit("npm was not found. Install Node.js from https://nodejs.org, then open a new terminal.")
    if not (UI_DIR / "node_modules").is_dir():
        sys.exit("The UI packages are not installed. Run:\n    npm install --prefix crosstalk/ui")


def port_busy(port):
    """True if something is listening on the port (on IPv4 or IPv6)."""
    try:
        with socket.create_connection(("localhost", port), timeout=1):
            return True
    except OSError:
        return False


def check_ports():
    busy = [f"{name} (port {port})" for name, port in (("API", API_PORT), ("UI", UI_PORT)) if port_busy(port)]
    if busy:
        sys.exit(f"Another {' and '.join(busy)} is already running, close it first.")


# ---------- Servers ----------

def start(name, command, cwd, log):
    """Start a server in its own process group, with all its output going to a log file."""
    # Its own group: Ctrl+C reaches only this script, which then stops the servers itself.
    group = (
        {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        if WINDOWS
        else {"start_new_session": True}
    )
    with log.open("wb") as output:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            stdin=subprocess.DEVNULL,  # so the server never swallows the Enter key
            stdout=output,
            stderr=subprocess.STDOUT,
            **group,
        )
    return {"name": name, "process": process, "log": log}


def check_alive(servers):
    for server in servers:
        if server["process"].poll() is not None:
            raise StartError(f"The {server['name']} stopped unexpectedly. See the log: {server['log']}")


def answers(url):
    # No proxy: these are local addresses.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url, timeout=2) as response:
            return response.status == 200
    except OSError:  # not listening yet, or an error status
        return False


def wait_until_ready(servers):
    waiting = {"API": API_URL, "UI": UI_URL}
    deadline = time.monotonic() + START_TIMEOUT
    while waiting:
        check_alive(servers)
        for name, url in list(waiting.items()):
            if answers(url):
                print(f"  {name} is up: {url}")
                del waiting[name]
        if waiting and time.monotonic() > deadline:
            problems = [f"The {s['name']} did not answer. See the log: {s['log']}"
                        for s in servers if s["name"] in waiting]
            raise StartError(f"Not ready after {START_TIMEOUT} seconds.\n" + "\n".join(problems))
        if waiting:
            time.sleep(0.5)


def wait_for_enter(prompt, servers):
    """Wait for Enter while still reacting to Ctrl+C and to a server that stops."""
    # A plain input() on Windows can hold back Ctrl+C until the line is finished, so the
    # keyboard is read on a side thread and this one stays free.
    print(prompt, end="", flush=True)
    typed = []
    reader = threading.Thread(
        target=lambda: typed.append(os.read(sys.stdin.fileno(), 1024)), daemon=True
    )
    reader.start()
    while reader.is_alive():
        check_alive(servers)
        time.sleep(0.2)
    if not typed or not typed[0]:  # input closed: on Windows Ctrl+C can look like this
        raise KeyboardInterrupt
    check_alive(servers)


def stop(server):
    """Stop a server and every process it started (npm starts node, which runs Vite)."""
    process = server["process"]
    if WINDOWS:
        # /T takes the whole process tree, /F because console apps ignore a polite request.
        taskkill = ["taskkill", "/T", "/F", "/PID", str(process.pid)]
        subprocess.run(taskkill, capture_output=True, check=False)
    else:
        # The group is signalled even if its first process already exited, so no child is left.
        try:
            os.killpg(process.pid, signal.SIGTERM)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                process.poll()  # collect the exit status, so the group can disappear
                os.killpg(process.pid, 0)  # raises once nothing is left
                time.sleep(0.1)
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()


def stop_all(servers):
    if not servers:
        return
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # a second Ctrl+C must not interrupt the cleanup
    print("Stopping the API and the UI ...")
    for server in servers:
        stop(server)
    deadline = time.monotonic() + 5
    while (port_busy(API_PORT) or port_busy(UI_PORT)) and time.monotonic() < deadline:
        time.sleep(0.2)
    left = [str(port) for port in (API_PORT, UI_PORT) if port_busy(port)]
    print(f"WARNING: port {', '.join(left)} is still in use." if left else "Stopped. Ports 8000 and 5173 are free.")


def interrupt(signum, frame):
    raise KeyboardInterrupt


# ---------- Main ----------

def main():
    parser = argparse.ArgumentParser(description="Start the whole CrossTalk presentation")
    parser.add_argument("--pause", type=float, default=4.0, help="seconds between demo steps (default 4)")
    parser.add_argument("--no-browser", action="store_true", help="don't open the browser")
    parser.add_argument("--no-reset", action="store_true", help="keep the existing data")
    parser.add_argument("--seed", action="store_true", help="load seed data instead of running the live demo")
    args = parser.parse_args()

    check_setup()
    check_ports()

    from crosstalk.database import init_db
    from demos import live_demo

    live_demo.point_modules_at_real_paths()
    # The reset has to happen before the API starts, while nothing holds the database open.
    if args.no_reset:
        init_db()  # the API needs a database file; existing data is left alone
    else:
        live_demo.reset()
    if args.seed:
        print("Loading the seed data ...")
        subprocess.run([sys.executable, "-m", "crosstalk.database.seed_demo"], cwd=ROOT, check=True)

    # Closing the terminal or a "kill" should clean up the same way Ctrl+C does.
    for name in ("SIGTERM", "SIGHUP", "SIGBREAK"):
        if hasattr(signal, name):
            signal.signal(getattr(signal, name), interrupt)

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    servers = []
    try:
        print("Starting the API and the UI ...")
        api = [sys.executable, "-m", "uvicorn", "crosstalk.api.main:app", "--port", str(API_PORT)]
        servers.append(start("API", api, ROOT, API_LOG))
        # --strictPort: fail instead of quietly moving to another port the API would not accept.
        ui = [npm_command(), "run", "dev", "--", "--port", str(UI_PORT), "--strictPort"]
        servers.append(start("UI", ui, UI_DIR, UI_LOG))
        wait_until_ready(servers)

        if not args.no_browser:
            webbrowser.open(UI_URL)

        if args.seed:
            print(f"\nDashboard ready with seed data: {UI_URL}")
            print("Press Ctrl+C to stop everything.")
        else:
            wait_for_enter("\nDashboard ready. Press Enter to start the live demo.", servers)
            passed = live_demo.run_demo(args.pause)
            print("\nDemo finished." if passed else "\nDemo finished, but a check FAILED (see above).", end=" ")
            print("Press Ctrl+C to stop everything.", flush=True)

        while True:
            check_alive(servers)
            time.sleep(0.5)
    except KeyboardInterrupt:
        print()
        return 0
    except StartError as error:
        print(error)
        return 1
    finally:
        stop_all(servers)


if __name__ == "__main__":
    sys.exit(main())
