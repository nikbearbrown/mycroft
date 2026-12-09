# Run audit: What-If Simulation Agent, set `quality-duplicate`

Written by `scripts/gigo/what-if-simulation-agent-run-audit.py` for a person to read. It compares what the six steps left behind; it does not say pass. Whether a difference matters, and whether the rules a step uses are adequate, is for a person to judge.

**34 comparisons: 34 agree, 0 differ, 0 not available.**

## Where two steps differ

Nothing differs among the comparisons that could be made.

## Every comparison

| # | Stage | Compares | Left | Right | Found | Note |
|---|---|---|---|---|---|---|
| C1 | corpus | files in the folder against the files its manifest freezes | ["q01-alder-first.json", "q02-alder-restated.json", "q03-birch-first.json", "q04-birch-resubmitted.json", "q05-cobalt-single.json"] | ["q01-alder-first.json", "q02-alder-restated.json", "q03-birch-first.json", "q04-birch-resubmitted.json", "q05-cobalt-single.json"] | agrees | manifest: quality-manifest.json |
| C2 | corpus | each file's SHA-256 against the frozen one | {"files": 5, "changed": []} | {"files": 5, "changed": []} | agrees | files in the folder and in the manifest only |
| I1 | step 2 | corpus files against ingested + rejected | ["q01-alder-first.json", "q02-alder-restated.json", "q03-birch-first.json", "q04-birch-resubmitted.json", "q05-cobalt-single.json"] | ["q01-alder-first.json", "q02-alder-restated.json", "q03-birch-first.json", "q04-birch-resubmitted.json", "q05-cobalt-single.json"] | agrees | ingested 5, rejected 0, corpus 5 |
| I2 | step 2 | ingested hashes against the files now on disk | {"checked": 5, "differ": []} | {"checked": 5, "differ": []} | agrees |  |
| I3 | step 2 | step 2's reference to step 1's record: the file named exists | logs/what-if-simulation-agent-provenance-2026-10-17.json | exists | agrees | what step 1's own record says, quoted not judged: approval state: none (sample mode; no live action requested); fixtures_ok: True |
| I4 | step 2 | each request step 3 accepted against the body step 2 ingested for that file | {"checked": 5, "differ": []} | {"checked": 5, "differ": []} | agrees |  |
| V1 | step 3 | requests step 3 saw against the files in the corpus | 5 | 5 | agrees |  |
| V2 | step 3 | accepted + rejected against requests seen | 5 | 5 | agrees | accepted 5, rejected 0 |
| V3 | step 3 | step 2's ingested + rejected against step 3's requests seen | 5 | 5 | agrees |  |
| V4 | step 3 | every file step 2 rejected is also rejected by step 3 | [] | [] | agrees | step 3 judges more than step 2 does, so it may reject more |
| V5 | step 3 | the requests rejected, recomputed from step 2's ingested bodies with the workflow's rules (plus the files step 2 could not read), against step 3's ... | [] | [] | agrees | the five Parse & Validate Input rules, then finite numbers |
| Q1 | step 4 | requests step 4 saw against step 3's accepted | 5 | 5 | agrees | step 3's accepted count |
| Q2 | step 4 | verified + rejected + collapsed duplicates against requests seen | 5 | 5 | agrees | verified 2, rejected 2, collapsed 1, duplicate groups 2 |
| Q3 | step 4 | the verified ids against step 3's accepted ids less those step 4 rejected or collapsed | ["q03-birch-first", "q05-cobalt-single"] | ["q03-birch-first", "q05-cobalt-single"] | agrees |  |
| Q4 | step 4 | each verified record's ten fields against the workflow's normalisation of step 3's request | {"checked": 2, "differ": []} | {"checked": 2, "differ": []} | agrees | normalised by the step-5 port's own Parse & Validate Input function |
| Q5 | step 4 | NO_TICKER flags against verified records whose ticker is the workflow's N/A | 0 | 0 | agrees |  |
| Q6 | step 4 | MANY_DEFAULTS flags against verified records with 5 or more fields supplied by the workflow | 0 | 0 | agrees |  |
| S0 | step 5 | the port's tables and weights against the workflow's JavaScript | {"signal table": true, "recommendation table": true, "weights written into results": true} | {"signal table": true, "recommendation table": true, "weights written into results": true} | agrees | the workflow's tables are read from its Aggregate & Score node |
| S1 | step 5 | result ids against step 3's accepted | ["q01-alder-first", "q02-alder-restated", "q03-birch-first", "q04-birch-resubmitted", "q05-cobalt-single"] | ["q01-alder-first", "q02-alder-restated", "q03-birch-first", "q04-birch-resubmitted", "q05-cobalt-single"] | agrees | step 3's accepted ids, in order |
| S2 | step 5 | each result's ten input fields against the normalised request | {"checked": 5, "differ": []} | {"checked": 5, "differ": []} | agrees |  |
| S3 | step 5 | the three component scores recomputed | {"checked": 5, "differ": []} | {"checked": 5, "differ": []} | agrees | round(raw x weight x 100) / 100 per simulation, tables and weights from the workflow |
| S4 | step 5 | the score recomputed and clamped | {"checked": 5, "differ": []} | {"checked": 5, "differ": []} | agrees | the weighted sum clamped to 1 to 5, then round(x x 100) / 100, with Math.round |
| S5 | step 5 | final recommendation against the workflow's cut points | {"checked": 5, "differ": []} | {"checked": 5, "differ": []} | agrees | cuts read from the workflow: 4.2 STRONG_BUY, 3.6 BUY, 2.8 HOLD, 1.8 SELL |
| S6 | step 5 | scenario probabilities recomputed | {"checked": 5, "differ": []} | {"checked": 5, "differ": []} | agrees | best and worst from the score by the workflow's formulas; expected is 100 less both |
| S7 | step 5 | risk-flag count recounted from the simulation outputs | {"checked": 5, "differ": []} | {"checked": 5, "differ": []} | agrees | the seven conditions of the workflow's Risk Flag Engine, evaluated on the result's own fields |
| S8 | step 5 | confidence recomputed | {"checked": 5, "differ": []} | {"checked": 5, "differ": []} | agrees | round(mean of the three confidence inputs x 100) |
| S9 | step 5 | the prompt carries this request's ticker and score | {"checked": 5, "differ": []} | {"checked": 5, "differ": []} | agrees | a string search of the prompt; the prompt is never sent |
| S10 | step 5 | step 5's log names this set's files | ["data/verified/what-if-simulation-agent/quality-duplicate/validated.json", "data/verified/what-if-simulation-agent/quality-duplicate/simulation-re... | ["data/verified/what-if-simulation-agent/quality-duplicate/validated.json", "data/verified/what-if-simulation-agent/quality-duplicate/simulation-re... | agrees | logs/what-if-simulation-agent-run-approved-tools-2026-12-06.json |
| L1 | step 6 | the log's records_seen against the records the last step saw | 5 | 5 | agrees | step 4's record_count |
| L2 | step 6 | the log's rejects, duplicates and flags against steps 3 and 4 | {"rejects": 2, "duplicates": 2, "flags": 0} | {"rejects": 2, "duplicates": 2, "flags": 0} | agrees | log rejects = step 3's rejected + step 4's rejects |
| L3 | step 6 | steps completed against the outputs that exist | [1, 2, 3, 4, 5, 6] | [1, 2, 3, 4, 5, 6] | agrees |  |
| L4 | step 6 | every path the log names exists | {"checked": 15, "differ": []} | {"checked": 15, "differ": []} | agrees |  |
| L5 | step 6 | the report's counting sentence against the log and step 4 | {"read": 5, "verified": 2, "flags": 0, "rejects": 2} | {"read": 5, "verified": 2, "flags": 0, "rejects": 2} | agrees | read in the report's run summary |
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
- files_in_folder: 5
- files_by_extension: {".json": 5}
- top_level_types: {"object": 5}
- files_not_ingested: []

### step 2 rejects

none

### step 3 rejects

none

### step 4 flags

- by code: {}
- all: []

### step 4 duplicates

- {"ticker": "ALD", "ids": ["q01-alder-first", "q02-alder-restated"], "identical": false, "differing_fields": ["revenue_growth"], "action": "rejected every request for this ticker; a person decides which is right"}
- {"ticker": "BFS", "ids": ["q03-birch-first", "q04-birch-resubmitted"], "identical": true, "differing_fields": [], "action": "kept q03-birch-first, collapsed the rest"}

### step 4 rejects

- {"id": "q01-alder-first", "reason": "conflicting requests for ALD: revenue_growth: 0.22 (q01-alder-first) vs 0.27 (q02-alder-restated)"}
- {"id": "q02-alder-restated", "reason": "conflicting requests for ALD: revenue_growth: 0.22 (q01-alder-first) vs 0.27 (q02-alder-restated)"}

### step 5 recommendations

- results: 5
- final recommendations: {"HOLD": 1, "SELL": 3, "STRONG_SELL": 1}
- risk flags raised in all: 13

### step 6

- agent log: logs/what-if-simulation-agent-2026-12-06-quality-duplicate.json
- report: reports/generated/what-if-simulation-agent-2026-12-06-quality-duplicate.md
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
- `data/raw/what-if-simulation-agent/ingest/quality-duplicate/ingested.json` fd2ad2ac465c
- `data/raw/what-if-simulation-agent/run-envelope.json` 42f4fd0456f1
- `data/raw/what-if-simulation-agent/sample/manifest.json` e67b5f9d3115
- `data/raw/what-if-simulation-agent/sample/quality-duplicate/q01-alder-first.json` a69032d65b38
- `data/raw/what-if-simulation-agent/sample/quality-duplicate/q02-alder-restated.json` 1745b20135e4
- `data/raw/what-if-simulation-agent/sample/quality-duplicate/q03-birch-first.json` 6f8a6c3bce48
- `data/raw/what-if-simulation-agent/sample/quality-duplicate/q04-birch-resubmitted.json` 2103ef3dc6fa
- `data/raw/what-if-simulation-agent/sample/quality-duplicate/q05-cobalt-single.json` 41b9bb1c82a0
- `data/raw/what-if-simulation-agent/sample/quality-manifest.json` aafa898b8552
- `data/verified/what-if-simulation-agent/quality-duplicate/quality-checked.json` db017fc72249
- `data/verified/what-if-simulation-agent/quality-duplicate/simulation-results.json` 1084da89423e
- `data/verified/what-if-simulation-agent/quality-duplicate/validated.json` 66595142e528
- `logs/what-if-simulation-agent-2026-12-06-quality-duplicate.json` 673dfaf4be0b
- `logs/what-if-simulation-agent-run-approved-tools-2026-10-17.json` 979a49a685c5
- `logs/what-if-simulation-agent-run-approved-tools-2026-12-06.json` 53e9471589e2
- `recipes/what-if-simulation-agent.md` 489b66c87b7a
- `reports/generated/what-if-simulation-agent-2026-12-06-quality-duplicate.md` b6aa410b1dc7
- `scripts/tools/what-if-simulation-agent-run-approved-tools.py` 9a56576aea33
