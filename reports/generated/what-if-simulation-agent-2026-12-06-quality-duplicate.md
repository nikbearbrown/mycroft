# What-If Simulation Agent: 2026-12-06 (quality-duplicate)

Reader: domain lead or human boss responsible for accepting the `What-If Simulation Agent` run. Decision enabled: approve the run for the next phase, request source/schema fixes, or block live execution. Run id `what-if-simulation-agent-2026-12-06-quality-duplicate`; mode `sample`; recipe status `DRAFT`.

## Run summary

The sample run for `quality-duplicate` read 5 request(s), verified 2 and raised 0 flag(s) and 2 reject(s). Step 5 simulated 5 request(s) from invented inputs. Request source or data fixes before the next phase: 2 request(s) rejected by step 4. Block live execution.

Stop conditions triggered: 0 of 4.

## Purpose

What-If Simulation Agent defines a Mycroft pipeline for collecting, transforming, or reviewing finance and intelligence signals related to what-if simulation agent. It answers whether the available local evidence and approved live sources are sufficient for a human decision without relying on unapproved external writes or unsupported analytical claims.

## Source inventory

- Declared workflow: `data/mycroft-main/n8n-workflows/originals/n8n_Workflows/What-If_Simulation_Agent/What-If Simulation Agent.json` (present); fixture set `quality-duplicate` under `data/raw/what-if-simulation-agent/sample/quality-duplicate` (frozen by `sample/quality-manifest.json`).
- Live services named by the workflow: a Groq chat-completions call and a PostgreSQL write, recorded only as unapproved handoffs.

## Inputs used

- `data/raw/what-if-simulation-agent/ingest/quality-duplicate/ingested.json` (step 2)
- `data/verified/what-if-simulation-agent/quality-duplicate/validated.json` (step 3)
- `data/verified/what-if-simulation-agent/quality-duplicate/quality-checked.json` (step 4)
- `data/verified/what-if-simulation-agent/quality-duplicate/simulation-results.json` (step 5)
- `data/raw/what-if-simulation-agent/run-envelope.json`
- `logs/what-if-simulation-agent-provenance-2026-10-17.json` (step 1)
- `logs/what-if-simulation-agent-run-approved-tools-2026-12-06.json` (step 5 log)

## Phase-gate results

| Gate | What the files show | Cleared by a person? |
|---|---|---|
| 1. Source gate | consistent: the declared workflow exists at `data/mycroft-main/n8n-workflows/originals/n8n_Workflows/What-If_Simulation_Agent/What-If Simulation Agent.json` | no, reported only |
| 2. Scope gate | consistent: run-envelope.json declares mode 'sample' (sample) | no, reported only |
| 3. Data-shape gate | consistent: 10 JSON files for this set parse | no, reported only |
| 4. Script-readiness gate | consistent: scripts exist for steps 1, 2, 3, 4, 5, 6 | no, reported only |
| 5. Approval gate | not met: no approval record: live actions are not approved, and none was attempted | no, reported only |
| 6. Report gate | consistent: this report and its agent log are written (the human clears the gate by reading them) | no, reported only |

## Steps completed

Steps 1, 2, 3, 4, 5, 6 of 6 ran for this set.

## Records seen

5 request file(s) read by step 3; 5 accepted; 5 read by step 4; 2 verified records.

## Rejects

- step 4: `q01-alder-first`: conflicting requests for ALD: revenue_growth: 0.22 (q01-alder-first) vs 0.27 (q02-alder-restated)
- step 4: `q02-alder-restated`: conflicting requests for ALD: revenue_growth: 0.22 (q01-alder-first) vs 0.27 (q02-alder-restated)

## Duplicates

- ALD: q01-alder-first, q02-alder-restated; conflicting; rejected every request for this ticker; a person decides which is right.
- BFS: q03-birch-first, q04-birch-resubmitted; identical; kept q03-birch-first, collapsed the rest.

## Flags

None.

## Typed TODOs

- Step 2 (Ingest declared inputs): [TODO: DEV] marker still in the recipe text.
- Step 4 (Transform and quality check): [TODO: DEV] marker still in the recipe text.
- Step 6 (Produce human report): [TODO: DEV] marker still in the recipe text.
- The recipe text was not edited by this contribution, so a `[TODO: DEV]` marker can remain on a step whose script now exists; closing it, and the recipe's status fields, is left to a maintainer or a follow-up change.

## Human approvals

No approval record exists, and none was requested. Gate decisions: none recorded; these gates are reported, not cleared.

## Verified findings

- Step 2 ingested 5 file(s) and rejected 0 (`data/raw/what-if-simulation-agent/ingest/quality-duplicate/ingested.json`); step 3 read the same 5.
- Step 3 read 5 request file(s), accepted 5 and rejected 0 (`data/verified/what-if-simulation-agent/quality-duplicate/validated.json`).
- Step 4 verified 2 of 5 accepted request(s): no flags (`data/verified/what-if-simulation-agent/quality-duplicate/quality-checked.json`).
- ALD has 2 requests (q01-alder-first, q02-alder-restated); rejected every request for this ticker; a person decides which is right.
- BFS has 2 requests (q03-birch-first, q04-birch-resubmitted); kept q03-birch-first, collapsed the rest.
- Step 5 ran 5 request(s) through the six ported nodes (`data/verified/what-if-simulation-agent/quality-duplicate/simulation-results.json`); final recommendations: HOLD x 1, SELL x 3, STRONG_SELL x 1; the aggregate raised 13 risk flag(s) in all.
- Each of step 5's scores was recomputed against its own recommendation band and each scenario's probabilities were summed; all agree (a mismatch would have stopped this report).
- Step 5 reads step 3's output, not step 4's, so these results have not had step 4's checks applied.
- Every company, ticker and number in the sample corpus is invented (each quality fixture says so); nothing here describes a real company or market.

## Inferred findings

- Two requests that disagree for one ticker cannot be ranked from the files; which one a person meant is theirs to say.

## Decision recommendation

Request source or data fixes before the next phase: 2 request(s) rejected by step 4. Block live execution.

| Decision | Options | Recommendation |
|---|---|---|
| Accept the sample run for the next phase | Accept / Rerun / Reject / Escalate | recommend: Rerun after fixes |
| Any live Groq call or PostgreSQL write | Approve / Block | recommend: Block (no approval record, none requested) |

Full data: agent log `logs/what-if-simulation-agent-2026-12-06-quality-duplicate.json`; audits `data/verified/what-if-simulation-agent/quality-duplicate/quality-audit.md`, data/verified/what-if-simulation-agent/quality-duplicate/validate-audit.md.
