# Run audit: portfolio-dashboard, set `odd-no-summary`

21 comparisons: 3 agree, 0 differ, 18 not available. This audit does not say pass; a person reads each row.

| # | Comparison | Left | Right | Result |
|---|---|---|---|---|
| C01 | the file's SHA-256 against the manifest | file on disk: "e17d5e8c631d" | manifest.json: "e17d5e8c631d" | **agrees** |
| C02 | step 2's recorded SHA-256 against the file | step 2 ingested.json: "e17d5e8c631d" | file on disk: "e17d5e8c631d" | **agrees** |
| C03 | step 3's promoted document against step 2's | step 3 document: "none (rejected)" | step 2 body: "present" | **not available** (step 3 rejected the set) |
| C04 | step 3's holding count against the document | step 3 record_count: 5 | the document's stocks list: 5 | **agrees** |
| C05 | step 4's holding count against step 3's | step 4 record_count: null | step 3 record_count: 5 | **not available** (the step that makes it did not run for this set) |
| C06 | step 4's verified plus rejected holdings against the count | verified_count + rejected holdings: null | record_count: null | **not available** (the step that makes it did not run for this set) |
| C07 | step 5's log names this set and its page | step 5 log fixture_set: null | this set: "odd-no-summary" | **not available** (the step that makes it did not run for this set) |
| C08 | step 5's page against what the port makes from step 3's document | dashboard.html: null | port output: null | **not available** (the step that makes it did not run for this set) |
| C09 | the render check's page length against the page on disk | render-check.json: "none: the original throws" | dashboard.html: null | **not available** (the step that makes it did not run for this set) |
| P01 | table rows against holdings | the page: null | the fetcher's summary: null | **not available** (the step that makes it did not run for this set) |
| P02 | each ticker cell against the fetcher's ticker | the page: null | the fetcher's summary: null | **not available** (the step that makes it did not run for this set) |
| P03 | each value cell against currentValue | the page: null | the fetcher's summary: null | **not available** (the step that makes it did not run for this set) |
| P04 | each gain cell and arrow against gainLoss | the page: null | the fetcher's summary: null | **not available** (the step that makes it did not run for this set) |
| P05 | each percent cell against gainLossPct | the page: null | the fetcher's summary: null | **not available** (the step that makes it did not run for this set) |
| P06 | card: portfolio value against totalCurrentValue | the page: null | the fetcher's summary: null | **not available** (the step that makes it did not run for this set) |
| P07 | card: total cost against totalCostBasis | the page: null | the fetcher's summary: null | **not available** (the step that makes it did not run for this set) |
| P08 | card: gain against totalGainLoss | the page: null | the fetcher's summary: null | **not available** (the step that makes it did not run for this set) |
| P09 | card: holdings against the list's length | the page: null | the fetcher's summary: null | **not available** (the step that makes it did not run for this set) |
| P10 | the UP or DOWN badge against totalGainLoss | the page: null | the fetcher's summary: null | **not available** (the step that makes it did not run for this set) |
| P11 | the chart's values against currentValue | the page: null | the fetcher's summary: null | **not available** (the step that makes it did not run for this set) |
| P12 | the footer date against lastUpdatedFormatted | the page: null | the fetcher's summary: null | **not available** (the step that makes it did not run for this set) |
