# Run audit: portfolio-dashboard, set `odd-empty`

21 comparisons: 9 agree, 0 differ, 12 not available. This audit does not say pass; a person reads each row.

| # | Comparison | Left | Right | Result |
|---|---|---|---|---|
| C01 | the file's SHA-256 against the manifest | file on disk: "39e1eb173c56" | manifest.json: "39e1eb173c56" | **agrees** |
| C02 | step 2's recorded SHA-256 against the file | step 2 ingested.json: "39e1eb173c56" | file on disk: "39e1eb173c56" | **agrees** |
| C03 | step 3's promoted document against step 2's | step 3 document: "present" | step 2 body: "present" | **agrees** |
| C04 | step 3's holding count against the document | step 3 record_count: 0 | the document's stocks list: 0 | **agrees** |
| C05 | step 4's holding count against step 3's | step 4 record_count: 0 | step 3 record_count: 0 | **agrees** |
| C06 | step 4's verified plus rejected holdings against the count | verified_count + rejected holdings: 0 | record_count: 0 | **agrees** |
| C07 | step 5's log names this set and its page | step 5 log fixture_set: "odd-empty" | this set: "odd-empty" | **agrees** |
| C08 | step 5's page against what the port makes from step 3's document | dashboard.html (characters): 198 | port output (characters): 198 | **agrees** |
| C09 | the render check's page length against the page on disk | render-check.json: "198 characters" | dashboard.html: "198 characters" | **agrees** |
| P01 | table rows against holdings | the page: null | the fetcher's summary: null | **not available** (the document has no holdings or no summary, so the node's own page has none of these) |
| P02 | each ticker cell against the fetcher's ticker | the page: null | the fetcher's summary: null | **not available** (the document has no holdings or no summary, so the node's own page has none of these) |
| P03 | each value cell against currentValue | the page: null | the fetcher's summary: null | **not available** (the document has no holdings or no summary, so the node's own page has none of these) |
| P04 | each gain cell and arrow against gainLoss | the page: null | the fetcher's summary: null | **not available** (the document has no holdings or no summary, so the node's own page has none of these) |
| P05 | each percent cell against gainLossPct | the page: null | the fetcher's summary: null | **not available** (the document has no holdings or no summary, so the node's own page has none of these) |
| P06 | card: portfolio value against totalCurrentValue | the page: null | the fetcher's summary: null | **not available** (the document has no holdings or no summary, so the node's own page has none of these) |
| P07 | card: total cost against totalCostBasis | the page: null | the fetcher's summary: null | **not available** (the document has no holdings or no summary, so the node's own page has none of these) |
| P08 | card: gain against totalGainLoss | the page: null | the fetcher's summary: null | **not available** (the document has no holdings or no summary, so the node's own page has none of these) |
| P09 | card: holdings against the list's length | the page: null | the fetcher's summary: null | **not available** (the document has no holdings or no summary, so the node's own page has none of these) |
| P10 | the UP or DOWN badge against totalGainLoss | the page: null | the fetcher's summary: null | **not available** (the document has no holdings or no summary, so the node's own page has none of these) |
| P11 | the chart's values against currentValue | the page: null | the fetcher's summary: null | **not available** (the document has no holdings or no summary, so the node's own page has none of these) |
| P12 | the footer date against lastUpdatedFormatted | the page: null | the fetcher's summary: null | **not available** (the document has no holdings or no summary, so the node's own page has none of these) |
