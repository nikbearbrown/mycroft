# Fixture manifest — Retail Investor Anxiety Index (frozen sample)

Frozen clock: **2026-12-08T12:00:00+00:00**. Every post is invented; tickers FAKEA–FAKEE are fictional. Machine-readable twin: `fixture-manifest.json`.

## What the sets are

- **clean** — 24 posts across r/wallstreetbets, r/investing and r/stocks (8 each). Every post satisfies the type contract, so any finding on this set is a false alarm.
- **defective** — 15 planted defects across two readable files and one truncated file. Each names the step that must catch it.

## Planted defects

| ID | Class | Where | Must be caught at | As |
|---|---|---|---|---|
| D01 | unparseable_file | `reddit-stocks-unparseable.json.broken` (whole file) | step 3 | `parse_errors` |
| D02 | malformed_row | `reddit-investing.json` data.children[2] | step 3 | `shape_errors` |
| D03 | missing_required_field | `reddit-investing.json` data.children[3].data | step 3 | `missing_fields` |
| D04 | missing_required_field | `reddit-investing.json` data.children[4].data | step 3 | `missing_fields` |
| D05 | duplicate | `reddit-investing.json` id "x777" | step 4 | `duplicates` |
| D06 | duplicate | `reddit-investing.json` data.children[4..5] | step 4 | `duplicates` |
| D07 | type_violation | `reddit-wallstreetbets.json` data.children[2].data | step 4 | `flags` |
| D08 | timestamp_unreadable | `reddit-wallstreetbets.json` data.children[3].data | step 4 | `flags` |
| D09 | stale_timestamp | `reddit-investing.json` data.children[6].data | step 4 | `flags` |
| D10 | range_violation | `reddit-investing.json` data.children[7].data | step 4 | `flags` |
| D11 | filtered_by_design | `reddit-wallstreetbets.json` data.children[4].data | step 4 | `filtered_out` |
| D12 | suspect_ticker | `reddit-wallstreetbets.json` data.children[5].data | step 5 | `flags` |
| D13 | empty_bucket | `(whole defective run)` subreddit "stocks" | step 5 | `flags` |
| D14 | filtered_by_design | `reddit-wallstreetbets.json` data.children[6].data | step 4 | `filtered_out` |
| D15 | count_mismatch | `reddit-wallstreetbets.json` data.dist | step 3 | `record_count` |

## Why each one is there

- **D01** — The stocks listing is truncated mid-object. The original would have failed at the Fetch node; a pipeline over saved files must report it, not skip it.
- **D02** — A child with no "data" object. Node 1A skips it with `if (!d) continue`, so it vanishes without a trace.
- **D03** — Empty title. Node 1A drops untitled posts silently (`if (!title) continue`).
- **D04** — No id. Node 1A keeps id-less posts and cannot deduplicate them.
- **D05** — The same post id in two subreddits (a crosspost). Node 1A keeps the first and drops the second without reporting it.
- **D06** — Two identical id-less posts. Node 1A keeps both, so the same title is scored twice.
- **D07** — score is the string "1.2k". Node 1A turns any non-number into null without saying so.
- **D08** — created_utc is in milliseconds, which reads as a date tens of thousands of years ahead.
- **D09** — Posted nine days before the frozen clock, outside the 48-hour freshness window.
- **D10** — upvote_ratio is 1.7. A ratio cannot exceed 1.
- **D11** — A three-word title. Node 1B drops posts under four words; the drop is by design, but the original never says how many it dropped.
- **D12** — "YOLO" and "WSB" are slang, but node 1B extracts any 2-5 letter capitalised word not on its 26-word list as a ticker.
- **D13** — With the stocks file unparseable, no stocks posts reach scoring. The original Signal Aggregator then reports stocks = 50, a neutral score that no record produced.
- **D14** — A title that is only a ticker and emoji. After 1B strips them nothing is left, so it is dropped.
- **D15** — The listing declares dist = 8 but carries 7 children. The original never compares them.

## Assumption a human must confirm

The 48-hour freshness window is this corpus's assumption. The recipe does not define one.

## Not covered

- model outputs: the five model calls are approval-required and not made, so a malformed or non-numeric model score (which the original turns into NaN) is not exercised
- narrative velocity across runs: the original keeps previous topics in n8n static data, which a single frozen run cannot exercise
- HTTP failures (rate limits, 403, timeouts) from Reddit
- the Supabase write and the dashboard webhook, both external actions

## What the original workflow does with these files

Produced by running the original workflow's own code nodes (1A, 1B, Keyword Pre-Scorer, Aggregate for Claude, Signal Aggregator) over these fixtures with no model outputs, which is what a sample run has. See `original_behaviour` in the JSON.

- **clean**: 24 posts in, 24 after 1A, 24 after 1B. Index **50**. Per subreddit: r/wallstreetbets 43 (from 8 posts), r/investing 56 (from 8 posts), r/stocks 52 (from 8 posts).
- **defective**: 15 posts in, 12 after 1A, 10 after 1B. Index **50**. Per subreddit: r/wallstreetbets 46 (from 5 posts), r/investing 54 (from 5 posts), r/stocks 50 (from 0 posts).

Read the defective line closely: r/stocks scores 50 from **0** posts. That 50 is the original's default, not a measurement (D13). On the clean set the index is also 50, and there it is a real average (50.08 over 24 posts). In the original's output the two cannot be told apart.
