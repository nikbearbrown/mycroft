# Step 2 ingest audit: what-if-simulation-agent, set `quality-extreme`

Source: Simulation request webhook (stood in for by invented sample requests). Type: sample fixtures (invented simulation requests, shaped as the workflow's webhook receives them). Fetched at 2026-10-17 (sample mode: true).
Records ingested: 4. Rejects: 0.

| File | Manifest | SHA-256 (first 12) | Top-level type | Kind |
|---|---|---|---|---|
| quality-extreme/q09-pe-four-hundred.json | quality-manifest.json | 5ab7a96fd8d3 | object | - |
| quality-extreme/q10-growth-nineteen-and-debt-eight.json | quality-manifest.json | 765cebc90519 | object | - |
| quality-extreme/q11-zeros-and-text.json | quality-manifest.json | f6acfa2e9cab | object | - |
| quality-extreme/q12-sitting-on-thresholds.json | quality-manifest.json | e3deeb6f3bd6 | object | - |

## Rejects

None.

## File ledger (names, extensions and top-level types only)

- Files in the folder: 4; by extension: .json x 4.
- Top-level JSON types among the ingested files: object x 4.
- Files not ingested: none.

This step ingests; it does not judge. A request with no fields, a value outside the workflow's range, a list where an object belongs, or a second request for a ticker is ingested like any other. Step 3 judges each request and step 4 judges the set.

Follows step 1: {"approval_state": "none (sample mode; no live action requested)", "chain_match": true, "checked_at": "2026-10-17T12:00:00+00:00", "file": "logs/what-if-simulation-agent-provenance-2026-10-17.json", "fixtures_ok": true, "found": true, "node_table_match": true, "readable": true}
