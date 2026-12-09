# Run-log entry, 2026-11-30: Portfolio Price Fetcher, run audit across steps 1 to 6 (sample mode)

Written as its own file because this change does not edit any existing file, including `logs/RUN_LOG.md`. A maintainer may paste it there.

- **Recipe:** `recipes/portfolio-price-fetcher.md` (status DRAFT, unchanged).
- **Added:** the run-audit script, its self-test, a run audit (`.md` and `.json`) beside the data for each of the six fixture sets, a one-table summary, this change's README and the self-test results.
- **Inputs:** the invented sample corpus with its two frozen manifests; the run envelope (`as_of` 2026-10-10, sample mode, live calls not approved); the workflow the recipe declares; the committed outputs of steps 1 to 6.
- **Result:** 168 comparisons over six sets, 105 agree, 3 differ, 60 not available; every comparison among steps 2 to 5 agrees where both sides exist; the three differences are step 6's log and report, which take step 2's status from the recipe text (it still marks steps 2, 4 and 6 `[TODO: DEV]` although all six scripts exist and ran; regenerating step 6 gives the same differences); the not-available rows are outputs never produced for a set. Self-test 36 of 36 as expected (includes 23 break tests); outputs byte-identical on rerun; committed audits equal a fresh run.
- **Open:** recipe text and status fields not edited; no gate cleared, no live call made, no approval record; the audit says what it found and a person judges whether it is adequate (see `README-run-audit.md`).
