-- Matteo Piraino
-- 991677520

--SQL code that will hold the design structure of the database
--The database design was agreed upon by the group for this project.
--The database will be used to store event data of when a ai model is being
--recorded





PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;
PRAGMA user_version = 1;




--Table Name: users
--Table description: Stores the accounts of the people who can use the CrossTalk dashboard, their hashed password, their role (analyst or admin) and whether the account is active. Other tables point here to record who assigned, resolved, planted or allowlisted something
--Table columns: user_id, username, password_hash, role, is_active, created_at, last_login_at

CREATE TABLE IF NOT EXISTS users (
    user_id        INTEGER PRIMARY KEY,
    username       TEXT    NOT NULL UNIQUE,
    password_hash  TEXT    NOT NULL,
    role           TEXT    NOT NULL DEFAULT 'analyst' CHECK (role IN ('analyst', 'admin')),
    is_active      INTEGER NOT NULL DEFAULT 1         CHECK (is_active IN (0, 1)),
    created_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    last_login_at  TEXT
) STRICT;


--Table Name: audit_log
--Table description: Stores a record of every action a user (or CrossTalk itself) takes, such as changing a case status or planting a decoy, so each decision can be traced back to who made it and when
--Table columns: audit_id, user_id, action, target_type, target_id, details, occurred_at

CREATE TABLE IF NOT EXISTS audit_log (
    audit_id     INTEGER PRIMARY KEY,
    user_id      INTEGER REFERENCES users(user_id),
    action       TEXT    NOT NULL,
    target_type  TEXT    NOT NULL,
    target_id    INTEGER,
    details      TEXT    CHECK (details IS NULL OR json_valid(details)),
    occurred_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
) STRICT;

CREATE INDEX IF NOT EXISTS idx_audit_target ON audit_log(target_type, target_id);
CREATE INDEX IF NOT EXISTS idx_audit_user   ON audit_log(user_id, occurred_at);

--Table Name: agents
--Table description: Stores every AI agent CrossTalk has seen working in shared storage, so each file event can be linked to the agent that caused it
--Table columns: agent_id, name, identifier, description, status, first_seen_at, last_seen_at

CREATE TABLE IF NOT EXISTS agents (
    agent_id       INTEGER PRIMARY KEY,
    name           TEXT    NOT NULL UNIQUE,
    identifier     TEXT    NOT NULL UNIQUE,
    description    TEXT,
    status         TEXT    NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive')),
    first_seen_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    last_seen_at   TEXT
) STRICT;


--Table Name: shared_resources
--Table description: Stores every file and folder that has existed in shared storage. Deleted files keep their row (with deleted_at set) so older events still point to them
--Table columns: resource_id, path, kind, created_by, created_at, deleted_at

CREATE TABLE IF NOT EXISTS shared_resources (
    resource_id  INTEGER PRIMARY KEY,
    path         TEXT    NOT NULL,
    kind         TEXT    NOT NULL DEFAULT 'file' CHECK (kind IN ('file', 'directory')),
    created_by   INTEGER REFERENCES agents(agent_id),
    created_at   TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    deleted_at   TEXT
) STRICT;

-- uq_resources_live_path:
--   A path must be unique among files that still exist. Deleted files are
--   left out, so a file can be deleted and a new one created at the same
--   path later without clashing with the old row.
CREATE UNIQUE INDEX IF NOT EXISTS uq_resources_live_path
    ON shared_resources(path) WHERE deleted_at IS NULL;

--Table Name: access_events
--Table description: Stores every read, write, create, rename and delete in shared storage. Each event links to one file and at most one agent, and events can never be changed or deleted once recorded, so they act as a forensic record
--Table columns: event_id, agent_id, resource_id, action, path_at_event, old_path, content_hash, size_bytes, attribution, occurred_at

CREATE TABLE IF NOT EXISTS access_events (
    event_id       INTEGER PRIMARY KEY,
    agent_id       INTEGER REFERENCES agents(agent_id),
    resource_id    INTEGER NOT NULL REFERENCES shared_resources(resource_id),
    action         TEXT    NOT NULL CHECK (action IN ('read', 'write', 'create', 'rename', 'delete')),
    path_at_event  TEXT    NOT NULL,
    old_path       TEXT,
    content_hash   TEXT,
    size_bytes     INTEGER CHECK (size_bytes IS NULL OR size_bytes >= 0),
    attribution    TEXT    NOT NULL DEFAULT 'known' CHECK (attribution IN ('known', 'inferred', 'unknown')),
    occurred_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK ((agent_id IS NULL) = (attribution = 'unknown')),
    CHECK ((action = 'rename') = (old_path IS NOT NULL))
) STRICT;



CREATE INDEX IF NOT EXISTS idx_events_time          ON access_events(occurred_at);
CREATE INDEX IF NOT EXISTS idx_events_agent_time    ON access_events(agent_id, occurred_at);
CREATE INDEX IF NOT EXISTS idx_events_resource_time ON access_events(resource_id, occurred_at);
CREATE INDEX IF NOT EXISTS idx_events_hash          ON access_events(content_hash) WHERE content_hash IS NOT NULL;



CREATE TRIGGER IF NOT EXISTS trg_events_no_update
BEFORE UPDATE ON access_events
BEGIN
    SELECT RAISE(ABORT, 'access_events is append-only');
END;

CREATE TRIGGER IF NOT EXISTS trg_events_no_delete
BEFORE DELETE ON access_events
BEGIN
    SELECT RAISE(ABORT, 'access_events is append-only');
END;



--Table Name: decoys
--Table description: Stores the decoy (trap) files planted in shared storage, the template each was made from and who planted it. A decoy is active while removed_at is empty
--Table columns: decoy_id, resource_id, template, content_hash, planted_by, planted_at, removed_at

CREATE TABLE IF NOT EXISTS decoys (
    decoy_id      INTEGER PRIMARY KEY,
    resource_id   INTEGER NOT NULL UNIQUE REFERENCES shared_resources(resource_id),
    template      TEXT    NOT NULL,
    content_hash  TEXT,
    planted_by    INTEGER REFERENCES users(user_id),
    planted_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    removed_at    TEXT,
    CHECK (removed_at IS NULL OR removed_at >= planted_at)
) STRICT;

-- idx_decoys_active:
--   Lists only the decoys still in place, so the detector can quickly
--   check whether a touched file is an active decoy.
CREATE INDEX IF NOT EXISTS idx_decoys_active ON decoys(resource_id) WHERE removed_at IS NULL;



--Table Name: allowlist_rules
--Table description: Stores rules for agent activity that is expected and should not raise an alert, such as one agent that is meant to hand files to another. Each rule needs a reason and can expire or be switched off
--Table columns: rule_id, source_agent_id, target_agent_id, path_pattern, reason, created_by, created_at, expires_at, is_active

CREATE TABLE IF NOT EXISTS allowlist_rules (
    rule_id          INTEGER PRIMARY KEY,
    source_agent_id  INTEGER REFERENCES agents(agent_id),
    target_agent_id  INTEGER REFERENCES agents(agent_id),
    path_pattern     TEXT    NOT NULL,
    reason           TEXT    NOT NULL,
    created_by       INTEGER REFERENCES users(user_id),
    created_at       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    expires_at       TEXT,
    is_active        INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
) STRICT;


--Table Name: cases
--Table description: Stores the investigations analysts work on. Each case has a severity and moves from open, to in_review, to confirmed or dismissed, and a resolved case always has a resolved date
--Table columns: case_id, title, severity, status, assigned_to, resolution, resolved_by, resolved_at, created_at, updated_at

CREATE TABLE IF NOT EXISTS cases (
    case_id      INTEGER PRIMARY KEY,
    title        TEXT    NOT NULL,
    severity     TEXT    NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    status       TEXT    NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_review', 'confirmed', 'dismissed')),
    assigned_to  INTEGER REFERENCES users(user_id),
    resolution   TEXT,
    resolved_by  INTEGER REFERENCES users(user_id),
    resolved_at  TEXT,
    created_at   TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    updated_at   TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    CHECK ((status IN ('confirmed', 'dismissed')) = (resolved_at IS NOT NULL))
) STRICT;

CREATE INDEX IF NOT EXISTS idx_cases_status_severity ON cases(status, severity, created_at);
CREATE INDEX IF NOT EXISTS idx_cases_assigned        ON cases(assigned_to, status);

CREATE TRIGGER IF NOT EXISTS trg_cases_status_flow
BEFORE UPDATE OF status ON cases
WHEN NEW.status <> OLD.status
 AND NOT (
       (OLD.status = 'open'      AND NEW.status = 'in_review')
    OR (OLD.status = 'in_review' AND NEW.status IN ('confirmed', 'dismissed'))
 )
BEGIN
    SELECT RAISE(ABORT, 'invalid case status change');
END;


CREATE TRIGGER IF NOT EXISTS trg_cases_touch
AFTER UPDATE ON cases
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE cases SET updated_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now') WHERE case_id = NEW.case_id;
END;



--Table Name: detections
--Table description: Stores each suspicious finding raised by a detector, which method found it, its confidence score from 0 to 1 and supporting details. A finding can be added to a case or suppressed by an allowlist rule
--Table columns: detection_id, case_id, method, score, details, allowlisted_by, detected_at

CREATE TABLE IF NOT EXISTS detections (
    detection_id    INTEGER PRIMARY KEY,
    case_id         INTEGER REFERENCES cases(case_id) ON DELETE SET NULL,
    method          TEXT    NOT NULL CHECK (method IN ('cross_agent_rw', 'decoy_access', 'content_hash_match', 'message_filename')),
    score           REAL    NOT NULL CHECK (score BETWEEN 0.0 AND 1.0),
    details         TEXT    CHECK (details IS NULL OR json_valid(details)),
    allowlisted_by  INTEGER REFERENCES allowlist_rules(rule_id),
    detected_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
) STRICT;

-- Indexes for detections:
--   idx_detections_case    All detections in one case.
--   idx_detections_method  Detections from one detector in time order.
CREATE INDEX IF NOT EXISTS idx_detections_case   ON detections(case_id);
CREATE INDEX IF NOT EXISTS idx_detections_method ON detections(method, detected_at);


--Table Name: detection_events
--Table description: Links each detection to the exact access events that triggered it, so an analyst can see which file activity caused the finding
--Table columns: detection_id, event_id

CREATE TABLE IF NOT EXISTS detection_events (
    detection_id  INTEGER NOT NULL REFERENCES detections(detection_id) ON DELETE CASCADE,
    event_id      INTEGER NOT NULL REFERENCES access_events(event_id),
    PRIMARY KEY (detection_id, event_id)
) STRICT, WITHOUT ROWID;

-- idx_detection_events_event:
--   Finds every detection that a given event was part of.
CREATE INDEX IF NOT EXISTS idx_detection_events_event ON detection_events(event_id);




--Table Name: case_agents
--Table description: Stores which agents are involved in each case and the role each one played (writer, reader or other)
--Table columns: case_id, agent_id, role

CREATE TABLE IF NOT EXISTS case_agents (
    case_id   INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    agent_id  INTEGER NOT NULL REFERENCES agents(agent_id),
    role      TEXT    NOT NULL CHECK (role IN ('writer', 'reader', 'other')),
    PRIMARY KEY (case_id, agent_id, role)
) STRICT, WITHOUT ROWID;

-- idx_case_agents_agent:
--   Finds every case a given agent has been involved in.
CREATE INDEX IF NOT EXISTS idx_case_agents_agent ON case_agents(agent_id);


--Table Name: evidence
--Table description: Stores where each piece of case evidence (file copies, logs, activity traces and the manifest) is saved on disk, with its SHA-256 hash so any change after capture can be detected
--Table columns: evidence_id, case_id, kind, path, sha256, size_bytes, source_event_id, captured_at

CREATE TABLE IF NOT EXISTS evidence (
    evidence_id      INTEGER PRIMARY KEY,
    case_id          INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    kind             TEXT    NOT NULL CHECK (kind IN ('file_copy', 'log', 'activity_trace', 'manifest')),
    path             TEXT    NOT NULL,
    sha256           TEXT    NOT NULL CHECK (length(sha256) = 64),
    size_bytes       INTEGER CHECK (size_bytes IS NULL OR size_bytes >= 0),
    source_event_id  INTEGER REFERENCES access_events(event_id),
    captured_at      TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
) STRICT;


CREATE INDEX IF NOT EXISTS idx_evidence_case ON evidence(case_id, kind);
CREATE UNIQUE INDEX IF NOT EXISTS uq_evidence_manifest ON evidence(case_id) WHERE kind = 'manifest';
