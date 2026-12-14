# Step 2 ingest audit: what-if-simulation-agent, set `defective`

Source: Simulation request webhook (stood in for by invented sample requests). Type: sample fixtures (invented simulation requests, shaped as the workflow's webhook receives them). Fetched at 2026-10-17 (sample mode: true).
Records ingested: 9. Rejects: 1.

| File | Manifest | SHA-256 (first 12) | Top-level type | Kind |
|---|---|---|---|---|
| defective/d01-growth-above-20.json | manifest.json | ea895909886c | object | defective |
| defective/d02-sentiment-above-1.json | manifest.json | 50673927b071 | object | defective |
| defective/d03-unknown-risk-appetite.json | manifest.json | 8c4dcc912666 | object | defective |
| defective/d04-negative-pe.json | manifest.json | 7e8fe1009a40 | object | defective |
| defective/d05-negative-debt-equity.json | manifest.json | d40f6252dfba | object | defective |
| defective/d06-two-rules-broken-at-once.json | manifest.json | 1ffdb09e77c0 | object | defective |
| defective/d07-growth-is-not-a-number.json | manifest.json | ac16c04965d7 | object | defective |
| defective/d08-sentiment-is-empty-text.json | manifest.json | d153ef0b2000 | object | defective |
| defective/d09-payload-is-a-list.json | manifest.json | fbcd098215e9 | array | defective |

## Rejects

- `defective/d10-truncated-json.txt`: not valid JSON (Expecting ',' delimiter)

## File ledger (names, extensions and top-level types only)

- Files in the folder: 10; by extension: .json x 9, .txt x 1.
- Top-level JSON types among the ingested files: array x 1, object x 8.
- Files not ingested: defective/d10-truncated-json.txt.

This step ingests; it does not judge. A request with no fields, a value outside the workflow's range, a list where an object belongs, or a second request for a ticker is ingested like any other. Step 3 judges each request and step 4 judges the set.

Follows step 1: {"approval_state": "none (sample mode; no live action requested)", "chain_match": true, "checked_at": "2026-10-17T12:00:00+00:00", "file": "logs/what-if-simulation-agent-provenance-2026-10-17.json", "fixtures_ok": true, "found": true, "node_table_match": true, "readable": true}
