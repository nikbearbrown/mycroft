#!/usr/bin/env bash
# Runs steps 1-5 on the seeded dev data. Stops at the first halt (exit code 2).
set -euo pipefail
cd "$(dirname "$0")/.."
python scripts/tools/subledger-to-gl-reconciliation-triage-verify-provenance.py --sample
python scripts/ingest/subledger-to-gl-reconciliation-triage-ingest-inputs.py --sample
python scripts/gigo/subledger-to-gl-reconciliation-triage-validate-data-shape.py --sample
python scripts/gigo/subledger-to-gl-reconciliation-triage-transform-quality-check.py --sample
python scripts/tools/subledger-to-gl-reconciliation-triage-run-approved-tools.py --sample
echo "Steps 1-5 done. Step 6 (human report) arrives in Sprint 8. HALT-AWAITING-HUMAN"
