# Sprint 4 — Ingest, validation and CI (planned Nov 30–Dec 4; built Dec 13, 2026)

## Built
- `scripts/lib/recon_triage/steps.py` and the three step scripts at the recipe's paths:
  1. **verify-provenance** — both files exist, SHA-256 recorded; stops if entity or period
     differ between the extracts, or if the mode is not `sample`.
  2. **ingest-inputs** — reads both CSVs read-only, every value kept as text; stops on a
     header mismatch.
  3. **validate-data-shape** — pydantic on every row; pandera on the whole file (unique ids,
     period, posting dates inside the period, currency); row counts and control totals tied
     to what the source system reported. Reports **every** finding, then stops.
- A halt writes `logs/...-HALT.json`, prints `HALT-AWAITING-HUMAN`, exits with code 2.
- `tests/test_steps.py`: 12 break tests — period mismatch, entity mismatch, missing file,
  live mode, missing column, same-id duplicate, truncated export, 3-decimal amount, date
  outside the period, multiple findings at once, and the script's exit code + halt log.
- `scripts/run-sample.sh`, `Dockerfile`, `.dockerignore`, `.github/workflows/ci.yml`
  (tests → generate data → verify answer-key lock → steps 1-5; plus a Docker job).

## What actually ran (build environment, 2026-12-13)
```
[verify-provenance] PASS
[ingest-inputs] PASS
[validate-data-shape] PASS
  subledger: 336 rows, export total 773559.44 = system reported 773559.44 (difference 0.00)
  gl:        328 rows, export total 920092.97 = system reported 920092.97 (difference 0.00)
pytest tests/test_steps.py: 12 passed
```

## Not verified
- **Docker was not built and CI was not run** — no Docker or GitHub runner in the build
  environment. Push to the personal repo and check the Actions tab; report the real result.
- GitHub only runs workflows from the repo root, so CI runs in `ledger-reconciliation-triage`,
  not inside the Mycroft fork's `projects/` folder.

## Video notes
- **Sprint video:** "Stopping bad data at the door." Run the clean data (PASS, totals tie to
  the cent), then plant a truncated export and a period mismatch and show the halts.
- **Concept video:** "Control totals, the oldest data check there is." Why the export must
  agree with its own source system before any matching.
