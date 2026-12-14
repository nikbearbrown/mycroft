# Run audit: portfolio-dashboard, set `odd-total-mismatch`

22 comparisons: 22 agree, 0 differ, 0 not available. This audit does not say pass; a person reads each row.

| # | Comparison | Left | Right | Result |
|---|---|---|---|---|
| C01 | the file's SHA-256 against the manifest | file on disk: "56af97c0f552" | manifest.json: "56af97c0f552" | **agrees** |
| C02 | step 2's recorded SHA-256 against the file | step 2 ingested.json: "56af97c0f552" | file on disk: "56af97c0f552" | **agrees** |
| C03 | step 3's promoted document against step 2's | step 3 document: "present" | step 2 body: "present" | **agrees** |
| C04 | step 3's holding count against the document | step 3 record_count: 5 | the document's stocks list: 5 | **agrees** |
| C05 | step 4's holding count against step 3's | step 4 record_count: 5 | step 3 record_count: 5 | **agrees** |
| C06 | step 4's verified plus rejected holdings against the count | verified_count + rejected holdings: 5 | record_count: 5 | **agrees** |
| C07 | step 5's log names this set and its page | step 5 log fixture_set: "odd-total-mismatch" | this set: "odd-total-mismatch" | **agrees** |
| C08 | step 5's page against what the port makes from step 3's document | dashboard.html (characters): 6986 | port output (characters): 6986 | **agrees** |
| C09 | the render check's page length against the page on disk | render-check.json: "6986 characters" | dashboard.html: "6986 characters" | **agrees** |
| P01 | table rows against holdings | rows in the page: 5 | holdings in the fetcher's summary: 5 | **agrees** |
| P02 | each ticker cell against the fetcher's ticker | ticker cells: ["NVDA", "MSFT", "GOOGL", "META", "AMD"] | fetcher tickers: ["NVDA", "MSFT", "GOOGL", "META", "AMD"] | **agrees** |
| P03 | each value cell against currentValue | value cells: ["$25,228.125", "$12,360.00", "$6,640.00", "$14,750.00", "$6,120.00"] | fetcher currentValue: [25228.125, 12360, 6640, 14750, 6120] | **agrees** |
| P04 | each gain cell and arrow against gainLoss | gain cells: ["↑ $2,728.125", "↑ $1,860.00", "↑ $1,040.00", "↑ $6,750.00", "↓ $1,080.00"] | fetcher gainLoss: [2728.125, 1860, 1040, 6750, -1080] | **agrees** |
| P05 | each percent cell against gainLossPct | percent cells: ["+12.13%", "+17.71%", "+18.57%", "+84.38%", "-15%"] | fetcher gainLossPct: ["12.13", "17.71", "18.57", "84.38", "-15.00"] | **agrees** (the page drops trailing zeros (-15.00 shows as -15%); the numbers are compared, not the text) |
| P06 | card: portfolio value against totalCurrentValue | card text: "$70,000.00" | fetcher totalCurrentValue: "70000.00" | **agrees** |
| P07 | card: total cost against totalCostBasis | card text: "$53,800.00" | fetcher totalCostBasis: "53800.00" | **agrees** |
| P08 | card: gain against totalGainLoss | card text: "+$11,298.13" | fetcher totalGainLoss: "11298.13" | **agrees** |
| P09 | card: holdings against the list's length | card text: "5" | holdings in the fetcher's summary: 5 | **agrees** |
| P10 | the UP or DOWN badge against totalGainLoss | badge text: "📈 Portfolio is UP $11,298.13 (+21%)" | fetcher totalGainLoss: "11298.13" | **agrees** |
| P11 | the chart's values against currentValue | chart data: ["25228.125", "12360", "6640", "14750", "6120"] | fetcher currentValue: [25228.125, 12360, 6640, 14750, 6120] | **agrees** |
| P12 | the footer date against lastUpdatedFormatted | footer: "Last updated: 10/10/2026, 12:00:00 AM" | fetcher lastUpdatedFormatted: "10/10/2026, 12:00:00 AM" | **agrees** |
| T01 | a total step 4 said is not the sum: the page shows the summary's number | step 4 flag summary.totalCurrentValue: "70000.00" | the page's card: "$70,000.00" | **agrees** |
