# Matteo Piraino
# 991677520
# CrossTalk report log.
# Creates a text report with the date and time filled in automatically,
# asks for the report text, and saves it as Log(YYYY-MM-DD)(HH-MM-SS).txt.
#
# A person runs it from the command line:
#     python -m crosstalk.database.report_log
# A bot calls it from Python instead:
#     from crosstalk.database.report_log import write_report
#     write_report("Agent B read a shared file.")

from datetime import datetime
from pathlib import Path

# Reports are saved in data/logs/reports, which .gitignore keeps out of git.
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
REPORTS_DIR = PROJECT_ROOT / "data" / "logs" / "reports"


# Saves a report and returns the path of the new file.
# The date and time are read from the computer's clock at the moment of
# saving, so nobody has to type them and they cannot be mistyped.
def write_report(report, folder=REPORTS_DIR):
    now = datetime.now()
    date = now.strftime("%Y-%m-%d")
    time = now.strftime("%H:%M:%S")

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    # Windows does not allow ":" in file names, so the time in the name
    # uses "-" instead.
    path = folder / f"Log({date})({now.strftime('%H-%M-%S')}).txt"

    # If two reports are saved in the same second, add a number so the
    # first one is not overwritten.
    number = 2
    while path.exists():
        path = folder / f"Log({date})({now.strftime('%H-%M-%S')})_{number}.txt"
        number += 1

    path.write_text(
        f"Date: {date}\n"
        f"Time: {time}\n"
        f"Report:\n"
        f"{report.strip()}\n",
        encoding="utf-8",
    )
    return path


# Asks the user to type the report. Several lines are allowed; an empty
# line finishes the report.
def ask_for_report():
    print("Date and time will be filled in automatically.")
    print("Type your report. Press Enter on an empty line to finish.")
    lines = []
    while True:
        line = input("> ")
        if line == "":
            break
        lines.append(line)
    return "\n".join(lines)


# Running this file asks for a report and saves it.
if __name__ == "__main__":
    text = ask_for_report()
    if text.strip():
        print("Report saved:", write_report(text))
    else:
        print("No report typed, nothing saved.")
