# Self-test results: n8n-risk-management-agent

56 of 56 checks passed; 34 of them are deliberate breaks that a script had to catch.

| Check | Expected | Got | Result |
|---|---|---|---|
| toFixed rounds an exact tie half up (0.125 -> 0.13) | 0.13 | 0.13 | pass |
| toFixed uses the binary value (1.005 -> 1.00) | 1.00 | 1.00 | pass |
| toFixed keeps the sign of a small negative (-0.001 -> -0.00) | -0.00 | -0.00 | pass |
| toFixed of NaN is the text NaN | NaN | NaN | pass |
| toFixed of Infinity is the text Infinity | Infinity | Infinity | pass |
| toFixed of 1e21 is exponent text | 1e+21 | 1e+21 | pass |
| parseFloat reads a leading number (12abc -> 12) | 12.0 | 12.0 | pass |
| parseFloat of N/A is NaN | nan | nan | pass |
| parseFloat of undefined is NaN | nan | nan | pass |
| parseFloat reads Infinity | inf | inf | pass |
| Number to text: 1e-7 | 1e-7 | 1e-7 | pass |
| Number to text: 100 is 100 | 100 | 100 | pass |
| undefined === undefined is true (a quote with no symbol matches a row with no Ticker) | True | True | pass |
| null === undefined is false | False | False | pass |
| 1 === '1' is false | False | False | pass |
| 0 / 0 is NaN | nan | nan | pass |
| 1 / 0 is Infinity | inf | inf | pass |
| -1 / 0 is -Infinity | -inf | -inf | pass |
| steps 1 to 5 write their outputs for a clean set | all three files exist | {'validated.json': True, 'quality-checked.json': True, 'risk-output.json': True} | pass |
| a second run is byte-identical | same bytes | compared | pass |
| step 6 writes a report and a log for a clean set | exit 0 | exit 0 | pass |
| a text price flows through as NaN and reads as risk score 0, HOLD (null in JSON) | NVDA: score 0, HOLD, price NaN | (0, 'HOLD') | pass |
| break: a changed byte in a frozen sample is caught at ingest | exit 1 and a SHA-256 reject | exit 1, rejects [{'file': 'clean/inputs.json', 'reason': 'SHA-256 differs from the one fro | pass |
| break: an envelope that approves live calls stops ingest and step 5 | both exit 1 | ingest and step 5 both refused | pass |
| break: a missing manifest stops ingest | exit 1 | exit 1 | pass |
| break: a workflow missing a node is caught at steps 1 and 2 | both exit 1 | both exit 1 | pass |
| break: something shaped like a real API key in the workflow stops step 1 | exit 1 | exit 1 | pass |
| break: a row without Avg_Cost is rejected at step 3 and not promoted | exit 1, nothing promoted | exit 1, promoted 0, rejects 1 | pass |
| break: fewer quotes than rows is rejected at step 3 and not promoted | exit 1, nothing promoted | exit 1, promoted 0, rejects 1 | pass |
| break: a quote with no Global Quote is rejected at step 3 and not promoted | exit 1, nothing promoted | exit 1, promoted 0, rejects 1 | pass |
| break: a quote with an empty Global Quote is rejected at step 3 and not promoted | exit 1, nothing promoted | exit 1, promoted 0, rejects 2 | pass |
| break: a row whose Shares is a list is rejected at step 3 and not promoted | exit 1, nothing promoted | exit 1, promoted 0, rejects 1 | pass |
| break: a document that is not an object is rejected at step 3 and not promoted | exit 1, nothing promoted | exit 1, promoted 0, rejects 1 | pass |
| break: a quote for a symbol that is not in the sheet is a reject and step 5 does not run it | a reject and no step-5 output | flags ['stale-quote'], rejects 1, step 5 ran: False | pass |
| break: a price of N/A is flagged | flag price-not-a-number | flags ['positions-do-not-sum-to-portfolio-value', 'price-not-a-number', 'stale-quote'], re | pass |
| break: a portfolio value of 0 is flagged | flag portfolio-value-not-positive | flags ['portfolio-value-not-positive', 'stale-quote'], rejects 0, step 5 ran: True | pass |
| break: an Avg_Cost of 0 is flagged | flag avg-cost-not-positive | flags ['avg-cost-not-positive', 'stale-quote'], rejects 0, step 5 ran: True | pass |
| break: negative shares are flagged | flag shares-not-positive | flags ['positions-do-not-sum-to-portfolio-value', 'shares-not-positive', 'stale-quote'], r | pass |
| break: a repeated ticker is flagged | flag duplicate-ticker | flags ['duplicate-ticker', 'positions-do-not-sum-to-portfolio-value', 'stale-quote'], reje | pass |
| break: a price far from its previous close is flagged | flag far-from-previous-close | flags ['change-not-price-minus-previous-close', 'far-from-previous-close', 'positions-do-n | pass |
| break: a reported change that is not price minus previous close is flagged | flag change-not-price-minus-previous-close | flags ['change-not-price-minus-previous-close', 'stale-quote'], rejects 0, step 5 ran: Tru | pass |
| break: an old trading day is flagged as stale | flag stale-quote | flags ['stale-quote'], rejects 0, step 5 ran: True | pass |
| break: sheet rows that disagree on Portfolio_Value are flagged | flag portfolio-value-differs-between-rows | flags ['portfolio-value-differs-between-rows', 'position-over-100-percent', 'stale-quote'] | pass |
| break: a changed volatility constant in the port (252 -> 250) is caught by the Node parity check | exit 1 with differences | exit 1 | pass |
| break: a changed risk increment in the port (+40 -> +45) is caught by the Node parity check | exit 1 with differences | exit 1 | pass |
| break: a changed alert threshold in the port (70 -> 71) is caught by the Node parity check | exit 1 with differences | exit 1 | pass |
| break: step 6 refuses an envelope that approves live calls and writes nothing | exit 2 | exit 2 | pass |
| break: step 6 refuses when step 2's SHA-256 is not the manifest's | exit 2 | exit 2 | pass |
| break: gate 1 fails on an empty tree | exit 1 | exit 1 | pass |
| break: gate 2 fails on an empty tree | exit 1 | exit 1 | pass |
| break: gate 3 fails on an empty tree | exit 1 | exit 1 | pass |
| break: gate 4 fails on an empty tree | exit 1 | exit 1 | pass |
| break: gate 5 fails on an empty tree | exit 1 | exit 1 | pass |
| break: gate 6 fails on an empty tree | exit 1 | exit 1 | pass |
| break: gate 5 fails when a log records a live call and no approval record exists | exit 1 | exit 1 | pass |
| break: gate 3 fails on a corrupt JSON file beside valid ones | exit 1 | exit 1 | pass |
