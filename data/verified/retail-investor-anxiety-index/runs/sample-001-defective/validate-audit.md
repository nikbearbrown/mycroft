# Validate-data-shape audit — Retail Investor Anxiety Index, `defective` set

Run `sample-001`. Schema: required fields from `data/raw/retail-investor-anxiety-index/sample/fixture-manifest.json` (version 1.0.0): `id`, `title`, `subreddit`, `score`, `num_comments`, `created_utc`, `upvote_ratio`.

This audit reports what step 3 found. It does not say pass; whether the result is adequate is the human decision at gate 3.

| Listing | Posts found | Declared | Promoted | Withheld | Missing-field entries |
|---|---:|---:|---:|---:|---:|
| `reddit-investing.json` | 8 | 8 | 6 | 2 | 3 |
| `reddit-stocks-unparseable.json.broken` | — | — | 0 | — | — (file will not parse) |
| `reddit-wallstreetbets.json` | 7 | 8 | 7 | 0 | 0 |

## Findings

- **Shape:** `reddit-investing.json` data.children[2] — no data object. Withheld.
- **Missing field:** `reddit-investing.json` data.children[3].data — `title` (blank); post withheld (nothing to score).
- **Missing field:** `reddit-investing.json` data.children[4].data — `id` (key_absent); post still promoted.
- **Missing field:** `reddit-investing.json` data.children[5].data — `id` (key_absent); post still promoted.
- **Will not parse:** `reddit-stocks-unparseable.json.broken` — JSONDecodeError: Unterminated string starting at: line 1 column 115 (char 114)
- **Count mismatch:** `reddit-wallstreetbets.json` declares 8 posts and holds 7. The recount is reported; the declared number is not used.

## Not checked here

- Duplicates, value types, timestamps, value ranges, slang read as tickers and empty subreddits are steps 4 and 5. Their absence above is not a finding.
