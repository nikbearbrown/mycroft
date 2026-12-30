# Quality notes — Retail Investor Anxiety Index, `defective` set

Run `sample-001`. Step 4 rebuilds the original workflow's cleaning nodes 1A and 1B and reports what they do without saying so. It says what it found; whether that is acceptable is a human decision.

**Posts:** 13 in from step 3 → 12 after 1A → 10 after 1B.

## Duplicates

- id {"id": "x777"}: 2 occurrences (reddit-wallstreetbets.json data.children[1].data, reddit-investing.json data.children[1].data), 1 duplicate. Original: node 1A keeps the first and drops 1 without reporting it.
- fallback: subreddit + title + created_utc (no id) {"subreddit": "investing", "title": "Should I move everything into cash before the holidays?", "created_utc": 1796713200}: 2 occurrences (reddit-investing.json data.children[4].data, reddit-investing.json data.children[5].data), 1 duplicate. Original: node 1A deduplicates by id only, so it keeps all 2 and the post is scored 2 times.

## Flags

- `type_violation` — `reddit-wallstreetbets.json` data.children[2].data `score`: score should be an integer, got str '1.2k'. Original: node 1A sets score to null, silently.
- `timestamp_in_future` — `reddit-wallstreetbets.json` data.children[3].data `created_utc`: 1796713200000 is 56,877 years after the frozen clock (1796731200); it looks like milliseconds, not seconds. Original: node 1A keeps it; nothing downstream reads it.
- `stale` — `reddit-investing.json` data.children[6].data `created_utc`: posted 216 hours before the frozen clock; the window is 48 hours. Original: node 1A keeps it and it is scored like a fresh post.
- `range_violation` — `reddit-investing.json` data.children[7].data `upvote_ratio`: upvote_ratio 1.7 is outside [0, 1]. Original: node 1A keeps it unchanged.

## Filtered out by node 1B

- `reddit-wallstreetbets.json` data.children[4].data: "FAKEC to zero" → 3 word(s) after cleaning ("fakec to zero"). The original drops it without a count.
- `reddit-wallstreetbets.json` data.children[6].data: "$FAKEE 🚀🚀🚀" → 0 word(s) after cleaning (""). The original drops it without a count.

## Rejects

- step 3: withheld by step 3 — reddit-investing.json data.children[2] no data object
- step 3: withheld by step 3 — reddit-investing.json data.children[3].data missing title: nothing to score
- step 3: not promoted by step 3 — no verified listing for r/stocks; raw: reddit-stocks-unparseable.json.broken (see validate-audit.md)
- step 4 (node 1A): dropped by node 1A as a repeated id — reddit-investing.json data.children[1].data id 'x777' was already seen
- step 4 (node 1B): filtered out by node 1B — reddit-wallstreetbets.json data.children[4].data fewer than 4 words after cleaning
- step 4 (node 1B): filtered out by node 1B — reddit-wallstreetbets.json data.children[6].data no words left after cleaning

## Assumption

- Stale means older than 48 hours before the frozen clock. That window is the fixture corpus's assumption; the recipe does not define one.

## Not checked here

- Slang read as tickers and subreddits with no posts are step 5's. 1B still extracts every capitalised 2-5 letter word as a ticker, as the original does.
