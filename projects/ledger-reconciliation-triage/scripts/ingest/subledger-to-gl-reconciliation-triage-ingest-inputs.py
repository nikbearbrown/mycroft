"""Step 2 — Ingest declared inputs. Usage: python scripts/ingest/subledger-to-gl-reconciliation-triage-ingest-inputs.py --sample"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "lib"))
from recon_triage.cli import RAW_DIR, parser, run  # noqa: E402
from recon_triage.steps import ingest  # noqa: E402

args = parser(__doc__).parse_args()
sys.exit(run("ingest-inputs", lambda: ingest(Path(args.input)),
             lambda r: RAW_DIR / f"raw-{r['period']}.json", args))
