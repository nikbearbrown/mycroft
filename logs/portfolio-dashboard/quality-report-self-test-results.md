# Self-test results: steps 4, 5 and 6 of portfolio-dashboard

34 of 34 cases passed; 24 are deliberate attempts to break the scripts.

| Case | Kind | Expected | Saw | Result |
|---|---|---|---|---|
| step 4 on the clean summary: no reject; only the page claim, the data's age and the printed percent | run | exit 0, three kinds of flag | exit 0, ['data-age', 'page-claim', 'percent-printed-differently'] | ok |
| step 5 writes the page, twice byte-identical | run | exit 0, same bytes | exit 0, 7015 bytes | ok |
| step 5's log names three approval-required handoffs, none approved | run | 3 handoffs, approved false | ["Webhook", "Call Portfolio Price Fetcher", "Generate HTML Dashboard (page script)"] | ok |
| step 6: fifteen sections in order and sixteen log fields in order | run | 15 sections, 16 fields | exit 0, 15 sections, 16 fields | ok |
| step 6: no gate is cleared, and the stop condition about unsupported claims is shown triggered by the page's own text | run | no gate decisions; claim condition triggered | gate_decisions [] | ok |
| step 6 is byte-identical on a rerun with the clock pinned | run | same bytes | same | ok |
| BREAK: the page is edited after step 5 | break | step 6 refuses, exit 2 | exit 2 | ok |
| BREAK: step 3's document is edited after step 2 | break | step 6 refuses, exit 2 | exit 2 | ok |
| BREAK: the envelope approves live calls | break | step 6 refuses, exit 2 | exit 2 | ok |
| BREAK: a ticker containing '<' is rejected | break | exit 1, one reject | exit 1, 1 rejects | ok |
| BREAK: a ticker containing '>' is rejected | break | exit 1, one reject | exit 1, 1 rejects | ok |
| BREAK: a ticker containing '&' is rejected | break | exit 1, one reject | exit 1, 1 rejects | ok |
| BREAK: a ticker containing '"' is rejected | break | exit 1, one reject | exit 1, 1 rejects | ok |
| BREAK: a ticker containing "'" is rejected | break | exit 1, one reject | exit 1, 1 rejects | ok |
| BREAK: a ticker containing '`' is rejected | break | exit 1, one reject | exit 1, 1 rejects | ok |
| BREAK: a ticker containing '\\' is rejected | break | exit 1, one reject | exit 1, 1 rejects | ok |
| BREAK: a ticker containing '$' is rejected | break | exit 1, one reject | exit 1, 1 rejects | ok |
| BREAK: a ticker containing '\n' is rejected | break | exit 1, one reject | exit 1, 1 rejects | ok |
| an unusual but safe ticker is flagged, not rejected | run | exit 0, unusual-ticker | exit 0, ['unusual-ticker', 'percent-printed-differently', 'page-claim', 'data-age'] | ok |
| BREAK: a total that is not the sum is flagged with both numbers | break | total-not-sum naming 70000.00 and the sum | ['percent-printed-differently', 'total-not-sum', 'page-claim', 'data-age'] | ok |
| BREAK: a gain that is not value minus cost is flagged | break | gain-not-value-minus-cost | ['gain-not-value-minus-cost', 'percent-not-gain-over-cost', 'percent-printed-differently', 'total-not-sum', 'page-claim', 'data-age'] | ok |
| BREAK: a percent that is not gain over cost is flagged | break | percent-not-gain-over-cost | ['percent-printed-differently', 'percent-not-gain-over-cost', 'percent-printed-differently', 'page-claim', 'data-age'] | ok |
| BREAK: a value that is not shares times price is flagged | break | value-not-shares-times-price | ['gain-not-value-minus-cost', 'value-not-shares-times-price', 'percent-printed-differently', 'total-not-sum', 'page-claim', 'data-age'] | ok |
| BREAK: a ticker twice is a duplicate, flagged | break | duplicate-ticker | ['percent-printed-differently', 'duplicate-ticker', 'total-not-sum', 'total-not-sum', 'total-not-sum', 'count-not-length', 'page-claim', 'data-age'] | ok |
| BREAK: nine holdings against eight colours is flagged | break | more-holdings-than-colours | ['percent-printed-differently', 'more-holdings-than-colours', 'total-not-sum', 'total-not-sum', 'total-not-sum', 'count-not-length', 'page-claim', 'data-age'] | ok |
| BREAK: a zero value and zero gain are flagged | break | non-positive-value and zero-gain-drawn-up | ['non-positive-value', 'zero-gain-drawn-up', 'percent-printed-differently', 'gain-not-value-minus-cost', 'value-not-shares-times-price', 'percent-printed-differently', 'total-not-sum', 'total-not-sum', 'page-claim', 'data-age'] | ok |
| BREAK: a percent below minus one hundred is flagged | break | percent-below-floor | ['percent-below-floor', 'percent-printed-differently', 'percent-not-gain-over-cost', 'percent-printed-differently', 'page-claim', 'data-age'] | ok |
| BREAK: a count that is not the list's length is flagged | break | count-not-length | ['percent-printed-differently', 'count-not-length', 'page-claim', 'data-age'] | ok |
| data of today's date is not flagged as old | run | no data-age flag | ['percent-printed-differently', 'page-claim'] | ok |
| an empty list is flagged as the No Data page | run | empty-list | ['empty-list', 'count-not-length', 'page-claim', 'data-age'] | ok |
| step 5 renders the No Data page for an empty list | run | exit 0, a short page | exit 0 | ok |
| BREAK: step 5 stops on a set step 4 rejected, and writes no page | break | exit 1, no page | exit 1 | ok |
| BREAK: step 5 stops on a set step 3 rejected, and writes no page | break | exit 1, no page | exit 1 | ok |
| BREAK: step 5 stops when step 4 has not run | break | exit 1 | exit 1 | ok |

## Did not test

- a live run
- real portfolio data
- a browser
- Chart.js
- whether the eight-colour flag matches how Chart.js picks colours for a ninth slice
