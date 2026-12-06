# Run audit: What-If Simulation Agent, set `defective`

Written by `scripts/gigo/what-if-simulation-agent-run-audit.py` for a person to read. It compares what the six steps left behind; it does not say pass. Whether a difference matters, and whether the rules a step uses are adequate, is for a person to judge.

**34 comparisons: 11 agree, 0 differ, 23 not available.**

## Where two steps differ

Nothing differs among the comparisons that could be made.

## Every comparison

| # | Stage | Compares | Left | Right | Found | Note |
|---|---|---|---|---|---|---|
| C1 | corpus | files in the folder against the files its manifest freezes | ["d01-growth-above-20.json", "d02-sentiment-above-1.json", "d03-unknown-risk-appetite.json", "d04-negative-pe.json", "d05-negative-debt-equity.json... | ["d01-growth-above-20.json", "d02-sentiment-above-1.json", "d03-unknown-risk-appetite.json", "d04-negative-pe.json", "d05-negative-debt-equity.json... | agrees | manifest: manifest.json |
| C2 | corpus | each file's SHA-256 against the frozen one | {"files": 10, "changed": []} | {"files": 10, "changed": []} | agrees | files in the folder and in the manifest only |
| I1 | step 2 | corpus files against ingested + rejected | ["d01-growth-above-20.json", "d02-sentiment-above-1.json", "d03-unknown-risk-appetite.json", "d04-negative-pe.json", "d05-negative-debt-equity.json... | ["d01-growth-above-20.json", "d02-sentiment-above-1.json", "d03-unknown-risk-appetite.json", "d04-negative-pe.json", "d05-negative-debt-equity.json... | agrees | ingested 9, rejected 1, corpus 10 |
| I2 | step 2 | ingested hashes against the files now on disk | {"checked": 9, "differ": []} | {"checked": 9, "differ": []} | agrees |  |
| I3 | step 2 | step 2's reference to step 1's record: the file named exists | logs/what-if-simulation-agent-provenance-2026-10-17.json | exists | agrees | what step 1's own record says, quoted not judged: approval state: none (sample mode; no live action requested); fixtures_ok: True |
| I4 | step 2 | each request step 3 accepted against the body step 2 ingested for that file | {"checked": 0, "differ": []} | {"checked": 0, "differ": []} | agrees |  |
| V1 | step 3 | requests step 3 saw against the files in the corpus | 10 | 10 | agrees |  |
| V2 | step 3 | accepted + rejected against requests seen | 10 | 10 | agrees | accepted 0, rejected 10 |
| V3 | step 3 | step 2's ingested + rejected against step 3's requests seen | 10 | 10 | agrees |  |
| V4 | step 3 | every file step 2 rejected is also rejected by step 3 | ["d10-truncated-json"] | ["d01-growth-above-20", "d02-sentiment-above-1", "d03-unknown-risk-appetite", "d04-negative-pe", "d05-negative-debt-equity", "d06-two-rules-broken-... | agrees | step 3 judges more than step 2 does, so it may reject more |
| V5 | step 3 | the requests rejected, recomputed from step 2's ingested bodies with the workflow's rules (plus the files step 2 could not read), against step 3's ... | ["d01-growth-above-20", "d02-sentiment-above-1", "d03-unknown-risk-appetite", "d04-negative-pe", "d05-negative-debt-equity", "d06-two-rules-broken-... | ["d01-growth-above-20", "d02-sentiment-above-1", "d03-unknown-risk-appetite", "d04-negative-pe", "d05-negative-debt-equity", "d06-two-rules-broken-... | agrees | the five Parse & Validate Input rules, then finite numbers |
| Q1 | step 4 | requests step 4 saw against step 3's accepted | — | — | not available | step 3 rejected 10 request(s), so step 4 stopped without writing |
| Q2 | step 4 | verified + rejected + collapsed against requests seen | — | — | not available | step 3 rejected 10 request(s), so step 4 stopped without writing |
| Q3 | step 4 | the verified ids against step 3's accepted less the dropped | — | — | not available | step 3 rejected 10 request(s), so step 4 stopped without writing |
| Q4 | step 4 | the normalised values carried into step 4 | — | — | not available | step 3 rejected 10 request(s), so step 4 stopped without writing |
| Q5 | step 4 | NO_TICKER flags counted again | — | — | not available | step 3 rejected 10 request(s), so step 4 stopped without writing |
| Q6 | step 4 | MANY_DEFAULTS flags counted again | — | — | not available | step 3 rejected 10 request(s), so step 4 stopped without writing |
| S0 | step 5 | the port's tables and weights against the workflow's JavaScript | — | — | not available | no data/verified/what-if-simulation-agent/defective/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed outputs... |
| S1 | step 5 | result ids against step 3's accepted | — | — | not available | no data/verified/what-if-simulation-agent/defective/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed outputs... |
| S2 | step 5 | each result's ten input fields against the normalised request | — | — | not available | no data/verified/what-if-simulation-agent/defective/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed outputs... |
| S3 | step 5 | the three component scores recomputed | — | — | not available | no data/verified/what-if-simulation-agent/defective/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed outputs... |
| S4 | step 5 | the score recomputed and clamped | — | — | not available | no data/verified/what-if-simulation-agent/defective/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed outputs... |
| S5 | step 5 | final recommendation against the workflow's cut points | — | — | not available | no data/verified/what-if-simulation-agent/defective/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed outputs... |
| S6 | step 5 | scenario probabilities recomputed | — | — | not available | no data/verified/what-if-simulation-agent/defective/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed outputs... |
| S7 | step 5 | risk-flag count recounted from the simulation outputs | — | — | not available | no data/verified/what-if-simulation-agent/defective/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed outputs... |
| S8 | step 5 | confidence recomputed | — | — | not available | no data/verified/what-if-simulation-agent/defective/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed outputs... |
| S9 | step 5 | the prompt carries this request's ticker and score | — | — | not available | no data/verified/what-if-simulation-agent/defective/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed outputs... |
| S10 | step 5 | step 5's log names this set's files | — | — | not available | no data/verified/what-if-simulation-agent/defective/simulation-results.json (step 5 reads only a set step 3 accepted in full; its committed outputs... |
| L1 | step 6 | the log's records_seen against the records the last step saw | — | — | not available | no step 6 agent log for the defective set |
| L2 | step 6 | the log's rejects, duplicates and flags against steps 3 and 4 | — | — | not available | no step 6 agent log for the defective set |
| L3 | step 6 | steps completed against the outputs that exist | — | — | not available | no step 6 agent log for the defective set |
| L4 | step 6 | every path the log names exists | — | — | not available | no step 6 agent log for the defective set |
| L5 | step 6 | the report's counting sentence against the log and step 4 | — | — | not available | no step 6 agent log for the defective set |
| L6 | step 6 | the report's step 2 sentence against step 2's output | — | — | not available | no step 6 agent log for the defective set |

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
- files_in_folder: 10
- files_by_extension: {".json": 9, ".txt": 1}
- top_level_types: {"array": 1, "object": 8}
- files_not_ingested: ["defective/d10-truncated-json.txt"]

### step 2 rejects

- {"file": "defective/d10-truncated-json.txt", "reason": "not valid JSON (Expecting ',' delimiter)"}

### step 3 rejects

- {"id": "d01-growth-above-20", "reasons": ["revenue_growth must be between -1.0 and 20.0"]}
- {"id": "d02-sentiment-above-1", "reasons": ["sentiment_score must be 0–1"]}
- {"id": "d03-unknown-risk-appetite", "reasons": ["risk_appetite must be low | medium | high"]}
- {"id": "d04-negative-pe", "reasons": ["pe_ratio must be positive"]}
- {"id": "d05-negative-debt-equity", "reasons": ["debt_equity must be positive"]}
- {"id": "d06-two-rules-broken-at-once", "reasons": ["revenue_growth must be between -1.0 and 20.0", "pe_ratio must be positive"]}
- {"id": "d07-growth-is-not-a-number", "reasons": ["revenue_growth is not a finite number (the workflow's range checks let it through; this gate does not)"]}
- {"id": "d08-sentiment-is-empty-text", "reasons": ["sentiment_score is not a finite number (the workflow's range checks let it through; this gate does not)"]}
- {"id": "d09-payload-is-a-list", "reasons": ["a request must be a JSON object"]}
- {"id": "d10-truncated-json", "reasons": ["does not parse as JSON (JSONDecodeError: Expecting ',' delimiter: line 1 column 72 (char 71))"]}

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
- `data/raw/what-if-simulation-agent/ingest/defective/ingested.json` 1fdd6df991b3
- `data/raw/what-if-simulation-agent/run-envelope.json` 42f4fd0456f1
- `data/raw/what-if-simulation-agent/sample/defective/d01-growth-above-20.json` ea895909886c
- `data/raw/what-if-simulation-agent/sample/defective/d02-sentiment-above-1.json` 50673927b071
- `data/raw/what-if-simulation-agent/sample/defective/d03-unknown-risk-appetite.json` 8c4dcc912666
- `data/raw/what-if-simulation-agent/sample/defective/d04-negative-pe.json` 7e8fe1009a40
- `data/raw/what-if-simulation-agent/sample/defective/d05-negative-debt-equity.json` d40f6252dfba
- `data/raw/what-if-simulation-agent/sample/defective/d06-two-rules-broken-at-once.json` 1ffdb09e77c0
- `data/raw/what-if-simulation-agent/sample/defective/d07-growth-is-not-a-number.json` ac16c04965d7
- `data/raw/what-if-simulation-agent/sample/defective/d08-sentiment-is-empty-text.json` d153ef0b2000
- `data/raw/what-if-simulation-agent/sample/defective/d09-payload-is-a-list.json` fbcd098215e9
- `data/raw/what-if-simulation-agent/sample/defective/d10-truncated-json.txt` df2270f77969
- `data/raw/what-if-simulation-agent/sample/manifest.json` e67b5f9d3115
- `data/raw/what-if-simulation-agent/sample/quality-manifest.json` aafa898b8552
- `data/verified/what-if-simulation-agent/defective/validated.json` 56ecc35d2009
- `recipes/what-if-simulation-agent.md` 489b66c87b7a
- `scripts/tools/what-if-simulation-agent-run-approved-tools.py` 9a56576aea33
