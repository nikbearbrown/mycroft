"""Step 1 — Verify provenance. Usage: python scripts/tools/subledger-to-gl-reconciliation-triage-verify-provenance.py --sample"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "lib"))
from recon_triage.cli import LOG_DIR, RECIPE, parser, run  # noqa: E402
from recon_triage.steps import verify_provenance  # noqa: E402

args = parser(__doc__).parse_args()
sys.exit(run("verify-provenance", lambda: verify_provenance(Path(args.input)),
             lambda r: LOG_DIR / f"{RECIPE}-{r['period']}-verify-provenance.json", args))
