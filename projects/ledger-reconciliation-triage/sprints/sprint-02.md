# Sprint 2 — Recipe spec, scaffold and schema (Nov 16–22, 2026)

## Built
- Repo scaffold that mirrors the Mycroft layout (`recipes/`, `scripts/ingest|gigo|tools/`,
  `data/raw|verified/`, `logs/`, `reports/generated/`), so it copies into the fork unchanged.
- `recipes/subledger-to-gl-reconciliation-triage.md`: status DRAFT, six steps, six phase
  gates, output contract, stop conditions, Snickerdoodle tables. 11 typed TODOs, counted.
- `scripts/lib/recon_triage/schema.py`: pydantic models `SubledgerRow`, `GLRow`,
  `Suggestion`, `ExceptionItem`, plus the five exception classes and review statuses.
- `tests/test_schema.py`: 18 tests (24 cases with parameters).
- `README.md`, `CLAUDE.md`, `requirements.txt`, `pytest.ini`, `.gitignore`.

## Rules the schema enforces
- Money is Decimal with two places; floats are rejected.
- Unknown columns are rejected, not silently dropped.
- Every exception item starts `unreviewed`.
- Only a named reviewer with a written note can confirm or reclassify (P4, P7).
- A model that abstains must say `unexplained`.

## What actually ran
- `pytest -v`: **23 passed** (run 2026-12-13 in the build environment, Python 3.13,
  pydantic 2.13). 18 test functions; parametrized cases make 23. Rerun locally and paste
  your own result here before marking Sprint 2 Done.

## Not done yet
- No step scripts (Sprint 4 onward). No data (Sprint 3).

## Video notes
- **Sprint video:** "Walking through the recipe and the schema." Show the recipe
  frontmatter (DRAFT, 11 TODOs), the six steps, then run `pytest -v` on screen and show
  a deliberate break: a float amount and a review with no reviewer, both refused.
- **Concept video:** "Data contracts: why a schema is a promise." Why rejecting bad data
  loudly beats fixing it quietly, using the float-money and unknown-column examples.

## Next (Sprint 3, Nov 23–29)
Seeded data generator with injected breaks; answer key frozen and hashed;
`PRE_REGISTRATION.md`.
