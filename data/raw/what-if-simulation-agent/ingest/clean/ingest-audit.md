# Step 2 ingest audit: what-if-simulation-agent, set `clean`

Source: Simulation request webhook (stood in for by invented sample requests). Type: sample fixtures (invented simulation requests, shaped as the workflow's webhook receives them). Fetched at 2026-10-17 (sample mode: true).
Records ingested: 15. Rejects: 0.

| File | Manifest | SHA-256 (first 12) | Top-level type | Kind |
|---|---|---|---|---|
| clean/c01-strong-buy-on-the-thresholds.json | manifest.json | 52fedba781e4 | object | clean |
| clean/c02-growth-ignored-by-the-market.json | manifest.json | 3e5207375554 | object | clean |
| clean/c03-bubble-risk.json | manifest.json | e75dd3a97322 | object | clean |
| clean/c04-hold-on-both-lower-thresholds.json | manifest.json | ea012b6686f2 | object | clean |
| clean/c05-both-bearish.json | manifest.json | ea429fb6c32b | object | clean |
| clean/c06-empty-body-all-defaults.json | manifest.json | ca3d163bab05 | object | clean |
| clean/c07-webhook-body-wrapper.json | manifest.json | cff0363eaf17 | object | clean |
| clean/c08-text-numbers-and-mixed-case.json | manifest.json | 38da03a832ab | object | clean |
| clean/c09-unknown-horizon-and-blank-name.json | manifest.json | a17b8f9096b9 | object | clean |
| clean/c10-rounding-ties-js-vs-python.json | manifest.json | 130c84c2a661 | object | clean |
| clean/c11-aggressive-on-its-limits.json | manifest.json | 72a401990174 | object | clean |
| clean/c12-zero-values-are-values.json | manifest.json | 48929e490fdf | object | clean |
| clean/c13-another-tie-65-and-a-half.json | manifest.json | b7baed9fe99d | object | clean |
| clean/c14-low-growth-middling-sentiment.json | manifest.json | 80becae945f1 | object | clean |
| clean/c15-medium-growth-high-sentiment.json | manifest.json | 31d850b16b5f | object | clean |

## Rejects

None.

## File ledger (names, extensions and top-level types only)

- Files in the folder: 15; by extension: .json x 15.
- Top-level JSON types among the ingested files: object x 15.
- Files not ingested: none.

This step ingests; it does not judge. A request with no fields, a value outside the workflow's range, a list where an object belongs, or a second request for a ticker is ingested like any other. Step 3 judges each request and step 4 judges the set.

Follows step 1: {"approval_state": "none (sample mode; no live action requested)", "chain_match": true, "checked_at": "2026-10-17T12:00:00+00:00", "file": "logs/what-if-simulation-agent-provenance-2026-10-17.json", "fixtures_ok": true, "found": true, "node_table_match": true, "readable": true}
