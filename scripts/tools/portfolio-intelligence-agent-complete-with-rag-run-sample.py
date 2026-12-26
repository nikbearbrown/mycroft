"""Purpose: Run the whole sample-mode pipeline in order, then the six gate checks. Stops at the first failing step.
Input: none beyond the repository.
Output: what each step writes.
Side effects: as the steps. No network.
Idempotent: Yes.
Recipe: recipes/portfolio-intelligence-agent-complete-with-rag.md
"""
import subprocess
import sys
from pathlib import Path

SLUG = "portfolio-intelligence-agent-complete-with-rag"
REPO = Path(__file__).resolve().parents[2]
STEPS = [("tools", "make-sample-inputs"), ("tools", "verify-provenance"), ("ingest", "ingest-inputs"), ("gigo", "validate-data-shape"),
         ("gigo", "transform-quality-check"), ("tools", "run-approved-tools"), ("tools", "parity-check"), ("tools", "produce-human-report")]

for layer, step in STEPS:
    r = subprocess.run([sys.executable, str(REPO / f"scripts/{layer}/{SLUG}-{step}.py")], capture_output=True, text=True)
    print(f"{step:26} exit {r.returncode}")
    if r.returncode:
        print(r.stdout + r.stderr)
        raise SystemExit(r.returncode)
raise SystemExit(subprocess.run([sys.executable, str(REPO / f"scripts/tools/{SLUG}-gate-check.py"), "--all"]).returncode)
