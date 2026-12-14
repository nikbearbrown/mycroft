# Run audit: What-If Simulation Agent, set `clean`

Written by `scripts/gigo/what-if-simulation-agent-run-audit.py` for a person to read. It compares what the six steps left behind; it does not say pass. Whether a difference matters, and whether the rules a step uses are adequate, is for a person to judge.

**34 comparisons: 34 agree, 0 differ, 0 not available.**

## Where two steps differ

Nothing differs among the comparisons that could be made.

## Every comparison

| # | Stage | Compares | Left | Right | Found | Note |
|---|---|---|---|---|---|---|
| C1 | corpus | files in the folder against the files its manifest freezes | ["c01-strong-buy-on-the-thresholds.json", "c02-growth-ignored-by-the-market.json", "c03-bubble-risk.json", "c04-hold-on-both-lower-thresholds.json"... | ["c01-strong-buy-on-the-thresholds.json", "c02-growth-ignored-by-the-market.json", "c03-bubble-risk.json", "c04-hold-on-both-lower-thresholds.json"... | agrees | manifest: manifest.json |
| C2 | corpus | each file's SHA-256 against the frozen one | {"files": 15, "changed": []} | {"files": 15, "changed": []} | agrees | files in the folder and in the manifest only |
| I1 | step 2 | corpus files against ingested + rejected | ["c01-strong-buy-on-the-thresholds.json", "c02-growth-ignored-by-the-market.json", "c03-bubble-risk.json", "c04-hold-on-both-lower-thresholds.json"... | ["c01-strong-buy-on-the-thresholds.json", "c02-growth-ignored-by-the-market.json", "c03-bubble-risk.json", "c04-hold-on-both-lower-thresholds.json"... | agrees | ingested 15, rejected 0, corpus 15 |
| I2 | step 2 | ingested hashes against the files now on disk | {"checked": 15, "differ": []} | {"checked": 15, "differ": []} | agrees |  |
| I3 | step 2 | step 2's reference to step 1's record: the file named exists | logs/what-if-simulation-agent-provenance-2026-10-17.json | exists | agrees | what step 1's own record says, quoted not judged: approval state: none (sample mode; no live action requested); fixtures_ok: True |
| I4 | step 2 | each request step 3 accepted against the body step 2 ingested for that file | {"checked": 15, "differ": []} | {"checked": 15, "differ": []} | agrees |  |
| V1 | step 3 | requests step 3 saw against the files in the corpus | 15 | 15 | agrees |  |
| V2 | step 3 | accepted + rejected against requests seen | 15 | 15 | agrees | accepted 15, rejected 0 |
| V3 | step 3 | step 2's ingested + rejected against step 3's requests seen | 15 | 15 | agrees |  |
| V4 | step 3 | every file step 2 rejected is also rejected by step 3 | [] | [] | agrees | step 3 judges more than step 2 does, so it may reject more |
| V5 | step 3 | the requests rejected, recomputed from step 2's ingested bodies with the workflow's rules (plus the files step 2 could not read), against step 3's ... | [] | [] | agrees | the five Parse & Validate Input rules, then finite numbers |
| Q1 | step 4 | requests step 4 saw against step 3's accepted | 15 | 15 | agrees | step 3's accepted count |
| Q2 | step 4 | verified + rejected + collapsed duplicates against requests seen | 15 | 15 | agrees | verified 15, rejected 0, collapsed 0, duplicate groups 0 |
| Q3 | step 4 | the verified ids against step 3's accepted ids less those step 4 rejected or collapsed | ["c01-strong-buy-on-the-thresholds", "c02-growth-ignored-by-the-market", "c03-bubble-risk", "c04-hold-on-both-lower-thresholds", "c05-both-bearish"... | ["c01-strong-buy-on-the-thresholds", "c02-growth-ignored-by-the-market", "c03-bubble-risk", "c04-hold-on-both-lower-thresholds", "c05-both-bearish"... | agrees |  |
| Q4 | step 4 | each verified record's ten fields against the workflow's normalisation of step 3's request | {"checked": 15, "differ": []} | {"checked": 15, "differ": []} | agrees | normalised by the step-5 port's own Parse & Validate Input function |
| Q5 | step 4 | NO_TICKER flags against verified records whose ticker is the workflow's N/A | 2 | 2 | agrees |  |
| Q6 | step 4 | MANY_DEFAULTS flags against verified records with 5 or more fields supplied by the workflow | 1 | 1 | agrees |  |
| S0 | step 5 | the port's tables and weights against the workflow's JavaScript | {"signal table": true, "recommendation table": true, "weights written into results": true} | {"signal table": true, "recommendation table": true, "weights written into results": true} | agrees | the workflow's tables are read from its Aggregate & Score node |
| S1 | step 5 | result ids against step 3's accepted | ["c01-strong-buy-on-the-thresholds", "c02-growth-ignored-by-the-market", "c03-bubble-risk", "c04-hold-on-both-lower-thresholds", "c05-both-bearish"... | ["c01-strong-buy-on-the-thresholds", "c02-growth-ignored-by-the-market", "c03-bubble-risk", "c04-hold-on-both-lower-thresholds", "c05-both-bearish"... | agrees | step 3's accepted ids, in order |
| S2 | step 5 | each result's ten input fields against the normalised request | {"checked": 15, "differ": []} | {"checked": 15, "differ": []} | agrees |  |
| S3 | step 5 | the three component scores recomputed | {"checked": 15, "differ": []} | {"checked": 15, "differ": []} | agrees | round(raw x weight x 100) / 100 per simulation, tables and weights from the workflow |
| S4 | step 5 | the score recomputed and clamped | {"checked": 15, "differ": []} | {"checked": 15, "differ": []} | agrees | the weighted sum clamped to 1 to 5, then round(x x 100) / 100, with Math.round |
| S5 | step 5 | final recommendation against the workflow's cut points | {"checked": 15, "differ": []} | {"checked": 15, "differ": []} | agrees | cuts read from the workflow: 4.2 STRONG_BUY, 3.6 BUY, 2.8 HOLD, 1.8 SELL |
| S6 | step 5 | scenario probabilities recomputed | {"checked": 15, "differ": []} | {"checked": 15, "differ": []} | agrees | best and worst from the score by the workflow's formulas; expected is 100 less both |
| S7 | step 5 | risk-flag count recounted from the simulation outputs | {"checked": 15, "differ": []} | {"checked": 15, "differ": []} | agrees | the seven conditions of the workflow's Risk Flag Engine, evaluated on the result's own fields |
| S8 | step 5 | confidence recomputed | {"checked": 15, "differ": []} | {"checked": 15, "differ": []} | agrees | round(mean of the three confidence inputs x 100) |
| S9 | step 5 | the prompt carries this request's ticker and score | {"checked": 15, "differ": []} | {"checked": 15, "differ": []} | agrees | a string search of the prompt; the prompt is never sent |
| S10 | step 5 | step 5's log names this set's files | ["data/verified/what-if-simulation-agent/clean/validated.json", "data/verified/what-if-simulation-agent/clean/simulation-results.json"] | ["data/verified/what-if-simulation-agent/clean/validated.json", "data/verified/what-if-simulation-agent/clean/simulation-results.json"] | agrees | logs/what-if-simulation-agent-run-approved-tools-2026-10-17.json |
| L1 | step 6 | the log's records_seen against the records the last step saw | 15 | 15 | agrees | step 4's record_count |
| L2 | step 6 | the log's rejects, duplicates and flags against steps 3 and 4 | {"rejects": 0, "duplicates": 0, "flags": 10} | {"rejects": 0, "duplicates": 0, "flags": 10} | agrees | log rejects = step 3's rejected + step 4's rejects |
| L3 | step 6 | steps completed against the outputs that exist | [1, 2, 3, 4, 5, 6] | [1, 2, 3, 4, 5, 6] | agrees |  |
| L4 | step 6 | every path the log names exists | {"checked": 25, "differ": []} | {"checked": 25, "differ": []} | agrees |  |
| L5 | step 6 | the report's counting sentence against the log and step 4 | {"read": 15, "verified": 15, "flags": 10, "rejects": 0} | {"read": 15, "verified": 15, "flags": 10, "rejects": 0} | agrees | read in the report's run summary |
| L6 | step 6 | the report's step 2 sentence against step 2's output | report does not say so | step 2 output exists | agrees |  |

## What the steps surfaced

### recipe against scripts

- {"step": 1, "name": "Verify provenance", "script": "scripts/tools/what-if-simulation-agent-verify-provenance.py", "script exists": true, "recipe still marks it [TODO: DEV]": false}
- {"step": 2, "name": "Ingest declared inputs", "script": "scripts/ingest/what-if-simulation-agent-ingest-inputs.py", "script exists": true, "recipe still marks it [TODO: DEV]": true}
- {"step": 3, "name": "Validate data shape", "script": "scripts/gigo/what-if-simulation-agent-validate-data-shape.py", "script exists": true, "recipe still marks it [TODO: DEV]": false}
- {"step": 4, "name": "Transform and quality check", "script": "scripts/gigo/what-if-simulation-agent-transform-quality-check.py", "script exists": true, "recipe still marks it [TODO: DEV]": true}
- {"step": 5, "name": "Run approved tools", "script": "scripts/tools/what-if-simulation-agent-run-approved-tools.py", "script exists": true, "recipe still marks it [TODO: DEV]": false}
- {"step": 6, "name": "Produce human report", "script": "scripts/tools/what-if-simulation-agent-produce-human-report.py", "script exists": true, "recipe still marks it [TODO: DEV]": true}

### step 2 file ledger

- note: File names, extensions and the top-level JSON type only. What a request means is judged by step 3 and the set by step 4; this ledger never looks inside.
- files_in_folder: 15
- files_by_extension: {".json": 15}
- top_level_types: {"object": 15}
- files_not_ingested: []

### step 2 rejects

none

### step 3 rejects

none

### step 4 flags

- by code: {"THRESHOLD_EDGE": 2, "NO_TICKER": 2, "NO_COMPANY": 2, "MANY_DEFAULTS": 1, "TEXT_NUMBER": 1, "HORIZON_COERCED": 1, "ZERO_VALUE": 1}
- all:
  - {"id": "c01-strong-buy-on-the-thresholds", "code": "THRESHOLD_EDGE", "severity": "low", "detail": "on a Sim 1 threshold: revenue_growth=0.25, sentiment_score=0.65; one rounding difference changes the signal"}
  - {"id": "c04-hold-on-both-lower-thresholds", "code": "THRESHOLD_EDGE", "severity": "low", "detail": "on a Sim 1 threshold: revenue_growth=0.1, sentiment_score=0.4; one rounding difference changes the signal"}
  - {"id": "c06-empty-body-all-defaults", "code": "NO_TICKER", "severity": "medium", "detail": "the request names no ticker; the workflow supplied \"N/A\""}
  - {"id": "c06-empty-body-all-defaults", "code": "NO_COMPANY", "severity": "medium", "detail": "the request names no company; the workflow supplied \"Unknown Company\""}
  - {"id": "c06-empty-body-all-defaults", "code": "MANY_DEFAULTS", "severity": "high", "detail": "10 of 10 fields were supplied by the workflow (company, ticker, revenue_growth, sentiment_score, risk_appetite, time_horizon, current_price, pe_ratio, debt_equity, market_cap_billions); line: 5 or more"}
  - {"id": "c08-text-numbers-and-mixed-case", "code": "TEXT_NUMBER", "severity": "low", "detail": "sent as text: revenue_growth='0.18', sentiment_score='0.55', current_price='52.10', pe_ratio='30', debt_equity='0.9', market_cap_billions='9'"}
  - {"id": "c09-unknown-horizon-and-blank-name", "code": "NO_TICKER", "severity": "medium", "detail": "the request names no ticker; the workflow supplied \"N/A\""}
  - {"id": "c09-unknown-horizon-and-blank-name", "code": "NO_COMPANY", "severity": "medium", "detail": "the request names no company; the workflow supplied \"Unknown Company\""}
  - {"id": "c09-unknown-horizon-and-blank-name", "code": "HORIZON_COERCED", "severity": "medium", "detail": "time_horizon 'weekly' is not one of 3month, 1year, 5year; the workflow used 1year"}
  - {"id": "c12-zero-values-are-values", "code": "ZERO_VALUE", "severity": "medium", "detail": "current_price, pe_ratio, market_cap_billions is exactly 0; the workflow keeps a zero as a value"}

### step 4 duplicates

none

### step 4 rejects

none

### step 5 recommendations

- results: 15
- final recommendations: {"BUY": 1, "HOLD": 2, "SELL": 7, "STRONG_BUY": 2, "STRONG_SELL": 3}
- risk flags raised in all: 23

### step 6

- agent log: logs/what-if-simulation-agent-2026-12-06.json
- report: reports/generated/what-if-simulation-agent-2026-12-06.md
- gate_decisions recorded in the log: 0
- todo_items in the log: 3
- stop_conditions listed: 4

### gate decisions on file for this recipe

none

## Not looked at

- Whether the simulators' investment logic is sound: it is compared with the workflow's own JavaScript, not judged.
- Whether the numeric lines in step 4 (five defaulted fields, P/E over 150, debt/equity over 5, growth over 5.0) suit real requests; they are labelled our judgment.
- Anything about live services: every request here is invented, and no Groq call, database write, approval record or credential is involved.
- Whether the manifests list the right fixtures, and whether any gate has been cleared by a person (see the gate decisions above).

## Inputs read (SHA-256, first 12 characters)

- `data/mycroft-main/n8n-workflows/originals/n8n_Workflows/What-If_Simulation_Agent/What-If Simulation Agent.json` c3aed9498eec
- `data/raw/what-if-simulation-agent/ingest/clean/ingested.json` 0abd4afa2210
- `data/raw/what-if-simulation-agent/run-envelope.json` 42f4fd0456f1
- `data/raw/what-if-simulation-agent/sample/clean/c01-strong-buy-on-the-thresholds.json` 52fedba781e4
- `data/raw/what-if-simulation-agent/sample/clean/c02-growth-ignored-by-the-market.json` 3e5207375554
- `data/raw/what-if-simulation-agent/sample/clean/c03-bubble-risk.json` e75dd3a97322
- `data/raw/what-if-simulation-agent/sample/clean/c04-hold-on-both-lower-thresholds.json` ea012b6686f2
- `data/raw/what-if-simulation-agent/sample/clean/c05-both-bearish.json` ea429fb6c32b
- `data/raw/what-if-simulation-agent/sample/clean/c06-empty-body-all-defaults.json` ca3d163bab05
- `data/raw/what-if-simulation-agent/sample/clean/c07-webhook-body-wrapper.json` cff0363eaf17
- `data/raw/what-if-simulation-agent/sample/clean/c08-text-numbers-and-mixed-case.json` 38da03a832ab
- `data/raw/what-if-simulation-agent/sample/clean/c09-unknown-horizon-and-blank-name.json` a17b8f9096b9
- `data/raw/what-if-simulation-agent/sample/clean/c10-rounding-ties-js-vs-python.json` 130c84c2a661
- `data/raw/what-if-simulation-agent/sample/clean/c11-aggressive-on-its-limits.json` 72a401990174
- `data/raw/what-if-simulation-agent/sample/clean/c12-zero-values-are-values.json` 48929e490fdf
- `data/raw/what-if-simulation-agent/sample/clean/c13-another-tie-65-and-a-half.json` b7baed9fe99d
- `data/raw/what-if-simulation-agent/sample/clean/c14-low-growth-middling-sentiment.json` 80becae945f1
- `data/raw/what-if-simulation-agent/sample/clean/c15-medium-growth-high-sentiment.json` 31d850b16b5f
- `data/raw/what-if-simulation-agent/sample/manifest.json` e67b5f9d3115
- `data/raw/what-if-simulation-agent/sample/quality-manifest.json` aafa898b8552
- `data/verified/what-if-simulation-agent/clean/quality-checked.json` 61598c17bda7
- `data/verified/what-if-simulation-agent/clean/simulation-results.json` 0e3c18cb6916
- `data/verified/what-if-simulation-agent/clean/validated.json` dbf5ea17078a
- `logs/what-if-simulation-agent-2026-12-06.json` 577134651146
- `logs/what-if-simulation-agent-run-approved-tools-2026-10-17.json` 979a49a685c5
- `logs/what-if-simulation-agent-run-approved-tools-2026-12-06.json` 53e9471589e2
- `recipes/what-if-simulation-agent.md` 489b66c87b7a
- `reports/generated/what-if-simulation-agent-2026-12-06.md` 94be27f8aad9
- `scripts/tools/what-if-simulation-agent-run-approved-tools.py` 9a56576aea33
