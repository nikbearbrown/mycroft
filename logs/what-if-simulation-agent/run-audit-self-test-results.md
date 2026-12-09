# Self-test results: what-if-simulation-agent, run audit

44 of 44 checks behaved as expected. Each row says what was run, what was seen and what was expected; the break tests are the rows in sections B and C. Each break test changes one thing in a scratch copy and expects the audit to show exactly the rows that depend on it.

| Section | Ran | Saw | Expected | As expected |
|---|---|---|---|---|
| A baseline | the audit on every set of the committed run | exit 0; (compared, agree, differ, n/a) {'clean': (34, 34, 0, 0), 'defective': (34, 11, 0, 23), 'quality-defaulted': (34, 17, 0, 17), 'quality-duplicate': (34, 34, 0, 0), 'quality-extreme': (34, 17, 0, 17)} | exit 0; {'clean': (34, 34, 0, 0), 'defective': (34, 11, 0, 23), 'quality-defaulted': (34, 17, 0, 17), 'quality-duplicate': (34, 34, 0, 0), 'quality-extreme': (34, 17, 0, 17)}: nothing differs where both sides exist; the rest are outputs never produced for a set | yes |
| A baseline | every row of every set: its fields | all rows complete | each row names what it compares, shows both values and says agrees, differs or not available | yes |
| A baseline | the stages the comparisons cover on the clean set | corpus, step 2, step 3, step 4, step 5, step 6 | corpus, step 2, step 3, step 4, step 5 and step 6, each compared | yes |
| A baseline | the step 5 rows on the clean set | 11 rows, 11 agree: S0, S1, S2, S3, S4, S5, S6, S7, S8, S9, S10 | eleven rows (S0 to S10); every score, recommendation, probability, flag count and confidence of the 15 results recomputed from the workflow's own JavaScript constants, all agreeing | yes |
| A baseline | the corpus, outputs and logs before and after the audit | unchanged | unchanged: the audit reads and writes only its own run-audit files | yes |
| A baseline | the audit run twice | same | byte-identical: eleven files (five audits and their JSON, one summary) | yes |
| A baseline | the committed audits against a fresh run | byte-identical | byte-identical (the committed files are what the script writes) | yes |
| A baseline | the audit's JSON for a verdict field | none | none: the audit surfaces; it never says pass | yes |
| A baseline | a search of the audit for network, subprocess, environment and clock use | 0 match(es) | none | yes |
| B break tests | one frozen fixture's byte changed (a price edited in c01) | exit 0; differing rows ['C2', 'I2'] | exit 0 (a difference is a finding, not a failure); exactly ['C2', 'I2'] (the file against the manifest, and against the hash step 2 recorded) | yes |
| B break tests | one corpus file removed | exit 0; differing rows ['C1', 'I1', 'I2', 'L4', 'V1'] | exit 0 (a difference is a finding, not a failure); exactly ['C1', 'I1', 'I2', 'L4', 'V1'] (the folder against the manifest and against what step 2 ingested; step 2's recorded hash has no file; step 3 saw one more file than exists; step 6's log names the file) | yes |
| B break tests | an extra file added to the corpus | exit 0; differing rows ['C1', 'I1', 'V1'] | exit 0 (a difference is a finding, not a failure); exactly ['C1', 'I1', 'V1'] | yes |
| B break tests | the request step 3 recorded for c02 edited (growth 0.3 became 0.31) | exit 0; differing rows ['I4', 'Q4', 'S2'] | exit 0 (a difference is a finding, not a failure); exactly ['I4', 'Q4', 'S2'] (step 2's body, and what steps 4 and 5 carried, no longer match it) | yes |
| B break tests | step 3's record count moved from 15 to 14 | exit 0; differing rows ['V1', 'V2', 'V3'] | exit 0 (a difference is a finding, not a failure); exactly ['V1', 'V2', 'V3'] | yes |
| B break tests | one accepted request moved to step 3's rejected list | exit 0; differing rows ['L2', 'Q1', 'Q3', 'S1', 'V5'] | exit 0 (a difference is a finding, not a failure); exactly ['L2', 'Q1', 'Q3', 'S1', 'V5'] (step 3's own acceptance recomputed; step 4 and step 5 saw one more than step 3 now accepts; the log's reject count) | yes |
| B break tests | one verified record's growth changed in step 4's output | exit 0; differing rows ['Q4'] | exit 0 (a difference is a finding, not a failure); exactly ['Q4'] | yes |
| B break tests | step 4's MANY_DEFAULTS flag removed | exit 0; differing rows ['L2', 'L5', 'Q6'] | exit 0 (a difference is a finding, not a failure); exactly ['L2', 'L5', 'Q6'] (the recount, the log's flag count and the report's sentence) | yes |
| B break tests | step 4's identical-duplicate group (BFS) removed from its list | exit 0; differing rows ['L2', 'Q2', 'Q3'] | exit 0 (a difference is a finding, not a failure); exactly ['L2', 'Q2', 'Q3'] (verified + rejected + collapsed no longer adds up; the collapsed request is now expected in the verified ids; the log's duplicate count) | yes |
| B break tests | one step 5 score raised by 0.1 | exit 0; differing rows ['S4'] | exit 0 (a difference is a finding, not a failure); exactly ['S4'] | yes |
| B break tests | one step 5 final recommendation changed | exit 0; differing rows ['S5'] | exit 0 (a difference is a finding, not a failure); exactly ['S5'] | yes |
| B break tests | one scenario probability moved by one point | exit 0; differing rows ['S6'] | exit 0 (a difference is a finding, not a failure); exactly ['S6'] | yes |
| B break tests | one risk_flag_count raised by one (the list unchanged) | exit 0; differing rows ['S7'] | exit 0 (a difference is a finding, not a failure); exactly ['S7'] | yes |
| B break tests | one confidence_pct changed | exit 0; differing rows ['S8'] | exit 0 (a difference is a finding, not a failure); exactly ['S8'] | yes |
| B break tests | one component score changed | exit 0; differing rows ['S3'] | exit 0 (a difference is a finding, not a failure); exactly ['S3'] | yes |
| B break tests | one result's company name changed | exit 0; differing rows ['S2'] | exit 0 (a difference is a finding, not a failure); exactly ['S2'] | yes |
| B break tests | one prompt replaced by an empty string | exit 0; differing rows ['S9'] | exit 0 (a difference is a finding, not a failure); exactly ['S9'] | yes |
| B break tests | one step 5 result removed | exit 0; differing rows ['S1'] | exit 0 (a difference is a finding, not a failure); exactly ['S1'] | yes |
| B break tests | one value in the step-5 port's own scoring table changed (BUY 4.2 to 4.3) | exit 0; differing rows ['S0'] | exit 0 (a difference is a finding, not a failure); exactly ['S0'] (the port's table against the workflow's JavaScript; the recorded results are still checked against the workflow's) | yes |
| B break tests | step 5's log made to name another set's file | exit 0; differing rows ['S10'] | exit 0 (a difference is a finding, not a failure); exactly ['S10'] | yes |
| B break tests | step 6's log: records_seen changed to 14 | exit 0; differing rows ['L1', 'L5'] | exit 0 (a difference is a finding, not a failure); exactly ['L1', 'L5'] (against step 4, and against the report's sentence) | yes |
| B break tests | step 6's report: the flag count in its sentence changed | exit 0; differing rows ['L5'] | exit 0 (a difference is a finding, not a failure); exactly ['L5'] | yes |
| B break tests | step 6's log names a file that does not exist | exit 0; differing rows ['L4'] | exit 0 (a difference is a finding, not a failure); exactly ['L4'] | yes |
| B break tests | step 6's log: step 2 dropped from steps_completed | exit 0; differing rows ['L3'] | exit 0 (a difference is a finding, not a failure); exactly ['L3'] | yes |
| B break tests | step 6's report says step 2 has no script yet, while step 2's output exists | exit 0; differing rows ['L6'] | exit 0 (a difference is a finding, not a failure); exactly ['L6'] | yes |
| B break tests | step 2's output for the clean set removed | exit 0; differing rows ['L3', 'L4']; not available 7 | exit 0 (a difference is a finding, not a failure); exactly ['L3', 'L4']; seven comparisons become not available (I1 to I4 and V3 to V5); step 6's log still lists step 2 and names the missing file | yes |
| B break tests | step 4's output for the clean set removed | exit 0; differing rows ['L3', 'L4']; not available 8 | exit 0 (a difference is a finding, not a failure); exactly ['L3', 'L4']; eight become not available (Q1 to Q6, L2, L5); step 6's log still lists step 4 and names the missing file | yes |
| B break tests | step 5's results for quality-duplicate removed | exit 0; differing rows ['L3', 'L4']; not available 11 | exit 0 (a difference is a finding, not a failure); exactly ['L3', 'L4']; eleven S rows become not available; step 6's log still lists step 5 and names the missing file | yes |
| C stop conditions | step 3's output truncated | exit 1; run audit stop: data/verified/what-if-simulation-agent/clean/validated.json is not valid JSON (Expec; wrote files: False | exit 1, nothing written, a message naming 'is not valid JSON' | yes |
| C stop conditions | the run envelope removed | exit 1; run audit stop: no run envelope at data/raw/what-if-simulation-agent/run-envelope.json; nothing writ; wrote files: False | exit 1, nothing written, a message naming 'no run envelope' | yes |
| C stop conditions | the declared workflow removed | exit 1; run audit stop: the workflow the recipe declares is not at data/mycroft-main/n8n-workflows/originals; wrote files: False | exit 1, nothing written, a message naming 'is not at' | yes |
| C stop conditions | a manifest truncated | exit 1; run audit stop: data/raw/what-if-simulation-agent/sample/manifest.json is not valid JSON (Expecting ; wrote files: False | exit 1, nothing written, a message naming 'is not valid JSON' | yes |
| C stop conditions | an unknown set | exit 2; run audit stop: unknown set 'no-such-set'; the sets are clean, defective, quality-defaulted, quality; wrote files: False | exit 2, nothing written, a message naming 'unknown set' | yes |
| C stop conditions | --no-write | exit 0; wrote files: False | counts printed, nothing written | yes |
| C stop conditions | --out-dir | audit written under the out dir: True; beside the data: False | written under the out dir and not beside the data | yes |

## Did not test

- Any live call: there is no approval record, and no Groq call or database write is involved.
- Whether the simulators' investment logic is sound: the audit compares the recorded results with the workflow's own JavaScript constants and formulas, and does not judge them.
- A change made to several outputs at once beyond the pairs above.
- The recipe's status and TODO markers, which this contribution did not edit.
