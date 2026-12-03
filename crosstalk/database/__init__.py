# Matteo Piraino
# 991677520
# CrossTalk database package.
# Lets other code write: from crosstalk.database import connect, record_event
from .cases import get_case, open_case, set_status
from .db import connect, init_db
from .accessEvents import file_fingerprint, record_event, record_events
