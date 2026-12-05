import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from crosstalk.detection.records import log_detection, make_detection

WATCHDOG_TO_OPERATION = {"created": "write", "modified": "write"}


def normalize(event: dict) -> dict | None:
    """Turn any supported event into the standard shape, or None to skip it."""
    if "operation" in event:
        return event
    op = WATCHDOG_TO_OPERATION.get(event.get("event_type", ""))
    if op is None:
        return None
    return {
        "timestamp": event["timestamp"],
        "operation": op,
        "file_path": event["file_path"],
        "agent_id": event.get("agent_id"),
        "source": "watchdog",
    }


@dataclass
class Access:
    agent_id: str | None
    timestamp: str
    source: str = "tool"
    command: str | None = None


@dataclass
class FileNode:
    writes: list[Access] = field(default_factory=list)
    reads: list[Access] = field(default_factory=list)


class ProvenanceGraph:
    def __init__(self):
        self.files: dict[str, FileNode] = {}

    def add_event(self, event: dict) -> None:
        """Add a normalized event to the graph."""
        event = normalize(event)  # type: ignore
        if event is None:
            return
        node = self.files.setdefault(event["file_path"], FileNode())
        access = Access(
            event.get("agent_id"),
            event["timestamp"],
            event.get("source", "tool"),
            event.get("command"),
        )
        if event["operation"] == "write":
            node.writes.append(access)
        elif event["operation"] == "read":
            node.reads.append(access)

    @classmethod
    def from_log(cls, path) -> "ProvenanceGraph":
        """Load a provenance graph from a JSONL log file."""
        graph = cls()
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    graph.add_event(json.loads(line))
        return graph

    def writers(self, path: str) -> set[str | None]:
        """Return a list of all writes to the given file."""
        node = self.files.get(path)
        return {a.agent_id for a in node.writes} if node else set()

    def readers(self, path: str) -> set[str | None]:
        """Return a list of all reads of the given file."""
        node = self.files.get(path)
        return {a.agent_id for a in node.reads} if node else set()

    def last_writer(self, path: str, before: str | None = None) -> str | None:
        """Return the agent_id of the last write to the given file, or None if none."""
        node = self.files.get(path)
        if node is None:
            return None
        writes = [a for a in node.writes if before is None or a.timestamp <= before]
        return max(writes, key=lambda a: a.timestamp).agent_id if writes else None

    def touched_by(self, agent_id: str) -> set[str]:
        """Return a set of all files that were read or written by the given agent."""
        return {
            path
            for path, node in self.files.items()
            if any(a.agent_id == agent_id for a in node.writes + node.reads)
        }


def check_read(
    graph: ProvenanceGraph, event: dict, permitted: set[tuple[str, str]]
) -> dict | None:
    """Check if a read event is a potential Crosstalk violation.
    Violation rules:
    - The event must be a read operation.
    - The event must have an agent_id (the reader).
    - There must be a last writer for the file before the read.
    - The reader and writer must be different agents.
    - The (writer, reader) pair must not be in the permitted set.
    """
    if event["operation"] != "read" or event.get("agent_id") is None:
        return None  # Skip non-read events or events without an agent_id
    reader = event["agent_id"]
    writer = graph.last_writer(event["file_path"], before=event["timestamp"])
    if writer is None or reader == writer or (writer, reader) in permitted:
        return None  # Skip if no writer, same agent, or permitted pair
    write_time = max(
        a.timestamp
        for a in graph.files[event["file_path"]].writes
        if a.agent_id == writer and a.timestamp <= event["timestamp"]
    )
    return make_detection(
        detection_type="provenance",
        file_path=event["file_path"],
        agents=[writer, reader],
        read_time=event["timestamp"],
        write_time=write_time,
        details={"source": event.get("source"), "command": event.get("command")},
    )


def load_permitted(path="config/permitted.json") -> set[tuple[str, str]]:
    """Load a set of permitted (reader, writer) pairs from a JSON file."""
    with open(path, encoding="utf-8") as f:
        return {tuple(pair) for pair in json.load(f)}


def detect(log_path: str | Path, 
           permitted: set[tuple[str, str]], 
           detections_log: str | Path | None = None) -> list[dict[str, Any]]:
    """Detect potential Crosstalk violations in a log file."""
    graph, detections = ProvenanceGraph(), []
    with open(log_path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            event = normalize(json.loads(line))
            if event is None:
                continue
            detection = check_read(graph, event, permitted)
            if detection:
                detections.append(detection)
                if detections_log:
                    log_detection(detection, detections_log)
            graph.add_event(event)
    return detections

# demo run
detect("test_scenarios/fixtures/collision.jsonl", load_permitted(),
       detections_log="data/logs/detections.jsonl")
