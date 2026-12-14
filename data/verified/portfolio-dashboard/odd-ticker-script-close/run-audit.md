# Run audit: portfolio-dashboard, set `odd-ticker-script-close`

22 comparisons: 7 agree, 0 differ, 15 not available. This audit does not say pass; a person reads each row.

| # | Comparison | Left | Right | Result |
|---|---|---|---|---|
| C01 | the file's SHA-256 against the manifest | file on disk: "46ea8ec18152" | manifest.json: "46ea8ec18152" | **agrees** |
| C02 | step 2's recorded SHA-256 against the file | step 2 ingested.json: "46ea8ec18152" | file on disk: "46ea8ec18152" | **agrees** |
| C03 | step 3's promoted document against step 2's | step 3 document: "present" | step 2 body: "present" | **agrees** |
| C04 | step 3's holding count against the document | step 3 record_count: 5 | the document's stocks list: 5 | **agrees** |
| C05 | step 4's holding count against step 3's | step 4 record_count: 5 | step 3 record_count: 5 | **agrees** |
| C06 | step 4's verified plus rejected holdings against the count | verified_count + rejected holdings: 5 | record_count: 5 | **agrees** |
| C07 | step 5's log names this set and its page | step 5 log fixture_set: null | this set: "odd-ticker-script-close" | **not available** (the step that makes it did not run for this set) |
| C08 | step 5's page against what the port makes from step 3's document | dashboard.html: null | port output: null | **not available** (the step that makes it did not run for this set) |
| C09 | the render check's page length against the page on disk | render-check.json: "7004 characters" | dashboard.html: null | **not available** (the step that makes it did not run for this set) |
| Q01 | a ticker step 4 rejected really is in the page unchanged | step 4 reject stocks[0].ticker: "NV</script>DA" | the page the original would return: "contains it verbatim" | **agrees** |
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
