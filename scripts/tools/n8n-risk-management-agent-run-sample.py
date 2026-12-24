"""Purpose: Run recipes/n8n-risk-management-agent.md end to end in sample mode: the sample-input generator, steps 1 to 6 over every set, the
Node parity check and the six gate checks, in order, and say which exited how. A stop in one set (a rate-limit reply, an unknown ticker)
is a finding the later steps report, not a reason to skip the rest, so every step runs; the exit status is 1 if any step or gate exited 1 (a set was rejected or stopped, or a gate condition failed: findings, not crashes) and 2 if one could not run at all.
Input: the recipe, the workflow and the frozen sample sets (or, with --regenerate, the repository's own dashboard and fetcher data).
Output: everything the steps write (under data/raw/, data/verified/, logs/ and reports/generated/, all named for this recipe), and one
        line per step on stdout. With --regenerate, the sample sets are rebuilt first (byte-identically).
Side effects: those files; no network, no model call, no credential read.
Idempotent: Yes (byte-identical on rerun; the clock is pinned to the run envelope's as_of).
Errors: exit 2 if a step could not run at all (missing script or interpreter).
Recipe: recipes/n8n-risk-management-agent.md
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SLUG = "n8n-risk-management-agent"
REPO = Path(__file__).resolve().parents[2]
STEPS = [("verify provenance (step 1)", "tools/verify-provenance", []), ("ingest declared inputs (step 2)", "ingest/ingest-inputs", []),
         ("validate data shape (step 3)", "gigo/validate-data-shape", []), ("transform and quality check (step 4)", "gigo/transform-quality-check", []),
         ("run approved tools (step 5)", "tools/run-approved-tools", []), ("parity check against the original JavaScript", "tools/parity-check", ["--out", f"data/verified/{SLUG}/parity-check.json"]),
         ("produce human report (step 6)", "tools/produce-human-report", [])]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--regenerate", action="store_true", help="rebuild the sample sets first")
    ap.add_argument("--repo", default=str(REPO))
    a = ap.parse_args()
    repo = Path(a.repo)
    worst = 0
    jobs = ([("build the sample sets", "tools/make-sample-inputs", [])] if a.regenerate else []) + STEPS
    for label, key, extra in jobs:
        layer, step = key.split("/")
        if step == "produce-human-report":                                   # pin generated_at to the run's date so a rerun is byte-identical
            env = json.loads((repo / f"data/raw/{SLUG}/run-envelope.json").read_text(encoding="utf-8"))
            extra = [*extra, "--now", env["as_of"]]
        r = subprocess.run([sys.executable, str(repo / f"scripts/{layer}/{SLUG}-{step}.py"), *extra], capture_output=True, text=True, cwd=repo)
        last = (r.stdout.strip().splitlines() or r.stderr.strip().splitlines() or [""])[-1][:110]
        print(f"exit {r.returncode}  {label:46} {last}")
        worst = max(worst, r.returncode)
    r = subprocess.run([sys.executable, str(repo / f"scripts/tools/{SLUG}-gate-check.py"), "--all"], capture_output=True, text=True, cwd=repo)
    print(f"exit {r.returncode}  the six gate checks" + "".join(f"\n        {l[:150]}" for l in r.stdout.splitlines() if '"passed": false' in l))
    return 2 if worst > 1 else (1 if (worst or r.returncode) else 0)


if __name__ == "__main__":
    sys.exit(main())
