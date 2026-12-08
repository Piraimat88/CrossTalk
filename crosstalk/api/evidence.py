# Reads evidence files for the API. Files are only read, never changed.
#
# The database stores a path for each piece of evidence. Only files inside the evidence
# folder are ever opened, so a wrong or tampered row cannot make the API serve other files.

import codecs
import hashlib
import os
from pathlib import Path

from crosstalk.database.db import PROJECT_ROOT

# The most of a file that is sent for preview.
PREVIEW_LIMIT = 200_000

_CHUNK = 64 * 1024


# CROSSTALK_EVIDENCE_DIR if it is set, otherwise data/evidence in the project.
def evidence_dir():
    return Path(os.environ.get("CROSSTALK_EVIDENCE_DIR") or PROJECT_ROOT / "data" / "evidence")


# The real location of a stored path (.. and links followed), or None if that is not
# inside the evidence folder.
def resolve_inside(stored_path):
    path = Path(stored_path).resolve()
    return path if path.is_relative_to(evidence_dir().resolve()) else None


# Reads a whole file once: its SHA-256, its size and its first `keep` bytes.
# Raises OSError if the file is missing or cannot be read.
def read_file(path, keep=0):
    digest = hashlib.sha256()
    size = 0
    head = bytearray()
    with path.open("rb") as file:
        while chunk := file.read(_CHUNK):
            digest.update(chunk)
            size += len(chunk)
            head += chunk[: max(keep - len(head), 0)]
    return digest.hexdigest(), size, bytes(head)


# True only if the file can be read and still has the SHA-256 recorded for it.
def hash_ok(stored_path, sha256):
    path = resolve_inside(stored_path)
    if path is None:
        return False
    try:
        actual, _, _ = read_file(path)
    except OSError:
        return False
    return actual == sha256.lower()


# The text shown for a file. `head` is the start of the file and `size` its full size.
# Bytes that are not UTF-8 are shown as a replacement character.
def preview_text(head, size):
    truncated = size > len(head)
    # When cut short, a character split by the cut is left out rather than shown as broken.
    text = codecs.getincrementaldecoder("utf-8")("replace").decode(head, final=not truncated)
    if truncated:
        text += f"\n\n[Preview truncated: first {len(head)} of {size} bytes shown]"
    return text
