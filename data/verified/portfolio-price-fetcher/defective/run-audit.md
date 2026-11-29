# Run audit: Portfolio Price Fetcher, set `defective`

Written by `scripts/gigo/portfolio-price-fetcher-run-audit.py` for a person to read. It compares what the six steps left behind; it does not say pass. Whether a difference matters, and whether the numbers a step uses are adequate, is for a person to judge.

**28 comparisons: 10 agree, 0 differ, 18 not available.**

## Where two steps differ

Nothing differs among the comparisons that could be made.

## Every comparison

| # | Stage | Compares | Left | Right | Found | Note |
|---|---|---|---|---|---|---|
| C1 | corpus | files in the folder against the files its manifest freezes | ["empty-result.json", "no-price.json", "price-not-a-number.json", "truncated-json.txt", "unknown-ticker.json"] | ["empty-result.json", "no-price.json", "price-not-a-number.json", "truncated-json.txt", "unknown-ticker.json"] | agrees | manifest: manifest.json |
| C2 | corpus | each file's SHA-256 against the frozen one | {"files": 5, "changed": []} | {"files": 5, "changed": []} | agrees | files in the folder and in the manifest only |
| I1 | step 2 | corpus files against ingested + rejected | ["empty-result.json", "no-price.json", "price-not-a-number.json", "truncated-json.txt", "unknown-ticker.json"] | ["empty-result.json", "no-price.json", "price-not-a-number.json", "truncated-json.txt", "unknown-ticker.json"] | agrees | ingested 4, rejected 1, corpus 5 |
| I2 | step 2 | ingested hashes against the files now on disk | {"ingested": 4, "hash differs": []} | {"ingested": 4, "hash differs": []} | agrees |  |
| I3 | step 2 | step 2's reference to step 1's record: the file named exists | logs/portfolio-price-fetcher-provenance-2026-10-10.json | exists | agrees | what step 1's own record says, quoted not judged: result "pass"; approval state: no approval record: live mode not approved; sample mode only |
| V1 | step 3 | records step 3 saw against the files in the corpus | 5 | 5 | agrees |  |
| V2 | step 3 | promoted + rejected against records seen | 5 | 5 | agrees | promoted 0, rejected 5 |
| V3 | step 3 | step 2's ingested + rejected against step 3's records seen | 5 | 5 | agrees |  |
| V4 | step 3 | every file step 2 rejected is also rejected by step 3 | ["truncated-json.txt"] | ["empty-result.json", "no-price.json", "price-not-a-number.json", "truncated-json.txt", "unknown-ticker.json"] | agrees | step 3 judges more than step 2 does, so it may reject more |
| V5 | step 3 | effective price and its source, recomputed from step 2's ingested body | {"records": 0, "differ": []} | {"records": 0, "differ": []} | agrees | regularMarketPrice unless null, absent or 0, then previousClose |
| Q1 | step 4 | records step 4 saw against step 3's promoted | — | — | not available | step 3 promoted nothing, so there was nothing for step 4 to check |
| Q2 | step 4 | verified + rejected against records seen | — | — | not available | step 3 promoted nothing, so there was nothing for step 4 to check |
| Q3 | step 4 | coverage against the declared portfolio | — | — | not available | step 3 promoted nothing, so there was nothing for step 4 to check |
| Q4 | step 4 | step 2's naming ledger against step 4's missing holdings | — | — | not available | step 3 promoted nothing, so there was nothing for step 4 to check |
| Q5 | step 4 | prices carried from step 3 into step 4 | — | — | not available | step 3 promoted nothing, so there was nothing for step 4 to check |
| Q6 | step 4 | previous-close fallbacks counted again | — | — | not available | step 3 promoted nothing, so there was nothing for step 4 to check |
| S1 | step 5 | tickers | — | — | not available | no data/verified/portfolio-price-fetcher/defective/portfolio-summary.json (step 5 reads only a set step 3 promoted in full; its committed outputs c... |
| S2 | step 5 | prices | — | — | not available | no data/verified/portfolio-price-fetcher/defective/portfolio-summary.json (step 5 reads only a set step 3 promoted in full; its committed outputs c... |
| S3 | step 5 | shares and buy prices against the workflow | — | — | not available | no data/verified/portfolio-price-fetcher/defective/portfolio-summary.json (step 5 reads only a set step 3 promoted in full; its committed outputs c... |
| S4 | step 5 | each holding's products recomputed | — | — | not available | no data/verified/portfolio-price-fetcher/defective/portfolio-summary.json (step 5 reads only a set step 3 promoted in full; its committed outputs c... |
| S5 | step 5 | totals recomputed | — | — | not available | no data/verified/portfolio-price-fetcher/defective/portfolio-summary.json (step 5 reads only a set step 3 promoted in full; its committed outputs c... |
| S6 | step 5 | step 5's log names this set's files | — | — | not available | no data/verified/portfolio-price-fetcher/defective/portfolio-summary.json (step 5 reads only a set step 3 promoted in full; its committed outputs c... |
| L1 | step 6 | records seen | — | — | not available | no step 6 agent log for the defective set |
| L2 | step 6 | rejects, duplicates and flags | — | — | not available | no step 6 agent log for the defective set |
| L3 | step 6 | steps completed against the outputs that exist | — | — | not available | no step 6 agent log for the defective set |
| L4 | step 6 | every path the log names | — | — | not available | no step 6 agent log for the defective set |
| L5 | step 6 | the report's counting sentence | — | — | not available | no step 6 agent log for the defective set |
| L6 | step 6 | the report's step 2 sentence | — | — | not available | no step 6 agent log for the defective set |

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
- holdings with no file named for them: ["AMD", "GOOGL", "META", "MSFT", "NVDA"]
- files named for no declared holding: ["empty-result.json", "no-price.json", "price-not-a-number.json", "unknown-ticker.json"]

### step 2 rejects

- {"file": "defective/truncated-json.txt", "reason": "not valid JSON (Invalid control character at)"}

### step 3 rejects

- {"file": "empty-result.json", "reason": "chart.result is missing or empty (the original reads result[0])"}
- {"file": "no-price.json", "reason": "neither regularMarketPrice nor previousClose is present"}
- {"file": "price-not-a-number.json", "reason": "effective price 'abc' is not a finite number > 0"}
- {"file": "truncated-json.txt", "reason": "the response is not valid JSON"}
- {"file": "unknown-ticker.json", "reason": "meta.symbol 'ZZZZ' is not in the workflow's portfolio"}

### step 6

no agent log or report was committed for this set

### gate decisions on file for this recipe

none

## Not looked at

- Whether the three quality lines (a 15% day move; 3 times and one third of the buy price) suit a real portfolio.
- Anything about live data: every price here is invented, and no live call, approval record or credential is involved.
- Whether the manifests list the right fixtures, and whether any gate has been cleared by a person (see the gate decisions above).

## Inputs read (SHA-256, first 12 characters)

- `data/mycroft-main/n8n-workflows/originals/n8n_Workflows/Portfolio_Visualization_Agent/Portfolio Price Fetcher.json` 74dd5d900358
- `data/raw/portfolio-price-fetcher/ingest/defective/ingested.json` 6108beb1cac8
- `data/raw/portfolio-price-fetcher/run-envelope.json` 3034740d152d
- `data/raw/portfolio-price-fetcher/sample/defective/empty-result.json` d901b4ecddfa
- `data/raw/portfolio-price-fetcher/sample/defective/no-price.json` e528c9c8e056
- `data/raw/portfolio-price-fetcher/sample/defective/price-not-a-number.json` 7e8d4775700c
- `data/raw/portfolio-price-fetcher/sample/defective/truncated-json.txt` a4d43096c6ca
- `data/raw/portfolio-price-fetcher/sample/defective/unknown-ticker.json` a949da2ddade
- `data/raw/portfolio-price-fetcher/sample/manifest.json` c6269ca18785
- `data/raw/portfolio-price-fetcher/sample/quality-manifest.json` 18f941fddae8
- `data/verified/portfolio-price-fetcher/defective/validated.json` 736c32ad283a
- `recipes/portfolio-price-fetcher.md` 74fa35d9fcfa
