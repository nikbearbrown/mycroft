# Step 2 ingest audit: portfolio-dashboard, set `odd-ticker-script-close`

Source: Portfolio Price Fetcher summary {stocks, summary} (stood in for by frozen sample documents). Type: sample fixtures (five derived from the fetcher's own verified records, seven invented odd hands). Fetched at 2026-12-13T00:00:00Z (sample mode: true).
Records ingested: 1. Rejects: 0.

| File | Kind | SHA-256 (first 12) | What it exercises |
|---|---|---|---|
| odd-ticker-script-close/portfolio-summary.json | invented | 46ea8ec18152 | a ticker containing a closing script tag (no payload), which the workflow concatenates into the page and into the script |

## Rejects

None.

This step ingests; it does not judge. A document with no summary, text where a number belongs, an empty stocks list, a ticker with markup in it or totals that do not add up is ingested like any other. Step 3 judges its shape and step 4 judges the document.

Follows step 1: {"approval_state": "no approval record: live mode (webhook, sub-workflow call) not approved", "checked_at": "2026-10-10T00:00:00+00:00", "file": "logs/portfolio-dashboard-provenance-2026-10-10.json", "found": true, "readable": true, "result": "pass"}
