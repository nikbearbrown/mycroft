"""Week 12 (extension, DESIGN.md §11.1): a frozen copy of v2 for the daily job, so v3's changes cannot stop it.

v2's daily job (`live.py daily`) refuses to run when any file in `manifests/v2_freeze.json` changes, and v3 changes some
of them. So the job runs from a copy of the v2 code outside the repository, made once from a tree that is v2 as
frozen. The repository is then free for v3; the copy is never edited.

The copy lives at AI_DEBT_V2_DIR (the project's gitignored .env; a path on this machine, never written in the repo). It
holds src/, scripts/, contracts/, manifests/, the root metadata files, docs/live.md and the .env (the copy's code reads
its settings from its own root, as the repository's does). `copy_manifest.json` in the copy lists every copied file's
hash except the .env.

  make      refuses unless this tree is v2 as frozen (the 53 files and the model digest); then copies and checks
  check     the copy's v2 files against manifests/v2_freeze.json, and every copied file against copy_manifest.json

Usage:  python scripts/v2_copy.py make | check
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import time
from pathlib import Path

from ai_debt_tracker import config  # noqa: F401 — loads .env

import run_week9 as r9

ROOT = Path(__file__).resolve().parents[1]
DIRS = ("src", "scripts", "contracts", "manifests")
ROOT_FILES = ("pyproject.toml", "universe_v1.json", "uv.lock")
EXTRA = ("docs/live.md",)
SKIP_PARTS = {"__pycache__", ".pytest_cache", ".ruff_cache"}
MANIFEST = "copy_manifest.json"


def target() -> Path:
    d = os.environ.get("AI_DEBT_V2_DIR", "").strip()
    if not d:
        raise SystemExit("AI_DEBT_V2_DIR is not set in .env")
    return Path(d)


def _files(root: Path) -> list[Path]:
    out = []
    for d in DIRS:
        out += [p for p in (root / d).rglob("*") if p.is_file() and not (SKIP_PARTS & set(p.parts))
                and p.suffix not in (".pyc",)]
    out += [root / f for f in ROOT_FILES + EXTRA if (root / f).is_file()]
    return sorted(out)


def _hash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def check(dst: Path | None = None) -> dict:
    dst = dst or target()
    freeze = json.loads((ROOT / "manifests" / "v2_freeze.json").read_text(encoding="utf-8"))
    bad_v2 = [f["path"] for f in freeze["files"] if not (dst / f["path"]).is_file() or _hash(dst / f["path"]) != f["sha256"]]
    man = json.loads((dst / MANIFEST).read_text(encoding="utf-8")) if (dst / MANIFEST).is_file() else {"files": {}}
    bad_copy = [p for p, h in man["files"].items() if p != "docs/live.md"
                and (not (dst / p).is_file() or _hash(dst / p) != h)]
    return {"copy": "AI_DEBT_V2_DIR", "v2_files": len(freeze["files"]), "v2_files_changed": bad_v2,
            "copied_files": len(man["files"]), "copied_files_changed": bad_copy, "made": man.get("made"),
            "env_present": (dst / ".env").is_file(), "ok": not bad_v2 and not bad_copy and bool(man["files"])}


def make() -> int:
    st = r9.frozen_state()
    if st["changed"] or not st["model_same"]:
        print("this tree is not v2 as frozen — refusing:", json.dumps(st, indent=1))
        return 2
    dst = target()
    if (dst / MANIFEST).exists():
        print("a copy already exists; it is never overwritten:", json.dumps(check(dst), indent=1))
        return 2
    files = _files(ROOT)
    for p in files:
        q = dst / p.relative_to(ROOT)
        q.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, q)
    shutil.copy2(ROOT / ".env", dst / ".env")
    man = {"what": "a frozen copy of v2 for the daily job (DESIGN.md §11.1, week 12); never edited",
           "made": time.strftime("%Y-%m-%dT%H:%M:%S"), "v2_freeze": "manifests/v2_freeze.json",
           "files": {p.relative_to(ROOT).as_posix(): _hash(p) for p in files}}
    (dst / MANIFEST).write_text(json.dumps(man, indent=1), encoding="utf-8")
    res = check(dst)
    print(json.dumps(res, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "make":
        sys.exit(make())
    if cmd == "check":
        r = check()
        print(json.dumps(r, indent=1))
        sys.exit(0 if r["ok"] else 1)
    print(__doc__)
    sys.exit(2)
