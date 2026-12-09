# Validate data shape: what-if-simulation-agent, `quality-defaulted`

Written by `scripts/gigo/what-if-simulation-agent-validate-data-shape.py`. This audit says what was found; it does not say pass.

- Folder read: `data/raw/what-if-simulation-agent/sample/quality-defaulted` (sample mode, invented requests)
- Requests in: 3; accepted: 3; rejected: 0
- Contract: the workflow's `Parse & Validate Input` node (defaults, then five rules, same messages). One stated addition: numeric fields must be finite.
- Open question for the maintainers, not a finding: in JavaScript a value that parses to NaN passes every comparison, so the node's own rules accept it; this gate rejects it so that no simulation runs on a non-number.

## Accepted

| Request | Fields filled by the workflow's defaults |
|---|---|
| `q06-nothing-but-an-empty-object` | company, ticker, revenue_growth, sentiment_score, risk_appetite, time_horizon, current_price, pe_ratio, debt_equity, market_cap_billions |
| `q07-name-and-ticker-only` | revenue_growth, sentiment_score, risk_appetite, time_horizon, current_price, pe_ratio, debt_equity, market_cap_billions |
| `q08-risk-and-unknown-horizon-only` | company, ticker, revenue_growth, sentiment_score, current_price, pe_ratio, debt_equity, market_cap_billions |

## What this audit did not look at

- Whether any request describes a real company: every one is invented.
- Anything past the input rules (the simulators run in step 5).
