"""Freeze the answer keys by hash (Sprint 3). Run by a named human, once.

Usage (from the project root):
  python scripts/tools/freeze-answer-key.py --by "Amruta Naik"
  python scripts/tools/freeze-answer-key.py --verify
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "lib"))

from recon_triage.answer_key import freeze, verify  # noqa: E402

KEYS = [Path("data/fixtures/answer-keys/answer-key-dev.json"),
        Path("data/fixtures/answer-keys/answer-key-test.json")]
LOCK = Path("data/fixtures/answer-keys/ANSWER-KEY.lock.json")


def main() -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--by", help="name of the person freezing the keys")
    g.add_argument("--verify", action="store_true")
    args = ap.parse_args()

    if args.verify:
        problems = verify(LOCK, Path("."))
        for p in problems:
            print("FAIL", p)
        print("answer keys match the lock" if not problems else "answer keys do NOT match the lock")
        return 0 if not problems else 2

    if LOCK.exists():
        print(f"{LOCK} already exists. The key is frozen; do not re-freeze.")
        return 2
    lock = freeze(KEYS, LOCK, args.by)
    for f, h in lock["files"].items():
        print(f"{h}  {f}")
    print(f"frozen by {lock['frozen_by']} at {lock['frozen_at']} -> {LOCK}. Commit it now.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
