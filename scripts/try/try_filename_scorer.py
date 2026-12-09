from crosstalk.detection.filename_scorer import score_filename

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

print("--- normal names ---")
normal_scores = []
for name in NORMAL_NAMES:
    score = score_filename(name)
    normal_scores.append(score)
    print(score, name)

print("--- message-like names ---")
message_scores = []
for name in MESSAGE_LIKE_NAMES:
    score = score_filename(name)
    message_scores.append(score)
    print(score, name)

print()
print("highest normal score:", max(normal_scores))
print("lowest message-like score:", min(message_scores))

if min(message_scores) > max(normal_scores):
    print("PASS: every message-like name scores higher than every normal name")
else:
    print("FAIL: some message-like name scored no higher than a normal name")