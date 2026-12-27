# Risk Management Agent: steps 1 to 6 and a gate check that can fail (sample mode)

`recipes/n8n-risk-management-agent.md` is an eight-node workflow: a manual trigger, a read of a Google Sheet's portfolio rows, one Alpha Vantage quote call per row, **Calculate Advanced Risk** (position share, unrealized profit and loss, a "volatility", a stop-loss, a 0-to-100 risk score from five rules, an action and an urgency), **Prepare for LLM**, a Groq chat-completion call, **Format Report** (an alert level) and an append of the row to a Google Sheet. Until now the recipe had no script and no data at all. This change adds all six steps in sample mode and a gate check; **no existing file is edited** (the recipe is still DRAFT with its typed TODOs open).

## What the run is made from

Frozen sample sets in `data/raw/n8n-risk-management-agent/sample/<set>/inputs.json`, with the SHA-256 of each in `manifest.json`. Each holds the portfolio rows the sheet would return, one quote response per row in Alpha Vantage's shape, and a recorded model reply. Everything is invented and labelled "not market data":

- **Five derived sets** (`clean`, `quality-duplicate`, `quality-far`, `quality-missing`, `quality-move`): shares and cost from this repository's Portfolio Dashboard samples, price and previous close from the Portfolio Price Fetcher's frozen quote files, re-shaped into the quote API's format (the day's change is price minus previous close).
- **Seven invented odd hands**, each the clean set changed in one way: a rate-limit reply instead of a quote (`odd-rate-limited`), an empty quote object (`odd-empty-quote`), a price that is the text `N/A` (`odd-price-text`), a portfolio value of 0 (`odd-zero-portfolio`), a cost basis of 0 (`odd-zero-cost`), a quote for a symbol that is not in the sheet (`odd-unknown-ticker`), the same ticker twice with different shares (`odd-duplicate-rows`).

## The pieces

| Piece | Script | What it writes |
|---|---|---|
| Inputs | `scripts/tools/n8n-risk-management-agent-make-sample-inputs.py` | `data/raw/n8n-risk-management-agent/sample/` (and `run-envelope.json`, written once, by hand) |
| Step 1, provenance | `scripts/tools/...-verify-provenance.py` | `logs/n8n-risk-management-agent-provenance-<date>.json` |
| Step 2, ingest | `scripts/ingest/...-ingest-inputs.py` | `data/raw/.../ingest/<set>/ingested.json`, `ingest-audit.md`, `ingest/source-check.json` |
| Step 3, validate | `scripts/gigo/...-validate-data-shape.py` | `data/verified/.../<set>/validated.json`, `validate-audit.md` |
| Step 4, quality check | `scripts/gigo/...-transform-quality-check.py` | `<set>/quality-checked.json`, `quality-audit.md` |
| Step 5, run approved tools | `scripts/tools/...-run-approved-tools.py` | `<set>/risk-output.json`, `logs/...-run-approved-tools-<date>.json` |
| Parity check | `scripts/tools/...-parity-check.py --out data/verified/.../parity-check.json` | the port against the workflow's own JavaScript in Node |
| Step 6, human report | `scripts/tools/...-produce-human-report.py` | `reports/generated/...-<date>-<set>.md`, `logs/...-<date>-<set>.json` |
| Gate check | `scripts/tools/...-gate-check.py --gate N`, `--all`, `--demonstrate` | one JSON line per gate; `logs/.../gate-test-demonstration-<date>.{json,md}` |
| Self-test | `scripts/tools/...-self-test.py` | `logs/n8n-risk-management-agent/self-test-results.{json,md}` |
| Everything in order | `scripts/tools/...-run-sample.py [--regenerate]` | all of the above |

## What each step decides

- **Step 1** confirms the declared workflow exists, parses, has exactly the eight nodes the recipe lists, records its SHA-256 and every `YOUR_...` placeholder it still carries, and runs a pattern scan for a real key. It says no approval record exists.
- **Step 2** ingests a set only if it matches the SHA-256 frozen in the manifest, keeps the document unchanged, and names every node as available, skipped or approval-required (the sheet read and append, the quote call and the model call are approval-required; none is made).
- **Step 3** checks the shape the code reads and accepts or rejects a set whole, because the workflow's code node stops the whole run on one bad item: equal numbers of rows and quotes, the four fields in each row, a `Global Quote` object with a symbol and a price in each quote.
- **Step 4** rejects only what would make the original throw (a quote whose symbol is in no sheet row) and flags, with evidence, what it does not stop on: a price that is not a number, a portfolio value, cost or share count that is zero or negative, a repeated ticker, rows that disagree on the portfolio value, positions that do not add up to it, a price far from its previous close, a change that is not price minus previous close, an old quote, and facts about the rules themselves. Thresholds are ours and are judgments.
- **Step 5** is a Python port of the three code nodes. It does not run a set step 3 or step 4 rejected. The sheet read, the quote call, the model call and the sheet append are recorded as declined handoffs; because the model call is declined, Format Report takes its own fallback and writes `Analysis pending`.
- **Step 6** writes the recipe's fifteen sections and sixteen log fields from the files, cross-checks them, labels findings verified or inferred, and only ever recommends a sample-mode next phase.
- **The gate check** evaluates each of the recipe's six gates as a condition that can fail. It never clears a gate: a named person does that.

## What the measurements found

- **The port equals the original.** The workflow's own JavaScript, run in Node (v26.5.0) with its clock pinned, and the port agree on all 824 runs compared (12 sets and 400 generated positions, each with the model call declined and with a recorded reply): 672 identical, 152 both throwing the same message, 0 different.
- **What the code does with what it is handed** (45 positions scored across the nine sets that reached step 5; the other three stopped):
  - A rate-limit reply or an empty quote object (step 3) and a quote for a symbol not in the sheet (step 4) stop the **whole run**, not one ticker: the node throws `No portfolio match for undefined` (or the symbol) and nothing is scored.
  - A price that is the text `N/A` becomes NaN in every figure for that ticker, no rule fires, and the row reads **risk score 0, alert INFO, action HOLD**: a failed quote reads as the safest row.
  - A portfolio value of 0 makes every position an infinite share of the portfolio ("severely oversized", TRIM 50%), and a cost basis of 0 makes the unrealized percent Infinity and the stop-loss price 0.
  - The same ticker twice in the sheet: both quotes join to the first row, so the second row's shares and cost are never used.
- **The rules, read from the code:** the "volatility" is one day's change over the price, times the square root of 252, times 100: one day's move scaled to a year, not a measured volatility. The stop-loss width and the High volatility rule both move with it. The five rule groups can add up to 150 points (40, 50, 30, 10 and 20), while the prompt sent to the model calls the score "out of 100": 6 of the 45 scored positions are above 100 (AMD, 105 in the clean set). With five holdings the average position is 20% of the portfolio, so the 5% cap flags every holding in a portfolio this size ("severely oversized" fires above 7.5%).
- **Action ladder on the invented portfolios:** 35 TRIM 50%, 6 SELL, 2 TRIM 25%, 1 EVALUATE, 1 HOLD; alert levels 37 WARNING, 7 CRITICAL, 1 INFO.
- **The recipe's own gate tests (the template defect `snickerdoodle check` reports statically, run here):** on scratch trees that break each gate on purpose, the recipe's tests for gates 1 to 5 still exit 0 (no recipe or workflow at all; an envelope that approves live calls with no approval record; a corrupt JSON file; no step scripts; a log that records a live call with no approval), and gate 6's test exits 1 although every report and log is present (its `[DATE]` is read as a shell character class). The gate check in this change fails on each of those trees. See `gate-test-demonstration-2026-12-24.md`. ripgrep is not installed on every machine; the demonstration uses a two-line stand-in with the same exit status and says so.

## Checks run

- `node scripts/conformance.mjs` (2,340 files) and `node scripts/manifest-check.mjs`: pass. The guard (`check_safe_diff.py`, strict version, zero modifications allowed, base `upstream/main`): additive only.
- Two further full regeneration passes give byte-identical files (the report step's clock is pinned to the run envelope's date).
- Self-test: 56 of 56 checks, 34 of them deliberate breaks (a changed byte in a sample, a live-mode envelope, a missing manifest, a workflow missing a node, a key-shaped string, six malformed inputs, ten quality cases, three changed constants in the port caught by the Node parity check, two refusals in step 6, every gate on an empty tree, a live call with no approval, a corrupt JSON file).
- Runs on the system Python 3.9.6; the parity check, gate 4 and the self-test need `node`.

## Not covered (please read)

- Any live call. There is no approval record. The Sheets read and append, the Alpha Vantage call and the Groq call are only recorded handoffs; the workflow's sheet ids and keys are `YOUR_...` placeholders.
- The recipe is not edited: it stays DRAFT with its typed TODOs open, so `snickerdoodle check` lists built-not-documented flags for the new scripts' options and the template's five gate-test flags. Closing them is a maintainer's edit.
- Whether the risk rules are good rules. The port is checked against the source, not against any market; "adequacy" is a person's judgment (P1). The thresholds in step 4 are ours. Nothing here is investment advice.
- A whole-run audit across all six steps (as `portfolio-price-fetcher` has) is not in this change.
