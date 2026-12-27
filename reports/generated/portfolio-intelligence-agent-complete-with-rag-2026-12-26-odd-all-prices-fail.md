# Portfolio intelligence sample run: odd-all-prices-fail

**Reader:** domain lead or human boss responsible for accepting this run.
**Decision enabled:** approve for the next phase, request source or schema fixes, or block live execution.

> Invented sample data. Not market data, not a real portfolio, not investment advice.

## Run summary

Set `odd-all-prices-fail`: every price fetch fails. Sample mode, 2026-12-26.

## Purpose

Check what the workflow's code does with its inputs, without any live action.

## Source inventory

- workflow `data/mycroft-main/n8n-workflows/originals/n8n_Workflows/Portfolio_Intelligence_Agent/Portfolio Intelligence Agent - Complete with RAG.json` (SHA-256 6e34b70a6f1b)
- frozen sample documents standing in for files, quotes and the model reply

## Inputs used

- data/raw/portfolio-intelligence-agent-complete-with-rag/sample/odd-all-prices-fail/inputs.json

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

- QNTA: no usable price; the workflow leaves this holding out of the total
- BRVL: no usable price; the workflow leaves this holding out of the total
- HLDX: no usable price; the workflow leaves this holding out of the total
- ORBN: no usable price; the workflow leaves this holding out of the total
- MSHP: no usable price; the workflow leaves this holding out of the total

## Duplicates

- none

## Flags

- holding_left_out_of_total: QNTA, BRVL, HLDX, ORBN, MSHP
- shape: quote for holdings[0]: no price in the response
- shape: quote for holdings[1]: no price in the response
- shape: quote for holdings[2]: no price in the response
- shape: quote for holdings[3]: no price in the response
- shape: quote for holdings[4]: no price in the response

## Typed TODOs

- [TODO: APPROVE] live quote calls, the model call, the email and the file appends stay declined
- [TODO: DEFINE] which data the model request should carry
- [TODO: DEFINE] which node owns the daily return, and where it reads yesterday's value
- [TODO: DEFINE] what a failed price fetch should do to the total

## Human approvals

None. No person approved anything in this run.

## Verified findings

- The run stopped: No holdings data.
- Port parity with the original JavaScript: 4976 node outputs, 0 mismatches.

## Inferred findings

- n8n was not run. The wiring result assumes a code node passes on only what it returns.
- The live workflow may differ from the committed export.

## Decision recommendation

Fix the source data before another run.
