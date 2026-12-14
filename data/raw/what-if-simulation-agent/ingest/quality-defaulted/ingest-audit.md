# Step 2 ingest audit: what-if-simulation-agent, set `quality-defaulted`

Source: Simulation request webhook (stood in for by invented sample requests). Type: sample fixtures (invented simulation requests, shaped as the workflow's webhook receives them). Fetched at 2026-10-17 (sample mode: true).
Records ingested: 3. Rejects: 0.

| File | Manifest | SHA-256 (first 12) | Top-level type | Kind |
|---|---|---|---|---|
| quality-defaulted/q06-nothing-but-an-empty-object.json | quality-manifest.json | 3b039bdc9dc4 | object | - |
| quality-defaulted/q07-name-and-ticker-only.json | quality-manifest.json | e5ff5efc14df | object | - |
| quality-defaulted/q08-risk-and-unknown-horizon-only.json | quality-manifest.json | 72d2c3f19bb3 | object | - |

## Rejects

None.

## File ledger (names, extensions and top-level types only)

- Files in the folder: 3; by extension: .json x 3.
- Top-level JSON types among the ingested files: object x 3.
- Files not ingested: none.

This step ingests; it does not judge. A request with no fields, a value outside the workflow's range, a list where an object belongs, or a second request for a ticker is ingested like any other. Step 3 judges each request and step 4 judges the set.

Follows step 1: {"approval_state": "none (sample mode; no live action requested)", "chain_match": true, "checked_at": "2026-10-17T12:00:00+00:00", "file": "logs/what-if-simulation-agent-provenance-2026-10-17.json", "fixtures_ok": true, "found": true, "node_table_match": true, "readable": true}
