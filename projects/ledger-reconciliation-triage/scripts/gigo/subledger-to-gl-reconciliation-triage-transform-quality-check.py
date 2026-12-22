"""Step 4 — Deterministic match (dbt on DuckDB). Usage: python scripts/gigo/subledger-to-gl-reconciliation-triage-transform-quality-check.py --sample"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "lib"))
from recon_triage.cli import VERIFIED_DIR, parser, read_json, run  # noqa: E402
from recon_triage.match import deterministic_match  # noqa: E402
from recon_triage.steps import load_manifest  # noqa: E402

args = parser(__doc__).parse_args()
period = load_manifest(Path(args.input))["period"]
verified = read_json(VERIFIED_DIR / f"verified-{period}.json")
sys.exit(run("transform-quality-check",
             lambda: deterministic_match(verified, VERIFIED_DIR / f"recon-{period}.duckdb"),
             lambda r: VERIFIED_DIR / f"exceptions-{period}.json", args))
