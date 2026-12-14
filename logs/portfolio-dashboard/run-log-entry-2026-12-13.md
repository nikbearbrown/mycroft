## 2026-12-13: portfolio-dashboard: steps 2 to 6, render check and run audit (sample mode)

- **Recipe:** `recipes/portfolio-dashboard.md` (unedited; still DRAFT, `todos_open: 5`).
- **Inputs:** twelve frozen sample summaries (five derived from the Portfolio Price Fetcher's own verified records, seven invented odd hands), SHA-256 in `data/raw/portfolio-dashboard/sample/manifest.json`.
- **Outputs:** ingest, validate and quality-check files per set; a page for each of the eight sets that reached step 5; `parity-check.json`; `render-check.{json,md}`; a run audit per set and `run-audit-summary.md`; a report and log for three sets; three self-test result files.
- **Result:** the port equals the original JavaScript (Node) on 11 of 12 sets, both throw on the twelfth, 0 differences on 400 generated summaries; run audit 256 comparisons, 163 agree, 0 differ, 93 not available; self-tests 33/33, 34/34, 23/23 (63 deliberate breaks).
- **Open:** no live call and no approval record; the recipe's TODOs and status are for a maintainer to close; a browser was not used. See `logs/portfolio-dashboard/README-steps-2-to-6-and-run-audit.md`.
