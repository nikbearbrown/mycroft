# Step 2 ingest audit: what-if-simulation-agent, set `quality-duplicate`

Source: Simulation request webhook (stood in for by invented sample requests). Type: sample fixtures (invented simulation requests, shaped as the workflow's webhook receives them). Fetched at 2026-10-17 (sample mode: true).
Records ingested: 5. Rejects: 0.

| File | Manifest | SHA-256 (first 12) | Top-level type | Kind |
|---|---|---|---|---|
| quality-duplicate/q01-alder-first.json | quality-manifest.json | a69032d65b38 | object | - |
| quality-duplicate/q02-alder-restated.json | quality-manifest.json | 1745b20135e4 | object | - |
| quality-duplicate/q03-birch-first.json | quality-manifest.json | 6f8a6c3bce48 | object | - |
| quality-duplicate/q04-birch-resubmitted.json | quality-manifest.json | 2103ef3dc6fa | object | - |
| quality-duplicate/q05-cobalt-single.json | quality-manifest.json | 41b9bb1c82a0 | object | - |

## Rejects

None.

## File ledger (names, extensions and top-level types only)

- Files in the folder: 5; by extension: .json x 5.
- Top-level JSON types among the ingested files: object x 5.
- Files not ingested: none.

This step ingests; it does not judge. A request with no fields, a value outside the workflow's range, a list where an object belongs, or a second request for a ticker is ingested like any other. Step 3 judges each request and step 4 judges the set.

Follows step 1: {"approval_state": "none (sample mode; no live action requested)", "chain_match": true, "checked_at": "2026-10-17T12:00:00+00:00", "file": "logs/what-if-simulation-agent-provenance-2026-10-17.json", "fixtures_ok": true, "found": true, "node_table_match": true, "readable": true}
