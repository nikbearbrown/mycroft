"""Freeze and verify the answer key (Sprint 3).

The answer key is the ground truth the suggestion step is graded against. It is
hashed and the hashes are committed BEFORE any model runs. Only the evaluation
step (Sprint 7) may read it; step scripts and models must never import this
module or open the key files (a test enforces this).
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze(key_paths: list[Path], lock_path: Path, frozen_by: str) -> dict:
    if not frozen_by.strip():
        raise ValueError("a named person must freeze the answer key")
    lock = {
        "frozen_by": frozen_by,
        "frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "files": {p.as_posix(): sha256(p) for p in key_paths},
        "rule": "No model may run against these datasets until this lock is committed. "
                "Editing a key after freezing invalidates every result graded against it.",
    }
    lock_path.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8", newline="\n")
    return lock


def verify(lock_path: Path, root: Path) -> list[str]:
    """Return a list of problems; empty means every key still matches its frozen hash."""
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    problems = []
    for rel, expected in lock["files"].items():
        p = root / rel
        if not p.exists():
            problems.append(f"missing: {rel}")
        elif sha256(p) != expected:
            problems.append(f"changed since freeze: {rel}")
    return problems
