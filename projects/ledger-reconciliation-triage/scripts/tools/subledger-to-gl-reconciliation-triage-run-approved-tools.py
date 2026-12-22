"""Step 5 — Near-match candidates (Splink) + rules baseline. XGBoost and LLM arrive in Sprint 6.
Usage: python scripts/tools/subledger-to-gl-reconciliation-triage-run-approved-tools.py --sample"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "lib"))
from recon_triage.cli import LOG_DIR, RECIPE, VERIFIED_DIR, parser, read_json, run  # noqa: E402
from recon_triage.steps import load_manifest  # noqa: E402
from recon_triage.suggest import run_suggestions  # noqa: E402

args = parser(__doc__).parse_args()
period = load_manifest(Path(args.input))["period"]
doc = read_json(VERIFIED_DIR / f"exceptions-{period}.json")
sys.exit(run("run-approved-tools", lambda: run_suggestions(doc),
             lambda r: LOG_DIR / f"{RECIPE}-{period}-suggestions.json", args))
