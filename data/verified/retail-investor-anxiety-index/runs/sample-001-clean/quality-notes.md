# Quality notes — Retail Investor Anxiety Index, `clean` set

Run `sample-001`. Step 4 rebuilds the original workflow's cleaning nodes 1A and 1B and reports what they do without saying so. It says what it found; whether that is acceptable is a human decision.

**Posts:** 24 in from step 3 → 24 after 1A → 24 after 1B.

## Duplicates

- None.

## Flags

- None.

## Filtered out by node 1B

- None.

## Rejects

- None.

## Assumption

- Stale means older than 48 hours before the frozen clock. That window is the fixture corpus's assumption; the recipe does not define one.

## Not checked here

- Slang read as tickers and subreddits with no posts are step 5's. 1B still extracts every capitalised 2-5 letter word as a ticker, as the original does.
