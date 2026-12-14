# Self-test results: what-if-simulation-agent, steps 4 and 6

38 of 38 checks behaved as expected. Each row says what was run, what was seen and what was expected; the break tests are the rows in sections D and H.

| Section | Ran | Saw | Expected | As expected |
|---|---|---|---|---|
| A step 4 clean | step 4 on the clean set | exit 0; 15 verified; flags ['c01:THRESHOLD_EDGE', 'c04:THRESHOLD_EDGE', 'c06:MANY_DEFAULTS', 'c06:NO_COMPANY', 'c06:NO_TICKER', 'c08:TEXT_NUMBER', 'c09:HORIZON_COERCED', 'c09:NO_COMPANY', 'c09:NO_TICKER', 'c12:ZERO_VALUE']; rejects 0; duplicates 0 | exit 0; 15 verified; exactly ten flags (two threshold edges, the empty body's three, text numbers, the blank name's three, the zeros); no rejects; no duplicates | yes |
| A step 4 clean | c06 (empty body) and c09 (blank ticker) both normalise to the ticker N/A | duplicates [] | no duplicate group: the workflow's N/A stand-in is not a ticker | yes |
| A step 4 clean | c06's normalised values | ticker N/A, company Unknown Company, risk medium, supplied by the workflow 10 of 10 | the workflow's own defaults: N/A, Unknown Company, medium; ten of ten supplied by the workflow | yes |
| A step 4 clean | c01's ticker (sent as 'ald') | ALD | ALD (upper-cased by the workflow's own rule) | yes |
| A step 4 clean | c12 (growth exactly 5.0, price and P/E and market cap 0) | ZERO_VALUE; flags on c12: ['ZERO_VALUE'] | ZERO_VALUE only: growth 5.0 is on the line, not over it | yes |
| B quality sets | step 4 on quality-duplicate (ALD twice with different growth; BFS twice, identical once normalised; CVL once) | exit 1; rejects ['q01-alder-first', 'q02-alder-restated']; duplicates [('ALD', False), ('BFS', True)]; verified ['q03', 'q05'] | exit 1; both ALD requests rejected, the conflicting field named; BFS collapsed to the first; verified q03 and q05; output still written | yes |
| B quality sets | step 4 on quality-defaulted (an empty object; a name and ticker only; a risk level and an unknown horizon only) | exit 0; flags ['q06:MANY_DEFAULTS', 'q06:NO_COMPANY', 'q06:NO_TICKER', 'q07:MANY_DEFAULTS', 'q08:HORIZON_COERCED', 'q08:MANY_DEFAULTS', 'q08:NO_COMPANY', 'q08:NO_TICKER'] | exit 0; MANY_DEFAULTS on all three (10, 8 and 8 of 10), NO_TICKER and NO_COMPANY on q06 and q08, HORIZON_COERCED on q08 | yes |
| B quality sets | step 4 on quality-extreme (P/E 400; growth 19.5 with debt/equity 8; zeros and text numbers; values on the thresholds) | exit 0; flags ['q09:EXTREME_VALUE', 'q10:EXTREME_VALUE', 'q11:TEXT_NUMBER', 'q11:ZERO_VALUE', 'q12:THRESHOLD_EDGE'] | exit 0; EXTREME_VALUE on q09 and q10, TEXT_NUMBER and ZERO_VALUE on q11, THRESHOLD_EDGE on q12 | yes |
| C identical duplicate | a byte-identical second ALD request added to a copy of the clean set | exit 0; duplicates [('ALD', True)]; verified 15; rejects 0 | exit 0; one identical duplicate collapsed to the first request; 15 verified; no rejects | yes |
| D break step 4 | step 4 on the defective set (step 3 rejected all ten) | exit 1; quality-checked.json written: False | exit 1; nothing written (the quality check reads accepted requests only) | yes |
| D break step 4 | step 4 where step 3 never ran | exit 2 | exit 2 and a message naming step 3 | yes |
| D break step 4 | step 4 run twice on the same set | same | byte-identical output and audit | yes |
| D break step 4 | a changed byte in one frozen fixture (P/E 400 became 401) after step 3 ran | exit 2; step 4 stop: quality-extreme/q09-pe-four-hundred.json changed since quality-manifest.json froze it; wrote output: False | exit 2, nothing written, message names changed since quality-manifest.json froze it | yes |
| D break step 4 | one fixture file removed after step 3 ran | exit 2; step 4 stop: /private<tmp>/brk-gone/raw/sam; wrote output: False | exit 2, nothing written, message names is gone | yes |
| D break step 4 | a manifest hash altered | exit 2; step 4 stop: quality-extreme/q12-sitting-on-thresholds.json changed since quality-manifest.json froz; wrote output: False | exit 2, nothing written, message names changed since quality-manifest.json froze it | yes |
| D break step 4 | the manifest that froze the set removed | exit 2; step 4 stop: quality-extreme/q09-pe-four-hundred.json is not listed in any manifest beside its set; ; wrote output: False | exit 2, nothing written, message names is not listed in any manifest | yes |
| D break step 4 | step 3's output truncated | exit 2; step 4 stop: <tmp>/brk-trunc/verified/quali; wrote output: False | exit 2, nothing written, message names is not step 3's output | yes |
| E what step 4 adds | steps 3 and 5 on quality-duplicate (two ALD requests with different growth, each valid alone), then step 4 on the same set | step 3 accepted 5 of 5; step 5 simulated 5, ALD twice with growth [0.22, 0.27], without complaint; step 4 rejected 2 | step 3 accepts all five and step 5 simulates all five, ALD twice (step 3 judges each file alone); step 4 is where the pair is seen and rejected | yes |
| F step 6 clean | step 6 on the clean set | exit 0; 15 sections | exit 0; the fifteen contract sections, in order | yes |
| F step 6 clean | the agent log's fields | 16 fields; stop conditions triggered 0; steps [1, 2, 3, 4, 5, 6] | the contract's sixteen fields in order; none of the four stop conditions triggered; steps 1 to 6 | yes |
| F step 6 clean | the recommendation | approves sample mode only | approves the next phase in sample mode only and blocks live execution | yes |
| F step 6 clean | step 6 run twice with --now pinned | same | byte-identical report and log | yes |
| G step 6 flagged | step 6 on quality-duplicate | exit 0; recommends fixes: True; quotes the conflict: True | exit 0; the report recommends fixes and blocks live execution; the ALD conflict is quoted | yes |
| H break step 6 | an envelope that declares live calls | exit 2; step 6 stop: the run envelope declares live calls, network, database writes or a mode other than sample (a sto; wrote nothing: True | exit 2, nothing written, message names live calls | yes |
| H break step 6 | an envelope whose mode is live | exit 2; step 6 stop: the run envelope declares live calls, network, database writes or a mode other than sample (a sto; wrote nothing: True | exit 2, nothing written, message names live calls | yes |
| H break step 6 | step 4's output removed | exit 2; step 6 stop: <tmp>/no4/clean/quality-checked.json not; wrote nothing: True | exit 2, nothing written, message names run step 4 first | yes |
| H break step 6 | one of step 4's verified requests removed | exit 2; step 6 stop: step 4's verified requests ['c02-growth-ignored-by-the-market', 'c03-bubble-risk', 'c04-hold-on-b; wrote nothing: True | exit 2, nothing written, message names are not step 3's accepted requests | yes |
| H break step 6 | one of step 5's results removed | exit 2; step 6 stop: step 5 holds results for ['c01-strong-buy-on-the-thresholds', 'c02-growth-ignored-by-the-market',; wrote nothing: True | exit 2, nothing written, message names step 5 holds results for | yes |
| H break step 6 | step 5's score changed so it no longer fits its recommendation | exit 2; step 6 stop: step 5's score 1.2 for c01-strong-buy-on-the-thresholds does not agree with its recommendation BU; wrote nothing: True | exit 2, nothing written, message names does not agree with its recommendation | yes |
| H break step 6 | one scenario probability moved by one point | exit 2; step 6 stop: step 5's scenario probabilities for c03-bubble-risk do not add to 100; wrote nothing: True | exit 2, nothing written, message names do not add to 100 | yes |
| H break step 6 | one result's prompt emptied | exit 2; step 6 stop: step 5's result for c02-growth-ignored-by-the-market has no prompt; wrote nothing: True | exit 2, nothing written, message names has no prompt | yes |
| H break step 6 | step 4's output truncated | exit 2; step 6 stop: <tmp>/t-trunc/clean/quality-checked.json; wrote nothing: True | exit 2, nothing written, message names cannot read | yes |
| H break step 6 | step 2's ingested count moved by one | exit 2; step 6 stop: step 2 read 14 file(s) but step 3 read 15; wrote nothing: True | exit 2, nothing written, message names step 2 read | yes |
| H break step 6 | step 2's output removed (the step was never run) | exit 0; steps [1, 3, 4, 5, 6] | exit 0; the report lists only the steps that ran, without step 2 | yes |
| H break step 6 | a hardcoded key planted in a copy of one of this recipe's scripts | exit 0; credential stop condition triggered: True | the report is still written, and the agent log records stop condition 1 as triggered, naming the file | yes |
| H break step 6 | an approval record present (the script reports sample runs only) | exit 2; step 6 stop: an approval record exists at logs/gate-decisions/what-if-simulation-agent-app | exit 2 and a message naming the approval record | yes |
| I existing steps | step 3 rerun into a temp folder against the committed clean output | byte-identical | byte-identical (this contribution changes no existing file) | yes |
| I existing steps | a search of the two new scripts for network use | 0 file(s) match | none: no URL, socket, urllib or requests | yes |

## Did not test

- Any live call (there is no approval record, and the Groq call and the PostgreSQL write are never made).
- Any real company or market data: every request in the sample corpus is invented.
- Whether the numeric lines in step 4 (five defaulted fields, P/E over 150, debt/equity over 5, growth over 5.0) are the right lines for real requests; they are labelled our judgment.
- Step 5 itself (it is copied in from its committed output, not rerun, because it writes a dated log into `logs/`).
- The recipe's status and TODO markers, which this contribution did not edit.
