# Sprint 5 — Exact matching and near-matches (planned Dec 7–11; built Dec 13, 2026)

## Built
- `dbt/` project on DuckDB (dbt-core 1.12, dbt-duckdb 1.11):
  - `int_exact_matches` — one-to-one on txn_id + amount + period, control account only.
    If two GL entries carry the same txn_id, only the earliest matches; the later one stays
    in the queue.
  - `exception_queue` — every unmatched item, status `unreviewed`. Same id and amount on a
    non-control account is paired as `both_mismatch` (hard evidence only).
  - 12 dbt tests, including: every subledger row is matched or queued; every control GL row
    is matched or queued; the queue explains the whole reconciling difference to the cent;
    no item is ever resolved.
- Step 4 script (`transform-quality-check`): loads verified data into DuckDB, runs
  `dbt build`, wraps each queue row in the pydantic `ExceptionItem`.
- `scripts/lib/recon_triage/nearmatch.py` — Splink 5 near-match candidates for one-sided
  subledger items. m/u weights are **fixed in code**, not trained (EM is unstable on ~40
  items, and fixed weights can be defended line by line). Threshold 0.80.
- `scripts/lib/recon_triage/rules.py` — the rules baseline from Chapter 7's definitions;
  abstains as `unexplained` when no rule fires.
- Step 5 script (`run-approved-tools`), Splink + rules only. XGBoost and LLM: Sprint 6.
- `tests/test_match_and_suggest.py`: 11 tests (runs dbt build).

## What actually ran (build environment, 2026-12-13, dev set)
```
[transform-quality-check] PASS   dbt: PASS=18 (6 models + 12 tests)
  matched 308, queued 40 (subledger_only 22, gl_only 12, both_mismatch 6)
[run-approved-tools] PASS
  Splink: 2 candidates, both on 1210-OTHER-RECEIVABLES, probability 0.9987
  rules suggestions: duplicate 8, mapping_error 8, missing_support 7,
                     timing_difference 7, unexplained 10 (10 abstained)
  all items unreviewed: True
Held-out test set (structure only): matched 308, queued 40, 2 candidates
Full suite: 58 passed
```
Splink's 2 candidates are the 2 mapping errors whose GL entry lost its txn_id (planted
noise), which exact matching cannot pair.

## Deliberately not done
- **The rules were not graded against the answer key.** Grading is Sprint 7, after the key
  is frozen (`CLAUDE.md`, `PRE_REGISTRATION.md`). The class counts above are not accuracy.
- The rules were written by the same author as the generator: expect them to look better on
  dev than on the noisier test set.
- Carry-forward and aging across two periods: Sprint 7.

## Video notes
- **Sprint video:** "Exact matches and near-matches." dbt build (18 PASS), 308 matched /
  40 queued, the reconciliation-identity test, then Splink finding the two mis-posted entries.
- **Concept video:** "Record linkage: how to tell two records are the same." Exact vs fuzzy,
  m and u probabilities, why a near-match is a hypothesis, never a match.
