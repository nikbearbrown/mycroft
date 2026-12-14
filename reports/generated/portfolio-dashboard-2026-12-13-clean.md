# Portfolio Dashboard run report: portfolio-dashboard-2026-12-13-clean

**Reader:** the domain lead or human boss responsible for accepting this run. **Decision enabled:** approve the run for a sample-mode next phase, request source or schema fixes, or block live execution.

## Run summary

Run `portfolio-dashboard-2026-12-13-clean`, sample mode, set `clean` (derived). Holdings in the document: 5. Steps completed: 1, 2, 3, 4, 5, 6. Not stopped.

## Purpose

Portfolio Dashboard turns the Portfolio Price Fetcher's summary into the HTML page a person opens. This run asks what the page contains for this summary.

## Source inventory

- Webhook: approval-required. a listener on the network; sample mode starts none (the run envelope stands in for the request)
- Call Portfolio Price Fetcher: approval-required. it runs the fetcher, which calls Yahoo Finance; sample mode reads 12 frozen documents instead. The node's workflow id is the placeholder 'YOUR_WORKFLOW_1_ID', so the link to the fetcher holds by name only
- Generate HTML Dashboard (page script): approval-required. a request from the viewer's browser to https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js; this step never opens the page and never fetches it
- Generate HTML Dashboard: available. local code, no source; run as a Python port in step 5 and checked against the original in Node
- Respond to Webhook: skipped. nothing called the webhook in sample mode; the page is written to a file in step 5 instead

## Inputs used

- `data/raw/portfolio-dashboard/sample/clean/portfolio-summary.json` (SHA-256 7c5c4bd26f5c…).
- The workflow the recipe declares, and the Python port of its calculation node.

## Phase-gate results

- Gate 1 Source: the recipe and workflow exist, and step 1 recorded: pass. Not cleared: no named person has logged a decision.
- Gate 2 Scope: envelope declares sample mode, live calls approved: False. Not cleared: no named person has logged a decision.
- Gate 3 Data-shape: step 3: promoted. Not cleared: no named person has logged a decision.
- Gate 4 Script-readiness: all six step scripts exist. Not cleared: no named person has logged a decision.
- Gate 5 Approval: no approval record; live calls, the webhook and the Chart.js load stay approval-required. Not cleared: no named person has logged a decision.
- Gate 6 Report: this report and its log. Not cleared: no named person has logged a decision.

## Steps completed

- Step 1, Verify provenance: done
- Step 2, Ingest declared inputs: done
- Step 3, Validate data shape: done
- Step 4, Transform and quality check: done
- Step 5, Run approved tools: done
- Step 6, Produce human report: done

## Records seen

5 holdings in set `clean` (5 without a reject).

## Rejects

None.

## Duplicates

None.

## Flags

- `percent-printed-differently` at stocks[4].gainLossPct: expected -15.00, found -15.
- `page-claim` at the page's own text: expected "Real-time tracking of your AI stock investments" and "Data from Yahoo Finance", found sample data.
- `data-age` at summary.lastUpdated: expected within 1 day(s) of the run (2026-12-13T00:00:00Z), found 2026-10-10T00:00:00.000Z (64 days earlier).

## Typed TODOs

The recipe still lists these, and this change does not edit the recipe:
- [TODO: DEV] step: Ingest declared inputs: scripts/ingest/portfolio-dashboard-ingest-inputs.py
- [TODO: DEV] step: Validate data shape: scripts/gigo/portfolio-dashboard-validate-data-shape.py
- [TODO: DEV] step: Transform and quality check: scripts/gigo/portfolio-dashboard-transform-quality-check.py
- [TODO: DEV] step: Run approved tools: scripts/tools/portfolio-dashboard-run-approved-tools.py
- [TODO: DEV] step: Produce human report: scripts/tools/portfolio-dashboard-produce-human-report.py

## Human approvals

None. No approval record exists, so the webhook, the call to the fetcher and the Chart.js load remain approval-required.

## Verified findings

- Step 2 ingested the frozen document (7c5c4bd26f5c), matching the manifest (`data/raw/portfolio-dashboard/sample/manifest.json`).
- Step 3: 5 holdings; promoted.
- Step 4: 5 of 5 holdings without a reject, 0 reject(s), 3 flag(s) (`quality-checked.json`).
- Step 5 wrote the page (6986 characters); it equals what the port makes from step 3's document (checked here), and the parity check compares the port with the original's own JavaScript run in Node (`parity-check.json`).
- Render check: table rows equal; chart script parses: True; NaN cells 0; elements the ticker added none.

## Inferred findings

- The sample is invented; nothing here says anything about a real portfolio or real prices.
- A flag is where the page would show a number or text a reader might trust and should not; whether that matters to a real reader is a judgment for the person who accepts the run.

## Decision recommendation

Approve a sample-mode next phase only. Live execution (the webhook, the fetcher call, the CDN script) stays blocked: no approval record exists, and the page's own "Real-time" and "Yahoo Finance" text is not supported by sample data.

Full data: `data/verified/portfolio-dashboard/clean/validated.json` and the files named in the log (`logs/portfolio-dashboard-2026-12-13-clean.json`).
