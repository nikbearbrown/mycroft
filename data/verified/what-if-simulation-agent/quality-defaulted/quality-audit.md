# Step 4 audit: what-if-simulation-agent, fixture set `quality-defaulted`

Requests read from step 3: 3 · verified: 3 · duplicate groups: 0 · rejected: 0 · flags: 8

## Verified records

| Request | Ticker | Growth | Sentiment | Risk | Horizon | Supplied by the workflow | Flags |
|---|---|---|---|---|---|---|---|
| `q06-nothing-but-an-empty-object` | N/A | 0.15 | 0.5 | medium | 1year | 10 of 10 | NO_TICKER, NO_COMPANY, MANY_DEFAULTS |
| `q07-name-and-ticker-only` | EMB | 0.15 | 0.5 | medium | 1year | 8 of 10 | MANY_DEFAULTS |
| `q08-risk-and-unknown-horizon-only` | N/A | 0.15 | 0.5 | high | 1year | 8 of 10 | NO_TICKER, NO_COMPANY, MANY_DEFAULTS, HORIZON_COERCED |

## Flags

| Request | Code | Severity | Detail |
|---|---|---|---|
| `q06-nothing-but-an-empty-object` | NO_TICKER | medium | the request names no ticker; the workflow supplied "N/A" |
| `q06-nothing-but-an-empty-object` | NO_COMPANY | medium | the request names no company; the workflow supplied "Unknown Company" |
| `q06-nothing-but-an-empty-object` | MANY_DEFAULTS | high | 10 of 10 fields were supplied by the workflow (company, ticker, revenue_growth, sentiment_score, risk_appetite, time_horizon, current_price, pe_ratio, debt_equity, market_cap_billions); line: 5 or more |
| `q07-name-and-ticker-only` | MANY_DEFAULTS | high | 8 of 10 fields were supplied by the workflow (revenue_growth, sentiment_score, risk_appetite, time_horizon, current_price, pe_ratio, debt_equity, market_cap_billions); line: 5 or more |
| `q08-risk-and-unknown-horizon-only` | NO_TICKER | medium | the request names no ticker; the workflow supplied "N/A" |
| `q08-risk-and-unknown-horizon-only` | NO_COMPANY | medium | the request names no company; the workflow supplied "Unknown Company" |
| `q08-risk-and-unknown-horizon-only` | MANY_DEFAULTS | high | 8 of 10 fields were supplied by the workflow (company, ticker, revenue_growth, sentiment_score, current_price, pe_ratio, debt_equity, market_cap_billions); line: 5 or more |
| `q08-risk-and-unknown-horizon-only` | HORIZON_COERCED | medium | time_horizon 'weekly' is not one of 3month, 1year, 5year; the workflow used 1year |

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
