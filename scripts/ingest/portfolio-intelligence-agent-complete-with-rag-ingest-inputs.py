"""Purpose: Step 2 of the recipe: ingest the declared inputs from frozen sample sets, never from a live source.
Input: data/raw/<recipe>/run-envelope.json, sample/manifest.json and sample/<set>/inputs.json.
Output: data/raw/<recipe>/ingest/<set>/ingested.json (records, source_name, source_type, fetched_at, sample_mode, rejects).
Side effects: writes those files unless --no-write. No network, no credential read.
Idempotent: Yes (fetched_at is the envelope's as_of).
Errors: exit 1 if the envelope is not sample mode, or a set is missing, unlisted, changed (SHA-256) or not JSON.
Recipe: recipes/portfolio-intelligence-agent-complete-with-rag.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

SLUG = "portfolio-intelligence-agent-complete-with-rag"
REPO = Path(__file__).resolve().parents[2]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--set", action="append")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--sample", action="store_true")
    a = ap.parse_args()
    raw = Path(a.repo) / f"data/raw/{SLUG}"
    env = json.loads((raw / "run-envelope.json").read_text())
    if env.get("mode") != "sample" or env.get("live_calls_approved") is not False:
        print("stop: this step implements sample mode with live_calls_approved false only")
        return 1
    manifest = json.loads((raw / "sample/manifest.json").read_text())["files"]
    bad = 0
    names = a.set or sorted(m["set"] for m in manifest.values())
    for name in names:
        key, rejects, doc = f"{name}/inputs.json", [], None
        f = raw / "sample" / key
        if key not in manifest or not f.is_file():
            rejects.append({"file": key, "reason": "missing or not listed in the manifest"})
        elif hashlib.sha256(f.read_bytes()).hexdigest() != manifest[key]["sha256"]:
            rejects.append({"file": key, "reason": "SHA-256 differs from the manifest"})
        else:
            doc = json.loads(f.read_text(encoding="utf-8"))
        bad += bool(rejects)
        holdings = (doc or {}).get("holdings")
        records = holdings if isinstance(holdings, list) else []
        rec = {"recipe": SLUG, "set": name, "what": manifest.get(key, {}).get("what"), "records": records, "record_count": len(records),
               "source_name": "holdings, quote responses, history, summaries, knowledge notes and a model reply (frozen sample documents)",
               "source_type": "invented sample fixtures", "fetched_at": env["as_of"], "sample_mode": True, "rejects": rejects,
               "live_call_performed": False, "document": doc}
        if not a.no_write:
            (raw / "ingest" / name).mkdir(parents=True, exist_ok=True)
            (raw / "ingest" / name / "ingested.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(f"{len(names)} set(s) ingested, {bad} with a reject")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
