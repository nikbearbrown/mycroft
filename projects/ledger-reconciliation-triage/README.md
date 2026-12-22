# Ledger Reconciliation Triage

A Mycroft recipe (book Chapter 7). It reconciles an AR subledger to the GL AR control
account, clears exact matches with no AI, suggests a reason for every unmatched item, and
stops for an accountant to decide. **The machine prepares; the human decides.**

**Status:** DRAFT, 6 typed TODOs open (Sprint 5 of 9 done). Steps 1-4 run end to end on
seeded sample data; step 5 runs Splink + rules; XGBoost and LLM are Sprint 6; the human
report is Sprint 8. No accuracy claim yet: grading is Sprint 7, after the answer key is frozen.

## Quick start

```bash
python -m venv .venv
source .venv/Scripts/activate            # Windows Git Bash  (Linux/Mac: .venv/bin/activate)
pip install -r requirements.txt
pytest -q                                # 58 tests
python scripts/tools/generate-seeded-data.py
bash scripts/run-sample.sh               # steps 1-5, ends HALT-AWAITING-HUMAN
```

## The steps

| # | Step | Script | Built |
|---|---|---|---|
| 1 | Verify provenance | `scripts/tools/...-verify-provenance.py` | Sprint 4 |
| 2 | Ingest inputs | `scripts/ingest/...-ingest-inputs.py` | Sprint 4 |
| 3 | Validate shape (pydantic, pandera, control totals) | `scripts/gigo/...-validate-data-shape.py` | Sprint 4 |
| 4 | Deterministic match (dbt on DuckDB) | `scripts/gigo/...-transform-quality-check.py` | Sprint 5 |
| 5 | Suggest a class (Splink + rules; XGBoost and LLM next) | `scripts/tools/...-run-approved-tools.py` | Sprint 5 / 6 |
| 6 | Human report | — | Sprint 8 |

Any step that finds a problem halts with exit code 2, writes `logs/...-HALT.json`, and
prints `HALT-AWAITING-HUMAN`.

## Layout

| Path | What |
|---|---|
| `recipes/` | the recipe file: intent, steps, gates, output contract, open TODOs |
| `scripts/lib/recon_triage/` | shared code: schema, generator, steps, matching, Splink, rules |
| `scripts/ingest/`, `scripts/gigo/`, `scripts/tools/` | step scripts (the recipe's paths) |
| `dbt/` | exact matching and the exception queue, with dbt tests |
| `tests/` | pytest: schema, generator, break tests, matching and suggestions |
| `data/fixtures/seeded/{dev,test}/` | seeded sample data (generated) |
| `data/fixtures/answer-keys/` | answer keys + `ANSWER-KEY.lock.json` (never read by a step) |
| `PRE_REGISTRATION.md` | metrics and thresholds fixed before grading |
| `sprints/` | one note per sprint: what was built and what actually ran |
| `SCOPING.md` | Sprint 1 gap analysis and choice of recipe |

## Honest limits
- All data is synthetic. Results describe this generator, not real ledgers.
- The same author wrote the generator, the rules and the answer key; the held-out test set
  (more noise) and a second reviewer of the key are the guards.
- Docker and the GitHub Actions workflow are written but were not run in the build
  environment; check the Actions tab after pushing.
