# Step 4 audit: what-if-simulation-agent, fixture set `quality-duplicate`

Requests read from step 3: 5 · verified: 2 · duplicate groups: 2 · rejected: 2 · flags: 0

## Verified records

| Request | Ticker | Growth | Sentiment | Risk | Horizon | Supplied by the workflow | Flags |
|---|---|---|---|---|---|---|---|
| `q03-birch-first` | BFS | 0.3 | 0.3 | high | 5year | 0 of 10 | none |
| `q05-cobalt-single` | CVL | 0.05 | 0.8 | medium | 3month | 0 of 10 | none |

## Flags

| Request | Code | Severity | Detail |
|---|---|---|---|
| (none) | | | |

## Duplicates and rejects

| Ticker | Requests | Identical | Action |
|---|---|---|---|
| ALD | q01-alder-first, q02-alder-restated | False | rejected every request for this ticker; a person decides which is right |
| BFS | q03-birch-first, q04-birch-resubmitted | True | kept q03-birch-first, collapsed the rest |

| Rejected request | Reason |
|---|---|
| `q01-alder-first` | conflicting requests for ALD: revenue_growth: 0.22 (q01-alder-first) vs 0.27 (q02-alder-restated) |
| `q02-alder-restated` | conflicting requests for ALD: revenue_growth: 0.22 (q01-alder-first) vs 0.27 (q02-alder-restated) |

## Notes

- The numeric lines are ours, a judgment, not the workflow's: 5 or more defaulted fields, P/E over 150, debt/equity over 5, revenue growth over 5. A flag asks a person to look; it is not a verdict.
- Every request in the sample corpus is invented. These checks say nothing about any real company.
- Step 5 still reads step 3's output; this step's verified_records are written beside it for the report and the audit to cross-check.

This audit reports what it found; it does not say pass. Whether a flag matters, and which of two conflicting requests is right, is a human call (gate 3).
