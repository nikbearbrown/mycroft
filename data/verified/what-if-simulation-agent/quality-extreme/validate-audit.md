# Validate data shape: what-if-simulation-agent, `quality-extreme`

Written by `scripts/gigo/what-if-simulation-agent-validate-data-shape.py`. This audit says what was found; it does not say pass.

- Folder read: `data/raw/what-if-simulation-agent/sample/quality-extreme` (sample mode, invented requests)
- Requests in: 4; accepted: 4; rejected: 0
- Contract: the workflow's `Parse & Validate Input` node (defaults, then five rules, same messages). One stated addition: numeric fields must be finite.
- Open question for the maintainers, not a finding: in JavaScript a value that parses to NaN passes every comparison, so the node's own rules accept it; this gate rejects it so that no simulation runs on a non-number.

## Accepted

| Request | Fields filled by the workflow's defaults |
|---|---|
| `q09-pe-four-hundred` | none |
| `q10-growth-nineteen-and-debt-eight` | none |
| `q11-zeros-and-text` | none |
| `q12-sitting-on-thresholds` | none |

## What this audit did not look at

- Whether any request describes a real company: every one is invented.
- Anything past the input rules (the simulators run in step 5).
