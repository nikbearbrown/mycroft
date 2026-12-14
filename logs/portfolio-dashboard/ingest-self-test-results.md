# Self-test results: steps 2 and 3 of portfolio-dashboard

33 of 33 cases passed; 22 are deliberate attempts to break the scripts.

| Case | Kind | Expected | Saw | Result |
|---|---|---|---|---|
| baseline: all 12 sets ingest | run | exit 0, 12 sets ingested | exit 0, 12 sets | ok |
| rerun is byte-identical | run | same bytes | same | ok |
| every source is named with a status; none performed | run | five rows, three approval-required, none live | {"Webhook": "approval-required", "Call Portfolio Price Fetcher": "approval-required", "Generate HTML Dashboard (page script)": "approval-required", "Generate HTML Dashboard": "available", "Respond to Webhook": "skipped"} | ok |
| BREAK: one digit changed after freezing | break | exit 1, reject names the SHA-256 | exit 1 | ok |
| BREAK: file not listed in the manifest | break | exit 1, 'not listed' | exit 1 | ok |
| BREAK: frozen but not valid JSON | break | exit 1, 'not valid JSON' | exit 1 | ok |
| BREAK: listed file missing | break | exit 1, 'missing' | exit 1 | ok |
| BREAK: envelope with live_calls_approved true | break | exit 1 and a STOP line | exit 1 | ok |
| BREAK: envelope with mode live | break | exit 1 and a STOP line | exit 1 | ok |
| BREAK: no run envelope | break | exit 1 and a STOP line | exit 1 | ok |
| BREAK: no manifest | break | exit 1, names the manifest | exit 1 | ok |
| BREAK: workflow without its Respond to Webhook node | break | exit 1, names the node | exit 1 | ok |
| BREAK: a set that has no folder | break | exit 2 | exit 2 | ok |
| step 3: the clean summary is promoted | run | promoted, 5 holdings | exit 0, 5 holdings, 0 rejects | ok |
| BREAK: a holding without gainLoss | break | rejected, names stocks[2].gainLoss | exit 1, missing ['stocks[2].gainLoss'] | ok |
| BREAK: a summary without lastUpdatedFormatted | break | rejected, names the field | exit 1, missing ['summary.lastUpdatedFormatted'] | ok |
| BREAK: no summary object | break | rejected, names summary | exit 1 | ok |
| BREAK: currentValue is text | break | rejected as not reading as a number | exit 1, parse_errors 1 | ok |
| BREAK: currentValue is null | break | rejected as not reading as a number | exit 1, parse_errors 1 | ok |
| BREAK: currentValue is true | break | rejected as not reading as a number | exit 1, parse_errors 1 | ok |
| BREAK: currentValue is empty text | break | rejected as not reading as a number | exit 1, parse_errors 1 | ok |
| BREAK: currentValue is an empty list | break | rejected as not reading as a number | exit 1, parse_errors 1 | ok |
| currentValue is text starting with a number: it reads as a number, so it is promoted | run | promoted (parseFloat reads it) | exit 0 | ok |
| currentValue is numeric text: it reads as a number, so it is promoted | run | promoted (parseFloat reads it) | exit 0 | ok |
| currentValue is text with a leading space: it reads as a number, so it is promoted | run | promoted (parseFloat reads it) | exit 0 | ok |
| currentValue is a huge number: it reads as a number, so it is promoted | run | promoted (parseFloat reads it) | exit 0 | ok |
| currentValue is Infinity: it reads as a number, so it is promoted | run | promoted (parseFloat reads it) | exit 0 | ok |
| BREAK: stocks is text | break | rejected, 'not a list' | exit 1 | ok |
| BREAK: a holding that is null | break | rejected, 'not an object' | exit 1 | ok |
| BREAK: an empty ticker | break | rejected, 'non-empty text' | exit 1 | ok |
| an empty stocks list has a shape the node handles: promoted with a note | run | promoted, one note | exit 0, notes 1 | ok |
| fields the node never reads are not required (and extras are ignored) | run | promoted | exit 0 | ok |
| BREAK: the document is a list | break | rejected | exit 1 | ok |

## Did not test

- a live run
- real portfolio data
- a very large document
- files with a byte-order mark
- a manifest that lists a file twice
