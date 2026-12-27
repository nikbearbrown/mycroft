# Validate-data-shape audit — Retail Investor Anxiety Index, `clean` set

Run `sample-001`. Schema: required fields from `data/raw/retail-investor-anxiety-index/sample/fixture-manifest.json` (version 1.0.0): `id`, `title`, `subreddit`, `score`, `num_comments`, `created_utc`, `upvote_ratio`.

This audit reports what step 3 found. It does not say pass; whether the result is adequate is the human decision at gate 3.

| Listing | Posts found | Declared | Promoted | Withheld | Missing-field entries |
|---|---:|---:|---:|---:|---:|
| `reddit-investing.json` | 8 | 8 | 8 | 0 | 0 |
| `reddit-stocks.json` | 8 | 8 | 8 | 0 | 0 |
| `reddit-wallstreetbets.json` | 8 | 8 | 8 | 0 | 0 |

## Findings

- None. Every post in this set has every required field and every listing count matches.

## Not checked here

- Duplicates, value types, timestamps, value ranges, slang read as tickers and empty subreddits are steps 4 and 5. Their absence above is not a finding.
