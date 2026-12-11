# RUN_LOG — Insider Signal Intelligence

Append-only execution history (SNICKERDOODLE P7). Concrete, dated, attributed.
Newest entries at top.

---

## 2026-12-11 — Research report section 9 (insiders vs. politicians)

- Gomathy S. requested; `RESEARCH_REPORT.md` §9 compares design with `congressional-signals/` from its committed recipe, status and reports only (cited by commit `d587f82`, `4088e5c`); no data pulled, nothing computed, no result changed.

---

## 2026-12-09 — Edge-case tests; `server.py` (read-only MCP tools) built; research report links checked

**Requested by:** Gomathy S. · **Recipe:** insider-signal-agent v0.1.0 (DRAFT). No real-data run; no return computed.

- **Research report:** `RESEARCH_REPORT.md` committed `81c3f1c`. All 10 RUN_LOG links checked against the anchors GitHub
  renders for `logs/RUN_LOG.md` on the fork's branch (`gh api`, HTML view): 10 of 10 resolve, none changed. The
  sentence saying they had not been checked is updated (`0d452d2e…015df`). No result changed.
- **Edge-case tests** `tests/test_edge_cases.py` (`d763b5f1…7e`, 14 tests, synthetic): amended filings (repeat 4/A collapsed
  from `match_amendments` to the score; price-only correction is not a repeat; repeat of an excluded original excluded;
  unmatched 4/A at its own filing date; late 4/A never rewrites a signal), missing tickers (unpriced in ENRICH and the
  backtest, for a buy and a cluster; kept in both coverage denominators), shared symbols (one series, no remapping;
  Rule 9 catches +100% but not +20%, the known limitation; shared = > 1 issuer CIK; SIGNALS never merges issuers;
  issuer clustering by CIK), joint filings across clusters (separate insiders in a later cluster; a later joint
  filing does not merge an earlier cluster; value counted once). Planted bugs: **14 of 14 fail the tests**; the
  first pass caught 13 (a repeat key ignoring price), so a test was added.
- **`server.py`** (`e6e49e64…d8ef`): four read-only MCP tools (`get_cluster`, `list_strong_clusters`,
  `get_backtest_summary`, `get_run_summary`), all annotated read-only / non-destructive / idempotent / closed-world. They
  answer only from three committed files pinned by SHA-256: `reports/signal_report_isa-20261206T070023Z.md`
  (`5e83c73a…6354c`), `logs/run_isa-20261206T070023Z.json` (`549b07f8…ca2a2`), `logs/backtest_rule14.json`
  (`b87ee1ae…a3bd`). Nothing is computed; backtest values are copied with all four caveats; no data/verified/ read,
  no network, no import of enrich / signals / backtest. Refuses on a hash mismatch, a report without the
  self-attestation or no-returns statement, unexpected columns, or counts that disagree with the run log.
  `python server.py --check`: 3 of 3 pins OK; 4,341 clusters (518 STRONG). C02794 = the G6 hand check (4 filings, score 14).
- **Tests** `tests/test_server.py` (`cee03442…da67`, 32 tests, synthetic plus the real committed files). Planted bugs:
  **25 of 25 fail the tests**. A baseline run without a mutation is now part of each harness: the first server run
  showed the git check fails outside a work tree, so that test now skips there (the clean copy passes). The
  2026-12-08 backtest harness was re-checked the same way: its clean copy passes, so its 24 of 24 stands.
- Suite **311, all pass**. Conformance passes. `fastmcp==3.2.4` (already pinned in `requirements.txt`) installed into the venv.
- Open: the recipe's REPORT stage names `server.py` (week 9) without listing its tools; not edited (recipes need a plan-mode step).

---

## 2026-12-08 — Rule 14 backtest: run once on the study period

**Requested by:** Gomathy S. · **Recipe:** insider-signal-agent v0.1.0 (DRAFT)

**Run:** `python backtest.py` (venv), 2026-12-08T19:37:42Z → exit 0, once. Gate checks 10 of 10 pass; Rule 14 vs code
11 of 11; `PRE_REGISTRATION.md` `65c31795…2557c` (= the copy SIGNALS used); `enriched_buys.csv` `bd5fdf25…aaafd`;
`clusters.json` `77aaf3c8…e1d316`; `backtest.py` `c39a44bd…`. Eligible buys recomputed: 50,446 (= clusters.json).
Every stored abnormal return = stock − SPY (within 2e-8).
- Outputs: `reports/backtest_rule14.md` SHA-256 `9078d148f48e4339728d9b6cb5424c6e97da6cec2d336ff48dd143d07d77c43e`;
  `logs/backtest_rule14.json` SHA-256 `b87ee1ae2c2f56d572b22b4075fee1ea9eb9b5b2b5276dd69419103d5bd8a3bd`.
- Counts (21d, combined): STRONG 518 clusters, 444 closed, 74 unpriced; WATCH 3,823 / 3,282 / 541; all eligible buys
  50,446 / 43,733 / 6,709 (4 not closed). At 63d, not closed: STRONG 28, WATCH 188, buys 2,286.
- Results (mean abnormal return, SE clustered by entry date):
  - 21d combined: STRONG +0.84% (p 0.2486), WATCH +0.54% (p 0.1028), all eligible buys −0.05% (p 0.8672).
  - 63d combined: STRONG −0.42% (p 0.7870), WATCH +0.89% (p 0.1365), all eligible buys +1.30% (p 0.1479).
  - **No Holm-adjusted p is below 0.05 in either family.** The smallest are 0.3436 (21d, WATCH, 2024 Q3 – 2026 Q3)
    and 0.2240 (63d, same cell).
  - Medians are negative in 17 of 18 main cells (the exception: STRONG, 2023 Q2 – 2024 Q2, 21d, +1.81%).
- Every table carries the survivorship statement, both coverage figures, the T_strong limitation and the
  2026-12-07 price-exposure deviation.
- Nothing was changed after the results were seen.

## 2026-12-08 — Rule 14 backtest built (`backtest.py`); implementation choices confirmed before any return was seen

**Confirmed by:** Gomathy S., 2026-12-08T19:37:35Z, before the real run. No return had been read, computed or viewed for the backtest.
The only prior exposure is the 2026-12-07 deviation (one buy's prices).

- `backtest.py` SHA-256 `c39a44bd3df82246725cb46063d3d5ceac7db9fd1f4c6dd022bee208e16b818d`; `tests/test_backtest.py` SHA-256 `285eb749261860c8cf99ff37494853c8e33ff4cc577117bd33c87ca4524a3264`
  (43 tests on synthetic data). Suite **265, all pass**. `--check-rule14`: 11 of 11 Rule 14 rows match the code.
- Planted bugs: **24 of 24 fail the tests** (CR1 factor, unclustered SE, Holm monotonicity / Bonferroni / family
  size / wrong p, one-sided p, normal instead of t, not-closed windows, all signal-date filings, unpriced filled
  with 0, median, share positive, cluster period, entry-month key, caveats, each halting check). The first pass
  caught 23 of 24; entry month = entry date was missed, so a test was added.
- **Choices Rule 14 leaves open, fixed now** (no rule changed):
  1. p from the t distribution with G − 1 df; CR1 SE with factor G/(G − 1).
  2. Holm on the main (entry-date) p-values only: one family of 9 per window, size fixed at 9. Sensitivity
     p-values (entry month, issuer) unadjusted.
  3. `series_ends_before_exit` (priced, series ends before the exit) is "not closed": excluded and counted,
     like `not_yet_closed`.
  4. A cluster's return uses only the completing filing's eligible buys as listed in `clusters.json`.
  5. Outputs `reports/backtest_rule14.md` and `logs/backtest_rule14.json`; the script refuses to run if either exists.

---

## 2026-12-07 — Decision (Gomathy S.): the recipe's `attestation` field stays `null` until VERIFIED; the G6 per-run record is linked from `last_gate` → RUN_LOG and status.md.

---

## 2026-12-07 — Gate G6 (attestation): cleared by Gomathy S.; signal report written

"G6 cleared by Gomathy S.: self-attestation for run isa-20261206T070023Z (external review pending); Xerox C02794 checked in full by hand (4 filings, score 14 recomputed); break attempt refused as expected; price-exposure deviation disclosed."

- Evidence: attestation record `logs/attestations/insider-signal-agent-isa-20261206T070023Z.md` (`7411d1bb…44b7d`,
  committed `20787d8`), and the two entries below.
- **Run:** `python langgraph_pipeline.py --resume isa-20261206T070023Z` on the real checkpoint → exit 0,
  "agent: attested; report signal_report_isa-20261206T070023Z.md". Report
  `reports/signal_report_isa-20261206T070023Z.md`, SHA-256
  `5e83c73a8b679ea8643cc46e5a918d179ea163d73d0fcf588e252b7da3b6354c`. Run log
  `logs/run_isa-20261206T070023Z.json` is now `549b07f8…ca2a2`. It was appended, not rewritten: the 3 earlier
  entries are unchanged, followed by `attestation_gate` (attested, no problems) and `report`.
- Checks on the report: no return value. A keyword scan (return, abnormal, exit/entry price, SPY, 21d/63d)
  hits only issuer names and the report's own "no returns" statements. The 4,341 cluster rows are identical
  to the packet's. Limits = the record's Did not test.
- Recipe `last_gate` G5 → G6 on the owner's explicit instruction, without a separate plan-mode step. Status
  stays DRAFT. The recipe `attestation` field was not set: SNICKERDOODLE reserves it for VERIFIED
  (frontmatter comment "set only at VERIFIED"). Held for the owner's decision.

## 2026-12-07 — G6 attestation record saved for run `isa-20261206T070023Z` (self-attestation; report not yet written)

**By:** Gomathy S. (self-attestation; external review pending) · **Recipe:** insider-signal-agent v0.1.0 (DRAFT)

- Record `logs/attestations/insider-signal-agent-isa-20261206T070023Z.md`, SHA-256
  `7411d1bb37a0e5ae9822140c22bf92102820c1168688fba8b27aa01437344b7d`; `check_attestation` reports no problems.
- Review: 5 STRONG clusters drawn by Claude (seed `1345668390440083216`). C02794 (Xerox Holdings Corp) was
  checked in full by the owner on sec.gov: 4 filings, 4 distinct owner CIKs, code P, `aff10b5One` false.
  The score was recomputed by hand under Rule 13 as 14, matching the packet, and the STRONG conditions hold.
  Claude cross-checked the 4 filings against `enriched_buys.csv`: all match. The other 4 sampled clusters
  were not checked.
- Break attempt: `python langgraph_pipeline.py --resume isa-20261206T070023Z --checkpoint-db <copy>` with no
  record in place → exit 2, "NOT attested; no report", no report written. It was run on a byte-identical copy
  of `logs/checkpoints/agent.sqlite` (`ece8e333…a0d4`), because a refused resume routes the graph to END and
  would end the run. The real checkpoint, run log and packet hashes are unchanged.
- Not done: `--resume` on the real checkpoint (writes the report). G6 not logged as cleared. Recipe status
  unchanged (DRAFT, `attestation: null`).

## 2026-12-07 — Deviation: prices of one buy printed before the Rule 14 backtest

While cross-checking filing 0000950170-25-077397 against `enriched_buys.csv` for G6, Claude's lookup printed
that row's entry price and 21d/63d exit prices (column filter too narrow). No return field was printed and no
return was computed. One buy of 78,495. Disclosed to the owner before the Rule 14 backtest; recorded under
"Deviations disclosed" in the G6 attestation. Later lookups selected named columns only.

---

## 2026-12-06 — Gate G5 (agent + review packet): cleared by Gomathy S.

"G5 cleared by Gomathy S.: --no-llm run isa-20261206T070023Z completed to the attestation gate; every cluster has ≥ 2 filing links; 25 of 25 sampled links resolve on sec.gov."

- Evidence: run `isa-20261206T070023Z` (gate 10 of 10 PASS; 518 STRONG, 3,823 WATCH; 18,080 filing links,
  every cluster ≥ 2; packet `a9b1a1cd…618afc`) and the link check below
  (`data/raw/link_check/results_isa-20261206T070023Z.json`, request log 25 lines, all HTTP 200).
- Recipe `last_gate` G4 → G5 and status.md updated on the owner's explicit instruction, without a separate
  plan-mode step. Status stays DRAFT. Next: G6 attestation for this run.

---

## 2026-12-06 — G5 link check: 25 of 25 filing links resolve on sec.gov

**Requested by:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT)

**Run:** `python link_check.py reports/review_packet_isa-20261206T070023Z.md` with `SEC_USER_AGENT` set to the
owner's name and contact email (value not recorded), rate 1 request/s → exit 0.
- Packet SHA-256 `a9b1a1cdc88e595dd528a1e7a1d01f3e28ae800890aa3573f578abe768618afc`; 18,080 unique filing links;
  seed `12227732368492747101` (first 16 hex digits of the packet hash); sample of 25.
- **25 requests, all HTTP 200; 25 of 25 resolve** (each page names the filing's accession number). 0 × 404,
  0 × 403/429. Requests 2026-12-07 01:26:18.720 – 01:26:42.803 UTC, minimum gap 1.0 s.
- Request log `data/raw/link_check/request_log.jsonl` (25 lines); results
  `data/raw/link_check/results_isa-20261206T070023Z.json`. Neither contains the User-Agent value (checked).
- G5 not cleared here: clearing it is the owner's logged decision.

---

## 2026-12-05 — AGENT decisions by Gomathy S.; recipe updated; AGENT re-run once (`isa-20261206T070023Z`)

**Decided by:** Gomathy S. (2026-12-05)
**Recipe:** insider-signal-agent v0.1.0, status stays **DRAFT** (owner's decision), `todos_open` 0

- **TODO 10 reason confirmed** as written: an in-memory checkpointer keeps tests fast and leaves nothing on
  disk, while SQLite keeps a paused run's exact state in a local file, so the attestation gate can be
  resumed later from a new process.
- **No notes without a model** kept. The P6 mismatch logged in the entry below is resolved by changing the
  recipe, not the script: Stop Conditions now read "No model available (`--no-llm` or
  `ANTHROPIC_API_KEY` missing) → no research notes, logged (not a halt)"; the Inputs row matches.
- **G5 condition changed.** Reason: AI notes are out of scope for v1. G5 is now: the `--no-llm` graph
  completes to the attestation gate; every signal has ≥ 2 filing links; a seeded random sample of 25
  filing links resolves on sec.gov. The run without `--no-llm` is no longer part of G5.
- **Attestation file named by run id:** `logs/attestations/insider-signal-agent-<run_id>.md` (was
  `<date>`), so two runs on one day cannot share a record. `langgraph_pipeline.py` and its tests changed
  (14 tests pass; new assertions on the path in the packet and in the interrupt).
- Added `link_check.py` (G5 link sample: seed = first 16 hex digits of the packet's SHA-256; requests
  through `ingest.SecClient` at 1 request/s, logged to `data/raw/link_check/request_log.jsonl`, never
  the User-Agent value) and `tests/test_link_check.py` (6 tests). No request made yet. Suite **222, all
  pass**.
- Process note: the recipe edits were made on the owner's explicit instruction, without a separate
  plan-mode step.

**Re-run:** `python langgraph_pipeline.py --no-llm` → exit 0, run **`isa-20261206T070023Z`**, paused at the
attestation gate. Gate 10 of 10 PASS; 518 STRONG, 3,823 WATCH, 18,080 filing links, 0 notes, no return
field (all identical to the first run). Packet `reports/review_packet_isa-20261206T070023Z.md`
(SHA-256 `a9b1a1cdc88e595dd528a1e7a1d01f3e28ae800890aa3573f578abe768618afc`), naming
`logs/attestations/insider-signal-agent-isa-20261206T070023Z.md`. Run log
`logs/run_isa-20261206T070023Z.json` (`1744917a…30f26`).
- **Superseded:** run `isa-20261206T023943Z` (its packet names the attestation by date). Archived on the
  owner's decision (2026-12-06), never committed, hashes unchanged by the move:
  `reports/archive/review_packet_isa-20261206T023943Z.md`
  (`ab7da73b4f97efe62cb3da43aaeeb59ca2fba8c2b23522680e642257bd3d818b`) and
  `logs/archive/run_isa-20261206T023943Z.json`
  (`0387b4d3eba0e53917e84bcd614c4649d8ffc71b470cb73b5d719d03b7fb23b4`). `reports/archive/` and
  `logs/archive/` are gitignored.

---

## 2026-12-05 — AGENT stage built (`langgraph_pipeline.py`); run once with --no-llm; TODO 10 closed

**Requested by:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT), `todos_open` 1 → 0

**Built:** `langgraph_pipeline.py` on LangGraph 1.2.8 (pinned) with `langgraph-checkpoint-sqlite` 3.1.3
(added to `requirements.txt`), installed in the venv `~/.venvs/insider-signals` (outside the repo).
Nodes: `conformance_gate` → `cluster_score` → `research` (optional) → `review_packet` → `attestation_gate`
(LangGraph interrupt) → `report`. Append-only run log in the state (`operator.add`), also written to
`logs/run_<run_id>.json`.
- Gate re-checks G2, G3, Rule 12 and G4 by hashes and summaries plus `signals.check_prereg`; it does not
  re-run `enrich.py --check`, which recomputes returns. No return is read or shown in this stage.
- **TODO 10 closed:** in-memory checkpointer for tests, SQLite (`logs/checkpoints/agent.sqlite`,
  gitignored) for real runs. Reason (AI-drafted, awaiting the owner's confirmation): an in-memory
  checkpointer keeps tests fast and leaves nothing on disk, while SQLite keeps a paused run's exact state
  in a local file, so the attestation gate can be resumed later from a new process.
- **Recipe/script mismatch (P6), open:** with no model available the research node writes no notes;
  the recipe's Stop Conditions say notes "degrade to rule-based".
- `tests/test_langgraph_pipeline.py`: 14 tests (each gate failure stops the run with nothing written; no
  report without a complete attestation, and the gate itself refuses; report re-check; no return values
  in packet or report; `--no-llm` never runs the research node; notes labeled, one per cluster, digits
  dropped; run log append-only across the resume; SQLite resume from a new connection). Six deliberate bugs
  (gate always passes, attestation not checked, `--no-llm` ignored, digits allowed, run id not required,
  return keys not scanned) each failed them. Suite **216, all pass** (run with the venv's Python; the
  LangGraph tests skip, with a message, where LangGraph is not installed).

**Run:** `python langgraph_pipeline.py --no-llm` → exit 0, run **`isa-20261206T023943Z`**, paused at the
attestation gate. Gate: 10 of 10 checks PASS. Packet `reports/review_packet_isa-20261206T023943Z.md`
(SHA-256 `ab7da73b…3d818b`, 2.7 MB), marked "NOT ATTESTED — NOT A REPORT": 518 STRONG and 3,823 WATCH
clusters with members and 18,080 filing links (every cluster has ≥ 2); 0 model notes; no return field.
Run log `logs/run_isa-20261206T023943Z.json` (`0387b4d3…b23b4`). No report written; it needs
`logs/attestations/insider-signal-agent-2026-12-05.md` naming the run id.
- G5 not cleared: it also needs a sample of links resolved on sec.gov and a run without `--no-llm`.

---

## 2026-12-05 — Gate G4 (signals + pre-registration check): cleared by Gomathy S.

"G4 cleared by Gomathy S.: --check-prereg 28/28 pass; 50,446 eligible buys → 4,341 clusters (STRONG 518, WATCH 3,823); SKIP 23,303 buys (46.19% of eligible; 29.69% of all verified); T_strong 12; no returns read."

- **Who / when:** Gomathy S., 2026-12-05, after reading the SIGNALS counts (both runs below).
- **What was cleared:** `data/verified/clusters.json`, SHA-256
  `77aaf3c8dc05b3d9f1759ee9d549228cebf142602c7d2be36f10d0bd09d1e316` (gitignored; rebuild with
  `signals.py`), from `signals.py` `9c047d45…87ba9`, `PRE_REGISTRATION.md` `65c31795…2557c`.
- **Handoff condition:** `signals.py --check-prereg` 28 of 28 PASS immediately before logging; counts
  logged; no return read.
- Recipe frontmatter `last_gate` set to "G4, 2026-12-05, logs/RUN_LOG.md#2026-12-05" (owner's
  instruction; edit made without a plan-mode step). Lifecycle status unchanged (DRAFT; 1 open TODO).

## 2026-12-05 — SIGNALS: Rule 13 clarifications registered; formatting fix; re-run (counts identical)

**Decided by:** Gomathy S., **before any returns were viewed**.

- **Rule 13 clarifications** (`PRE_REGISTRATION.md`, dated 2026-12-05; the three interpretations of the
  first run, confirmed; no rule value changes): merging judged with the filings known on each date (a
  later bridging filing does not undo a signal); completing filing = first in accession order on the
  signal date that brings the window to 2 insiders; a cluster's Rule 11 period = its completing
  filing's `source_quarter`.
- **Skip rate** now reported both ways: over eligible buys (main) and over all verified buys.
- **Fixes:** decimals written without trailing zeros (a score was `35.0` in one cluster and `35` in
  another); `clusters.json` created with mode 644 (was 600 from `mkstemp`). 2 tests added; suite
  **202, all pass**. `clusters.json` added to `.gitignore` (SHA-256 kept here and in status.md).
- **Re-run (once):** `python signals.py` → exit 0; `--check-prereg` 28 of 28 PASS. `clusters.json`
  SHA-256 `77aaf3c8dc05b3d9f1759ee9d549228cebf142602c7d2be36f10d0bd09d1e316` (replaces `0dec88f8…f4eb6`).
  **Every count identical to the first run:** summary (all three periods), funnel, T_strong 12, and
  all 4,341 clusters field by field with numbers compared as values. Changed: number formatting, the
  new skip-rate fields, script and PRE_REGISTRATION hashes, timestamp.

| | Combined | 2023 Q2 – 2024 Q2 | 2024 Q3 – 2026 Q3 |
|---|---|---|---|
| Skip rate over eligible buys (main) | 46.19% | 43.84% | 47.74% |
| Skip rate over all verified buys | 29.69% (23,303 / 78,495) | 28.66% (8,783 / 30,647) | 30.35% (14,520 / 47,848) |

- No return read, computed or viewed.

---

## 2026-12-05 — SIGNALS built (`signals.py`, gate G4 check); run once on the study period

**Requested by:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT)

**Built:** `signals.py` (stdlib only), per `PRE_REGISTRATION.md` Rules 1–6, 10, 12 and 13.
- Reads `enriched_buys.csv` through a fixed list of 18 identity, date, role, size and flag columns;
  every price, return, window and price-status column is skipped at the reader and a read list naming
  one is refused. `clusters.json` holds no return. **No return was read, computed or viewed.**
- Halts, writing nothing, if `enriched_buys.csv` ≠ the SHA-256 in `enrich_summary.json`, if
  `fund_lookup.csv` ≠ Rule 12's SHA-256 (and its summary's), or if an eligible buy's issuer is missing
  from the fund file.
- `--check-prereg` (G4): 28 registered values parsed from `PRE_REGISTRATION.md` and compared with the
  code (Rules 3, 4, 6, 10, 12, 13); a normal run performs it first and halts on a mismatch. **28 of 28 PASS.**
- Interpretations made in code (to confirm): a later filing that bridges two insiders' owner sets
  does not undo an earlier signal (merging is judged with the filings known on each date); the
  completing filing is the first, in accession order on the signal date, after which there are 2
  insiders (all filings on that date are listed too); a cluster's Rule 11 period is the
  `source_quarter` of its completing filing.
- `tests/test_signals.py`: 32 tests (role mapping incl. FORMER, co-/interim and titles without the
  officer flag; insider merging; window edges; next anchor; label fixed at the signal date; each STRONG
  condition; eligibility; hash and missing-issuer halts; no return column read; G4 tamper tests). Six
  deliberate bugs (exclusive window, FORMER ignored, wrong next anchor, later members scored, 10b5-1
  ignored, unknown fund kept) each failed them. Suite **200, all pass**.

**Run:** `python signals.py` → exit 0. Inputs: `enriched_buys.csv` `bd5fdf25…aaafd`, `fund_lookup.csv`
`ee8262ad…ae6a7`, `PRE_REGISTRATION.md` `f45d04ab…679939`. Output `data/verified/clusters.json`, SHA-256
`0dec88f8db93bb4759bf233fa1e651c45c4ce10511a1e1160f73aeb90b8f4eb6` (9.8 MB).

| | Combined | 2023 Q2 – 2024 Q2 | 2024 Q3 – 2026 Q3 |
|---|---|---|---|
| Eligible buys | 50,446 | 20,034 | 30,412 |
| Clusters | 4,341 | 1,737 | 2,604 |
| STRONG | 518 | 160 | 358 |
| WATCH | 3,823 | 1,577 | 2,246 |
| SKIP buys | 23,303 | 8,783 | 14,520 |
| Skip rate (SKIP ÷ eligible buys) | 46.19% | 43.84% | 47.74% |

- **T_strong = 12** (nearest-rank 90th percentile of 4,341 cluster scores; computed once over the full period).
- Funnel (first rule that excludes): 78,495 verified → Rule 2 repeats 699 → Rule 1 3,032 → Rule 3 4,028 →
  Rule 4 5,630 → Rule 10 2,060 → Rule 12 fund 12,600 → **50,446 eligible**. Rule 12 unknown issuers
  excluded: **0** (0 buys).
- G4 not cleared (the owner's logged decision). Rule 14 not run.

**Process note:** `data/verified/` changed on the owner's explicit written instruction, without a
separate plan-mode step.

---

## 2026-12-05 — Decision: Rules 12–14 registered (fund exclusion; clusters, scores, labels; backtest)

**Decided by:** Gomathy S., **before any clusters, scores, labels or returns were computed or viewed**
(SIGNALS not written; per-buy returns in `enriched_buys.csv` never viewed).

- **Rule 12:** fund issuers by (a) name patterns, (b) N-CSR/N-CSRS/N-CEN/N-PORT on or after 2023-04-01,
  (c) N-54A election in force at any time in the study (the code's reading; chosen over "no later N-54C",
  which would have made 6 issuers / 24 eligible buys not funds), (d) Schedule 12. Fund and `unknown`
  issuers' buys are excluded from clustering, scoring and the backtest and stay in `data/verified/`;
  the unknown count is reported. SIGNALS joins `is_fund` on issuer CIK, pinned to `fund_lookup.csv`
  `ee8262ad…ae6a7`.
- **Rule 13:** role weights, title → role mapping (CEO / CFO by title, with or without the officer flag;
  `FORMER` titles excluded; highest role wins), size buckets, insiders merged by overlapping owner CIKs,
  window inclusive at d₀ + 30 with the next filing as anchor when no cluster forms, label fixed at the
  signal date, T_strong = nearest-rank 90th percentile of all clusters' scores (stated limitation),
  STRONG / WATCH / SKIP. **Closes recipe TODOs 7, 8 and 9** (`todos_open` 4 → 1), with the owner's
  reasons written in the recipe; the recipe's SIGNALS section now points to Rule 13 (old proposed values
  and `[TODO: DEFINE]` markers removed). Recipe edit made without a plan-mode step (owner's instruction).
- **Rule 14:** groups STRONG / WATCH / all eligible buys; primary mean 21-day abnormal return, secondary
  63-day; two-sided tests against 0; SEs clustered by entry date, entry month and issuer as
  sensitivities; Holm families = the 9 primary tests and the 9 secondary tests; combined and Rule 11
  periods; survivorship caveat with every result; frozen once any return is viewed.

**Original Schedule 12 list (11 names, 10 issuers) checked against (a)–(c) in `lookups.jsonl`:** 9 issuers
already caught by (c), none by (a) or (b): Prospect Capital (CIK 1287032), FS KKR Capital (1422183),
Hercules Capital (1280784), Ares Capital (1287750), BCP Investment / Portman Ridge Finance (1372807, one
issuer renamed), Blue Owl Capital Corp III (1807427), Blue Owl Technology Finance (1747777), Blue Owl
Technology Finance II (1889668), Redwood Enhanced Income (1870267). None of them is on Schedule 12 now,
which lists only issuers (a)–(c) cannot catch. Kept: Capital Southwest (17313), caught by no other criterion.

**Schedule 12 citation check:** `fund_lookup.py --check-schedule12`, run by Gomathy S. with the owner's
User-Agent (value not logged), 2026-12-06 01:07:59 UTC → exit 0, "Schedule 12 1 issuer(s), all citations
found": Capital Southwest's 10-K of 2025-05-20, `0000017313-25-000042`, is in its EDGAR filing list.
1 request (HTTP 200); `request_log.jsonl` 4,049 → 4,050 lines, SHA-256 `4f510797…9b30f1`.

**Also:** `tests/test_fund_lookup.py` docstring corrected ((b) starts 2023-04-01, not 2023-01-01; (c) is
an election in force during the study). Suite 168, all pass.

---

## 2026-12-05 — Fund-issuer lookup (EDGAR submissions API); outputs built

**Requested by:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT)

**Built:** `fund_lookup.py` (stdlib; same fair-access client as INGEST: `SEC_USER_AGENT` required,
1 req/s default, refusal → back off → halt; checkpoint/resume in `data/raw/fund_lookup/lookups.jsonl`)
and `tests/test_fund_lookup.py`. Suite: **168 tests, all pass**. Script SHA-256 `eb375c4d…6e09aad`.

**Fetches (as stated by the owner):**
- A first, exploratory fetch on 2026-12-05 used a generic User-Agent and 4 workers. Its output is
  not used; no file from it is in `data/raw/fund_lookup/`.
- The proper re-run, 2026-12-05 23:02 – 2026-12-06 00:10 UTC, used the owner's User-Agent (value not
  logged) at the default rate (1 req/s, one worker): **4,049 requests, all HTTP 200**; **all 4,005
  issuers looked up** (every issuer of an in-scope eligible buy under Rules 1–6 and 10), status `ok`
  for all 4,005, 0 unknown; 36 issuers needed older filing pages (4,046 pages in all).
- The request log also holds 3 Capital Southwest requests at 00:11 UTC (its submissions record and two
  10-K documents): **likely an earlier manual verification; source not recorded.**
- `lookups.jsonl` SHA-256 `1f3b83e5…af845c2` (4,005 lines); `request_log.jsonl` SHA-256
  `ca31d140…c7fedf` (4,049 lines).

**Run:** `python fund_lookup.py --finalize-only` (no requests; request log 4,049 lines before and after) → exit 0.
- `data/verified/fund_lookup.csv` SHA-256 `ee8262ad1cd94bf87c2fab0d5a83c91f7e5e777364ced55082ae366d965ae6a7`
  (4,005 rows).
- `data/verified/fund_lookup_summary.json` SHA-256 `22fbe51d00f79894a9d7b0ada061f7ddf4da5de77e8633fea78667fad93d2513`
  (rebuilt with `--finalize-only` on 2026-12-06 after the Schedule 12 check, so that `request_log_lines`
  reads 4,050; first build `2f4049c5…bb443` read 4,049. CSV unchanged, `ee8262ad…ae6a7`; no requests).
- Funds: **508 of 4,005 issuers** (not a fund 3,497; unknown 0). By criterion: (a) name 392, (b)
  registered-fund form 395, (c) BDC election 110, (d) Schedule 12 1; caught by one criterion only:
  a 2, b 62, c 53, d 1.
- In-scope eligible buys (Rules 1–6, 10): 63,046, of which **12,600 at fund issuers** (2023 Q2 – 2024 Q2:
  4,727 of 24,761; 2024 Q3 – 2026 Q3: 7,873 of 38,285). Over all verified buys: 13,713 of 78,495.
- Schedule 12 now holds 1 issuer (Capital Southwest, CIK 17313; 10-K 2025-05-20, `0000017313-25-000042`);
  citation confirmed by `--check-schedule12` (entry above).

No clusters, scores, labels or returns were computed or viewed.

**Process note:** `data/verified/` and the recipe changed on the owner's explicit written instruction,
without a separate plan-mode step.

---

## 2026-11-20 — Gate G3 (enrich + price coverage): cleared by Gomathy S.

"G3 cleared by Gomathy S.: in-scope coverage 81.96% (all-buys 78.98%); all halting checks pass, including the cache-consistency fix; Rule 9 mismatches (2,352) excluded; no_data 8,808 after one logged retry (4 symbols recovered); survivorship risk and symbol-reuse limitation recorded; Rule 11 periods: 2023 Q2 – 2024 Q2 in-scope 76.20%, 2024 Q3 – 2026 Q3 in-scope 85.66%."

- **Who / when:** Gomathy S., 2026-11-20, after reviewing `data/verified/enrich-audit.md` (post-retry).
- **What was cleared:** `data/verified/enriched_buys.csv`, 78,495 rows, SHA-256
  `bd5fdf25b9df9bd584be2d6f5b1778e03d7656297dc4337dd3cc798b071aaafd`; audit `enrich-audit.md` SHA-256
  `d507a6d5476ea8c3d5779095a3aee57a00f80ff702e65113cda4e8569c939dc3`.
- **Handoff condition (Rules 8 and 10):** priced in-scope ÷ in-scope buys ≥ 80% → 61,993 / 75,638 = 81.96%.
  `enrich.py --check` immediately before logging: 11 of 11 halting checks PASS (`unpriced_current` is the
  cache-consistency check added today).
- G3 does not change the recipe's lifecycle status (DRAFT; 4 open TODOs). No returns viewed.
- Recipe frontmatter `last_gate` set to "G3, 2026-11-20, logs/RUN_LOG.md#2026-11-20" (owner's
  instruction; it was `null` and had not recorded G1 or G2). Edit made without a plan-mode step.

## 2026-11-20 — ENRICH: new halting check `unpriced_current`; survivorship sentence updated

**Requested by:** Gomathy S.

- **Check gap closed** (found in the retry entry below): new halting check `unpriced_current` in
  `enrich.py`: every unpriced buy's `price_status` must recompute from the current price cache, so
  `--check` fails if the cache now has data for a symbol the promoted file shows as unpriced (or gives a
  different reason). 3 tests, including the ADGM/ARAY case (cached after promotion → FAIL; re-run → PASS);
  suite **147, all pass**; with the check disabled the tests fail.
- **Survivorship sentence** (status.md, recipe Risks), owner's wording: "Survivorship risk: 8,808 buys
  have no price data (8,832 before the 2026-11-20 retry), concentrated in older quarters. They likely
  include delisted companies, plus some listed securities Yahoo did not return. Missing delisted stocks
  can bias results upward. Must be reported with the backtest." Recipe edit made without a plan-mode
  step (text dictated by the owner).
- **Stale doc fixed:** `DATA_CONTRACT.md` still called Rule 10 "proposed (not registered)"; corrected.
- **Runs:** `enrich.py --offline` (0 requests; `fetch_log.jsonl` 235 lines before and after; same
  `enriched_buys.csv` `bd5fdf25…aaafd`) so the summary and audit list the new check;
  `share_types.py` re-run against the new file (input hash matches; coverage 78.98% / 81.96%);
  `--check` → all **11** checks PASS. Coverage **81.96% over in-scope buys**, **78.98% over all buys**.
- G3 not cleared. No returns viewed.

## 2026-11-20 — ENRICH: targeted retry of no_data symbols (halted by the refusal guard); symbol-reuse limitation

**Requested by:** Gomathy S., before clearing G3: retry the 808 symbols cached as `no_data` once,
gently, with the same batching and pauses; no mapping or renaming. Some look like fetch failures
rather than delistings (TCBI, LGF).

**Built:** `enrich.py --retry-no-data`: re-requests only symbols cached as `no_data` for the cached
SPY range (2023-03-24 to 2026-11-09, exclusive), same batches (40) and pauses (3 s); batches are logged
with `"mode": "retry_no_data"`; refused with `--offline` or `--refresh`. Split histories (Rule 9) are now
requested per symbol through that symbol's own price fetch date (previously one range through the latest
fetch date, which would have re-requested all 3,741 split histories after any new fetch). Offline re-run on
a scratch copy with the new split ranges: same `enriched_buys.csv` (`7868d1b3…0c04e`), 0 requests.
4 new tests (suite 141, all pass); two deliberate bugs (retry disabled; global split range) each failed them.

**Run:** `python enrich.py --retry-no-data` (yfinance 1.3.0, pandas 3.0.3, venv outside the repo),
2026-11-20 21:20–21:22 UTC → **exit 3, halted, nothing promoted**. 21 batches planned; batch 1: 1 ok of 40;
batch 2: 1 ok of 40; batch 3: 0 of 40 on both attempts (60 s back-off between), so the guard "every symbol
in a batch of 10 or more failed" treated it as a refusal. Recovered so far: **ADGM, ARAY** (cached, not
promoted). 78 symbols re-recorded as `no_data` with `fetched_at` 2026-11-20; 728 not yet re-requested
(including TCBI, LGF). Batch 3 included symbols that appear to be still listed (e.g. BYON, BLFS), so this
may be throttling rather than genuine absence (a judgment, not verified). `fetch_log.jsonl` +4 lines.
`--check` on the promoted file: all 10 checks PASS (promoted file unchanged).
- **Decided** (Gomathy S.): continue with a control symbol. Every retry batch now carries SPY as a
  known-good control (39 symbols + SPY = 40 per request; SPY's answer discarded, never cached); a batch
  halts only if SPY fails or the source refuses explicitly (401/403/429, rate limit); a batch whose other
  symbols all fail is recorded as `no_data`. Each symbol is retried once: symbols in a non-refused retry batch
  (`fetch_log.jsonl`) are skipped, so the 80 from batches 1–2 were not asked again; batch 3's 40 (refused)
  were. 3 more tests (suite 144, all pass); deliberate bugs (control failure ignored; retry-once ignored;
  control recorded into the cache) each failed them.

**Run (resumed):** `python enrich.py --retry-no-data`, 2026-11-20 21:3x–21:37 UTC → **exit 0, promoted**.
728 symbols in 19 batches, SPY control OK in all 19, 0 refusals; then split histories for the 4 recovered
symbols (range through 2026-11-21, exclusive; ok 4). Retry overall (both runs): 808 symbols requested once
each; **4 recovered: ADGM, ARAY, JOB, ROKU** (24 buys, all in scope, all priced; Rule 9 mismatches unchanged
at 2,352); 804 still `no_data`, **including TCBI and LGF** (no mapping or renaming tried).
`fetch_log.jsonl` 211 → 235 lines.
- `enriched_buys.csv` SHA-256 `bd5fdf25b9df9bd584be2d6f5b1778e03d7656297dc4337dd3cc798b071aaafd` (gitignored).
- Coverage: **81.96% over in-scope buys** (61,993 / 75,638; G3 measure) · **78.98% over all buys**
  (61,993 / 78,495). Rule 11: 2023 Q2 – 2024 Q2 76.20% / 73.62%; 2024 Q3 – 2026 Q3 85.66% / 82.41%
  (in-scope / all). `no_data` buys 8,832 → 8,808.
- `--check`: all 10 checks PASS.
- G3 not cleared. No returns viewed.
- **Gap found:** `--check` does not compare unpriced statuses with the current cache, so it still passes
  although ADGM and ARAY now have cached prices; the promoted file is stale against the cache, not wrong
  against itself.

**Known limitation added** (status.md, recipe Risks): "32 symbols are used by more than one issuer (729
buys); Rule 9 catches large price gaps but not all reuse." Counts reproduced from `enriched_buys.csv`
(`symbol_used` with more than one `issuer_cik`: 32 symbols, 729 buys). Recipe edit made without a
plan-mode step (text dictated by the owner).

## 2026-11-13 — Decision: Rules 10 and 11 registered; Rule 8 denominator amended; ENRICH re-run offline

**Decided by:** Gomathy S., **before any returns were viewed** (per-buy returns existed in
`enriched_buys.csv` `fa146273…5bde`; none viewed, summarized or reported).

- **Fix first:** `CONVERTIBLE` titles → out (new reason `convertible`; convertibles are usually
  preferred). 1 buy moved out; in scope 75,639 → **75,638**. Tests added.
- **Rule 10** (instrument type, `share_types.py` SHA-256 `551a5ca6…31de44`): in-scope reasons common,
  ordinary, beneficial_interest, lp_common_units, depositary_common, share_equivalent_named;
  everything else out, kept in `data/verified/` with its reason, excluded from clustering, scoring
  and coverage. **Rule 8 is measured over in-scope buys** (logged under Amendments).
  Registered text: "Both coverage figures (over all buys and over in-scope buys) were seen before
  this denominator was chosen. Every report must show both."
- **Rule 11:** results for 2023 Q2 – 2024 Q2 reported separately from 2024 Q3 – 2026 Q3, and combined.

**Built:** `enrich.py`: `rule10_scope` / `rule10_reason` on every row; new halting check
`rule10_scope`; `coverage` gates on priced in-scope ÷ in-scope; audit and summary show both figures
(plus the pre-Rule 10 measure, any priced ÷ all buys = 80.09%, labelled) by quarter and by Rule 11
period, and Rule 10 counts by reason. Test fixture `vrow` now defaults `security_title` to "Common
Stock" (blank would be out of scope). 6 new enrich tests; suite **137, all pass**. Two deliberate bugs
(gating on all buys; scope check disabled) each failed the tests.

**Run:** `python enrich.py --offline` → exit 0; `fetch_log.jsonl` 211 lines before and after;
price and split manifests unchanged (no requests). `--check`: all 10 checks PASS.
- `enriched_buys.csv` SHA-256 `7868d1b32dfad10cf190e1be2049a3314d693e4196df7c7dbd02d2107470c04e`
  (replaces `fa146273…`; gitignored).
- Coverage: **81.93% over in-scope** (61,969 / 75,638; G3 measure) · **78.95% over all buys**
  (61,969 / 78,495). Rule 11 periods, in-scope / all: 2023 Q2 – 2024 Q2 76.15% / 73.57%;
  2024 Q3 – 2026 Q3 85.64% / 82.39%. Per-quarter figures match `share_types.py` exactly.
- No return statistics computed or viewed.

**Also changed:** recipe (G3 denominator, Rules 10–11), DATA_CONTRACT (new columns, G3 row), status.
**Process note:** recipe and `data/verified/` changed on the owner's explicit written instruction,
without a separate plan-mode step. **G3 not cleared.**

---

## 2026-11-13 — Rule 10 scope decisions (calls 1–5); `share_types.py` updated and re-run (not registered)

**Decided by:** Gomathy S. (1) depositary with unstated underlying: out. (2) units that are not LP
common units: out. (3) SUBORDINATE VOTING SHARES, REGISTERED SHARES and titles ending in STOCK: **in**
(new reason `share_equivalent_named`); fund share classes (Class I, Z, Advisor, A1/A2/A3 …): out.
(4) titles naming only a company: out (`unclassifiable`). (5) ADS / ADR without a stated underlying
count as common: accepted.

**Changed:** `share_types.py` (new in-scope rule after `common`); tests updated (suite 131, all pass).
Applied as written: `CONVERTIBLE STOCK` (1 buy) ends in STOCK → in; `CLASS B STOCK, $0.01 PAR VALUE`
(1) does not → out.

**Run:** same input (SHA-256 `fa146273…5bde`) → in scope **75,639** (+181), out 2,856. Coverage over
all buys **78.95%** (61,969 / 78,495); over in-scope **81.93%** (61,969 / 75,639). 2023 Q2 – 2024 Q2
below 80% on both measures. No return, entry or exit column read.

**Not done:** Rule 10 not registered; denominator not chosen; G3 not cleared; nothing committed.

---

## 2026-11-12 — Rule 10 revised on instrument type; `share_types.py` built and run (not registered)

**Decided by:** Gomathy S. (scope by instrument type, not by coverage). **Recipe:** insider-signal-agent v0.1.0 (DRAFT)

**Scope:** in: common stock, ordinary shares, LP common units, depositary / ADR shares representing
common or ordinary shares, shares of beneficial interest. Out: preferred (incl. depositary for
preferred), notes, debentures, bonds, warrants, rights, options, foreign-exchange suffix (e.g.
`(2330.TW)`), unclassifiable titles. Three out-reasons are the **AI's reading** of "unclassifiable",
for the owner to decide: `depositary_underlying_unstated` (82), `units_not_lp_common` (315),
`share_class_not_named_common` (601).

**Built:** `share_types.py` (stdlib; first-match rules, word boundaries, a fixed list of COMMON
misspellings; halts if the input hash ≠ `enrich_summary.json`; reads only `security_title`,
`source_quarter`, `price_status`, `filing_price_check`). `tests/test_share_types.py`: 12 tests, 66
titles covering every reason, plus UNITED/UNITS, CYANOTECH/NOTE, BONDBLOXX/BOND, depositary for
preferred, misspellings. Suite 131, all pass. Four deliberate bugs (no boundary on UNITS, no boundary
on NOTE, depositary-for-preferred disabled, suffix rule after common) each failed the tests.
Supersedes the scratchpad classifier in the entry below.

**Run:** `python share_types.py` on `enriched_buys.csv` SHA-256 `fa146273…5bde` → in scope **75,458**,
out 3,037. Outputs `data/raw/share_types/share_types_summary.json`, `share_types-audit.md`.
- Coverage: current 80.09% (62,868 / 78,495); **Rule 10 over all buys 78.79%** (61,848 / 78,495);
  **over in-scope buys 81.96%** (61,848 / 75,458). By quarter, over in-scope: 73.71% (2023 Q2) to
  90.27% (2026 Q2); 2023 Q2 – 2024 Q2 below 80% on both measures.
- All 212 `foreign_exchange_suffix` buys are Rule 9 mismatches (211 are `COMMON SHARES (2330.TW)`).
- No return, entry or exit column was read.

**Requirement set by the owner:** when Rule 10 is registered, the entry must state that both coverage
figures were seen before the denominator was chosen, and every future report must show both
(recorded in `PRE_REGISTRATION.md` → Not yet registered).

**Not done:** Rule 10 not registered or applied; G3 not cleared.

---

## 2026-11-12 — Survivorship risk recorded; share-type counts (no returns viewed); Rule 10 proposed, not registered

**Requested by:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT)

**Survivorship risk** added to `status.md` and a new `## Risks` section of the recipe, in the owner's
words. `no_data` by quarter: 1,800 / 7,964 (2023 Q2) falling to 64 / 5,115 (2026 Q3); total 8,832.

**Share-type counts:** an ad-hoc classifier (session scratchpad `share_types.py`, not committed) read
only `security_title`, `source_quarter`, `price_status`, `filing_price_check` from
`enriched_buys.csv` (SHA-256 `fa146273…5bde`). No return, entry or exit column was read. First match
wins: warrants, notes, depositary/ADR, preferred, units, rights/options (→ other), foreign/ordinary,
common, other.

| Category | Buys | Priced | Rule 9 mismatch |
|---|---|---|---|
| common | 72,537 | 59,500 | 1,308 |
| foreign / ordinary | 1,716 | 1,077 | 352 |
| other | 1,568 | 892 | 98 |
| units | 1,236 | 990 | 3 |
| preferred | 886 | 117 | 482 |
| depositary / ADR | 529 | 291 | 88 |
| notes | 22 | 1 | 21 |
| warrants | 1 | 0 | 0 |
| **total** | **78,495** | **62,868** | **2,352** |

Totals match `enrich_summary.json`. Under a common-only rule (proposed Rule 10, strict match),
coverage would be 59,500 / 78,495 = **75.80%** over all buys and 59,500 / 72,537 = **82.03%** over
common buys. **Rule 10 is not registered or applied**; the decision is the owner's.

**Process note:** recipe edited on the owner's explicit written instruction (exact text supplied),
without a separate plan-mode step. **G3 not cleared.**

---

## 2026-11-09 — Rule 9 (filed price vs market) registered, built and run; coverage 80.09%

**Decided by:** Gomathy S. (Rule 9 registered in `PRE_REGISTRATION.md`, dated 2026-11-09, before any
returns were viewed; the first ENRICH run had computed per-buy returns, none viewed or summarized).

**Rule 9:** a buy whose filed price differs by more than 25% from the stock's unadjusted close on
`TRANS_DATE` (or the last bar before it), splits undone, gets `price_status = price_mismatch_vs_filing`
and no prices or returns. **Built:** `enrich.py` (split cache, `filing_price_check` halting check,
audit section); 9 new tests (suite 119, all pass; three deliberate Rule 9 bugs each failed them).

**Run:** `python enrich.py` with the price cache → 0 price requests; split histories for the 3,741
symbols with a priced buy, 94 batches of 40, 3 s apart, 2026-11-09 23:58 – 2026-11-10 00:10 UTC,
**0 refusals**. Exit 0; `--check` all PASS; a second run made no requests and gave the same file.
- `enriched_buys.csv` SHA-256 `fa14627333ac754a7f904e3417e5475241d7523659d46d6385779a7c65295bde`
  (replaces `657b98cd…`, gitignored).
- **Coverage 80.09%** (62,868 of 78,495; minimum 80%; thresholds unchanged). By quarter 71.58%
  (2023 Q2) to 87.48% (2025 Q4); 2023 Q2 – 2024 Q4 each below 80%.
- Rule 9: 65,220 checked → ok 61,688, **mismatch 2,352**, not checkable 1,180 (no bar on or before
  the trade date; stay priced). Split adjustment applied to 6,484 checked buys (93.4% of them match
  vs 96.7% without a split, consistent with Yahoo's Close being split-adjusted).
- Mismatches: 535 issuers; largest TSM 211 (2026 Q2–Q3), AMH 79, GAM 72, ACR 51; 1,897 carry no
  PARSE flag; 2,289 use a same-day bar.
- Windows: 21d closed 62,864, series_ends_before_exit 4, not yet closed 0; 63d closed 59,754,
  **not yet closed 3,114**. No return statistics were computed or reported.
- File sizes: `prices_manifest.json` 1.55 MB, `fetch_log.jsonl` 0.10 MB, `splits_manifest.json`
  0.84 MB, all under 5 MB, so committed.

**Open:** G3 not cleared.

---

## 2026-11-09 — ENRICH built and run on the study period; 78,495 rows promoted (G3 not cleared)

**Fellow:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT)

**Built:** `enrich.py` (Rules 7–8) and `tests/test_enrich.py` (17 tests, no network; suite 110, all
pass). Three deliberate bugs (entry on the filing day, exit one day early, no whole-batch refusal
check) each made the tests fail.

**Run:** `python enrich.py` (yfinance 1.3.0, pandas 3.0.3, in a virtual environment outside the
repo) → exit 0. 4,641 symbols (4,640 from the buys + SPY) in 117 batches of 40, threads off, 3 s
apart, 2026-11-09 23:18–23:39 UTC; **0 refusals**. Range 2023-03-24 to 2026-11-09 (exclusive); last
SPY bar 2026-11-06. Cache: 3,833 symbols with data, 808 without. Then `--offline` (0 requests, same
`enriched_buys.csv`) and `--check` → all checks PASS.
- `enriched_buys.csv` SHA-256 `657b98cd80721c0ae5ab5cd2e1bff7a6a44b67bb5e6ff2fac86ea342c95f9448` (gitignored).
- **Coverage 83.09%** (65,220 of 78,495 buys priced; minimum 80%). By quarter from 73.87% (2023 Q2)
  rising to 92.53% (2026 Q2); 2023 Q2 – 2024 Q1 are each below 80%.
- price_status: priced 65,220 · no_data 8,832 · placeholder_symbol 2,945 · series_starts_after_entry
  1,014 · unparseable_symbol 298 · multiple_symbols 175 · no_bar_on_entry_date 11.
- Windows: 21d closed 65,216, series_ends_before_exit 4, not yet closed 0. 63d closed 61,860,
  **not yet closed 3,360** (all 2026 Q3).
- No return statistics were computed or reported.

**Findings for the owner:**
- `no_data` has two kinds: 562 symbols Yahoo does not know ("no timezone found") and 246 it knows
  but returned no bars for ("no price data found"), including symbols of companies expected to be
  listed (TCBI, KFS). A re-request of TCBI and KFS outside the script (one request, same answer)
  showed it is not transient. Not overridden.
- 32 symbols are filed by more than one issuer CIK (729 buys); the symbol is not checked against the issuer.
- Requests outside `fetch_log.jsonl`: the format probe disclosed in the Rules 7–8 entry, and the
  TCBI/KFS re-request above.

**Open:** G3 is not cleared until the owner logs it.

---

## 2026-11-09 — Decision: Rules 7–8 (return windows, G3 coverage); TODOs 4 and 5 closed

**Decided by:** Gomathy S., before any prices for the study's buys were fetched and before any
returns were computed.

- **Rule 7:** primary return window 21 trading days; one secondary window of 63 trading days.
- **Rule 8:** minimum price coverage for G3 is 80% of verified buys.
- Registered in `PRE_REGISTRATION.md` (dated 2026-11-09). Recipe TODOs 4 and 5 closed;
  `todos_open` 6 → 4.
- **Disclosed:** before this entry was written, one yfinance format probe was made (SPY, AAPL and a
  made-up symbol, 2026-10-01 to 2026-10-07). No study buy was priced and no return was computed.
- Process note: the recipe was edited on the owner's explicit written instruction (CLAUDE.md asks
  for plan mode before edits under `recipes/`).

---

## 2026-11-05 — Decision: Rule 2b; TODO 3 closed; 2023 Q1 parse outputs kept out of git

**Decided by:** Gomathy S.

- **Rule 2b** registered in `PRE_REGISTRATION.md` (dated 2026-11-05, before any prices, returns,
  clusters or scores were computed): "A 4/A whose original is not found in the study period, or
  that has no DATE_OF_ORIG_SUB, is its own event at its own filing date, flagged amendment_match =
  none_in_study or no_date_of_orig_sub." This is what `conformance.py` already does; no code or
  count changes (168 `none_in_study`, 0 `no_date_of_orig_sub` in the study period).
- **TODO 3 closed** (4/A → original accession matching) by Rules 2, 2a and 2b. Recipe
  `todos_open` 7 → 6.
- **2023 Q1 parse outputs** (`data/raw/parsed/2023q1_*`, produced before `trans_date_after_filing`
  existed; 2023 Q1 is outside the study) added to `.gitignore`: kept on disk, not committed.

---

## 2026-11-05 — Gate decision: G2 cleared (study period)

G2 cleared by Gomathy S. for the study period 2023 Q2 – 2026 Q3 after reviewing the conformance audit: 98 of 98 halting checks pass; 78,495 buys promoted (SHA-256 a7ec5529…db75b16); spot-check 25/25 consistent (15 exact, 10 rounding only, 0 other).

---

## 2026-11-04 — PARSE and GIGO on the study period (2023 Q2 – 2026 Q3); 78,495 buys promoted

**Fellow:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT)

**PARSE:** `python parse.py --quarters 2023q2:2026q3` → 78,495 qualifying buys. `trans_date_after_filing`
excluded 11 buys (2023q2 1, 2023q3 1, 2024q1 3, 2024q2 2, 2024q4 1, 2025q2 3): exactly the 11 that
halted the earlier dry run.

**GIGO:** `python conformance.py --quarters 2023q2:2026q3`, User-Agent set (value not logged) → exit 0.
- All 7 halting checks PASS in all 14 quarters (98 of 98). 78,495 buys promoted;
  `insider_buys.csv` SHA-256 `a7ec55298bf886c0090f7c5fc4e93bfb18faeabc5d4c407db8d77abefdb75b16` (44.6 MB, gitignored).
- Spot-check (seed 16486067862572434945, a new sample over 14 quarters): 25 requests, all HTTP 200,
  spaced ≥ 1.0 s, all on the issuer-CIK path. **15 exact, 10 rounding only, 0 other mismatches.**
- Amendments: 1,743 buys on 1,033 4/A filings. Original: unique 849, resolved by Rule 2a 9,
  multiple 7 (own events), none in study 168 (72 with an original date before 2023 Q2; 96 inside
  the study period but not matched on issuer, owner set and date). 135 links to an earlier quarter.
  699 repeat buys (128 across quarters).
- Eligible for clustering (counts only): 78,495 → Rule 2 −699 → Rule 1 −3,032, Rule 3 −4,028,
  Rule 4 −5,630 → **65,106** at 4,146 issuers, from 38,320 filings (Rule 5). Cannot be STRONG
  (Rules 1, 6): 4,404 plan, 0 unknown.

**Open:** TODO 3, for the 168 4/As with no original found. G2 was cleared on 2026 Q3; the owner has
not logged a G2 decision for the study-period promotion.

---

## 2026-11-04 — Gate decision: G1 cleared

G1 cleared by Gomathy S. for 2023 Q1 – 2026 Q3: 15 requests, all HTTP 200, at 1 request/second, SHA-256 recorded for every quarter.

Note (from `data/raw/form345/request_log.jsonl`): the 15 requests are the 2026-11-04 batch
(data-set page + 14 ZIPs). 2026 Q3 was fetched on 2026-11-03 with 2 more requests, also HTTP 200,
so the log holds 17 requests for the 15 quarters. `ingest.py --verify` on 2023q1:2026q3 → PASS.

---

## 2026-11-04 — Decisions: dates rule, study period, Rules 2a and 6, file size, rounding

**Decided by:** Gomathy S., before any returns were computed.

- **Dates:** PARSE excludes a buy whose trade date is after its filing date, under the new counted
  reason `trans_date_after_filing` (last in the reason order). GIGO's independent filter applies
  the same rule. Tests added.
- **Study period:** 2023 Q2 – 2026 Q3 (14 quarters), changed from 2023 Q1 – 2026 Q3 because
  `AFF10B5ONE` is blank on most 2023 Q1 filings. The 2023 Q1 download stays on disk, outside the study.
- **`PRE_REGISTRATION.md`:** Rule 2a (several candidate originals: link only if exactly one holds an
  identical buy; otherwise its own event, `amendment_match = multiple`) and Rule 6 (`unknown`
  10b5-1 is treated like plan: may cluster, cannot be STRONG). Implemented in `conformance.py`.
- **TODO 3 stays open:** Rule 2a covers the several-candidates case, but not a 4/A whose original
  is not found (`none_in_study`) or one with no `DATE_OF_ORIG_SUB`.
- **File size:** `data/verified/insider_buys.csv` is gitignored and removed from the index (the
  file stays on disk); its SHA-256 is recorded in `conformance_summary.json` and `status.md`.
- **Rounding:** settled for sub-$1 buys by Rule 4; at $1.00 and above the 2-decimal rounding changes
  price by at most 0.5%, accepted as negligible.

---

## 2026-11-04 — Full study period ingested and parsed; GIGO halted on dates (15 quarters)

**Fellow:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT)

**INGEST:** `python ingest.py --quarters 2023q1:2026q2 --rate 1`, User-Agent set (value not logged).
15 requests (data-set page + 14 ZIPs), all HTTP 200. `--verify` on 2023q1:2026q3 → PASS
(15 quarters). G1 is not cleared until the owner logs it.

**PARSE:** all 15 quarters; 84,580 qualifying buys. Findings: 2023 Q1 has 4,934 buys with
`is_10b5_1 = unknown` (`AFF10B5ONE` blank on all Jan–Feb and most Mar 2023 filings); Rule 1 does
not yet say how unknown is treated. 2023 Q3/Q4 and 2024 Q1 each lose 430–1,030 code P rows to
`price = 0.0`, mostly one or two issuers (FOMO Worldwide; Himalaya Technologies), consistent with
the data set rounding sub-half-cent prices to 0.00.

**Built:** cross-quarter 4/A matching in `conformance.py` (`match_amendments`, for Rule 2) and Rule 1–5
eligibility counts (`prereg_counts`). New verified columns: `amendment_match`, `amends_accession`,
`repeats_original_buy`. 5 new tests; suite 88, all pass.

**GIGO:** `python conformance.py --quarters 2023q1:2026q3` (offline dry run into a scratch folder)
→ **HALT, exit 1**: the `dates` check fails for 11 buys in 6 quarters (TRANS_DATE after FILING_DATE,
e.g. trade 2027-07-27 filed 2023-07-28). All other checks pass in all 15 quarters. Nothing
promoted; `data/verified/` still holds the 2026 Q3-only promotion. Spot-check not run.

**Diagnostic (in memory, not promoted; counts only):** amendments 1,962 buys on 1,135 4/A filings;
original unique 916, none in study 203, **multiple 16**; 142 links to an earlier quarter; 724 repeat
buys (130 across quarters). Eligible under Rules 1–5: 70,090 of 84,580 (includes the 11 date-failing buys).

**Blocker for the owner:** how to treat buys dated after their filing (exclude in PARSE with a new
reason, or keep halting). Also: Rule 6 was referenced but is not registered.

---

## 2026-11-04 — Gate decision: G2 cleared

G2 cleared by Gomathy S. after reviewing the conformance audit: all 7 halting checks pass; 5,115 buys promoted; spot-check 25/25 consistent (15 exact, 10 rounding only). Confirmation re-run at 18:08Z: same CSV hash, 0 new SEC requests (deterministic).

---

## 2026-11-04 — Decision: Rules 2–5 pre-registered; TODO 6 closed; TODO 3 updated

**Decided by:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT), todos_open 8 → 7

**Registered in `PRE_REGISTRATION.md` (2026-11-04), before any returns were computed.** They apply
to cluster detection and scoring only; every row stays in `data/verified/` with its flags:
Rule 2 (a 4/A buy repeating its original's buy counts once, at the original's filing date);
Rule 3 (more than 30 calendar days from trade to filing → excluded); Rule 4 (price below $1.00
→ excluded); Rule 5 (all owners on one filing = one insider).

**TODO changes:** 6 (joint filings) closed by Rule 5. 3 (4/A matching, DEV) stays open and now
references Rule 2. New open item, not counted: identify fund and trust issuers (e.g. via SIC codes)
and decide whether to exclude them; not implemented.

**Count (2026 Q3, from `data/verified/insider_buys.csv` SHA-256 `dead8bee…26e07`; a count, not an
outcome):** 5,115 buys → 42 repeated 4/A buys collapse into their originals (Rule 2) → 5,073 →
excluded, first rule that applies: Rule 1 334, Rule 3 196, Rule 4 491 → **4,052 eligible for
clustering**, at 913 issuers. Each rule alone on 5,115: Rule 1 336, Rule 3 215, Rule 4 588.
Rule 5 changes how insiders are counted, not the number of eligible buys.

**Interpretations to confirm (AI-drafted, in `PRE_REGISTRATION.md`):** Rule 2 is applied first and
Rules 1/3/4 are judged on the original's row; "same owner" = same set of owner CIKs; Rule 3 keeps
exactly 30 days; Rule 4 uses the data set's rounded price. The reason sentence for TODO 6 in the
recipe is also AI-drafted.

**Process note:** recipe edited on the owner's written instruction, without a separate plan-mode step.

---

## 2026-11-04 — GIGO built; run on 2026 Q3; 5,115 buys promoted to data/verified/

**Fellow:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT)

**Built:** `conformance.py` (stdlib only). Halting checks: hash, required columns, keys, dates,
codes, buy-filter purity (independent re-derivation from raw), identity. Promotion via a staging
folder only when all pass; on failure the audit goes to `data/raw/conformance/` and
`data/verified/` is unchanged. Spot-check of N = 25 seeded random buys against their EDGAR
filings. `ingest.SecClient.get` gained `allow_404`.
`tests/test_conformance.py`: 24 tests, including 7 that each break one halting check and prove
`data/verified/` keeps its bytes. A mutation run (failure branch disabled) made those 7 fail.
Suite: 83 tests, all pass.

**Run (real data):** `python conformance.py --quarters 2026q3`, User-Agent set (value not logged).
- All 7 halting checks PASS. 5,115 buys promoted → `data/verified/insider_buys.csv`,
  SHA-256 `dead8bee1a423dd97028b8e643b3e1ad24185c138cc7f3cad2410b1c86026e07`.
- Spot-check (seed 14553824015086086844): 23 requests (2 accessions sampled twice), all HTTP 200,
  spaced ≥ 1.0 s; all 25 resolved on the issuer-CIK path. **15 exact matches, 10 rounding only,
  0 other mismatches.** The data set rounds shares and price to 2 decimals (e.g. filed `0.006`
  → `0.01`). A re-run after adding the rounding classification used the cache: 0 requests.
- Rule 1 counts: 336 buys kept but excluded from clustering (private 135, ESPP/DRIP 201, both 0);
  136 plan buys may cluster but cannot be STRONG; 0 unknown; 4,779 cluster-eligible.
- Amendments: 144 buys on 92 Form 4/A filings; original found in quarter for 65 filings (unique),
  none for 27; **42 amendment buys repeat a buy on their original** (possible double count).
- Symbols: `NONE` 165 buys (41 issuers), `N/A` 45 (21), `NA` 3 (1).
- Lag (calendar days): median 2, p90 6, p99 342, max 7,308. 791 buys filed > 2 business days
  after the trade (no holiday calendar), none marked `L`; `TRANS_TIMELINESS`: blank 5,095, `E` 20.
- Joint filings: 686 buys from 231 filings.
- Not promoted, reported: 2 Form 4 rows with TRANS_DATE after FILING_DATE (codes S, J); 4 blank codes.

**Gate:** G2 is **not cleared**. Clearing it is the owner's logged decision after reading
`data/verified/conformance-audit.md`; G1 also still requires the full study period.

**Open for the owner:** (1) rounding: use filing values for low-priced buys, exclude them, or
accept; (2) the 42 repeated amendment buys (TODO 3); (3) Rule 1's `unknown` 10b5-1 case;
(4) confirm the AI-drafted reasons for closing TODOs 1 and 2.

**Process note:** recipe and `data/verified/` changed on the owner's written instruction
without a separate plan-mode step (see the entry below).

---

## 2026-11-04 — Decision: flagged-buy rule pre-registered; TODOs 1 and 2 closed

**Decided by:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT), todos_open 10 → 8

**Rule (registered in `PRE_REGISTRATION.md`, Rule 1, dated 2026-11-04):** buys flagged
`espp_or_drip_flag` or `private_purchase_flag` stay in `data/verified/` with their flags but are
excluded from cluster detection and scoring. 10b5-1 plan buys may join clusters but cannot score
STRONG. Flag definitions are those in `parse.py` at `86c002c`.

**Recorded before any results:** no prices, returns, clusters or scores exist; `conformance.py`
had not been run. This entry and `PRE_REGISTRATION.md` were committed before the first GIGO run.

**TODO closures:** 1 (private-purchase rule) → the rule above. 2 (spot-check N) → 25, as
instructed for the G2 spot-check. The one-sentence reasons in the recipe were drafted by the AI
and await the owner's confirmation.

**Still open:** treatment of `is_10b5_1 = unknown` for STRONG (0 such buys in 2026 Q3).

**Process note:** CLAUDE.md asks for plan mode before edits under `recipes/` and
`data/verified/`. These edits were made directly on the owner's explicit written instruction,
which set out the change; no separate plan-mode step was used.

---

## 2026-11-03 — PARSE built; run on local 2026 Q3

**Fellow:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT)

**Built:** `parse.py` (stdlib only): provenance check against manifest.json; headers read from
each file (missing required column → halt; AFF10B5ONE optional); SUBMISSION ⋈ NONDERIV_TRANS
with all REPORTINGOWNERs attached (joint filings stay one row); Form 4 / 4-A only; one class per
row; buy filter; AFF10B5ONE and RPTOWNER_RELATIONSHIP normalization; provisional footnote flags.
`tests/test_parse.py`: 24 tests on a synthetic fixture with real headers. Suite: 57 tests, all pass.

**Run (real data, no network):** `python parse.py --quarters 2026q3`, ZIP SHA-256 `a4e6a681…92c90f3`.
- Funnel: 59,885 non-derivative rows → 59,834 Form 4/4-A → 5,183 code P → **5,115 qualifying buys**.
- Independent recount from the raw TSVs (separate script) gave the same numbers.
- Excluded: 54,719. Largest reasons: sale 25,430; grant 9,791; option exercise (M) 7,433; tax withholding (F) 6,801. Code P rows failing the filter: 68 (price 53, shares 8, not acquired 6, equity swap 1).
- Qualifying buys by 10b5-1: plan 136, no plan 4,979, unknown 0.
- Flags (not excluded): likely private / issuer 135; ESPP / DRIP 201; joint filing 686.
- Context: 225 Form 4 code P rows are in the derivative table (excluded by design).

**Design change during the run:** flags first read footnotes from every column. The samples showed
holdings notes ("includes shares acquired through the DRIP") flagging purchases that weren't
DRIP. Flags now read only footnotes on the transaction's own fields. That removed 107 ESPP/DRIP
flags and 5 private flags. The 10b5-1 mention check still reads every footnote.

**Outputs:** `data/raw/parsed/2026q3_parse_summary.json`, `2026q3_parse-audit.md` (committed);
`2026q3_form4_transactions.csv` (gitignored, rebuildable).

**Open:** the private-purchase rule is still [TODO: DEFINE], and should cover ESPP/DRIP too. Nothing has entered data/verified/; that is G2.

---

## 2026-11-03 — INGEST built; live run on 2026 Q3

**Fellow:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT)

**Built:** `ingest.py` (stdlib only): SEC_USER_AGENT required (name + email), 1 req/s
default, rates >= 10/s refused, ZIP URLs read from SEC's data-set page, manifest with
SHA-256, request log, checkpoint/resume via `.part` + hash, backoff then halt on 403/429/5xx,
safe extraction. `tests/test_ingest.py`: 33 unittest tests, no network. All pass.

**Live run (real data):** `python ingest.py --quarters 2026q3`, User-Agent set (value not logged).
- 2 requests to SEC (data-set page, ZIP), both HTTP 200, started 1.005 s apart.
- `2026q3_form345.zip`: 8,660,776 bytes, SHA-256 `a4e6a681cfcfa43a3d9e4ca9cfec1fd26a59d0a01eac7e9f7b5a0122092c90f3`.
- Extracted 8 TSVs + SEC's metadata JSON and readme HTM.
- Re-run: skipped (hash matched), 0 requests.

**G1 check:** `python ingest.py --quarters 2026q3 --verify` → PASS. G1 itself is not
cleared; that requires the full study period and the owner's logged decision.

**Resolved [verify] items (from the 2026 Q3 file, read locally):**
- `AFF10B5ONE` exists in SUBMISSION; values `0` (22,834), `false` (6,314), `1` (3,798),
  `true` (1,237), blank (3,969). PARSE must normalize them; blank = unknown.
- `RPTOWNER_RELATIONSHIP` is comma-separated and mixed case (e.g. `Director,Officer`), not the
  readme's uppercase.
- The file header says `FORM3_HOLDINGS_REPORTED`; the readme says `FORM3_HOLDING_REPORTED`.

**Raw counts (before any filter):** NONDERIV_TRANS 59,885 records, of which 5,184 have `TRANS_CODE = P`.

**Changed:** recipe (manifest field `user_agent` → `user_agent_set`, AFF10B5ONE note),
DATA_CONTRACT (resolved [verify] items, extracted file list), fixture rebuilt from real headers.

---

## 2026-11-03 — TODO closure batch: study period, G6 reviewer

**Fellow:** Gomathy S. · **Decided by:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT)

- [TODO: DEFINE] Study period → **2023 Q1 – 2026 Q3**. Reason: SEC's 10b5-1 flag (`AFF10B5ONE`) exists for 2023+ data.
- [TODO: APPROVE] G6 reviewer → **Gomathy S. (self-attestation during development; external review pending)**.
  Attestations and reports must state they are self-attested until an external reviewer is named.

**Result:** `todos_open` 12 → 10.

---

## 2026-11-03 — Module scaffold (spec only)

**Fellow:** Gomathy S.
**Recipe:** insider-signal-agent v0.1.0 (DRAFT)

**Built:** README, _MANIFEST, DATA_CONTRACT, status, requirements, recipe, empty `tests/`.
**Checked:** SEC's Insider Transactions Data Sets page and readme PDF (coverage, tables,
fields, Trans Code List) and SEC's "Accessing EDGAR Data" fair-access rules, on 2026-11-03.
**Runs against real data:** none.
**Open:** 12 recipe TODOs at scaffold time; 2 `[verify]` items (AFF10B5ONE column, RPTOWNER_RELATIONSHIP format).
