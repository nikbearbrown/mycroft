# Input sensitivity map: self-test results

Recipe: what-if-simulation-agent. 19 of 19 checks behaved as expected; 12 are deliberate attempts to break the map (one change each, in a scratch copy). Expected effects were written from the logic of the thing changed before the first run.

| Section | Ran | Saw | Expected | As expected |
|---|---|---|---|---|
| A committed run | the map with --no-write on the repository | exit 0; says nothing written: True | exit 0, prints a one-line summary, writes nothing | yes |
| A committed run | a fresh 300-request run into a scratch folder | exit 0; byte-identical to the committed .md and .json: True | exit 0; the committed outputs are what the script writes (idempotent) | yes |
| B invariants | the map twice on the scratch copy (40 requests) | exits 0/0; the two runs are byte-identical: True | exit 0 both; identical output (seeded, no clock) | yes |
| B invariants | which fields the map groups as never | ['company', 'current_price', 'market_cap_billions', 'ticker', 'time_horizon'] | exactly ['company', 'current_price', 'market_cap_billions', 'ticker', 'time_horizon']: the workflow's Sim 1, Sim 2, Sim 3 and aggregate code never read price, market cap, company or ticker, and the horizon only scales return estimates | yes |
| B invariants | the human report's wording | says 'does not say pass': True; contains a verdict word (PASS/FAIL/wrong): False | describes only; never a verdict | yes |
| B invariants | --no-write with an --out-dir | the folder was created: False | nothing is created or written | yes |
| B invariants | every file the map reads (port, step 4, workflow, recipe), hashed before the runs and after them | unchanged: True | unchanged: the map only reads its inputs | yes |
| C pe-cut | the balanced investor's P/E limit moved from 40 to 60 in a scratch port | P/E 40.01 same as 40: True; P/E 80 differs from 40: True; growth's counts unchanged: True | the step leaves 40 (40.01 gives the same answer as 40), P/E 80 now differs from 40, and growth's counts do not change | yes |
| C price-counts | a scratch aggregate that adds one point to the raw score when the price is over 1000 | price can change the score in 40 of 40; company and ticker still 0: True; price grouped as step | price's count becomes greater than 0 (the sweep crosses 1000) and it is no longer grouped as never; company and ticker stay 0 | yes |
| C horizon-flat | the horizon multiplier fixed at 1.0 in a scratch aggregate | horizon: 1 different return estimate(s), 1 different score(s); baseline had 3 | the three horizons now give one return estimate (the baseline gives three) and still one score | yes |
| C seed | a different seed (7) with the same 40 requests | exit 0; sections A and B unchanged: True; never-set unchanged: True | A and B do not depend on the seed; the fields that never move the score stay the same five | yes |
| C step4-line | step 4's DEFAULT_LINE changed from 5 to 4 in a scratch copy | line 4; both requests flagged: True | section F follows step 4's own function: line 4, and the request that leaves out four fields is now flagged too | yes |
| C workflow-weight | the workflow's Sim 2 debt/equity criterion weight changed from 0.20 to 0.10 in a scratch copy | declared debt/equity weight 0.1; measured count 3 (baseline 3) | the declared column reads 0.1 (it is read from the workflow, not typed in) and the measured count, which runs the port, does not change | yes |
| C workflow-read | a comment 'data.pe_ratio' appended to the workflow's Sim 1 JavaScript in a scratch copy | Sim 1 node reads: {'pe_ratio': 1, 'revenue_growth': 1, 'sentiment_score': 1} | section D now lists pe_ratio (1 read) under the Sim 1 node: it follows the workflow's text | yes |
| C no-workflow | the workflow file removed from a scratch copy | exit 0; D: not available; E: not available; A and C unchanged: True | D and E say 'not available'; A, B, C and F, which run the port, are unaffected | yes |
| D trunc-wf | the workflow truncated | exit 1; message has 'does not parse': True; wrote output: False | exit 1, says 'does not parse', writes nothing | yes |
| D no-port | the step-5 port removed | exit 2; message has 'missing': True; wrote output: False | exit 2, says 'missing', writes nothing | yes |
| D zero-requests | --requests 0 | exit 2; message has 'at least 1': True; wrote output: False | exit 2, says 'at least 1', writes nothing | yes |
| D badopt | an unknown option | exit 2 | exit 2 | yes |

## Did not test

- Whether the 300 random requests in the stated ranges are representative of any real use.
- Two fields changed together (the map changes one at a time).
- A port whose simulators were rewritten (only a P/E cut, an aggregate term and the horizon multiplier were changed).
- Whether the workflow's cuts and weights suit investing; the map describes behaviour and does not judge it.
- Any live call: there is none; the map only runs the local port on invented requests.

## Broke during testing, fixed

- Nothing failed: every check behaved as expected on the first run. Two of my own checks (the read-only check and the --no-write check) were rewritten for clarity before that first run, so a first-run pass is not evidence they could fail; the break tests are.
