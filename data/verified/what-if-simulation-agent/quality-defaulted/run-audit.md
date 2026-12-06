# Run audit: What-If Simulation Agent, set `quality-defaulted`

Written by `scripts/gigo/what-if-simulation-agent-run-audit.py` for a person to read. It compares what the six steps left behind; it does not say pass. Whether a difference matters, and whether the rules a step uses are adequate, is for a person to judge.

**34 comparisons: 17 agree, 0 differ, 17 not available.**

## Where two steps differ

Nothing differs among the comparisons that could be made.

## Every comparison

| # | Stage | Compares | Left | Right | Found | Note |
|---|---|---|---|---|---|---|
| C1 | corpus | files in the folder against the files its manifest freezes | ["q06-nothing-but-an-empty-object.json", "q07-name-and-ticker-only.json", "q08-risk-and-unknown-horizon-only.json"] | ["q06-nothing-but-an-empty-object.json", "q07-name-and-ticker-only.json", "q08-risk-and-unknown-horizon-only.json"] | agrees | manifest: quality-manifest.json |
| C2 | corpus | each file's SHA-256 against the frozen one | {"files": 3, "changed": []} | {"files": 3, "changed": []} | agrees | files in the folder and in the manifest only |
| I1 | step 2 | corpus files against ingested + rejected | ["q06-nothing-but-an-empty-object.json", "q07-name-and-ticker-only.json", "q08-risk-and-unknown-horizon-only.json"] | ["q06-nothing-but-an-empty-object.json", "q07-name-and-ticker-only.json", "q08-risk-and-unknown-horizon-only.json"] | agrees | ingested 3, rejected 0, corpus 3 |
| I2 | step 2 | ingested hashes against the files now on disk | {"checked": 3, "differ": []} | {"checked": 3, "differ": []} | agrees |  |
| I3 | step 2 | step 2's reference to step 1's record: the file named exists | logs/what-if-simulation-agent-provenance-2026-10-17.json | exists | agrees | what step 1's own record says, quoted not judged: approval state: none (sample mode; no live action requested); fixtures_ok: True |
| I4 | step 2 | each request step 3 accepted against the body step 2 ingested for that file | {"checked": 3, "differ": []} | {"checked": 3, "differ": []} | agrees |  |
| V1 | step 3 | requests step 3 saw against the files in the corpus | 3 | 3 | agrees |  |
| V2 | step 3 | accepted + rejected against requests seen | 3 | 3 | agrees | accepted 3, rejected 0 |
| V3 | step 3 | step 2's ingested + rejected against step 3's requests seen | 3 | 3 | agrees |  |
| V4 | step 3 | every file step 2 rejected is also rejected by step 3 | [] | [] | agrees | step 3 judges more than step 2 does, so it may reject more |
| V5 | step 3 | the requests rejected, recomputed from step 2's ingested bodies with the workflow's rules (plus the files step 2 could not read), against step 3's ... | [] | [] | agrees | the five Parse & Validate Input rules, then finite numbers |
| Q1 | step 4 | requests step 4 saw against step 3's accepted | 3 | 3 | agrees | step 3's accepted count |
| Q2 | step 4 | verified + rejected + collapsed duplicates against requests seen | 3 | 3 | agrees | verified 3, rejected 0, collapsed 0, duplicate groups 0 |
| Q3 | step 4 | the verified ids against step 3's accepted ids less those step 4 rejected or collapsed | ["q06-nothing-but-an-empty-object", "q07-name-and-ticker-only", "q08-risk-and-unknown-horizon-only"] | ["q06-nothing-but-an-empty-object", "q07-name-and-ticker-only", "q08-risk-and-unknown-horizon-only"] | agrees |  |
| Q4 | step 4 | each verified record's ten fields against the workflow's normalisation of step 3's request | {"checked": 3, "differ": []} | {"checked": 3, "differ": []} | agrees | normalised by the step-5 port's own Parse & Validate Input function |
| Q5 | step 4 | NO_TICKER flags against verified records whose ticker is the workflow's N/A | 2 | 2 | agrees |  |
| Q6 | step 4 | MANY_DEFAULTS flags against verified records with 5 or more fields supplied by the workflow | 3 | 3 | agrees |  |
| S0 | step 5 | the port's tables and weights against the workflow's JavaScript | — | — | not available | no data/verified/what-if-simulation-agent/quality-defaulted/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed... |
| S1 | step 5 | result ids against step 3's accepted | — | — | not available | no data/verified/what-if-simulation-agent/quality-defaulted/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed... |
| S2 | step 5 | each result's ten input fields against the normalised request | — | — | not available | no data/verified/what-if-simulation-agent/quality-defaulted/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed... |
| S3 | step 5 | the three component scores recomputed | — | — | not available | no data/verified/what-if-simulation-agent/quality-defaulted/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed... |
| S4 | step 5 | the score recomputed and clamped | — | — | not available | no data/verified/what-if-simulation-agent/quality-defaulted/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed... |
| S5 | step 5 | final recommendation against the workflow's cut points | — | — | not available | no data/verified/what-if-simulation-agent/quality-defaulted/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed... |
| S6 | step 5 | scenario probabilities recomputed | — | — | not available | no data/verified/what-if-simulation-agent/quality-defaulted/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed... |
| S7 | step 5 | risk-flag count recounted from the simulation outputs | — | — | not available | no data/verified/what-if-simulation-agent/quality-defaulted/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed... |
| S8 | step 5 | confidence recomputed | — | — | not available | no data/verified/what-if-simulation-agent/quality-defaulted/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed... |
| S9 | step 5 | the prompt carries this request's ticker and score | — | — | not available | no data/verified/what-if-simulation-agent/quality-defaulted/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed... |
| S10 | step 5 | step 5's log names this set's files | — | — | not available | no data/verified/what-if-simulation-agent/quality-defaulted/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed... |
| L1 | step 6 | the log's records_seen against the records the last step saw | — | — | not available | no step 6 agent log for the quality-defaulted set |
| L2 | step 6 | the log's rejects, duplicates and flags against steps 3 and 4 | — | — | not available | no step 6 agent log for the quality-defaulted set |
| L3 | step 6 | steps completed against the outputs that exist | — | — | not available | no step 6 agent log for the quality-defaulted set |
| L4 | step 6 | every path the log names exists | — | — | not available | no step 6 agent log for the quality-defaulted set |
| L5 | step 6 | the report's counting sentence against the log and step 4 | — | — | not available | no step 6 agent log for the quality-defaulted set |
| L6 | step 6 | the report's step 2 sentence against step 2's output | — | — | not available | no step 6 agent log for the quality-defaulted set |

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
- files_in_folder: 3
- files_by_extension: {".json": 3}
- top_level_types: {"object": 3}
- files_not_ingested: []

### step 2 rejects

none

### step 3 rejects

none

### step 4 flags

- by code: {"NO_TICKER": 2, "NO_COMPANY": 2, "MANY_DEFAULTS": 3, "HORIZON_COERCED": 1}
- all:
  - {"id": "q06-nothing-but-an-empty-object", "code": "NO_TICKER", "severity": "medium", "detail": "the request names no ticker; the workflow supplied \"N/A\""}
  - {"id": "q06-nothing-but-an-empty-object", "code": "NO_COMPANY", "severity": "medium", "detail": "the request names no company; the workflow supplied \"Unknown Company\""}
  - {"id": "q06-nothing-but-an-empty-object", "code": "MANY_DEFAULTS", "severity": "high", "detail": "10 of 10 fields were supplied by the workflow (company, ticker, revenue_growth, sentiment_score, risk_appetite, time_horizon, current_price, pe_ratio, debt_equity, market_cap_billions); line: 5 or more"}
  - {"id": "q07-name-and-ticker-only", "code": "MANY_DEFAULTS", "severity": "high", "detail": "8 of 10 fields were supplied by the workflow (revenue_growth, sentiment_score, risk_appetite, time_horizon, current_price, pe_ratio, debt_equity, market_cap_billions); line: 5 or more"}
  - {"id": "q08-risk-and-unknown-horizon-only", "code": "NO_TICKER", "severity": "medium", "detail": "the request names no ticker; the workflow supplied \"N/A\""}
  - {"id": "q08-risk-and-unknown-horizon-only", "code": "NO_COMPANY", "severity": "medium", "detail": "the request names no company; the workflow supplied \"Unknown Company\""}
  - {"id": "q08-risk-and-unknown-horizon-only", "code": "MANY_DEFAULTS", "severity": "high", "detail": "8 of 10 fields were supplied by the workflow (company, ticker, revenue_growth, sentiment_score, current_price, pe_ratio, debt_equity, market_cap_billions); line: 5 or more"}
  - {"id": "q08-risk-and-unknown-horizon-only", "code": "HORIZON_COERCED", "severity": "medium", "detail": "time_horizon 'weekly' is not one of 3month, 1year, 5year; the workflow used 1year"}

### step 4 duplicates

none

### step 4 rejects

none

### step 6

no agent log or report was committed for this set

### gate decisions on file for this recipe

none

## Not looked at

- Whether the simulators' investment logic is sound: it is compared with the workflow's own JavaScript, not judged.
- Whether the numeric lines in step 4 (five defaulted fields, P/E over 150, debt/equity over 5, growth over 5.0) suit real requests; they are labelled our judgment.
- Anything about live services: every request here is invented, and no Groq call, database write, approval record or credential is involved.
- Whether the manifests list the right fixtures, and whether any gate has been cleared by a person (see the gate decisions above).

## Inputs read (SHA-256, first 12 characters)

- `data/mycroft-main/n8n-workflows/originals/n8n_Workflows/What-If_Simulation_Agent/What-If Simulation Agent.json` c3aed9498eec
- `data/raw/what-if-simulation-agent/ingest/quality-defaulted/ingested.json` 9d5eda434a0a
- `data/raw/what-if-simulation-agent/run-envelope.json` 42f4fd0456f1
- `data/raw/what-if-simulation-agent/sample/manifest.json` e67b5f9d3115
- `data/raw/what-if-simulation-agent/sample/quality-defaulted/q06-nothing-but-an-empty-object.json` 3b039bdc9dc4
- `data/raw/what-if-simulation-agent/sample/quality-defaulted/q07-name-and-ticker-only.json` e5ff5efc14df
- `data/raw/what-if-simulation-agent/sample/quality-defaulted/q08-risk-and-unknown-horizon-only.json` 72d2c3f19bb3
- `data/raw/what-if-simulation-agent/sample/quality-manifest.json` aafa898b8552
- `data/verified/what-if-simulation-agent/quality-defaulted/quality-checked.json` 6615edb128bd
- `data/verified/what-if-simulation-agent/quality-defaulted/validated.json` e52a7446785f
- `recipes/what-if-simulation-agent.md` 489b66c87b7a
- `scripts/tools/what-if-simulation-agent-run-approved-tools.py` 9a56576aea33
