# status.md — Insider Signal Intelligence module

_Snapshot updated at the end of each working session. See `logs/RUN_LOG.md` for full history._

**Last updated:** 2026-12-09
**Fellow:** Gomathy S.
**Module:** `insider-signals/`, which contributes the `insider-signal-agent` recipe.

---

## Recipe lifecycle state

| Recipe | State | Evidence |
|--------|-------|----------|
| `insider-signal-agent` | **DRAFT** | 0 open TODOs (TODOs 7–9 closed 2026-12-05 by Rule 13; TODO 10 closed 2026-12-05, reason confirmed by Gomathy S.); INGEST, PARSE, GIGO, ENRICH, SIGNALS, AGENT (to the attestation gate) run on the study period (2023 Q2 – 2026 Q3); signal report written for run `isa-20261206T070023Z`; last gate G6 (cleared 2026-12-07, self-attestation) |

**Last gate:** G6 (attestation), cleared by Gomathy S. on 2026-12-07: self-attestation for run `isa-20261206T070023Z` (external review pending), record `logs/attestations/insider-signal-agent-isa-20261206T070023Z.md` (`7411d1bb…44b7d`); Xerox C02794 checked in full by hand (4 filings, score 14 recomputed); a resume with no record was refused as expected; price-exposure deviation (one buy's prices printed, no return computed) disclosed. Report `reports/signal_report_isa-20261206T070023Z.md` (`5e83c73a…b6354c`), no returns (`logs/RUN_LOG.md#2026-12-07`). Earlier: G5 (agent + review packet), cleared by Gomathy S. on 2026-12-06: `--no-llm` run `isa-20261206T070023Z` completed to the attestation gate; every cluster has ≥ 2 filing links; 25 of 25 sampled links resolve on sec.gov (`link_check.py`, seed `12227732368492747101`) (`logs/RUN_LOG.md#2026-12-06`). Earlier: G4 (signals + pre-registration check), cleared by Gomathy S. on 2026-12-05: `--check-prereg` 28/28 pass; 50,446 eligible buys → 4,341 clusters (STRONG 518, WATCH 3,823); SKIP 23,303 buys (46.19% of eligible; 29.69% of all verified); T_strong 12; no returns read; `clusters.json` SHA-256 `77aaf3c8…e1d316` (`logs/RUN_LOG.md#2026-12-05`). Earlier: G3 (enrich + price coverage), cleared by Gomathy S. on 2026-11-20: in-scope coverage 81.96% (61,993 / 75,638; all-buys 78.98%); 11 of 11 halting checks pass; `enriched_buys.csv` SHA-256 `bd5fdf25…aaafd` (`logs/RUN_LOG.md#2026-11-20`). Earlier: G2 cleared 2026-11-05 for the study period 2023 Q2 – 2026 Q3 (98 of 98 halting checks; 78,495 buys, `a7ec5529…db75b16`; spot-check 25/25); G2 cleared 2026-11-04 for 2026 Q3; G1 cleared 2026-11-04 for 2023 Q1 – 2026 Q3.

Lifecycle: `DRAFT → SPECIFIED → RUNNABLE-SAMPLE → RUNNABLE-LIVE → VERIFIED`

## Current dataset

- Source: SEC Insider Transactions Data Sets, study period **2023 Q2 – 2026 Q3** (14 quarters; changed 2026-11-04 from 2023 Q1 – 2026 Q3). 2023 Q1 is downloaded and kept on disk but is not in the study.
- Downloaded: **2023 Q1 – 2026 Q3** (15 quarters, G1 cleared 2026-11-04). Raw files are gitignored; `manifest.json` and `request_log.jsonl` are committed.
- Verified (2026-11-04, 14 study quarters): `data/verified/insider_buys.csv`, **78,495 buys**, SHA-256 `a7ec55298bf886c0090f7c5fc4e93bfb18faeabc5d4c407db8d77abefdb75b16` (gitignored; rebuild with `parse.py` + `conformance.py --quarters 2023q2:2026q3`). Eligible for clustering under Rules 1–6, 2a and 2b: **65,106**.
- Enriched (re-run 2026-11-20 after a one-time targeted retry of the 808 `no_data` symbols: 4 recovered, 24 buys; **G3 cleared 2026-11-20**): `data/verified/enriched_buys.csv`, 78,495 rows, SHA-256 `bd5fdf25b9df9bd584be2d6f5b1778e03d7656297dc4337dd3cc798b071aaafd` (gitignored). In scope (Rule 10) 75,638. Coverage **81.96% over in-scope buys** (G3 measure, minimum 80%) · **78.98% over all buys**. `no_data` buys now 8,808. 2,352 buys `price_mismatch_vs_filing`. Prices through 2026-11-06.
- Clusters (SIGNALS, **G4 cleared 2026-12-05**): `data/verified/clusters.json`, 4,341 clusters, SHA-256 `77aaf3c8dc05b3d9f1759ee9d549228cebf142602c7d2be36f10d0bd09d1e316` (gitignored; rebuild with `signals.py`). No returns.

## Next actions (week 1–2)

- ~~Write `ingest.py` and its tests~~ (done 2026-11-03: 33 tests passing).
- ~~Ingest the full study period, run `--verify`, log the G1 decision~~ (done 2026-11-04: 2023 Q1 – 2026 Q3 downloaded; G1 cleared).
- ~~Start PARSE~~ (done 2026-11-03: 2026 Q3 gives 5,115 qualifying buys of 59,834 Form 4 rows; 57 tests passing).
- ~~Decide the private-purchase rule~~ (done 2026-11-04: `PRE_REGISTRATION.md` Rule 1).
- ~~GIGO `conformance.py`~~ (done 2026-11-04: all halting checks pass on 2026 Q3; 5,115 buys in `data/verified/insider_buys.csv`; spot-check 15 exact / 10 rounding only / 0 other; 83 tests passing).
- ~~Read the conformance audit and log the G2 decision~~ (G2 cleared 2026-11-04).
- ~~Decide the rounding and repeated-amendment handling~~ (2026-11-04: Rules 2–5 in `PRE_REGISTRATION.md`; 4,052 buys eligible for clustering in 2026 Q3).
- ~~Identify fund and trust issuers~~ (2026-12-05: `fund_lookup.py`; all 4,005 issuers looked up on EDGAR, 0 unknown; **508 funds**, 12,600 of 63,046 in-scope eligible buys; `data/verified/fund_lookup.csv` `ee8262ad…ae6a7`). Excluded from clustering, scoring and the backtest by Rule 12.
- ~~Register Rules 12–14~~ (2026-12-05: fund exclusion; clusters, scores and labels, covering TODOs 7–9; backtest).
- ~~Confirm the Schedule 12 citation~~ (2026-12-06: `fund_lookup.py --check-schedule12`, all citations found, 1 request).
- ~~Register the `is_10b5_1 = unknown` treatment~~ (2026-11-04: Rule 6).
- Rounding: settled for sub-$1 buys by Rule 4; for buys at $1.00 and above the 2-decimal rounding changes price by at most 0.5%, accepted as negligible.
- ~~Log the G2 decision for the study-period promotion~~ (G2 cleared 2026-11-05).
- ~~Close TODO 3 (4/A matching)~~ (2026-11-05: Rules 2, 2a and 2b).
- ~~Register the return windows and G3 coverage~~ (2026-11-09: Rules 7–8; TODOs 4 and 5 closed).
- ~~Build and run ENRICH~~ (2026-11-09: coverage 83.09%, then 80.09% after Rule 9; audit `data/verified/enrich-audit.md`).
- ~~Ticker sanity check~~ (2026-11-09: Rule 9).
- ~~Read the enrich audit and log the G3 decision~~ (G3 cleared 2026-11-20).
- ~~Decide Rule 10~~ (2026-11-13: Rules 10 and 11 registered; G3 denominator = in-scope buys; both coverage figures in every report).
- ~~Build SIGNALS~~ (2026-12-05: `signals.py`; 50,446 eligible buys → 4,341 clusters: STRONG 518, WATCH 3,823; SKIP 23,303 buys (46.19% of eligible; 29.69% of all verified); T_strong 12; `--check-prereg` 28/28 PASS; no returns read).
- ~~Read the SIGNALS counts and log the G4 decision~~ (G4 cleared 2026-12-05).
- ~~Build the AGENT stage~~ (2026-12-05: `langgraph_pipeline.py`; re-run `isa-20261206T070023Z` with `--no-llm` paused at the attestation gate; review packet `reports/review_packet_isa-20261206T070023Z.md` (`a9b1a1cd…618afc`), NOT ATTESTED; supersedes `isa-20261206T023943Z` (archived, gitignored); TODO 10 closed, reason confirmed by Gomathy S.).
- ~~AGENT decisions~~ (2026-12-05: no notes without a model; AI notes out of scope for v1; G5 = `--no-llm` run + seeded 25-link sample on sec.gov via `link_check.py`; attestation named `logs/attestations/insider-signal-agent-<run_id>.md`; status stays DRAFT).
- ~~G5 link sample and gate decision~~ (2026-12-06: 25 of 25 sampled filing links resolve on sec.gov; G5 cleared).
- ~~G6 attestation for run `isa-20261206T070023Z`~~ (2026-12-07: self-attestation recorded; G6 cleared; signal report written, no returns).
- ~~Rule 14 backtest~~ (2026-12-08: `backtest.py`, 43 tests, 24 of 24 planted bugs caught; run once on the study period; no Holm-adjusted p < 0.05 in either family of 9; report `reports/backtest_rule14.md` (`9078d148…77c43e`) carries the survivorship caveat, both coverage figures, the T_strong limitation and the 2026-12-07 price-exposure deviation; `logs/RUN_LOG.md#2026-12-08`).
- ~~Research report~~ (2026-12-09: `RESEARCH_REPORT.md`; 10 of 10 RUN_LOG links resolve on the fork).
- ~~Edge-case tests and `server.py`~~ (2026-12-09: `tests/test_edge_cases.py` 14 tests, 14 of 14 planted bugs caught; `server.py` four read-only MCP tools over three SHA-pinned committed outputs, `tests/test_server.py` 32 tests, 25 of 25 planted bugs caught; suite 311 pass).

## Open decisions / blockers

- G6 is a **self-attestation** (Gomathy S.) during development; external review pending. Cleared 2026-12-07 for run `isa-20261206T070023Z` only.
- Recipe `attestation` frontmatter field stays `null` until VERIFIED (owner's decision, 2026-12-07). The G6 per-run record is linked from `last_gate` → RUN_LOG and from this file.
- Survivorship risk: 8,808 buys have no price data (8,832 before the 2026-11-20 retry), concentrated in older quarters. They likely include delisted companies, plus some listed securities Yahoo did not return. Missing delisted stocks can bias results upward. Must be reported with the backtest.
- Known limitation: 32 symbols are used by more than one issuer (729 buys); Rule 9 catches large price gaps but not all reuse.
- See the `[TODO]` list in `recipes/insider-signal-agent.md`.
