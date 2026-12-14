# Run audit: Portfolio Price Fetcher, set `quality-duplicate`

Written by `scripts/gigo/portfolio-price-fetcher-run-audit.py` for a person to read. It compares what the six steps left behind; it does not say pass. Whether a difference matters, and whether the numbers a step uses are adequate, is for a person to judge.

**28 comparisons: 21 agree, 1 differ, 6 not available.**

## Where two steps differ

- **L3** (step 6): steps the log says were completed against the steps that have outputs now (steps 1 to 5 by their output files). Left: [1, 3, 4, 6]. Right: [1, 2, 3, 4, 6]. The log lists fewer steps than have outputs; the recipe still marks step(s) [2, 4, 6] [TODO: DEV] (see recipe against scripts below).

## Every comparison

| # | Stage | Compares | Left | Right | Found | Note |
|---|---|---|---|---|---|---|
| C1 | corpus | files in the folder against the files its manifest freezes | ["AMD.json", "GOOGL.json", "META.json", "MSFT.json", "NVDA-restated.json", "NVDA.json"] | ["AMD.json", "GOOGL.json", "META.json", "MSFT.json", "NVDA-restated.json", "NVDA.json"] | agrees | manifest: quality-manifest.json |
| C2 | corpus | each file's SHA-256 against the frozen one | {"files": 6, "changed": []} | {"files": 6, "changed": []} | agrees | files in the folder and in the manifest only |
| I1 | step 2 | corpus files against ingested + rejected | ["AMD.json", "GOOGL.json", "META.json", "MSFT.json", "NVDA-restated.json", "NVDA.json"] | ["AMD.json", "GOOGL.json", "META.json", "MSFT.json", "NVDA-restated.json", "NVDA.json"] | agrees | ingested 6, rejected 0, corpus 6 |
| I2 | step 2 | ingested hashes against the files now on disk | {"ingested": 6, "hash differs": []} | {"ingested": 6, "hash differs": []} | agrees |  |
| I3 | step 2 | step 2's reference to step 1's record: the file named exists | logs/portfolio-price-fetcher-provenance-2026-10-10.json | exists | agrees | what step 1's own record says, quoted not judged: result "pass"; approval state: no approval record: live mode not approved; sample mode only |
| V1 | step 3 | records step 3 saw against the files in the corpus | 6 | 6 | agrees |  |
| V2 | step 3 | promoted + rejected against records seen | 6 | 6 | agrees | promoted 6, rejected 0 |
| V3 | step 3 | step 2's ingested + rejected against step 3's records seen | 6 | 6 | agrees |  |
| V4 | step 3 | every file step 2 rejected is also rejected by step 3 | [] | [] | agrees | step 3 judges more than step 2 does, so it may reject more |
| V5 | step 3 | effective price and its source, recomputed from step 2's ingested body | {"records": 6, "differ": []} | {"records": 6, "differ": []} | agrees | regularMarketPrice unless null, absent or 0, then previousClose |
| Q1 | step 4 | records step 4 saw against step 3's promoted | 6 | 6 | agrees | step 3's promoted_count |
| Q2 | step 4 | verified + rejected against records seen | 6 | 6 | agrees | verified 4, rejected 2, duplicate groups 1 |
| Q3 | step 4 | coverage: present + missing against the tickers the workflow declares | ["AMD", "GOOGL", "META", "MSFT", "NVDA"] | ["AMD", "GOOGL", "META", "MSFT", "NVDA"] | agrees | step 4's own 'expected' list: ['NVDA', 'MSFT', 'GOOGL', 'META', 'AMD'] |
| Q4 | step 4 | every holding step 2 saw no file for is also missing in step 4 | [] | ["NVDA"] | agrees | step 4 may list more, for example a holding whose only files were rejected as conflicting duplicates |
| Q5 | step 4 | each verified price against the price step 3 promoted for that ticker | {"verified": 4, "differ": []} | {"verified": 4, "differ": []} | agrees |  |
| Q6 | step 4 | PRICE_FELL_BACK flags against verified records priced from previousClose | 2 | 2 | agrees |  |
| S1 | step 5 | tickers | — | — | not available | no data/verified/portfolio-price-fetcher/quality-duplicate/portfolio-summary.json (step 5 reads only a set step 3 promoted in full; its committed o... |
| S2 | step 5 | prices | — | — | not available | no data/verified/portfolio-price-fetcher/quality-duplicate/portfolio-summary.json (step 5 reads only a set step 3 promoted in full; its committed o... |
| S3 | step 5 | shares and buy prices against the workflow | — | — | not available | no data/verified/portfolio-price-fetcher/quality-duplicate/portfolio-summary.json (step 5 reads only a set step 3 promoted in full; its committed o... |
| S4 | step 5 | each holding's products recomputed | — | — | not available | no data/verified/portfolio-price-fetcher/quality-duplicate/portfolio-summary.json (step 5 reads only a set step 3 promoted in full; its committed o... |
| S5 | step 5 | totals recomputed | — | — | not available | no data/verified/portfolio-price-fetcher/quality-duplicate/portfolio-summary.json (step 5 reads only a set step 3 promoted in full; its committed o... |
| S6 | step 5 | step 5's log names this set's files | — | — | not available | no data/verified/portfolio-price-fetcher/quality-duplicate/portfolio-summary.json (step 5 reads only a set step 3 promoted in full; its committed o... |
| L1 | step 6 | the log's records_seen against records the last step saw | 6 | 6 | agrees | step 4's record_count |
| L2 | step 6 | the log's counts of rejects, duplicates and flags against step 4's lists | {"rejects": 2, "duplicates": 1, "flags": 3} | {"rejects": 2, "duplicates": 1, "flags": 3} | agrees |  |
| L3 | step 6 | steps the log says were completed against the steps that have outputs now (steps 1 to 5 by their output files) | [1, 3, 4, 6] | [1, 2, 3, 4, 6] | differs | the log lists fewer steps than have outputs; the recipe still marks step(s) [2, 4, 6] [TODO: DEV] (see recipe against scripts below) |
| L4 | step 6 | every path the log names exists | {"named": 14, "missing": []} | {"named": 14, "missing": []} | agrees |  |
| L5 | step 6 | the report's counting sentence against the log and step 4 | {"read": 6, "verified": 4, "of": 5, "flags": 3, "rejects": 2} | {"read": 6, "verified": 4, "of": 5, "flags": 3, "rejects": 2} | agrees | read in the report's run summary |
| L6 | step 6 | the report says step 2 has no script; whether step 2 has an output for this set | report does not say so | step 2 output exists | agrees |  |

## What the steps surfaced

### recipe against scripts

- {"step": 1, "name": "Verify provenance", "script": "scripts/tools/portfolio-price-fetcher-verify-provenance.py", "script exists": true, "recipe still marks it [TODO: DEV]": false}
- {"step": 2, "name": "Ingest declared inputs", "script": "scripts/ingest/portfolio-price-fetcher-ingest-inputs.py", "script exists": true, "recipe still marks it [TODO: DEV]": true}
- {"step": 3, "name": "Validate data shape", "script": "scripts/gigo/portfolio-price-fetcher-validate-data-shape.py", "script exists": true, "recipe still marks it [TODO: DEV]": false}
- {"step": 4, "name": "Transform and quality check", "script": "scripts/gigo/portfolio-price-fetcher-transform-quality-check.py", "script exists": true, "recipe still marks it [TODO: DEV]": true}
- {"step": 5, "name": "Run approved tools", "script": "scripts/tools/portfolio-price-fetcher-run-approved-tools.py", "script exists": true, "recipe still marks it [TODO: DEV]": false}
- {"step": 6, "name": "Produce human report", "script": "scripts/tools/portfolio-price-fetcher-produce-human-report.py", "script exists": true, "recipe still marks it [TODO: DEV]": true}

### step 2 naming ledger

- holdings declared: ["AMD", "GOOGL", "META", "MSFT", "NVDA"]
- holdings with no file named for them: []
- files named for no declared holding: []

### step 2 rejects

none

### step 3 rejects

none

### step 4 flags

- by code: {"HOLDING_MISSING": 1, "PRICE_FELL_BACK": 2}
- all:
  - {"ticker": "NVDA", "code": "HOLDING_MISSING", "severity": "high", "detail": "no verified price for NVDA (its records conflict (see rejects)); the portfolio summary would leave out 50 shares, cost basis 22,500.00"}
  - {"ticker": "GOOGL", "code": "PRICE_FELL_BACK", "severity": "medium", "detail": "regularMarketPrice was null; the previous close 166.0 was used, so this is yesterday's price, not today's"}
  - {"ticker": "META", "code": "PRICE_FELL_BACK", "severity": "medium", "detail": "regularMarketPrice was 0; the previous close 590.0 was used, so this is yesterday's price, not today's"}

### step 4 duplicates

- {"ticker": "NVDA", "files": ["NVDA-restated.json", "NVDA.json"], "identical": false, "action": "rejected every record for this ticker; a person decides which is right"}

### step 4 rejects

- {"file": "NVDA-restated.json", "reason": "conflicting records for NVDA: 530.0 (NVDA-restated.json) vs 504.5625 (NVDA.json)"}
- {"file": "NVDA.json", "reason": "conflicting records for NVDA: 530.0 (NVDA-restated.json) vs 504.5625 (NVDA.json)"}

### step 4 coverage

- expected: ["NVDA", "MSFT", "GOOGL", "META", "AMD"]
- present: ["MSFT", "GOOGL", "META", "AMD"]
- missing: ["NVDA"]

### step 6

- agent log: logs/portfolio-price-fetcher-2026-11-17-quality-duplicate.json
- report: reports/generated/portfolio-price-fetcher-2026-11-17-quality-duplicate.md
- gate_decisions recorded in the log: 0
- todo_items in the log: 3
- stop_conditions listed: 4

### gate decisions on file for this recipe

none

## Not looked at

- Whether the three quality lines (a 15% day move; 3 times and one third of the buy price) suit a real portfolio.
- Anything about live data: every price here is invented, and no live call, approval record or credential is involved.
- Whether the manifests list the right fixtures, and whether any gate has been cleared by a person (see the gate decisions above).

## Inputs read (SHA-256, first 12 characters)

- `data/mycroft-main/n8n-workflows/originals/n8n_Workflows/Portfolio_Visualization_Agent/Portfolio Price Fetcher.json` 74dd5d900358
- `data/raw/portfolio-price-fetcher/ingest/quality-duplicate/ingested.json` ccaf59204e18
- `data/raw/portfolio-price-fetcher/run-envelope.json` 3034740d152d
- `data/raw/portfolio-price-fetcher/sample/manifest.json` c6269ca18785
- `data/raw/portfolio-price-fetcher/sample/quality-duplicate/AMD.json` 532888a5c92e
- `data/raw/portfolio-price-fetcher/sample/quality-duplicate/GOOGL.json` dbc623c1b7a4
- `data/raw/portfolio-price-fetcher/sample/quality-duplicate/META.json` aa1eaca6a180
- `data/raw/portfolio-price-fetcher/sample/quality-duplicate/MSFT.json` d51610de8e6b
- `data/raw/portfolio-price-fetcher/sample/quality-duplicate/NVDA-restated.json` 4e18428b4e96
- `data/raw/portfolio-price-fetcher/sample/quality-duplicate/NVDA.json` 2633560d6573
- `data/raw/portfolio-price-fetcher/sample/quality-manifest.json` 18f941fddae8
- `data/verified/portfolio-price-fetcher/quality-duplicate/quality-checked.json` b44615b7e791
- `data/verified/portfolio-price-fetcher/quality-duplicate/validated.json` bbb72bb3c730
- `logs/portfolio-price-fetcher-2026-11-17-quality-duplicate.json` 0ee6eedeb5eb
- `recipes/portfolio-price-fetcher.md` 74fa35d9fcfa
- `reports/generated/portfolio-price-fetcher-2026-11-17-quality-duplicate.md` 6ce8662303cd
