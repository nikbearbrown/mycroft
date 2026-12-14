# Step 4 audit: what-if-simulation-agent, fixture set `clean`

Requests read from step 3: 15 · verified: 15 · duplicate groups: 0 · rejected: 0 · flags: 10

## Verified records

| Request | Ticker | Growth | Sentiment | Risk | Horizon | Supplied by the workflow | Flags |
|---|---|---|---|---|---|---|---|
| `c01-strong-buy-on-the-thresholds` | ALD | 0.25 | 0.65 | low | 1year | 0 of 10 | THRESHOLD_EDGE |
| `c02-growth-ignored-by-the-market` | BFS | 0.3 | 0.3 | high | 5year | 0 of 10 | none |
| `c03-bubble-risk` | CVL | 0.05 | 0.8 | medium | 3month | 0 of 10 | none |
| `c04-hold-on-both-lower-thresholds` | DMF | 0.1 | 0.4 | medium | 3month | 0 of 10 | THRESHOLD_EDGE |
| `c05-both-bearish` | ELM | -0.2 | 0.1 | low | 1year | 0 of 10 | none |
| `c06-empty-body-all-defaults` | N/A | 0.15 | 0.5 | medium | 1year | 10 of 10 | NO_TICKER, NO_COMPANY, MANY_DEFAULTS |
| `c07-webhook-body-wrapper` | FWL | 0.4 | 0.5 | medium | 1year | 0 of 10 | none |
| `c08-text-numbers-and-mixed-case` | GHL | 0.18 | 0.55 | high | 5year | 0 of 10 | TEXT_NUMBER |
| `c09-unknown-horizon-and-blank-name` | N/A | 0.12 | 0.45 | low | 1year | 2 of 10 | NO_TICKER, NO_COMPANY, HORIZON_COERCED |
| `c10-rounding-ties-js-vs-python` | HWO | 0.125 | 0.345 | medium | 1year | 0 of 10 | none |
| `c11-aggressive-on-its-limits` | IRB | 0.05 | 0.35 | high | 1year | 0 of 10 | none |
| `c12-zero-values-are-values` | JQY | 5 | 0.875 | medium | 1year | 0 of 10 | ZERO_VALUE |
| `c13-another-tie-65-and-a-half` | KBY | 0.655 | 0.655 | high | 5year | 0 of 10 | none |
| `c14-low-growth-middling-sentiment` | LKD | 0.08 | 0.5 | low | 5year | 0 of 10 | none |
| `c15-medium-growth-high-sentiment` | MLF | 0.18 | 0.7 | medium | 1year | 0 of 10 | none |

## Flags

| Request | Code | Severity | Detail |
|---|---|---|---|
| `c01-strong-buy-on-the-thresholds` | THRESHOLD_EDGE | low | on a Sim 1 threshold: revenue_growth=0.25, sentiment_score=0.65; one rounding difference changes the signal |
| `c04-hold-on-both-lower-thresholds` | THRESHOLD_EDGE | low | on a Sim 1 threshold: revenue_growth=0.1, sentiment_score=0.4; one rounding difference changes the signal |
| `c06-empty-body-all-defaults` | NO_TICKER | medium | the request names no ticker; the workflow supplied "N/A" |
| `c06-empty-body-all-defaults` | NO_COMPANY | medium | the request names no company; the workflow supplied "Unknown Company" |
| `c06-empty-body-all-defaults` | MANY_DEFAULTS | high | 10 of 10 fields were supplied by the workflow (company, ticker, revenue_growth, sentiment_score, risk_appetite, time_horizon, current_price, pe_ratio, debt_equity, market_cap_billions); line: 5 or more |
| `c08-text-numbers-and-mixed-case` | TEXT_NUMBER | low | sent as text: revenue_growth='0.18', sentiment_score='0.55', current_price='52.10', pe_ratio='30', debt_equity='0.9', market_cap_billions='9' |
| `c09-unknown-horizon-and-blank-name` | NO_TICKER | medium | the request names no ticker; the workflow supplied "N/A" |
| `c09-unknown-horizon-and-blank-name` | NO_COMPANY | medium | the request names no company; the workflow supplied "Unknown Company" |
| `c09-unknown-horizon-and-blank-name` | HORIZON_COERCED | medium | time_horizon 'weekly' is not one of 3month, 1year, 5year; the workflow used 1year |
| `c12-zero-values-are-values` | ZERO_VALUE | medium | current_price, pe_ratio, market_cap_billions is exactly 0; the workflow keeps a zero as a value |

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
