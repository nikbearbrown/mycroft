# What-If Simulation Agent: 2026-12-06

Reader: domain lead or human boss responsible for accepting the `What-If Simulation Agent` run. Decision enabled: approve the run for the next phase, request source/schema fixes, or block live execution. Run id `what-if-simulation-agent-2026-12-06`; mode `sample`; recipe status `DRAFT`.

## Run summary

The sample run for `clean` read 15 request(s), verified 15 and raised 10 flag(s) and 0 reject(s). Step 5 simulated 15 request(s) from invented inputs. Approve the next phase in sample mode only. 10 flag(s) (1 high severity) are listed for a person to read; live execution (the Groq call and the PostgreSQL write) stays blocked.

Stop conditions triggered: 0 of 4.

## Purpose

What-If Simulation Agent defines a Mycroft pipeline for collecting, transforming, or reviewing finance and intelligence signals related to what-if simulation agent. It answers whether the available local evidence and approved live sources are sufficient for a human decision without relying on unapproved external writes or unsupported analytical claims.

## Source inventory

- Declared workflow: `data/mycroft-main/n8n-workflows/originals/n8n_Workflows/What-If_Simulation_Agent/What-If Simulation Agent.json` (present); fixture set `clean` under `data/raw/what-if-simulation-agent/sample/clean` (frozen by `sample/manifest.json`).
- Live services named by the workflow: a Groq chat-completions call and a PostgreSQL write, recorded only as unapproved handoffs.

## Inputs used

- `data/raw/what-if-simulation-agent/ingest/clean/ingested.json` (step 2)
- `data/verified/what-if-simulation-agent/clean/validated.json` (step 3)
- `data/verified/what-if-simulation-agent/clean/quality-checked.json` (step 4)
- `data/verified/what-if-simulation-agent/clean/simulation-results.json` (step 5)
- `data/raw/what-if-simulation-agent/run-envelope.json`
- `logs/what-if-simulation-agent-provenance-2026-10-17.json` (step 1)
- `logs/what-if-simulation-agent-run-approved-tools-2026-10-17.json` (step 5 log)

## Phase-gate results

| Gate | What the files show | Cleared by a person? |
|---|---|---|
| 1. Source gate | consistent: the declared workflow exists at `data/mycroft-main/n8n-workflows/originals/n8n_Workflows/What-If_Simulation_Agent/What-If Simulation Agent.json` | no, reported only |
| 2. Scope gate | consistent: run-envelope.json declares mode 'sample' (sample) | no, reported only |
| 3. Data-shape gate | consistent: 20 JSON files for this set parse | no, reported only |
| 4. Script-readiness gate | consistent: scripts exist for steps 1, 2, 3, 4, 5, 6 | no, reported only |
| 5. Approval gate | not met: no approval record: live actions are not approved, and none was attempted | no, reported only |
| 6. Report gate | consistent: this report and its agent log are written (the human clears the gate by reading them) | no, reported only |

## Steps completed

Steps 1, 2, 3, 4, 5, 6 of 6 ran for this set.

## Records seen

15 request file(s) read by step 3; 15 accepted; 15 read by step 4; 15 verified records.

## Rejects

None.

## Duplicates

None.

## Flags

| Request | Code | Severity | Detail |
|---|---|---|---|
| `c01-strong-buy-on-the-thresholds` | THRESHOLD_EDGE | low | on a Sim 1 threshold: revenue_growth=0.25, sentiment_score=0.65; one rounding difference changes the signal |
| `c04-hold-on-both-lower-thresholds` | THRESHOLD_EDGE | low | on a Sim 1 threshold: revenue_growth=0.1, sentiment_score=0.4; one rounding difference changes the signal |
| `c06-empty-body-all-defaults` | NO_TICKER | medium | the request names no ticker; the workflow supplied "N/A" |
| `c06-empty-body-all-defaults` | NO_COMPANY | medium | the request names no company; the workflow supplied "Unknown Company" |
| `c06-empty-body-all-defaults` | MANY_DEFAULTS | high | 10 of 10 fields were supplied by the workflow (company, ticker, revenue_growth, sentiment_score, risk_appetite, time_horizon, current_price, pe_ratio, debt_equity, market_cap_billions); line: 5 or more |
| `c08-text-numbers-and-mixed-case` | TEXT_NUMBER | low | sent as text: revenue_growth='0.18', sentiment_score='0.55', current_price='52.10', pe_ratio='30', debt_equity='0.9', market_cap_billions='9' |
| `c09-unknown-horizon-and-blank-name` | NO_TICKER | medium | the request names no ticker; the workflow supplied "N/A" |
| `c09-unknown-horizon-and-blank-name` | NO_COMPANY | medium | the request names no company; the workflow supplied "Unknown Company" |
| `c09-unknown-horizon-and-blank-name` | HORIZON_COERCED | medium | time_horizon 'weekly' is not one of 3month, 1year, 5year; the workflow used 1year |
| `c12-zero-values-are-values` | ZERO_VALUE | medium | current_price, pe_ratio, market_cap_billions is exactly 0; the workflow keeps a zero as a value |

## Typed TODOs

- Step 2 (Ingest declared inputs): [TODO: DEV] marker still in the recipe text.
- Step 4 (Transform and quality check): [TODO: DEV] marker still in the recipe text.
- Step 6 (Produce human report): [TODO: DEV] marker still in the recipe text.
- The recipe text was not edited by this contribution, so a `[TODO: DEV]` marker can remain on a step whose script now exists; closing it, and the recipe's status fields, is left to a maintainer or a follow-up change.

## Human approvals

No approval record exists, and none was requested. Gate decisions: none recorded; these gates are reported, not cleared.

## Verified findings

- Step 2 ingested 15 file(s) and rejected 0 (`data/raw/what-if-simulation-agent/ingest/clean/ingested.json`); step 3 read the same 15.
- Step 3 read 15 request file(s), accepted 15 and rejected 0 (`data/verified/what-if-simulation-agent/clean/validated.json`).
- Step 4 verified 15 of 15 accepted request(s): 1 HORIZON_COERCED, 1 MANY_DEFAULTS, 2 NO_COMPANY, 2 NO_TICKER, 1 TEXT_NUMBER, 2 THRESHOLD_EDGE, 1 ZERO_VALUE (`data/verified/what-if-simulation-agent/clean/quality-checked.json`).
- `c01-strong-buy-on-the-thresholds` THRESHOLD_EDGE (low): on a Sim 1 threshold: revenue_growth=0.25, sentiment_score=0.65; one rounding difference changes the signal.
- `c04-hold-on-both-lower-thresholds` THRESHOLD_EDGE (low): on a Sim 1 threshold: revenue_growth=0.1, sentiment_score=0.4; one rounding difference changes the signal.
- `c06-empty-body-all-defaults` NO_TICKER (medium): the request names no ticker; the workflow supplied "N/A".
- `c06-empty-body-all-defaults` NO_COMPANY (medium): the request names no company; the workflow supplied "Unknown Company".
- `c06-empty-body-all-defaults` MANY_DEFAULTS (high): 10 of 10 fields were supplied by the workflow (company, ticker, revenue_growth, sentiment_score, risk_appetite, time_horizon, current_price, pe_ratio, debt_equity, market_cap_billions); line: 5 or more.
- `c08-text-numbers-and-mixed-case` TEXT_NUMBER (low): sent as text: revenue_growth='0.18', sentiment_score='0.55', current_price='52.10', pe_ratio='30', debt_equity='0.9', market_cap_billions='9'.
- `c09-unknown-horizon-and-blank-name` NO_TICKER (medium): the request names no ticker; the workflow supplied "N/A".
- `c09-unknown-horizon-and-blank-name` NO_COMPANY (medium): the request names no company; the workflow supplied "Unknown Company".
- `c09-unknown-horizon-and-blank-name` HORIZON_COERCED (medium): time_horizon 'weekly' is not one of 3month, 1year, 5year; the workflow used 1year.
- `c12-zero-values-are-values` ZERO_VALUE (medium): current_price, pe_ratio, market_cap_billions is exactly 0; the workflow keeps a zero as a value.
- Step 5 ran 15 request(s) through the six ported nodes (`data/verified/what-if-simulation-agent/clean/simulation-results.json`); final recommendations: BUY x 1, HOLD x 2, SELL x 7, STRONG_BUY x 2, STRONG_SELL x 3; the aggregate raised 23 risk flag(s) in all.
- Each of step 5's scores was recomputed against its own recommendation band and each scenario's probabilities were summed; all agree (a mismatch would have stopped this report).
- Every company, ticker and number in the sample corpus is invented (each quality fixture says so); nothing here describes a real company or market.

## Inferred findings

- A request that leaves most fields empty still gets a full simulation from the workflow's defaults; whether a user would expect that, or an error, is not something these files show. The five-default line is our judgment.
- A price of zero is kept by the workflow's `??` rule on purpose (the sample exercises it); whether a real request would mean it is an inference.
- A value exactly on a Sim 1 threshold lands on the higher level; the step-5 port copies JavaScript's comparison, so the signal there is faithful but fragile to any upstream rounding.

## Decision recommendation

Approve the next phase in sample mode only. 10 flag(s) (1 high severity) are listed for a person to read; live execution (the Groq call and the PostgreSQL write) stays blocked.

| Decision | Options | Recommendation |
|---|---|---|
| Accept the sample run for the next phase | Accept / Rerun / Reject / Escalate | recommend: Accept (sample mode) |
| Any live Groq call or PostgreSQL write | Approve / Block | recommend: Block (no approval record, none requested) |

Full data: agent log `logs/what-if-simulation-agent-2026-12-06.json`; audits `data/verified/what-if-simulation-agent/clean/quality-audit.md`, data/verified/what-if-simulation-agent/clean/validate-audit.md.
