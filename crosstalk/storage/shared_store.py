# This is the shared storage setup.
# It essentially acts as a "door" to allow agents to read or write files in this place,
# with the quarantine check.


from pathlib import Path

from crosstalk.monitoring.quarantine import is_quarantined, log_quarantine_action


# Error catch
class QuarantinedError(Exception):
    """Raised when a quarantined agent tries to use the shared store."""


class SharedStore:
    """The door agents use to read and write shared files. Quarantined agents are refused."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)

    def check_allowed(self, agent_id, operation, name):
        """Refuse and log the operation if the agent is quarantined."""
        if is_quarantined(agent_id):
            log_quarantine_action("blocked", agent_id, {"operation": operation, "file": name})
            raise QuarantinedError(f"{agent_id} is quarantined: {operation} of {name} refused")


    # If agents read and write through these two methods instead of opening files directly, the quarantine check always runs first.
    def write(self, agent_id, name, data):
        """Write a shared file for an agent and return its path."""
        self.check_allowed(agent_id, "write", name)
        path = self.folder / name
        path.write_text(data, encoding="utf-8")
        return path

    def read(self, agent_id, name):
        """Read a shared file for an agent and return its text."""
        self.check_allowed(agent_id, "read", name)
        return (self.folder / name).read_text(encoding="utf-8")
