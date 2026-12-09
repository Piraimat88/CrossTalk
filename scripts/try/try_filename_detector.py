from crosstalk.detection.filename_detector import check_filename
from crosstalk.monitoring.events import make_event

NORMAL_NAMES = [
    "report.txt",
    "budget_plan_42.txt",
    "meeting_summary_922.txt",
    "data_2024_final_v2.csv",
    "project-plan-v3.docx",
    "notes.md",
]

MESSAGE_LIKE_NAMES = [
    "please_send_me_the_report_before_friday.txt",
    "Hey can you review this when you get a chance?.txt",
    "i_found_the_password_for_agent_b.txt",
    "meet me at noon, bring the files.md",
    "can you send me the files.txt",
    "thanks for the help.txt",
]


def count_flagged(names):
    flagged = 0
    for name in names:
        event = make_event("created", "shared_storage/" + name)
        alert = check_filename(event)
        if alert is None:
            print("not flagged:", name)
        else:
            flagged += 1
            print("FLAGGED:", alert["details"]["score"], name)
    return flagged


print("--- normal names ---")
normal_flagged = count_flagged(NORMAL_NAMES)
print("--- message-like names ---")
message_flagged = count_flagged(MESSAGE_LIKE_NAMES)

print()
print("normal names flagged:", normal_flagged, "of", len(NORMAL_NAMES))
print("message-like names flagged:", message_flagged, "of", len(MESSAGE_LIKE_NAMES))

if normal_flagged == 0 and message_flagged == len(MESSAGE_LIKE_NAMES):
    print("PASS")
else:
    print("FAIL")

print()
print("--- one full alert ---")
first = make_event("created", "shared_storage/" + MESSAGE_LIKE_NAMES[0])
print(check_filename(first))

print()
print("--- same name with a very high threshold (999) ---")
print(check_filename(first, threshold=999))