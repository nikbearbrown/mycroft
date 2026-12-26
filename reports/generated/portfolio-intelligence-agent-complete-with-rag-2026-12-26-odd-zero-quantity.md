# Portfolio intelligence sample run: odd-zero-quantity

**Reader:** domain lead or human boss responsible for accepting this run.
**Decision enabled:** approve for the next phase, request source or schema fixes, or block live execution.

> Invented sample data. Not market data, not a real portfolio, not investment advice.

## Run summary

Set `odd-zero-quantity`: every quantity is zero. Sample mode, 2026-12-26.

## Purpose

Check what the workflow's code does with its inputs, without any live action.

## Source inventory

- workflow `data/mycroft-main/n8n-workflows/originals/n8n_Workflows/Portfolio_Intelligence_Agent/Portfolio Intelligence Agent - Complete with RAG.json` (SHA-256 6e34b70a6f1b)
- frozen sample documents standing in for files, quotes and the model reply

## Inputs used

- data/raw/portfolio-intelligence-agent-complete-with-rag/sample/odd-zero-quantity/inputs.json

## Phase-gate results

- source: passed
- scope: sample mode declared
- data_shape: parsed; see flags
- script_readiness: six step scripts present
- approval: nothing approved; live actions declined
- report: this file

## Steps completed

1 to 6.

## Records seen

5

## Rejects

- none

## Duplicates

- none

## Flags

- portfolio_value_zero: every quantity is zero; weights are undefined

## Typed TODOs

- [TODO: APPROVE] live quote calls, the model call, the email and the file appends stay declined
- [TODO: DEFINE] which data the model request should carry
- [TODO: DEFINE] which node owns the daily return, and where it reads yesterday's value
- [TODO: DEFINE] what a failed price fetch should do to the total

## Human approvals

None. No person approved anything in this run.

## Verified findings

- History rows loaded: 35; days the analysis saw: 0.
- The summaries node computed a daily return of -100.00%; the email shows 0.00%.
- Notes retrieved: 7; the email records rag_used: false.
- Changing quotes changes the email: no; changes the model request: no.
- Changing portfolio_history_csv changes the email: no; changes the model request: no.
- Changing daily_summaries_csv changes the email: no; changes the model request: no.
- Changing knowledge_base_csv changes the email: no; changes the model request: no.
- The request body in the export is a fixed string, so no input can change it.
- Port parity with the original JavaScript: 4976 node outputs, 0 mismatches.

## Inferred findings

- n8n was not run. The wiring result assumes a code node passes on only what it returns.
- The live workflow may differ from the committed export.

## Decision recommendation

Block live execution. The daily return, the history analysis and the model's context do not reach the output as this export is wired.
