# Step 4 quality audit: portfolio-dashboard, set `odd-empty`

Holdings: 0. Without a reject: 0. Rejects: 0. Flags: 4.

## Rejects (step 5 stops on these)

None.

## Flags

| Code | Where | Expected | Found | Note |
|---|---|---|---|---|
| empty-list | stocks | no holdings | 0 | the node answers with its own No Data page and nothing else |
| count-not-length | summary.totalStocks | 0 | 5 | the page shows the list's length; the summary's count is never read |
| page-claim | the page's own text | "Real-time tracking of your AI stock investments" and "Data from Yahoo Finance" | sample data | the node writes this text on every page; in sample mode the numbers are neither live nor from Yahoo Finance |
| data-age | summary.lastUpdated | within 1 day(s) of the run (2026-12-13T00:00:00Z) | 2026-10-10T00:00:00.000Z (64 days earlier) | the page says real-time and shows this date at the bottom |

## Notes

- Flags are what this step found. None of them is a verdict; a person decides what a flag means for the run.

Parameters (ours, judgments): {"MONEY_TOLERANCE": 0.01, "PERCENT_TOLERANCE": 0.01, "PALETTE_COLOURS": 8, "STALE_DAYS": 1, "PERCENT_FLOOR": -100.0}.
