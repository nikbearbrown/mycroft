# Self-test results: run audit, page port and render check of portfolio-dashboard

23 of 23 cases passed; 17 are deliberate attempts to break the scripts.

| Case | Kind | Expected | Saw | Result |
|---|---|---|---|---|
| audit baseline: every comparison on the clean set agrees | run | 21 agree | 21 rows, ['agrees'] | ok |
| BREAK: one value cell in the page is changed (25,228.125 to 25,228.126) | break | differ exactly ['C08', 'P03'] | differ ['C08', 'P03'], not available [] | ok |
| BREAK: the headline badge says DOWN where the portfolio is up | break | differ exactly ['C08', 'C09', 'P10'] | differ ['C08', 'C09', 'P10'], not available [] | ok |
| BREAK: a gain arrow is flipped | break | differ exactly ['C08', 'P04'] | differ ['C08', 'P04'], not available [] | ok |
| BREAK: the footer date is changed | break | differ exactly ['C08', 'P12'] | differ ['C08', 'P12'], not available [] | ok |
| BREAK: the chart's first value is changed | break | differ exactly ['C08', 'P11'] | differ ['C08', 'P11'], not available [] | ok |
| BREAK: the holdings card says 6 | break | differ exactly ['C08', 'P09'] | differ ['C08', 'P09'], not available [] | ok |
| BREAK: a table row is deleted from the page | break | differ exactly ['C08', 'C09', 'P01', 'P02', 'P03', 'P04', 'P05'] | differ ['C08', 'C09', 'P01', 'P02', 'P03', 'P04', 'P05'], not available [] | ok |
| BREAK: step 2 records a different SHA-256 | break | differ exactly ['C02'] | differ ['C02'], not available [] | ok |
| BREAK: step 3's holding count is changed | break | differ exactly ['C04', 'C05'] | differ ['C04', 'C05'], not available [] | ok |
| BREAK: step 4's verified count is changed | break | differ exactly ['C06'] | differ ['C06'], not available [] | ok |
| BREAK: the page is deleted: comparisons become not available, none differs | break | differ exactly [], not available exactly ['C08', 'C09', 'P01', 'P02', 'P03', 'P04', 'P05', 'P06', 'P07', 'P08', 'P09', 'P10', 'P11', 'P12'] | differ [], not available ['C08', 'C09', 'P01', 'P02', 'P03', 'P04', 'P05', 'P06', 'P07', 'P08', 'P09', 'P10', 'P11', 'P12'] | ok |
| BREAK: step 3's document is edited after step 2 | break | differ exactly ['C03', 'C08'] | differ ['C03', 'C08'], not available [] | ok |
| a stopped set: step 4's reject is confirmed against the page the original would return | run | Q01 agrees, nothing differs | agrees | ok |
| the port against the original JavaScript on 400 generated summaries | run | 0 differences; mostly pages, some throws | 375 identical pages, 25 both throw, 0 different | ok |
| render check: a clean summary gives a parsing chart script and no extra elements | run | parses, none extra, no NaN | {"chart_script_parses": true, "nan_cells": 0} | ok |
| render check: an apostrophe in a ticker stops the chart script parsing | break | parses false, SyntaxError | SyntaxError: Unexpected identifier 'D' | ok |
| render check: a closing script tag in a ticker cuts the chart script short | break | less than half the control's script, and it does not parse | 145 of 1270 characters | ok |
| render check: a tag in a ticker adds an element the control does not have | break | {'b': 1} | {"b": 1} | ok |
| render check: text where a price belongs reads NaN in three cells and one chart value | break | 3 NaN cells, 1 NaN chart value | 3, 1 | ok |
| render check: a missing summary returns no page | break | throws | throws | ok |
| render check: an empty list is the No Data page | run | No Data page | True | ok |
| render check: a summary total that is not the sum shows the summary's number | run | card disagrees with the holdings | {"value_shown": "70,000.00", "sum_of_holdings": "65,098.125", "agree": false} | ok |

## Did not test

- a live run
- a browser
- Chart.js
- documents with more than a few dozen holdings
- tickers with non-BMP characters
