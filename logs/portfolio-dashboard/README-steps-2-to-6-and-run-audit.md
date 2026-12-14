# Portfolio Dashboard: steps 2 to 6, a render check and a run audit (sample mode)

`recipes/portfolio-dashboard.md` is the second half of the Portfolio Price Fetcher: four nodes (a webhook, a call to the fetcher, one code node that builds an HTML page with a pie chart, and the reply). Step 1 (provenance) and the webhook and fetcher-call stubs existed. This change builds steps 2 to 6 in sample mode, ports the one calculation node and checks the port against the original, measures what the page really contains, and compares the page with the fetcher's own numbers. New files only. The recipe is not edited, no gate is cleared and nothing live is called.

## What the page is made from

The fetcher hands the dashboard `{stocks, summary}`. For this change that is a set of frozen documents in `data/raw/portfolio-dashboard/sample/`, with the SHA-256 of each in `manifest.json`:

- **Five derived sets** (`clean`, `quality-duplicate`, `quality-far`, `quality-missing`, `quality-move`): the fetcher's own verified records run through the fetcher's own step-5 port. `clean` is byte-identical to the fetcher's committed `portfolio-summary.json`. (`quality-duplicate` holds five holdings, not six: the fetcher's step 5 keeps one record per ticker.)
- **Seven invented odd hands**, each the clean set changed in one way: a ticker with an apostrophe (`odd-ticker-quote`), with a tag (`odd-ticker-tag`), with a closing script tag and no payload (`odd-ticker-script-close`); a price that is the text N/A (`odd-price-text`); an empty list (`odd-empty`); no summary (`odd-no-summary`); a summary total that is not the sum of the holdings (`odd-total-mismatch`). Every company, ticker and number is invented and each file says so.

## The pieces

| Piece | Script | What it writes |
|---|---|---|
| Inputs | `scripts/tools/portfolio-dashboard-make-sample-inputs.py` (`--check` compares every file with what it would make) | `data/raw/portfolio-dashboard/run-envelope.json`, `sample/<set>/portfolio-summary.json`, `sample/manifest.json` |
| Step 2, ingest | `scripts/ingest/portfolio-dashboard-ingest-inputs.py` | `data/raw/portfolio-dashboard/ingest/<set>/ingested.json` and `ingest-audit.md`, `ingest/source-check.json` |
| Step 3, validate | `scripts/gigo/portfolio-dashboard-validate-data-shape.py` | `data/verified/portfolio-dashboard/<set>/validated.json`, `validate-audit.md` |
| Step 4, quality check | `scripts/gigo/portfolio-dashboard-transform-quality-check.py` | `<set>/quality-checked.json`, `quality-audit.md` |
| Step 5, run approved tools | `scripts/tools/portfolio-dashboard-run-approved-tools.py` | `<set>/dashboard.html`, `logs/portfolio-dashboard-run-approved-tools-<date>-<set>.json` |
| Parity check | `scripts/tools/portfolio-dashboard-parity-check.py` | `data/verified/portfolio-dashboard/parity-check.json` |
| Render check | `scripts/gigo/portfolio-dashboard-render-check.py` | `data/verified/portfolio-dashboard/render-check.json` and `.md` |
| Step 6, human report | `scripts/tools/portfolio-dashboard-produce-human-report.py --fixture-set <set>` | `reports/generated/portfolio-dashboard-<date>-<set>.md`, `logs/portfolio-dashboard-<date>-<set>.json` (three sets: `clean`, `odd-ticker-quote`, `odd-no-summary`) |
| Run audit | `scripts/gigo/portfolio-dashboard-run-audit.py` | `<set>/run-audit.json` and `.md`, `run-audit-summary.md` |
| Self-tests | `scripts/tools/portfolio-dashboard-{ingest,quality-report,run-audit}-self-test.py` | `logs/portfolio-dashboard/*-self-test-results.{json,md}` |

Run order: make-sample-inputs, ingest, validate, quality check, run-approved-tools per set, render check, parity check (`--out data/verified/portfolio-dashboard/parity-check.json`), run audit, human report. Steps 2 to 4 and the audit take `--set <name>` or all sets; each takes `--sample`, which only states the mode (the run envelope must say sample).

## What each step decides

- **Step 2** ingests a document only if it matches the SHA-256 frozen in the manifest, keeps it unchanged, and names every node and script the workflow carries as available, skipped or approval-required: the webhook, the call to the fetcher (its workflow id is the placeholder `YOUR_WORKFLOW_1_ID`), and the Chart.js script the page loads from a CDN when a person opens it. It judges nothing.
- **Step 3** checks the shape the node actually reads: the stocks list and seven fields per holding, the summary and five fields, and that the seven values the node passes through `parseFloat` read as numbers. It rejects two of the twelve sets (`odd-no-summary`, `odd-price-text`).
- **Step 4** rejects a holding whose ticker contains `< > & " ' \` \ $` or a control character, because the node places the ticker into a table cell and into a quoted string in the page's script with no escaping. Everything else it only flags, never "pass": an empty list, totals that are not the sum, a row whose own fields disagree, a count that is not the list's length, a duplicate, a value of zero or below, more holdings than the page's eight colours, a percent below minus one hundred, a gain of exactly zero (drawn green and up), a percent printed differently from the fetcher's text, the page's own "Real-time" and "Yahoo Finance" text, and the data's age against the run's date. The thresholds are ours and are judgments (in `quality-checked.json`).
- **Step 5** is a Python port of Generate HTML Dashboard. It stops (exit 1, nothing written) on a set step 3 or step 4 rejected, or one the original would throw on. The page is written to a file; the Chart.js script is never loaded, so the pie chart is never drawn.
- **Step 6** writes the recipe's fifteen sections and sixteen log fields from the files, cross-checks them (step 2's SHA-256 against the manifest, step 3's document against step 2's, step 5's page against the port, character for character) and refuses with exit 2 if they disagree. It judges the four stop conditions from evidence and reports the six gates as what the files show; none is cleared.

## What the measurements found

- **The port equals the original.** The workflow's own JavaScript run in Node (v26.5.0) gives the same page as the port, character for character, on 11 of the 12 sets; on the twelfth (no summary) both throw. A further 400 generated summaries full of numbers and text that JavaScript treats oddly (huge and tiny numbers, exponents, numeric text, empty text, null, true, lists, objects, missing fields) show 0 differences. The first run of that comparison found a real bug in the port (a number like 1e300 overflowed the decimal context in the number formatter), now fixed and covered.
- **On the pages that exist, every figure agrees with the fetcher's.** The run audit has 256 comparisons across 12 sets: 163 agree, 0 differ, 93 are not available (the page was not made for a set a step stopped). It reads the page with its own HTML parser and compares the table cells, card values, headline badge, chart values and footer date with the fetcher's numbers.
- **What the page does with what it is handed** (render check, structure only; no browser and Chart.js not loaded; each set is compared with the same document whose tickers are plain letters):
  - an apostrophe in a ticker makes the page's chart script fail to parse (`SyntaxError`), so no pie would be drawn;
  - a closing script tag in a ticker cuts the chart script to 145 characters of 1,270, the script does not parse, and the table cell shows the ticker without the tag;
  - a tag in a ticker adds a `<b>` element to the table that the control does not have;
  - text where a price belongs prints `NaN` in three table cells and one chart value, while the summary cards still show the fetcher's totals;
  - a missing summary makes the node throw, so no page is returned at all;
  - a summary total that is not the sum shows the summary's number (70,000.00) beside holdings that sum to 65,098.125;
  - an empty list gives the node's own No Data page, while a summary that says five holdings goes unread.
- **On the clean set:** step 4 reports three things and rejects nothing. The page prints the percent as a JavaScript number, so the fetcher's `-15.00` is shown as `-15%`. The page writes "Real-time tracking of your AI stock investments" and "Data from Yahoo Finance" on every page, over sample data. The summary's date is 64 days before the run's date.

## Checks run

- `node scripts/conformance.mjs` over the new Markdown, JSON and Python paths (142 files), `node scripts/manifest-check.mjs`: pass. The guard (`check_safe_diff.py`, base `upstream/main`): additive only. `git diff` against `upstream/main` shows 0 modified, 0 removed, 0 renamed.
- Three full regeneration passes in a row give byte-identical files.
- Self-tests: 33 of 33 (steps 2 and 3; 22 deliberate breaks), 34 of 34 (steps 4, 5 and 6; 24), 23 of 23 (the audit, the port and the render check; 17). One break was run against the scripts themselves: removing `$` from step 4's unsafe set made the matching self-test fail, and restoring it made it pass.
- Runs on the system Python 3.9.6; the parity and render checks and the audit's self-test need `node`.

## Not covered (please read)

- Any live call. There is no approval record. The webhook, the call to the fetcher and the Chart.js load are only recorded handoffs.
- A browser. The render check counts structure; it does not draw the page or the chart, and it does not run or craft any payload (the odd tickers are plain text).
- Real portfolio data. Every number and name is invented or derived from the fetcher's invented fixtures.
- Whether the step-4 thresholds suit a real portfolio (the tolerances, the eight colours, the one-day freshness, the minus-one-hundred floor) is a judgment for the person who accepts the run.
- The recipe still shows steps 2 to 6 as `[TODO: DEV]` and `todos_open: 5`, because it was not edited. Step 6's report lists them. Closing them and updating the status fields is a small edit to that one file, for a maintainer.
- `snickerdoodle check portfolio-dashboard` lists the new scripts' options as `built-not-documented` for the same reason (the recipe's step-command table lists only `--sample`, `--no-write`, and the options step 1 already had). The five `gate-test-cannot-*` flags it also shows were already there.
- Step 3 and step 5 read their own predecessors' files and not the original Call Portfolio Price Fetcher node's output, which this change cannot run.
