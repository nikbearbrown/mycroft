# Sprint 3 — Seeded data and answer key (planned Nov 23–29; built Dec 13, 2026)

## Built
- `scripts/lib/recon_triage/generate.py` + `scripts/tools/generate-seeded-data.py`: a seeded
  AR subledger, a GL receivables extract and a manifest, with breaks planted from Chapter 7's
  five classes. Two sets from the same generator with different settings:
  - **dev**: seed 42, noise 0.15 — may be inspected while building rules and models
  - **test**: seed 1337, noise 0.30 — held out; graded once, in Sprint 7
- Each set: 336 subledger rows, 328 GL rows, **40 planted breaks (8 per class)**.
- How each class is planted (Chapter 7):
  - timing difference: month-end receipt whose GL entry lands next period
  - mapping error: GL entry on 1210-OTHER-RECEIVABLES instead of the control account
  - duplicate: same transaction posted twice under a *different* id, either side
    (same-id duplicates halt the run instead, per Chapter 7)
  - missing support: manual GL adjustment with no subledger record, or a subledger item
    with no document reference
  - unexplained: one-sided items that fit none of the above
- **Noise:** a share of breaks get misleading cues (a timing difference dated mid-month, a
  missing-support item that still has an invoice id...). Without noise the classes would be
  separable by construction and the evaluation would prove nothing.
- `scripts/lib/recon_triage/answer_key.py` + `scripts/tools/freeze-answer-key.py`: hash the
  keys into `ANSWER-KEY.lock.json`; `--verify` fails if a key changed. CI runs the verify.
- `PRE_REGISTRATION.md`: question, data, approaches and metrics fixed. **Thresholds and
  sign-off are blank — Amruta fills them in.**
- `tests/test_generate.py`: 12 tests, including a leakage guard that fails if any step
  script or model file mentions the answer key.

## What actually ran (build environment, 2026-12-13)
```
dev: 336 subledger rows, 328 GL rows, 40 planted breaks
test: 336 subledger rows, 328 GL rows, 40 planted breaks
pytest tests/test_generate.py: 12 passed
```

## Not done yet — Amruta's steps to close Sprint 3
1. `python scripts/tools/generate-seeded-data.py`
2. Open both answer keys and read them (each item: its ids and its true class).
3. Fill in the thresholds and sign-off in `PRE_REGISTRATION.md`.
4. `python scripts/tools/freeze-answer-key.py --by "Amruta Naik"`
5. Commit the data, keys, lock and signed pre-registration **together**.
- Second reviewer of the keys: none yet (open risk, carried to Sprint 9).

## Video notes
- **Sprint video:** "Test data where I know the answers." Show the five planted break types,
  the counts (8 per class), the noise idea, and the freeze command printing the hashes.
- **Concept video:** "Why you lock the test before the model runs." Pre-registration: fix
  the metrics and the answer key first, or you will unconsciously grade yourself kindly.
