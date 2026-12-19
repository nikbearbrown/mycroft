---
status: DRAFT
todos_open: 6
last_gate: null
attestation: null
recipe_version: 0.2.0
---

# Subledger-to-GL Reconciliation Triage

> **Status basis (2026-12-13, end of Sprint 5).** Steps 1-4 run end to end on seeded
> sample data; step 5 runs its Splink and rules parts; step 6 does not exist yet. 58 tests
> and 12 dbt tests pass. Six typed TODOs remain open, so the recipe stays DRAFT
> (SNICKERDOODLE.md: DRAFT -> SPECIFIED needs zero open TODOs).
>
> **Not claimed:** any accuracy figure (grading is Sprint 7, after the answer key is
> frozen), any live data, any production use. Chapter 7 of the Mycroft book is the intent.

## Purpose

Reconcile an AR subledger extract to the GL AR control account for one entity and one
period. Clear exact matches with no judgment, suggest a class for every remaining item,
and hand an aged exception queue to an accountant. It answers one question for a human:
**which unmatched items need attention this period, and what is the most likely reason
for each?** It never resolves an item, proposes a journal entry, or decides materiality.

## Source Inventory

| Source | Type | Path | Human Check |
|---|---|---|---|
| AR subledger extract | CSV | `data/fixtures/seeded/<set>/subledger.csv` | Same entity, account and period as the GL file |
| GL receivables extract (12xx) | CSV | `data/fixtures/seeded/<set>/gl.csv` | Same entity and period; only the control account is reconciled, other 12xx accounts are a search pool for mis-postings |
| Extract manifest | JSON | `data/fixtures/seeded/<set>/manifest.json` | Entity, period, as-of, mode, and each source system's reported row count and total |
| Prior-period open items | JSON | `data/verified/subledger-to-gl-reconciliation-triage/open-items-<PERIOD>.json` | Present for every period after the first |
| Answer keys (sample mode only) | JSON | `data/fixtures/answer-keys/answer-key-{dev,test}.json` | Frozen by hash (`ANSWER-KEY.lock.json`) before any model is graded; never read by a step script |

Done (Sprint 3): `scripts/tools/generate-seeded-data.py` creates a dev set (seed 42, noise
0.15) and a held-out test set (seed 1337, noise 0.30), each with 40 planted breaks (8 per
class) and an answer key. Evidence: `tests/test_generate.py`.

## Inputs

| Input | Type | Source | Required? |
|---|---|---|---|
| Subledger extract | CSV, schema `SubledgerRow` | Source Inventory | Yes |
| GL extract | CSV, schema `GLRow` | Source Inventory | Yes |
| Prior open items | JSON, schema `ExceptionItem` | Previous run | No (first period) |
| Run envelope | JSON: entity, account, period, mode | Run setup | Yes |
| LLM credentials | Environment variables | `.env`, never committed | Only for the LLM suggestion |

## Phase Gates

1. Source gate: both extracts exist, parse, and declare the same entity, account and
   period. Test: step 1 script (exit code 2 on any finding). Human capacity: accountant.
2. Scope gate: the run envelope declares `sample` mode, or `live` mode with an approval
   record. Human capacity: accountant.
3. Data-shape gate: every row passes the schema; control totals are computed for both
   sides; no duplicate IDs. Human capacity: accountant.
4. Script-readiness gate: all six step scripts exist, compile and pass their tests.
   Human capacity: developer.
5. Approval gate: any model call that sends ledger fields to an external API needs an
   approval record naming a human. `[TODO: APPROVE]` Decide whether the Groq API may
   receive synthetic ledger fields, or whether only the local Ollama model is allowed.
6. Report gate: the agent log and human report contain every field and section in the
   Output Contract. Human capacity: accountant.

## Steps

1. Step name: Verify provenance. Labor: AI with Human gate.
   Script called: `scripts/tools/subledger-to-gl-reconciliation-triage-verify-provenance.py`
   Done (Sprint 4): checks both files exist, records SHA-256, stops if entity or period
   differ, or if the mode is not `sample`. Evidence: `tests/test_steps.py`.
   Output: source_paths, sha256, entity, account, period, checked_at.
   Where output goes: `logs/`
2. Step name: Ingest declared inputs. Labor: AI.
   Script called: `scripts/ingest/subledger-to-gl-reconciliation-triage-ingest-inputs.py`
   Done (Sprint 4): reads both CSVs read-only, keeps every value as text, stops on a
   header mismatch.
   Output: records, source_name, fetched_at, sample_mode, rejects.
   Where output goes: `data/raw/subledger-to-gl-reconciliation-triage/`
3. Step name: Validate data shape. Labor: AI with Human gate.
   Script called: `scripts/gigo/subledger-to-gl-reconciliation-triage-validate-data-shape.py`
   Done (Sprint 4): every row against `SubledgerRow` / `GLRow` (pydantic); file-level
   checks with pandera (unique ids, period, dates inside the period, currency); row counts
   and control totals tied to the manifest; reports every finding, then stops.
   Output: record_count, control_total_subledger, control_total_gl, difference, findings,
   schema_version.
   Where output goes: `data/verified/subledger-to-gl-reconciliation-triage/`
4. Step name: Transform and quality check (deterministic match). Labor: AI, no model.
   Script called: `scripts/gigo/subledger-to-gl-reconciliation-triage-transform-quality-check.py`
   Done (Sprint 5): dbt models on DuckDB match one-to-one on txn_id + amount + period on
   the control account; same id and amount on another account is paired as
   `both_mismatch`; every unmatched row becomes an `ExceptionItem` (status `unreviewed`).
   dbt tests prove every row is matched or queued and that the queue explains the whole
   reconciling difference. `[TODO: DEV]` Carry forward prior open items and update their
   age (two-period run). Due Sprint 7.
   Output: matched_count, exception_count, carried_forward, control check
   (matched + exceptions = total, per side).
   Where output goes: `data/verified/subledger-to-gl-reconciliation-triage/`
5. Step name: Run approved tools (suggest a class). Labor: AI with Human gate.
   Script called: `scripts/tools/subledger-to-gl-reconciliation-triage-run-approved-tools.py`
   Done (Sprint 5): Splink (fixed, readable m/u weights) proposes near-match candidates
   above 0.80; the rules baseline adds one `Suggestion` per item and abstains when no rule
   fires. `[TODO: DEV]` XGBoost and an LLM each add one `Suggestion` per item. Due Sprint 6. The ML model abstains (class `unexplained`) below its
   calibrated confidence. Status stays `unreviewed`. No write tools, no resolution.
   Output: suggestions per item, abstain counts, model and prompt versions.
   Where output goes: `logs/`
6. Step name: Produce human report. Labor: AI, then Human.
   Script called: `scripts/tools/subledger-to-gl-reconciliation-triage-produce-human-report.py`
   `[TODO: DEV]` Write the exception queue sorted by urgency class and age, and the agent
   log. Ends with `HALT-AWAITING-HUMAN`.
   Where output goes: `reports/generated/`, `logs/`

`[TODO: DEFINE]` Metrics are fixed in `PRE_REGISTRATION.md`; the pass thresholds and the
sign-off are blank until the author fills them and freezes the answer keys. Closes when
the signed file and `ANSWER-KEY.lock.json` are committed.

## Output Contract

### Agent output
File: `logs/subledger-to-gl-reconciliation-triage-[DATE].json`
Fields: run_id, mode, entity, account, period, source_files, sha256, records_seen,
rejects, duplicates, control_totals, matched_count, exception_count, carried_forward,
suggestions_by_source, abstain_counts, model_versions, stop_conditions, gate_decisions,
generated_at, report_path.

### Human report
File: `reports/generated/subledger-to-gl-reconciliation-triage-[DATE].md`
`[TODO: REPORT FIELD]` Proposed, to be confirmed by the reviewer:
- Reader: staff accountant or controller responsible for the period's AR reconciliation.
- Decision enabled: confirm or reclassify each exception, escalate material unexplained
  items, and sign off the reconciliation or send it back.
- Sections: run summary, control totals, matched count, exception queue (one row per item:
  class suggestions from each source, evidence, amount, periods open, status), aged
  carry-forward, items needing escalation, what the run did not check.

## Stop Conditions

- Stop if entity, account or period differ between the two extracts.
- Stop if either file fails the schema, or duplicate IDs appear on one side.
- Stop if matched + exceptions does not equal total rows on either side.
- Stop if any step tries to set an item's status to anything other than `unreviewed`.
- Stop if credentials are hardcoded instead of read from environment variables.
- Stop before any model call that sends ledger fields to an external API without an
  approval record (gate 5).

## Snickerdoodle

### Run Commands
Sample mode (no live data, no external writes):
`snickerdoodle run subledger-to-gl-reconciliation-triage --mode dialogic --sample`

Direct (without the Snickerdoodle CLI), steps 1-5:
`python scripts/tools/generate-seeded-data.py && bash scripts/run-sample.sh`

### Step Commands

| Step | CLI Command | Flags |
|---|---|---|
| Verify provenance | `snickerdoodle run subledger-to-gl-reconciliation-triage --step verify-provenance` | `--sample` `--no-write` |
| Ingest declared inputs | `snickerdoodle run subledger-to-gl-reconciliation-triage --step ingest-inputs` | `--sample` |
| Validate data shape | `snickerdoodle run subledger-to-gl-reconciliation-triage --step validate-data-shape` | `--sample` |
| Transform and quality check | `snickerdoodle run subledger-to-gl-reconciliation-triage --step transform-quality-check` | `--sample` |
| Run approved tools | `snickerdoodle run subledger-to-gl-reconciliation-triage --step run-approved-tools` | `--sample` `--no-write` |
| Produce human report | `snickerdoodle run subledger-to-gl-reconciliation-triage --step produce-human-report` | `--sample` `--no-write` |

### Gate Commands

| Gate | CLI Command |
|---|---|
| Gate 1 - Source gate | `snickerdoodle gate subledger-to-gl-reconciliation-triage --gate 1 --decision approve --note "Sources checked"` |
| Gate 2 - Scope gate | `snickerdoodle gate subledger-to-gl-reconciliation-triage --gate 2 --decision approve --note "Sample mode declared"` |
| Gate 3 - Data-shape gate | `snickerdoodle gate subledger-to-gl-reconciliation-triage --gate 3 --decision approve --note "Schema and control totals pass"` |
| Gate 4 - Script-readiness gate | `snickerdoodle gate subledger-to-gl-reconciliation-triage --gate 4 --decision approve --note "Scripts built and tested"` |
| Gate 5 - Approval gate | `snickerdoodle gate subledger-to-gl-reconciliation-triage --gate 5 --decision approve --note "Model calls approved"` |
| Gate 6 - Report gate | `snickerdoodle gate subledger-to-gl-reconciliation-triage --gate 6 --decision approve --note "Report and log complete"` |

### Script Locations

| Step | Script Path | Layer |
|---|---|---|
| Verify provenance | `scripts/tools/subledger-to-gl-reconciliation-triage-verify-provenance.py` | tools |
| Ingest declared inputs | `scripts/ingest/subledger-to-gl-reconciliation-triage-ingest-inputs.py` | ingest |
| Validate data shape | `scripts/gigo/subledger-to-gl-reconciliation-triage-validate-data-shape.py` | gigo |
| Transform and quality check | `scripts/gigo/subledger-to-gl-reconciliation-triage-transform-quality-check.py` | gigo |
| Run approved tools | `scripts/tools/subledger-to-gl-reconciliation-triage-run-approved-tools.py` | tools |
| Produce human report | `scripts/tools/subledger-to-gl-reconciliation-triage-produce-human-report.py` | tools |

### Output Locations

| Output | Path | Format |
|---|---|---|
| Raw ingest | `data/raw/subledger-to-gl-reconciliation-triage/` | JSON |
| Verified data | `data/verified/subledger-to-gl-reconciliation-triage/` | JSON |
| Agent log | `logs/subledger-to-gl-reconciliation-triage-[DATE].json` | JSON |
| Human report | `reports/generated/subledger-to-gl-reconciliation-triage-[DATE].md` | Markdown |
| Gate decisions | `logs/gate-decisions/` | JSON |

## Provenance

- Intent: `chapters/07-subledger-to-gl-reconciliation-triage.md` (Mycroft book).
- Scoping and choice of recipe: `SCOPING.md` (Sprint 1).
- Author: Amruta, Humanitarians AI. Created 2026-11-22.
