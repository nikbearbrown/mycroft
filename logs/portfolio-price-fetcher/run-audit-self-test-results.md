# Run audit self-test results: portfolio-price-fetcher

**36 of 36 checks behaved as expected.** Each row: what was run, what was seen, what was expected. The break tests change one thing in a scratch copy of the run's outputs and expect the audit to show that difference and no other.

| Section | Ran | Saw | Expected | As expected |
|---|---|---|---|---|
| baseline | audit all six sets over the committed outputs | exit 0; compared per set [28, 28, 28, 28, 28, 28] | exit 0; 28 comparisons per set | yes |
| baseline | which rows differ on the committed outputs | {'clean': ['L3', 'L6'], 'quality-duplicate': ['L3']} | only step 6 rows: L3 and L6 for clean (step 6 takes step 2's status from the recipe, which still marks it [TODO: DEV]), L3 for quality-duplicate | yes |
| baseline | any difference among steps 2 to 5 on the committed outputs | [] | none: every difference is in step 6 | yes |
| baseline | defective set: rows that cannot be compared | 18 not available: ['L1', 'L2', 'L3', 'L4', 'L5', 'L6', 'Q1', 'Q2', 'Q3', 'Q4', 'Q5', 'Q6', 'S1', 'S2', 'S3', 'S4', 'S5', 'S6'] | 18: step 3 promoted nothing, so steps 4 to 6 have no output for it, and each says so | yes |
| baseline | clean set: the portfolio total, 65098.125 held in binary, written by step 5 as 65098.13 | S5 agrees: 65098.13 | agrees: JavaScript's toFixed(2) rounds half away from zero (Python's default would give 65098.12) | yes |
| read only | hash every input file, run the audit, hash again | inputs unchanged: True | no input file changes | yes |
| idempotent | run the audit twice and compare every output file | 13 files; identical: True | byte-identical | yes |
| no verdict | search the written audits for a verdict word | 'PASS' count 0; 'pass' count outside 'does not say pass': 0 | none: an audit says what it found, not pass | yes |
| provenance | the audit records the SHA-256 of every input it read | 17 inputs listed for the clean set | 15 or more, each a 64-character hash | yes |
| no network, credentials or clock | search the audit script's source for network, environment, subprocess and clock access | found: none | none: it only reads files, so it cannot make a live call or read a key | yes |
| recipe against scripts | read the audit's table of the recipe's six steps against their scripts | [(1, True, False), (2, True, True), (3, True, False), (4, True, True), (5, True, False), (6, True, True)] | six steps; every script exists; the recipe marks steps 2, 4 and 6 [TODO: DEV] | yes |
| break: a step's script removed | delete step 2's script in a scratch copy | step 2 script exists: False | the table shows step 2's script as missing; no comparison row changes | yes |
| --no-write | run with --no-write | exit 0; output folder exists: False | exit 0, nothing written | yes |
| break: a changed byte in a fixture | change one digit of clean/NVDA.json | exit 0; differs ['C2', 'I2', 'L3', 'L6'] | exit 0; differs ['C2', 'I2', 'L3', 'L6'] (the baseline's ['L3', 'L6'] plus ['C2', 'I2']) | yes |
| break: a removed fixture | delete clean/AMD.json | exit 0; differs ['C1', 'I1', 'I2', 'L3', 'L4', 'L6', 'V1'] | exit 0; differs ['C1', 'I1', 'I2', 'L3', 'L4', 'L6', 'V1'] (the baseline's ['L3', 'L6'] plus ['C1', 'I1', 'I2', 'L4', 'V1']) | yes |
| break: a stray fixture | add clean/TSLA.json (in no manifest) | exit 0; differs ['C1', 'I1', 'L3', 'L6', 'V1'] | exit 0; differs ['C1', 'I1', 'L3', 'L6', 'V1'] (the baseline's ['L3', 'L6'] plus ['C1', 'I1', 'V1']) | yes |
| break: a changed ingest hash | alter the SHA-256 step 2 recorded for one file | exit 0; differs ['I2', 'L3', 'L6'] | exit 0; differs ['I2', 'L3', 'L6'] (the baseline's ['L3', 'L6'] plus ['I2']) | yes |
| break: step 3 counts moved | raise step 3's promoted_count by one | exit 0; differs ['L3', 'L6', 'Q1', 'V2'] | exit 0; differs ['L3', 'L6', 'Q1', 'V2'] (the baseline's ['L3', 'L6'] plus ['V2', 'Q1']) | yes |
| break: a price changed in step 3 | change AMD's effective price in step 3's output | exit 0; differs ['L3', 'L6', 'Q5', 'V5'] | exit 0; differs ['L3', 'L6', 'Q5', 'V5'] (the baseline's ['L3', 'L6'] plus ['V5', 'Q5']) | yes |
| break: step 4 counts moved | raise step 4's verified_count by one | exit 0; differs ['L3', 'L5', 'L6', 'Q2'] | exit 0; differs ['L3', 'L5', 'L6', 'Q2'] (the baseline's ['L3', 'L6'] plus ['Q2', 'L5']) | yes |
| break: a flag removed in step 4 | delete one PRICE_FELL_BACK flag from step 4's output | exit 0; differs ['L2', 'L3', 'L5', 'L6', 'Q6'] | exit 0; differs ['L2', 'L3', 'L5', 'L6', 'Q6'] (the baseline's ['L3', 'L6'] plus ['Q6', 'L2', 'L5']) | yes |
| break: a total changed in step 5 | change the summary's totalCurrentValue | exit 0; differs ['L3', 'L6', 'S5'] | exit 0; differs ['L3', 'L6', 'S5'] (the baseline's ['L3', 'L6'] plus ['S5']) | yes |
| break: shares changed in step 5 | change NVDA's shares in the summary | exit 0; differs ['L3', 'L6', 'S3', 'S4', 'S5'] | exit 0; differs ['L3', 'L6', 'S3', 'S4', 'S5'] (the baseline's ['L3', 'L6'] plus ['S3', 'S4', 'S5']) | yes |
| break: a stray holding in step 5 | add a sixth stock to the summary | exit 0; differs ['L3', 'L6', 'S1', 'S2', 'S3', 'S5'] | exit 0; differs ['L3', 'L6', 'S1', 'S2', 'S3', 'S5'] (the baseline's ['L3', 'L6'] plus ['S1', 'S2', 'S3', 'S5']) | yes |
| break: step 6 log count moved | change records_seen in step 6's agent log | exit 0; differs ['L1', 'L3', 'L5', 'L6'] | exit 0; differs ['L1', 'L3', 'L5', 'L6'] (the baseline's ['L3', 'L6'] plus ['L1', 'L5']) | yes |
| break: a report sentence changed | change 'verified 5 of 5' to 'verified 4 of 5' in step 6's report | exit 0; differs ['L3', 'L5', 'L6'] | exit 0; differs ['L3', 'L5', 'L6'] (the baseline's ['L3', 'L6'] plus ['L5']) | yes |
| break: a report removed | delete step 6's report | exit 0; differs ['L3', 'L4']; not available ['L5', 'L6'] | exit 0; differs ['L3', 'L4'] (the baseline's ['L3', 'L6'] less ['L6'] plus ['L4']); ['L5', 'L6'] not available | yes |
| break: a path named in the log is gone | delete one fixture a step 6 log names as a source | exit 0; differs ['C1', 'I1', 'I2', 'L3', 'L4', 'L6', 'V1'] | exit 0; differs ['C1', 'I1', 'I2', 'L3', 'L4', 'L6', 'V1'] (the baseline's ['L3', 'L6'] plus ['C1', 'I1', 'I2', 'V1', 'L4']) | yes |
| break: step 3's output removed | delete step 3's validated.json for the clean set | exit 0; differs ['L3', 'L4', 'L6']; not available ['Q1', 'Q5', 'V1', 'V2', 'V3', 'V4', 'V5'] | exit 0; differs ['L3', 'L4', 'L6'] (the baseline's ['L3', 'L6'] plus ['L4']); ['V1', 'V2', 'V3', 'V4', 'V5', 'Q1', 'Q5'] not available | yes |
| break: step 2's output removed | delete step 2's ingested.json for the clean set | exit 0; differs []; not available ['I1', 'I2', 'I3', 'Q4', 'V3', 'V4', 'V5'] | exit 0; differs [] (the baseline's ['L3', 'L6'] less ['L3', 'L6'] plus []); ['I1', 'I2', 'I3', 'V3', 'V4', 'V5', 'Q4'] not available | yes |
| break: a duplicate's rejects removed | empty step 4's rejects for the quality-duplicate set | exit 0; differs ['L2', 'L3', 'L5', 'Q2'] | exit 0; differs ['L2', 'L3', 'L5', 'Q2'] (the baseline's ['L3'] plus ['Q2', 'L2', 'L5']) | yes |
| break: broken JSON in step 3 | truncate step 3's validated.json | exit 1; run audit stop: data/verified/portfolio-price-fetcher/clean/validated.json is not valid JSON (Unterminated str; written: False | exit 1 and nothing written | yes |
| break: no run envelope | delete the run envelope | exit 1; run audit stop: no run envelope at data/raw/portfolio-price-fetcher/run-envelope.json; nothing written; written: False | exit 1 and nothing written | yes |
| break: workflow missing | delete the workflow the recipe declares | exit 1; run audit stop: the workflow the recipe declares is not at data/mycroft-main/n8n-workflows/originals/n8n_Workf; written: False | exit 1 and nothing written | yes |
| break: a set that does not exist | audit --set no-such-set | exit 2 | exit 2 | yes |
| committed outputs | compare the committed run audits with a fresh run | identical: True | byte-identical for all 13 files | yes |

## Did not test

- Any live call, any approval record or any real price: every price in the fixtures is invented.
- Whether the manifests list the right fixtures, or whether the quality lines suit a real portfolio.
- Sets or outputs added after this was written: the baseline rows state today's expected differences and will need updating when steps 5 and 6 are run on more sets.
- Windows paths and Python older than 3.9.
