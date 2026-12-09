# Run audit: What-If Simulation Agent, set `quality-extreme`

Written by `scripts/gigo/what-if-simulation-agent-run-audit.py` for a person to read. It compares what the six steps left behind; it does not say pass. Whether a difference matters, and whether the rules a step uses are adequate, is for a person to judge.

**34 comparisons: 17 agree, 0 differ, 17 not available.**

## Where two steps differ

Nothing differs among the comparisons that could be made.

## Every comparison

| # | Stage | Compares | Left | Right | Found | Note |
|---|---|---|---|---|---|---|
| C1 | corpus | files in the folder against the files its manifest freezes | ["q09-pe-four-hundred.json", "q10-growth-nineteen-and-debt-eight.json", "q11-zeros-and-text.json", "q12-sitting-on-thresholds.json"] | ["q09-pe-four-hundred.json", "q10-growth-nineteen-and-debt-eight.json", "q11-zeros-and-text.json", "q12-sitting-on-thresholds.json"] | agrees | manifest: quality-manifest.json |
| C2 | corpus | each file's SHA-256 against the frozen one | {"files": 4, "changed": []} | {"files": 4, "changed": []} | agrees | files in the folder and in the manifest only |
| I1 | step 2 | corpus files against ingested + rejected | ["q09-pe-four-hundred.json", "q10-growth-nineteen-and-debt-eight.json", "q11-zeros-and-text.json", "q12-sitting-on-thresholds.json"] | ["q09-pe-four-hundred.json", "q10-growth-nineteen-and-debt-eight.json", "q11-zeros-and-text.json", "q12-sitting-on-thresholds.json"] | agrees | ingested 4, rejected 0, corpus 4 |
| I2 | step 2 | ingested hashes against the files now on disk | {"checked": 4, "differ": []} | {"checked": 4, "differ": []} | agrees |  |
| I3 | step 2 | step 2's reference to step 1's record: the file named exists | logs/what-if-simulation-agent-provenance-2026-10-17.json | exists | agrees | what step 1's own record says, quoted not judged: approval state: none (sample mode; no live action requested); fixtures_ok: True |
| I4 | step 2 | each request step 3 accepted against the body step 2 ingested for that file | {"checked": 4, "differ": []} | {"checked": 4, "differ": []} | agrees |  |
| V1 | step 3 | requests step 3 saw against the files in the corpus | 4 | 4 | agrees |  |
| V2 | step 3 | accepted + rejected against requests seen | 4 | 4 | agrees | accepted 4, rejected 0 |
| V3 | step 3 | step 2's ingested + rejected against step 3's requests seen | 4 | 4 | agrees |  |
| V4 | step 3 | every file step 2 rejected is also rejected by step 3 | [] | [] | agrees | step 3 judges more than step 2 does, so it may reject more |
| V5 | step 3 | the requests rejected, recomputed from step 2's ingested bodies with the workflow's rules (plus the files step 2 could not read), against step 3's ... | [] | [] | agrees | the five Parse & Validate Input rules, then finite numbers |
| Q1 | step 4 | requests step 4 saw against step 3's accepted | 4 | 4 | agrees | step 3's accepted count |
| Q2 | step 4 | verified + rejected + collapsed duplicates against requests seen | 4 | 4 | agrees | verified 4, rejected 0, collapsed 0, duplicate groups 0 |
| Q3 | step 4 | the verified ids against step 3's accepted ids less those step 4 rejected or collapsed | ["q09-pe-four-hundred", "q10-growth-nineteen-and-debt-eight", "q11-zeros-and-text", "q12-sitting-on-thresholds"] | ["q09-pe-four-hundred", "q10-growth-nineteen-and-debt-eight", "q11-zeros-and-text", "q12-sitting-on-thresholds"] | agrees |  |
| Q4 | step 4 | each verified record's ten fields against the workflow's normalisation of step 3's request | {"checked": 4, "differ": []} | {"checked": 4, "differ": []} | agrees | normalised by the step-5 port's own Parse & Validate Input function |
| Q5 | step 4 | NO_TICKER flags against verified records whose ticker is the workflow's N/A | 0 | 0 | agrees |  |
| Q6 | step 4 | MANY_DEFAULTS flags against verified records with 5 or more fields supplied by the workflow | 0 | 0 | agrees |  |
| S0 | step 5 | the port's tables and weights against the workflow's JavaScript | — | — | not available | no data/verified/what-if-simulation-agent/quality-extreme/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed o... |
| S1 | step 5 | result ids against step 3's accepted | — | — | not available | no data/verified/what-if-simulation-agent/quality-extreme/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed o... |
| S2 | step 5 | each result's ten input fields against the normalised request | — | — | not available | no data/verified/what-if-simulation-agent/quality-extreme/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed o... |
| S3 | step 5 | the three component scores recomputed | — | — | not available | no data/verified/what-if-simulation-agent/quality-extreme/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed o... |
| S4 | step 5 | the score recomputed and clamped | — | — | not available | no data/verified/what-if-simulation-agent/quality-extreme/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed o... |
| S5 | step 5 | final recommendation against the workflow's cut points | — | — | not available | no data/verified/what-if-simulation-agent/quality-extreme/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed o... |
| S6 | step 5 | scenario probabilities recomputed | — | — | not available | no data/verified/what-if-simulation-agent/quality-extreme/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed o... |
| S7 | step 5 | risk-flag count recounted from the simulation outputs | — | — | not available | no data/verified/what-if-simulation-agent/quality-extreme/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed o... |
| S8 | step 5 | confidence recomputed | — | — | not available | no data/verified/what-if-simulation-agent/quality-extreme/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed o... |
| S9 | step 5 | the prompt carries this request's ticker and score | — | — | not available | no data/verified/what-if-simulation-agent/quality-extreme/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed o... |
| S10 | step 5 | step 5's log names this set's files | — | — | not available | no data/verified/what-if-simulation-agent/quality-extreme/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed o... |
| L1 | step 6 | the log's records_seen against the records the last step saw | — | — | not available | no step 6 agent log for the quality-extreme set |
| L2 | step 6 | the log's rejects, duplicates and flags against steps 3 and 4 | — | — | not available | no step 6 agent log for the quality-extreme set |
| L3 | step 6 | steps completed against the outputs that exist | — | — | not available | no step 6 agent log for the quality-extreme set |
| L4 | step 6 | every path the log names exists | — | — | not available | no step 6 agent log for the quality-extreme set |
| L5 | step 6 | the report's counting sentence against the log and step 4 | — | — | not available | no step 6 agent log for the quality-extreme set |
| L6 | step 6 | the report's step 2 sentence against step 2's output | — | — | not available | no step 6 agent log for the quality-extreme set |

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
- files_in_folder: 4
- files_by_extension: {".json": 4}
- top_level_types: {"object": 4}
- files_not_ingested: []

### step 2 rejects

none

### step 3 rejects

none

### step 4 flags

- by code: {"EXTREME_VALUE": 2, "TEXT_NUMBER": 1, "ZERO_VALUE": 1, "THRESHOLD_EDGE": 1}
- all:
  - {"id": "q09-pe-four-hundred", "code": "EXTREME_VALUE", "severity": "medium", "detail": "pe_ratio 400 > 150"}
  - {"id": "q10-growth-nineteen-and-debt-eight", "code": "EXTREME_VALUE", "severity": "medium", "detail": "debt_equity 8 > 5; revenue_growth 19.5 > 5"}
  - {"id": "q11-zeros-and-text", "code": "TEXT_NUMBER", "severity": "low", "detail": "sent as text: revenue_growth='0.12', sentiment_score='0.5'"}
  - {"id": "q11-zeros-and-text", "code": "ZERO_VALUE", "severity": "medium", "detail": "current_price, pe_ratio, market_cap_billions is exactly 0; the workflow keeps a zero as a value"}
  - {"id": "q12-sitting-on-thresholds", "code": "THRESHOLD_EDGE", "severity": "low", "detail": "on a Sim 1 threshold: revenue_growth=0.1, sentiment_score=0.4; one rounding difference changes the signal"}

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
- `data/raw/what-if-simulation-agent/ingest/quality-extreme/ingested.json` e4c5c26609ae
- `data/raw/what-if-simulation-agent/run-envelope.json` 42f4fd0456f1
- `data/raw/what-if-simulation-agent/sample/manifest.json` e67b5f9d3115
- `data/raw/what-if-simulation-agent/sample/quality-extreme/q09-pe-four-hundred.json` 5ab7a96fd8d3
- `data/raw/what-if-simulation-agent/sample/quality-extreme/q10-growth-nineteen-and-debt-eight.json` 765cebc90519
- `data/raw/what-if-simulation-agent/sample/quality-extreme/q11-zeros-and-text.json` f6acfa2e9cab
- `data/raw/what-if-simulation-agent/sample/quality-extreme/q12-sitting-on-thresholds.json` e3deeb6f3bd6
- `data/raw/what-if-simulation-agent/sample/quality-manifest.json` aafa898b8552
- `data/verified/what-if-simulation-agent/quality-extreme/quality-checked.json` 4711b261a121
- `data/verified/what-if-simulation-agent/quality-extreme/validated.json` f8c2446c4f03
- `recipes/what-if-simulation-agent.md` 489b66c87b7a
- `scripts/tools/what-if-simulation-agent-run-approved-tools.py` 9a56576aea33
