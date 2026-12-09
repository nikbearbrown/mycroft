# Step 4 audit: what-if-simulation-agent, fixture set `quality-extreme`

Requests read from step 3: 4 · verified: 4 · duplicate groups: 0 · rejected: 0 · flags: 5

## Verified records

| Request | Ticker | Growth | Sentiment | Risk | Horizon | Supplied by the workflow | Flags |
|---|---|---|---|---|---|---|---|
| `q09-pe-four-hundred` | FTR | 0.4 | 0.7 | high | 1year | 0 of 10 | EXTREME_VALUE |
| `q10-growth-nineteen-and-debt-eight` | GLH | 19.5 | 0.9 | medium | 5year | 0 of 10 | EXTREME_VALUE |
| `q11-zeros-and-text` | HLP | 0.12 | 0.5 | low | 1year | 0 of 10 | TEXT_NUMBER, ZERO_VALUE |
| `q12-sitting-on-thresholds` | IVB | 0.1 | 0.4 | medium | 1year | 0 of 10 | THRESHOLD_EDGE |

## Flags

| Request | Code | Severity | Detail |
|---|---|---|---|
| `q09-pe-four-hundred` | EXTREME_VALUE | medium | pe_ratio 400 > 150 |
| `q10-growth-nineteen-and-debt-eight` | EXTREME_VALUE | medium | debt_equity 8 > 5; revenue_growth 19.5 > 5 |
| `q11-zeros-and-text` | TEXT_NUMBER | low | sent as text: revenue_growth='0.12', sentiment_score='0.5' |
| `q11-zeros-and-text` | ZERO_VALUE | medium | current_price, pe_ratio, market_cap_billions is exactly 0; the workflow keeps a zero as a value |
| `q12-sitting-on-thresholds` | THRESHOLD_EDGE | low | on a Sim 1 threshold: revenue_growth=0.1, sentiment_score=0.4; one rounding difference changes the signal |

## Duplicates and rejects

| Ticker | Requests | Identical | Action |
|---|---|---|---|
| (none) | | | |

Rejects: none.

## Notes

- The numeric lines are ours, a judgment, not the workflow's: 5 or more defaulted fields, P/E over 150, debt/equity over 5, revenue growth over 5. A flag asks a person to look; it is not a verdict.
- Every request in the sample corpus is invented. These checks say nothing about any real company.
- Step 5 still reads step 3's output; this step's verified_records are written beside it for the report and the audit to cross-check.

This audit reports what it found; it does not say pass. Whether a flag matters, and which of two conflicting requests is right, is a human call (gate 3).
