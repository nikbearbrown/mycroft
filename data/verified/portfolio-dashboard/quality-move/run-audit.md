# Run audit: portfolio-dashboard, set `quality-move`

21 comparisons: 21 agree, 0 differ, 0 not available. This audit does not say pass; a person reads each row.

| # | Comparison | Left | Right | Result |
|---|---|---|---|---|
| C01 | the file's SHA-256 against the manifest | file on disk: "288185dea81d" | manifest.json: "288185dea81d" | **agrees** |
| C02 | step 2's recorded SHA-256 against the file | step 2 ingested.json: "288185dea81d" | file on disk: "288185dea81d" | **agrees** |
| C03 | step 3's promoted document against step 2's | step 3 document: "present" | step 2 body: "present" | **agrees** |
| C04 | step 3's holding count against the document | step 3 record_count: 5 | the document's stocks list: 5 | **agrees** |
| C05 | step 4's holding count against step 3's | step 4 record_count: 5 | step 3 record_count: 5 | **agrees** |
| C06 | step 4's verified plus rejected holdings against the count | verified_count + rejected holdings: 5 | record_count: 5 | **agrees** |
| C07 | step 5's log names this set and its page | step 5 log fixture_set: "quality-move" | this set: "quality-move" | **agrees** |
| C08 | step 5's page against what the port makes from step 3's document | dashboard.html (characters): 6992 | port output (characters): 6992 | **agrees** |
| C09 | the render check's page length against the page on disk | render-check.json: "6992 characters" | dashboard.html: "6992 characters" | **agrees** |
| P01 | table rows against holdings | rows in the page: 5 | holdings in the fetcher's summary: 5 | **agrees** |
| P02 | each ticker cell against the fetcher's ticker | ticker cells: ["NVDA", "MSFT", "GOOGL", "META", "AMD"] | fetcher tickers: ["NVDA", "MSFT", "GOOGL", "META", "AMD"] | **agrees** |
| P03 | each value cell against currentValue | value cells: ["$25,228.125", "$12,360.00", "$6,640.00", "$14,750.00", "$3,720.00"] | fetcher currentValue: [25228.125, 12360, 6640, 14750, 3720] | **agrees** |
| P04 | each gain cell and arrow against gainLoss | gain cells: ["↑ $2,728.125", "↑ $1,860.00", "↑ $1,040.00", "↑ $6,750.00", "↓ $3,480.00"] | fetcher gainLoss: [2728.125, 1860, 1040, 6750, -3480] | **agrees** |
| P05 | each percent cell against gainLossPct | percent cells: ["+12.13%", "+17.71%", "+18.57%", "+84.38%", "-48.33%"] | fetcher gainLossPct: ["12.13", "17.71", "18.57", "84.38", "-48.33"] | **agrees** (the page drops trailing zeros (-15.00 shows as -15%); the numbers are compared, not the text) |
| P06 | card: portfolio value against totalCurrentValue | card text: "$62,698.13" | fetcher totalCurrentValue: "62698.13" | **agrees** |
| P07 | card: total cost against totalCostBasis | card text: "$53,800.00" | fetcher totalCostBasis: "53800.00" | **agrees** |
| P08 | card: gain against totalGainLoss | card text: "+$8,898.13" | fetcher totalGainLoss: "8898.13" | **agrees** |
| P09 | card: holdings against the list's length | card text: "5" | holdings in the fetcher's summary: 5 | **agrees** |
| P10 | the UP or DOWN badge against totalGainLoss | badge text: "📈 Portfolio is UP $8,898.13 (+16.54%)" | fetcher totalGainLoss: "8898.13" | **agrees** |
| P11 | the chart's values against currentValue | chart data: ["25228.125", "12360", "6640", "14750", "3720"] | fetcher currentValue: [25228.125, 12360, 6640, 14750, 3720] | **agrees** |
| P12 | the footer date against lastUpdatedFormatted | footer: "Last updated: 10/10/2026, 12:00:00 AM" | fetcher lastUpdatedFormatted: "10/10/2026, 12:00:00 AM" | **agrees** |
