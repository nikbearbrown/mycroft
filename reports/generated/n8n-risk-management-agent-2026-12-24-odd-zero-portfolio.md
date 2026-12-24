# Risk Management Agent: human report, set odd-zero-portfolio, 2026-12-24

**Reader:** the domain lead or human boss responsible for accepting the Risk Management Agent run
**Decision enabled:** approve the run for the next sample-mode phase, request source or data fixes, or block live execution

## Run summary
Sample mode, set `odd-zero-portfolio` (invented), run date 2026-12-24. Step 3 accepted; step 4 checked; step 5 ran. 5 positions were scored by the ported code.
No live call was made, no external write was made and no model was called. Every figure below is read from the files named.

## Purpose
Risk Management Agent defines a Mycroft pipeline for collecting, transforming, or reviewing finance and intelligence signals related to risk management agent. It answers whether the available local evidence and approved live sources are sufficient for a human decision without relying on unapproved external writes or unsupported analytical claims.

## Source inventory
- Manual Trigger (skipped): trigger: a person clicks run. no click in sample mode; the run envelope stands in for it
- Get Portfolio from Sheets (approval-required): source: reads the Portfolio sheet of a Google Sheet. a read of an external sheet; sample mode reads 12 frozen portfolio documents instead Placeholders: YOUR_GOOGLE_SHEETS_CREDENTIAL_ID, YOUR_GOOGLE_SHEET_ID.
- Fetch Live Prices (approval-required): source: one Alpha Vantage GLOBAL_QUOTE call per portfolio row. a live network call that needs an API key; sample mode reads frozen quote responses instead Placeholders: YOUR_ALPHA_VANTAGE_KEY.
- Calculate Advanced Risk (available): calculation: position share, unrealized profit and loss, volatility from the day's change, stop-loss, risk score, action. local code, no source; run as a Python port in step 5 and checked against the original in Node
- Prepare for LLM (available): calculation: builds the summary the model is asked about. local code; run as a port in step 5
- Call Groq API (approval-required): source: a chat-completion call to a hosted model. a model call over the network with an API key; declined, so Format Report uses its own fallback text Placeholders: YOUR_GROQ_API_KEY.
- Format Report (available): calculation: alert level and the report row. local code; run as a port in step 5
- Log to Sheets (approval-required): sink: appends the report row to a Google Sheet. an external write; declined (no_write), whatever the approval state Placeholders: YOUR_GOOGLE_SHEETS_CREDENTIAL_ID, YOUR_GOOGLE_SHEET_ID, YOUR_SHEET_GID.

## Inputs used
- Workflow: `data/mycroft-main/n8n-workflows/originals/n8n_Workflows/Risk_Management_Agent/Json_code.json`, SHA-256 `2281266994364c528baacb8172239572e6775a1236cd7018ba8c6aba9d7d46f2` (step 1).
- Set file: `data/raw/n8n-risk-management-agent/sample/odd-zero-portfolio/inputs.json`, SHA-256 `0d7ee1fa9a12a760b6056f2e6cac9cd658987849ca1704c0eb3f17c86612d384`, kind invented: the derived clean set, changed in one way. Exercises: the sheet's Portfolio_Value is 0: every position is an infinite share of the portfolio.
- Run envelope: mode sample, live calls approved False, as_of 2026-12-24T00:00:00Z.

## Phase-gate results
What the files show, by `scripts/tools/n8n-risk-management-agent-gate-check.py`. None is cleared here; a named person clears a gate.
- Gate 1 Source gate: conditions hold.
- Gate 2 Scope gate: conditions hold.
- Gate 3 Data-shape gate: conditions hold.
- Gate 4 Script-readiness gate: conditions hold.
- Gate 5 Approval gate: conditions hold.
- Gate 6 Report gate: this step writes the files it examines; run the gate check after it.

## Steps completed
1. Verify provenance: done
2. Ingest declared inputs: done
3. Validate data shape: accepted
4. Transform and quality check: checked
5. Run approved tools: ran
6. Produce human report: this report

## Records seen
5 portfolio rows and 5 quote responses (step 2: 5 records).

## Rejects
- none

## Duplicates
- none found by step 4

## Flags
- portfolio-value-not-positive (NVDA): Portfolio_Value '0': the position share is Infinity, so 'Position severely oversized' fires and the action is TRIM 50%
- stale-quote (NVDA): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24
- portfolio-value-not-positive (MSFT): Portfolio_Value '0': the position share is Infinity, so 'Position severely oversized' fires and the action is TRIM 50%
- stale-quote (MSFT): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24
- portfolio-value-not-positive (GOOGL): Portfolio_Value '0': the position share is Infinity, so 'Position severely oversized' fires and the action is TRIM 50%
- stale-quote (GOOGL): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24
- portfolio-value-not-positive (META): Portfolio_Value '0': the position share is Infinity, so 'Position severely oversized' fires and the action is TRIM 50%
- stale-quote (META): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24
- portfolio-value-not-positive (AMD): Portfolio_Value '0': the position share is Infinity, so 'Position severely oversized' fires and the action is TRIM 50%
- stale-quote (AMD): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24

## Typed TODOs
The recipe is not edited by this contribution, so its typed TODOs are all still open: APPROVE: 1, DATA SOURCE: 2, DEFINE: 1, DEV: 15.

## Human approvals
None. No approval record exists (`logs/gate-decisions/n8n-risk-management-agent-approval.json`), so no live call, external write or model call is approved.

## Verified findings
- Per position (risk score, alert level, action): NVDA 40 WARNING TRIM 50%; MSFT 40 WARNING TRIM 50%; GOOGL 40 WARNING TRIM 50%; META 45 WARNING TRIM 50%; AMD 105 CRITICAL SELL.
- The model call is declined, so ai_analysis reads "Analysis pending" on 5 of 5 rows.
- AMD scored above 100, although the prompt to the model calls the score out of 100.
- The port matches the original JavaScript in Node (824 runs compared: 672 identical, 152 both throwing the same message, 0 different; node v26.5.0).

## Inferred findings
Readings of an invented sample, not facts about any real portfolio:
- With 5 holdings the average position is 20% of the portfolio, so a 5% cap that fires 'Position oversized' above 5% and 'severely oversized' above 7.5% flags a portfolio this size whatever its holdings.
- The 'volatility' is one day's change scaled to a year; a quiet stock on a bad day reads as volatile and the stop-loss moves with it (step 4 note).

## Decision recommendation
Approve the next phase **in sample mode only**. Do not approve live execution: no approval record exists, the workflow's sheet ids and API keys are placeholders, and the ported rules' adequacy is a person's judgment (P1), not something this report establishes. Nothing here is investment advice.
