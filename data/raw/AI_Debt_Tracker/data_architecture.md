# Data architecture

What the tracker stores, where it is stored, what may change it, and how any published number is traced back to
the filing that produced it. Sizes and counts below were measured on the local data folder on 2026-12-18.

## The two-layer contract

```
  SEC bytes ─► raw layer (immutable) ─► run layer (append-only, per run) ─► published signals ─► data/verified/
  (EDGAR,       filing cache, notes      episodes, readings, ledgers,        contract 1.0         only after a
   notes zips)  data and its debt        signals, checkpoints, logs          validated            named human's gate
                subset, answer key
```

- **Only ingest code touches the network.** `sec.py` is the one door to sec.gov: a declared `User-Agent`, rate
  limits, and a cache. Filed documents never change once accepted, so they are cached forever. The submissions
  index changes, so it is always fetched fresh.
- **The agent reads the raw layer only through `edgar_pit`**, which refuses anything accepted at or after the cut-off.
- **Nothing is corrected in place.** A wrong answer-key record is a logged defect (P30–P49) fixed in the code that
  builds it, and the record is rebuilt. A wrong run is archived beside its successor, never overwritten (week 9 kept
  its three earlier v2 dev runs).
- **Nothing enters `data/verified/` yet.** Signals stay in this project's raw layer until the launch gate is cleared
  by a named human (P4).

## Inventory

### In the repository (code, documents, small manifests)

| What | Where | Changed by |
|---|---|---|
| The universe, frozen at the week 1 gate | `universe_v1.json`, `manifests/generalisation.csv` | nobody after the gate |
| Episodes | `manifests/dev.csv` (95), `test.csv` (400), `live_q3.csv` (99, week 10) | built by script; dev and test frozen |
| Hand-made truth | `manifests/handcheck/` (printed debt tables), `triage_labels*.json`, `reader_truth*.json` | labelled before the run they score |
| Freezes | `manifests/v1_freeze.json`, `v2_freeze.json` (file hashes, model digest, settings) | written once per version |
| Gates | `manifests/week1_gate.json` … `week9_gate.json` | the human who cleared the gate |
| Signal contract | `contracts/signals_v1.schema.json` (1.0-draft, week 7), `signals_1.0.schema.json` (frozen, week 10) | a new version for any rule change |
| Run log | `logs/RUN_LOG.md` (repository root) | append-only |

### In the local data folder (`$AI_DEBT_DATA`, outside the repository)

| What | Path | Size | Mutability |
|---|---|---|---|
| SEC Financial Statement and Notes data, as downloaded | `fsn/` (11 zips, 4.2 GB) and `spike/fsn/` (the 10 months fetched by the week 0 spike) | — | immutable |
| Its debt subset, per month | `fsn_debt/<period>/` (`sub.tsv`, `dim.tsv`, `num.tsv.gz`, `txt.tsv.gz`, `labels.tsv`) | 233 MB; 2024 Q1 – 2026-11 | rebuildable from the zips |
| The answer key, one record per report | `answer_key/<cik>/<accession>.json` + `index.json` | 18 MB, 1,095 files | rebuildable |
| Filed documents and EDGAR indexes | `edgar_cache/` | 2.3 GB, 8,334 files | immutable once cached |
| Parsed documents (headings, sentences, cells) | `docs_cache/` | 346 MB, 2,102 files | rebuildable |
| Point-in-time access logs | `logs/edgar_pit_*.jsonl` | 8.7 MB | append-only |
| Runs | `week5/` … `week10/` | — | append-only; one directory per run |

A run directory has the same shape every time:

| File | Holds |
|---|---|
| `episodes/<episode>.json` | the whole record: opening reading, candidates, triage decisions, readings, closing ledger, checks, findings, timings, cache use, the contract result |
| `signals/<episode>.json` | the published signal record |
| `triage/`, `readings/`, `opening/` `<accession>.json` | the model's decision per filing, reused by later episodes of the same version |
| `checkpoints/<cik>.sqlite` | LangGraph state |
| `run_log.jsonl`, `run_summary.json` | events, sessions, crashes |
| `sector_index.json` | the sector records |
| `grades.json`, `failures.json` | written by the grading scripts, never by the run |

## Provenance: tracing one number

A published number, for example a company's bonds outstanding in a signal record, traces back like this:

1. **Signal record:** `signals/<episode>.json` names its `episode`, `as_of` (the cut-off), its
   `provenance.opening_report` (an accession) and `provenance.filings_read` (accessions).
2. **Episode record:** `episodes/<episode>.json` holds the closing ledger. Each instrument has an `id`, and each
   change has the `source` accession and the event that made it.
3. **Reading:** each event in `readings` points at sentence and cell ids (`s14`, a table cell) in a named document of
   that filing. The amount, rate and date were parsed by code from those words (`ledger/values.py`).
4. **Document:** `edgar_cache/` holds the exact bytes from `https://www.sec.gov/Archives/edgar/data/<cik>/<accession>/…`,
   and `logs/edgar_pit_*.jsonl` records that the call was allowed at that cut-off.
5. **Opening bonds:** these point at rows and cells of the opening report's debt table (`opening/<accession>.json`).

A **grade** traces the other way. `grades.json` → the answer-key record of the target report
(`answer_key/<cik>/<accession>.json`, with the XBRL member, tag and how each field was read: `rate_from`,
`maturity_from`) → `fsn_debt/<period>/` → the SEC's notes zip for that month.

The two paths never meet inside the agent. `eval/` is imported by nothing outside it (`tests/test_edgar_pit.py`
enforces P11), and `edgar_pit` refuses the target report itself.

## The guards, and what they cost

| Guard | What it stops | Cost |
|---|---|---|
| Point-in-time cut-off (`edgar_pit`), with a same-day margin | Reading the answer, or anything filed after it | Bonds priced before quarter end are seen only from the window's start, which opens 30 days before the start report's period end (P21) |
| Grader isolation (P11) | The agent learning from the key | A fifth MCP server was not built; the grader is a package |
| Freezes | A run claiming to be v1 or v2 while using changed code | Live mode cannot improve without a new version (v3) |
| Contract validation before writing | A negative total or a missing field reaching Mycroft | A refused record is kept but not served (v1: 2 of 400 on test; v2: 0) |
| Human gates | Clearing on vibes | One named decision per week, logged |

## Null rules, stated once

- A signal that cannot be computed is `null`, with the reason in `not_computed`. It is never a zero. In 1.0 this
  applies to `debt_vs_capex` and `unannounced_share`.
- A total the ledger does not provide is graded as **not provided**, a miss but not a wrong number.
- A foreign-currency change is not converted. It is counted in `foreign_changes_not_converted`.
- The maturity wall is known to the year only, so it is an upper bound.

## Volume

On one laptop, everything is files:

- one JSON per episode, per filing decision and per answer-key report;
- SQLite only for checkpoints.

A run of 400 episodes writes a few thousand small files and reads the cache.

## Coverage, and the holes that cannot be measured

- **Grading level:** the key grades a company only as finely as it tags its debt. In the frozen universe 15 of the
  AI-25 are graded per bond (L1); Microsoft, Alphabet, Amazon and Meta per offering (L2); Oracle, Intel, Dell, Vistra,
  Constellation Energy and IBM on totals (L3). Each episode can be downgraded by the target report's own tagging
  (P19).
- **Reports not yet in the notes data:** the SEC publishes the notes data monthly. A report filed in December 2026
  is graded when the December file appears; until then `docs/live.md` lists it as waiting.
- **Unannounced debt:** debt that changed with no filing (a draw on a facility, a private loan) is visible only as
  a difference against the next report. It is not measured on test or live (§9.2).
- **Securitisations:** the key leaves out vehicle-financing and asset-backed notes, and v2 still takes them from
  annual reports (P75, open).
