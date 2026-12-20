"""Step 3 — Validate data shape. Usage: python scripts/gigo/subledger-to-gl-reconciliation-triage-validate-data-shape.py --sample"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "lib"))
from recon_triage.cli import RAW_DIR, VERIFIED_DIR, parser, read_json, run  # noqa: E402
from recon_triage.steps import load_manifest, validate_shape  # noqa: E402

args = parser(__doc__).parse_args()
manifest = load_manifest(Path(args.input))
raw = read_json(RAW_DIR / f"raw-{manifest['period']}.json")
sys.exit(run("validate-data-shape", lambda: validate_shape(raw, manifest),
             lambda r: VERIFIED_DIR / f"verified-{r['period']}.json", args))
