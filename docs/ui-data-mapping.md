# UI ↔ Database Mapping

How each Analyst Interface screen gets its data from the CrossTalk database (`crosstalk/database/schema.sql`).

Related issue: #52 · Parent: #11

> **Status:** aligned with `crosstalk/database/schema.sql`, which is the source of truth, and with the demo data from `python -m crosstalk.database.seed_demo`. See [Open questions](#open-questions) for what is still undecided.

---

## Terms

| UI term | Database |
|---|---|
| Alert | a row in `detections` |
| Case | a row in `cases` |
| Evidence file | a row in `evidence` |
| Agent | a row in `agents` |
| File (in an alert) | `shared_resources.path`, or `access_events.path_at_event` at the time of the event |

---

## System Overview

| UI element | Source |
|---|---|
| Open alerts | `COUNT(*)` from `detections` where `allowlisted_by IS NULL` and the linked case is not `dismissed` |
| Critical alerts | same, joined to `cases.severity = 'critical'` |
| Open cases | `COUNT(*)` from `cases` where `status IN ('open', 'in_review')` |
| Resolved today | `COUNT(*)` from `cases` where `status IN ('confirmed', 'dismissed')` and `resolved_at` is today (in the viewer's local time; the database stores UTC) |
| Agents monitored | `COUNT(*)` from `agents` |
| Agents with alerts | distinct `access_events.agent_id` linked through `detection_events` to open detections |
| Evidence files | `COUNT(*)` from `evidence` |
| Latest alerts (5 rows) | `detections` ordered by `detected_at DESC`, limit 5 (fields: see Live Alerts) |
| Open cases list | `cases` where `status IN ('open', 'in_review')`, ordered by `created_at DESC` |
| Agents list | `agents.name`, `agents.description` (shown as role), `agents.status`, `agents.last_seen_at` + open alert count per agent |

---

## Live Alerts

### Alert list

| UI column | Source |
|---|---|
| Alert ID | `detections.detection_id` (shown as `AL-<id>`) |
| Event (title) | built from `detections.method` + file name, e.g. "Cross-agent read of notes.txt" |
| Agent(s) | `agents.name` via `detection_events` → `access_events.agent_id` |
| File | `access_events.path_at_event` of the triggering event |
| Time | `detections.detected_at` |
| Severity | `cases.severity` of the linked case (`detections.case_id`); see [open question 1](#open-questions) |
| Method badge | `detections.method` |

Search: event title, agent name, file path.
Filters: severity, method.

### Alert details

| UI field | Source |
|---|---|
| Method | `detections.method` |
| Score | `detections.score` |
| Agents and roles | `case_agents` of the linked case, or the agents of the triggering `access_events` |
| File | `access_events.path_at_event` |
| Detected | `detections.detected_at` |
| Related case | `detections.case_id` → `cases.case_id`, `cases.status` |
| Why it was flagged | `detections.details.summary` (JSON key) |
| Allowlisted | `detections.allowlisted_by IS NOT NULL` |

---

## Cases

### Case list

| UI field | Source |
|---|---|
| Case ID | `cases.case_id` (shown as `CT-<id>`) |
| Title | `cases.title` |
| Severity | `cases.severity` |
| Status | `cases.status` |
| Time | `cases.created_at` |

Filters: All / Open (`open`, `in_review`) / Closed (`confirmed`, `dismissed`).

### Case details

| UI field | Source |
|---|---|
| Involved agents + role | `case_agents` → `agents.name`, `case_agents.role` |
| Related file | file of the first triggering event (`access_events.path_at_event`) |
| Opened | `cases.created_at` |
| Assigned to | `cases.assigned_to` → `users.username` |
| Detection reason | `detections.details.summary` of the case's detections + `detections.method` |
| Timeline (max 4 events) | `access_events` linked to the case's detections through `detection_events`, ordered by `occurred_at` |
| Resolution | `cases.resolution`, `cases.resolved_by`, `cases.resolved_at` |
| Evidence count | `COUNT(*)` from `evidence` where `case_id` = this case |

---

## Evidence

### Evidence list

| UI field | Source |
|---|---|
| File name | last part of `evidence.path` |
| Type tag | `evidence.kind` |
| Case | `evidence.case_id` |
| Time | `evidence.captured_at` |

### Evidence viewer

| UI field | Source |
|---|---|
| Path | `evidence.path` |
| Agent | `evidence.source_event_id` → `access_events.agent_id` → `agents.name` |
| Case link | `evidence.case_id` |
| Captured | `evidence.captured_at` |
| Size | `evidence.size_bytes` |
| SHA-256 | `evidence.sha256` (64 hex characters), shown shortened, e.g. `5ed0d7970351…7071`, with the full value on hover |
| Integrity | the API recomputes SHA-256 of the file and compares it with `evidence.sha256` |
| Content preview | file content read from `evidence.path` by the API (read-only) |
| Highlighted lines | not shown for now; see [open question 4](#open-questions) |

---

## Shared values

These values are used by detection, the database and the UI. They match `schema.sql` exactly.

### `detections.method`
| Value | UI label | Meaning |
|---|---|---|
| `cross_agent_rw` | Cross-agent read/write | Agent A wrote a file and a different agent B read it |
| `decoy_access` | Decoy touched | An agent read or changed a planted decoy file |
| `content_hash_match` | Same content passed | The same file content (hash) appeared under another agent |
| `message_filename` | Hidden message | A file name looks like a sentence |

### `detections.details` (JSON)
Always contains `summary`, one sentence the UI shows under "Why it was flagged". Other keys depend on the method, for example `writer_event_id`, `reader_event_id`, `event_id` and `resource_id`.

### `cases.status`
| Value | UI label |
|---|---|
| `open` | Open |
| `in_review` | In review |
| `confirmed` | Confirmed |
| `dismissed` | Dismissed |

Allowed changes: `open → in_review → confirmed / dismissed`.

### `cases.severity`
`critical`, `high`, `medium`, `low` → UI labels Critical, High, Medium, Low.

### `case_agents.role`
| Value | UI label | Meaning |
|---|---|---|
| `writer` | Wrote | Agent that created or changed the file |
| `reader` | Read | Agent that read the file |
| `other` | Involved | Any other involvement, e.g. an agent that touched a decoy |

### `evidence.kind`
| Value | UI tag |
|---|---|
| `file_copy` | FILE |
| `log` | LOG |
| `activity_trace` | TRACE |
| `manifest` | JSON |

### `access_events.action`
`read`, `write`, `create`, `rename`, `delete`

### `agents.status`
`active`, `inactive`

### `shared_resources.kind`
`file`, `directory`. Decoy files are ordinary `shared_resources` rows that also have a row in the `decoys` table.

### Formats
- **Timestamps** are UTC with a `Z` suffix and milliseconds, e.g. `2026-12-03T12:38:18.620Z`. The UI shows them in the viewer's local time.
- **Paths** are stored as absolute paths of the machine running CrossTalk, so on Windows they use backslashes (`C:\...\q3-plan.md`). The UI shows them unchanged and takes the file name after the last `/` or `\`.
- **SHA-256** (`evidence.sha256`) is a 64-character hex string. The UI shows the first 12 and last 4 characters.

---

## Open questions

1. **Severity of an alert.** *Open.* `detections` has no severity column. The UI shows the severity of the linked case. A detection with no case (`case_id` is NULL) has no severity yet. Should detection set one, e.g. from `score`?
2. **"Why it was flagged" text.** *Resolved.* `detections.details` has a `summary` key with one sentence, and the UI shows it directly. Other keys are method-specific.
3. **Evidence storage.** *Resolved.* One `evidence` row per file, linked to its case. A case can have one `manifest` row.
4. **Highlighted lines in evidence.** *Open.* The UI does not highlight lines for now. The mock no longer has diff evidence.
5. **Users and allowlist.** *Resolved.* Both live in the database (`users`, `allowlist_rules`). `detections.allowlisted_by` points to the rule, and allowlisted detections are not counted as alerts.
6. **Case-to-event link.** *Resolved.* A case's events are found through `detections` → `detection_events` → `access_events`. `access_events` has no `case_id`.
