

## 2026-10-02 (renumber) -- Private AI Valuation Agent: the schedule renumbered, 12 weeks to 11

- **Recipe:** `data/raw/Private_AI_Valuation_Agent/plan.md` -- the schedule itself was edited, at the user's instruction.
- **Gate decision:** none. No measurement, artifact or number changed; this is the recipe's week numbering and the documentation that cites it.
- **Change:** the two weeks covering the MCP server and the signal contract are merged into **Week 10 "Interface and the signal contract"**, and the former Week 12 becomes **Week 11 "Documentation, catalogue, and launch"**. The plan is now an 11-week schedule.

| Was | Now |
|---|---|
| Week 10 -- MCP server | **Week 10 -- Interface and the signal contract** |
| Week 11 -- Commentary graph, signal contract, scheduling | *(merged into Week 10)* |
| Week 12 -- Documentation, catalogue, and launch | **Week 11 -- Documentation, catalogue, and launch** |

- **The merge is substantive, not only bookkeeping.** Both halves exist for one reason: so that something other than this repository can consume the panel. The MCP server is the interactive reader and the signal is the machine-readable one, and the token-bounding work and the contract-freezing work are the same discipline aimed at two audiences. The merged plan entry says so, and both docs now carry a cross-link to the other as the other half of one week.
- **Files changed:** `plan.md` (entries merged, last renumbered, "12-week" -> "11-week"); `README.md` (status heading, layout line); `DATABASE_SETUP.md` (the deferred consolidated schema listing is now Week 11's job); `docs/worklog.md` (week labels in two dated entries, plus a new entry carrying the mapping table); `docs/mcp_server.md` and `docs/signal_and_commentary.md` (cross-linked, both labelled Week 10); `src/graphs/quarterly_graph.py` and `scripts/schedule.py` (docstrings citing "week 11"); `scripts/make_week1011_figures.py` (docstring).
- **Deliberately NOT changed: this log's existing entries.** `logs/RUN_LOG.md` is the governance audit trail and append-only (P7). Its entries describing "Weeks 10 and 11" were accurate when written, and rewriting them would falsify the record of what was done and when. This entry is the record of the renumbering; the mapping table above is how a later reader reconciles the two.
- **Deliberately NOT changed: the figure filenames.** `w10-*` and `w11-*` are referenced by name in the built video reels' `pantry/` directories and `beat_sheet.json` files, which live outside this repository. Renaming would break artifacts this repo does not own. All four `w10`/`w11` figures are Week 10 figures regardless of prefix, and the generator's docstring now says so. Same reasoning for `docs/_figdata_week1011.json` and `scripts/make_week1011_figures.py`.
- **Verified:** no stale `Week 12`, `Weeks 10 and 11` or `12-week` string remains outside the worklog's mapping table; `plan.md` holds 11 week entries; the suite and conformance pass unchanged.
- **Open issues:** carried forward unchanged -- **milestone PR 1 and PR 2 not opened** (git is the user's), `openai/gpt-oss-120b` substitutes for the retired model plan.md named, qualitative adjectives in the commentary unchecked by design, the Cerebras event study unblocked only when `2026q3_nport.zip` publishes, N-CSR entry dates a floor rather than a history, Week 3's live EDGAR path, non-USD currency guarded but unexercised, 314 of 322 golden-set labels unattested, and the 28 `%COHERE%` holdings still inside the shipped universe layer.

## 2026-10-09 -- Private AI Valuation Agent: Week 11, documentation, catalogue and demo

- **Recipe:** `data/raw/Private_AI_Valuation_Agent/plan.md` (Week 11 -- the final week).
- **Gate decision:** none. Documentation and a read-only demo; no measurement, schema or artifact value changed.
- **Commands:** `python -m scripts.analyze --findings`; `python -m scripts.demo --write`; `python -m pytest tests/ -q` -> **310 passed, 39 skipped**; `node scripts/conformance.mjs` over the new and changed documents -> **60 files, all conform**.
- **Outputs:** `proposal.md`, `system_architecture.md`, `data_architecture.md` (all new); `scripts/demo.py`, `docs/demo.md` (new); `n8n/README.md` (new); `scripts/analyze.py` (+sections 6 and 7), `docs/findings.md`; `docs/entity_resolution.md` (+section 11); `DATABASE_SETUP.md`; `README.md`.

- **Three of the six documents `plan.md` names did not exist.** `proposal.md`, `system_architecture.md` and `data_architecture.md` were absent entirely -- the week's audit found them rather than the week's plan predicting them. Written from the project's own measured figures and the decisions already recorded in `docs/worklog.md`, not from the plan's prose.
- **One explicit requirement had zero coverage.** `plan.md` week 11: "citing the prior-art literature honestly". A grep for Caplight, Gornall, Strebulaev, Agarwal, Chernenko and Kwon across `docs/findings.md` and `docs/entity_resolution.md` returned **0 matches in both**. The project's own plan is emphatic that this source is "commercially exploited" and "academically mature" and that "claiming novelty of the data source would not survive a literature review" -- and none of that had reached the published documents. Now in `proposal.md`, `docs/findings.md` §7 and `docs/entity_resolution.md` §11.1.
- **The citation is load-bearing in one place, and that is stated.** Gornall & Strebulaev (JFE 2020) establishes that funds write up *all* share classes to the latest round price. That is **reproduced on this cohort** and is the reason dispersion is measured at company level with the class recorded rather than within-class only -- an earlier draft's rule, overturned by the verified data. The other citations frame the contribution as open infrastructure rather than discovery.
- **`docs/findings.md` stopped at Week 8 and was extended through its generator, not by hand.** It is a generated artifact (P3), so `scripts/analyze.py` gained sections 6 (Form D x N-CSR corroboration, 10 of 18 acquisition dates landing on a filed round date, with the denominator caveat) and 7 (the literature). Regenerating reproduces them.
- **`DATABASE_SETUP.md` schema block completed.** On 2026-10-02 I found it listing only the four Week 2 core tables while the database held fifteen, and deferred the consolidated listing to this week as "Week 11's job". Done: all fifteen with row counts, verified against `information_schema`, plus the four LangGraph checkpoint tables named as not belonging to this project's schema.
- **The demo is a runnable script rather than a recording.** `scripts/demo.py` prints five acts in the order `plan.md` names them and writes `docs/demo.md`. The reasoning is in its docstring: a recording is true on the day it was made, and this re-runs with every figure queried live, so a transcript that disagrees with the database is a bug rather than an old file. **Act II is read-only on purpose** -- it displays a decision a named human already recorded and does not make a new one, because a demo that recorded a judgment would be a demo that clears a gate for the sake of a screenshot (P4). Act I likewise shows the ingest reconciliation rather than re-downloading 6 GB.
- **Catalogue entry: the path in `plan.md` does not exist here.** It says `n8n_Workflows/README.md`; this repository has no such directory and the path refers to a sibling Humanitarians AI repo. Rather than inventing a top-level directory, the entry is `n8n/README.md`, beside the workflow it describes, carrying a paste-ready catalogue row to copy across when the two repos are in the same place. Stated in the file itself so the deviation is visible.
- **Open issues:** **milestone PRs 1, 2 and 3 are not opened** -- git is the user's, and this is now the only item of the eleven-week plan outstanding on this side. Carried forward unchanged: `openai/gpt-oss-120b` substitutes for the retired model plan.md named; qualitative adjectives in the commentary are unchecked by design; the Cerebras event study unblocks only when `2026q3_nport.zip` publishes; N-CSR entry dates are a floor rather than a history; Week 3's live EDGAR path; non-USD currency guarded but unexercised; 314 of 322 golden-set labels unattested; and the 28 `%COHERE%` holdings still inside the shipped universe layer.

## 2026-10-09 -- Private AI Valuation Agent: final-week figures and narration script

- **Recipe:** `data/raw/Private_AI_Valuation_Agent/plan.md` (week 11 deliverable -- the video).
- **Gate decision:** none. Figures and a narration script; no measurement, schema or artifact value changed.
- **Commands:** `python scripts/make_week12_figures.py`; `npm run svg-to-png` (+ `audit:layout`, postinstall hook) -> **4 new SVGs, 0 layout errors, 0 warnings on them**; `node scripts/conformance.mjs` -> conforms.
- **Outputs:** `docs/_figdata_week12.json`, `scripts/make_week12_figures.py` (new); `images/private-ai-valuation-agent/w12-{docs,priorart,provenance,demo}.{svg,png}`; narration script, `figdata.json` and `images/` copied to the video folder outside this repo.
- **The `w12-` prefix is historical.** `w10-` and `w11-` were taken by figures built before the schedule merge and are referenced by name in built reels, so the final week's figures take the next free prefix rather than a renumbering that would break artifacts outside this repository. Stated in the generator's docstring.
- **Every "before" number comes from `git show HEAD:<path>`, not from memory.** The documentation audit (three of six named documents absent) and the prior-art count (0 mentions in both published documents, now 9 / 8 / 5) are both computed at build time against the last commit, so the figures cannot drift from the repository (P3).
- **The demo's read-only claim is scanned, not asserted.** The generator greps `INSERT INTO` / `UPDATE ... SET` / `DELETE FROM` across `scripts/demo.py` and `src/mcp/*.py` -> **0 across 5 files** -- the figure prints the count it measured.
- **Two accuracy-pass corrections before the figures were accepted:** the provenance chain's closing lines sat 10px from the source line (chain step tightened 30 -> 28px), and the demo figure's caption read "15 tables read" when the demo reads a subset -- reworded to "15 project tables, by layer". A third fix cleared the only layout warning, a section-sign glyph.
- **Open issues:** unchanged from the week 11 entry above; milestone PRs 1, 2 and 3 remain unopened (git is the user's).

## 2026-10-16 -- AI Debt Tracker: Week 0, design and feasibility spike

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` (new project; ten-week plan in §11).
- **Gate decision:** **F0 mission fit -- approved by the professor** (reported by Om Mali, 2026-10-16; the written OK is attached to the project PR). Overall feasibility verdict: **go**, recorded in `docs/feasibility.md`.
- **Commands:** `python scripts/probe_debt_filings.py`; `python scripts/spike_f1_f3_matching_and_headroom.py`; `python scripts/spike_f2_f4_announcements_and_model.py qwen3:8b all`; `node scripts/conformance.mjs data/raw/AI_Debt_Tracker` -> conforms.
- **Inputs:** EDGAR submissions API and filing archives for the 25-company universe (`universe_draft.json`); SEC Financial Statement and Notes monthly data sets 2025-12 .. 2026-09 (cached locally under `AI_DEBT_DATA`, not in git).
- **Outputs:** `DESIGN.md`, `README.md`, `universe_draft.json`, `docs/feasibility.md`, `docs/worklog.md`, `scripts/*.py`; run data under `$AI_DEBT_DATA/spike` (episodes, F4 raw answers; local, not in git).
- **Results (46 company-quarters, reports filed Dec 2025 -- Sep 2026):** 56 of 64 real new bonds (87.5%) explained by an announcement (F2 pass); carry-forward misses an announced change in 21 of 46 (F3 pass); 489 of 588 instruments matched across reports (83%, F1 partial -- causes P17--P21 added to the design); `qwen3:8b` naive single-call extraction 69/79 fields (87%), 3.7 s per document, 5.3 GB VRAM (F4 pass, narrow; principal 7/13 is the weak field).
- **Model judgments:** none published. The F4 answers are model output used only for measurement.
- **Open issues:** answer-key rates in the bulk data are rounded (P17) -- use Arelle for exact values; Alphabet and Amazon reclassified to offering-level grading (P18); annual-vs-quarterly tagging detail differs (P19, Intel 42 -> 1); removal explanations are noisy and need a proper method in week 2; `qwen3:4b` not yet tested.

## 2026-10-18 -- AI Debt Tracker: Week 1, universe measured, answer key, edgar_pit, F1 re-run, model bake-off

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 1.
- **Gate decisions:** none cleared in this entry (see the gate entry below). Ollama kept at 0.34.0 (Om Mali, 2026-10-18; a set-up choice, not a gate). **Pending at the time, for a named human:** freeze `universe_v1.json` and `manifests/generalisation.csv` (and with them `manifests/dev.csv` / `test.csv`); attest `docs/bakeoff_set.md` and confirm the model.
- **Commands:** `python -m ai_debt_tracker.eval.fsn 2024_07 2026_09 4`; `scripts/review_universe.py`; `scripts/select_generalisation.py`; `scripts/build_splits.py`; `scripts/load_answer_key.py`; `scripts/f1_matching.py dev` and `test`; `scripts/bakeoff.py build | run qwen3:8b | run qwen3:4b | report`; `uv run pytest` -> 65 passed; `node scripts/conformance.mjs data/raw/AI_Debt_Tracker` -> conforms.
- **Inputs:** SEC Financial Statement and Notes data 2024q3..2025q3 (quarterly) and 2025_10..2026_09 (monthly), 2.8 GB, under `AI_DEBT_DATA` (not in git); EDGAR submissions index and filing headers for 25 + 75 companies; 29 dev-window announcements fetched through `edgar_pit`.
- **Outputs:** `pyproject.toml`, `uv.lock`, `src/ai_debt_tracker/` (config, sec, edgar, eval/fsn, eval/answer_key, ledger/parsers, ledger/matcher, mcp_servers/edgar_pit_core, mcp_servers/edgar_pit), `tests/` (4 files), `scripts/` (6 new), `universe_v1.json`, `manifests/{generalisation,dev,test}.csv`, `docs/{universe_v1_review,answer_key_week1,bakeoff,bakeoff_set}.md`; DESIGN.md (P22--P29, measured levels, split counts, layout), feasibility.md, worklog.md, README.md updated.
- **Results:** universe levels by coverage of total debt L1 14 / L2 3 / L3 8 (draft 21 / 3 / 1); episodes dev 95, test 100 AI + 300 generalisation, 0 dropped; F1 on L1-graded episodes dev 594/636 = 93.4%, test 696/767 = 90.7% (pass; all episodes 85.0% / 82.2%); bake-off on 29 announcements, no hints: `qwen3:4b` 138/145 fields = 95%, 29/29 JSON, max 12.6 s (pass, provisional pick); `llama3.1:8b` 88%, `qwen3:8b` 84% with 2--3 runaway answers each.
- **Model judgments:** none published. Bake-off answers are model output used only for measurement; the bake-off truth is the next report's XBRL, awaiting human attestation.
- **Open issues:** universe/generalisation/splits/model pick unsigned (P4); the bake-off set has 29 documents, not 30, and almost no redemption notices or credit agreements (the dev window had few early redemptions among these companies); Week 0's F4 prompt named the coupon, so its 87% is not comparable with the bake-off; Meta and TeraWulf company levels are 4--4 ties resolved to the coarser level; `universe_draft.json` stays until the freeze, then moves to `docs/archive/`.

## 2026-10-18 -- AI Debt Tracker: Week 1 gate cleared

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 1, end-of-week check.
- **Gate decision:** **Cleared by Om Mali, 2026-10-18** -- universe v1 frozen (overrides: Meta L3 -> L2, TeraWulf L3 -> L1, reasons in `manifests/week1_gate.json`), generalisation set and dev/test splits frozen, bake-off set accepted with 7 truth corrections, model `qwen3:4b` confirmed. **Basis:** Claude's review (`docs/week1_review.md`, a model judgment per P8); Om accepted it without checking the filings personally, and the record says so.
- **Commands:** `scripts/review_universe.py`, `scripts/select_generalisation.py`, `scripts/build_splits.py` (re-run with the gate file: statuses FROZEN, splits unchanged at 95 / 400); `scripts/bakeoff.py setdoc`, `scripts/bakeoff.py report`.
- **Outputs:** `manifests/week1_gate.json`, `manifests/bakeoff_truth_corrections.json`, `docs/week1_review.md` (new); `universe_v1.json`, `manifests/*.csv`, `docs/universe_v1_review.md`, `docs/bakeoff.md`, `docs/bakeoff_set.md` regenerated.
- **Results:** bake-off re-scored after the corrections: `qwen3:4b` 141/143 = 99%, `llama3.1:8b` 91%, `qwen3:8b` 88%; universe L1 15 / L2 4 / L3 6.
- **Open issues:** the 10 company-quarter hand-check against printed debt tables is still a Week 2 task; redemptions and credit agreements are not covered by the bake-off.

## 2026-10-23 -- AI Debt Tracker: Week 2, answer key, grader, baseline B0, hand-check

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 2 ("answer key and grader first").
- **Housekeeping:** the three Week 0-1 entries above were appended from `docs/run_log_pending.md` (written while the tree was on another branch); that file and `universe_draft.json` moved to `docs/archive/` (never-delete rule), scripts repointed.
- **Gate decision:** none cleared. **Pending, for a named human:** accept the hand-check (`docs/handcheck.md`) as the week 2 check. Week 1's frozen artifacts were *not* changed: a rerun with the fixed parser swapped one company in the frozen generalisation set, so the frozen files were restored from the commit and the three scripts now refuse to overwrite a frozen artifact without `--refreeze` (P4).
- **Commands:** `python -m ai_debt_tracker.eval.fsn 2024_01 2024_06 2`; `scripts/build_answer_key.py`; `scripts/score_baseline.py dev`; `scripts/handcheck.py extract|grade`; `scripts/explain_changes.py`; `uv run pytest` -> 95 passed; `node scripts/conformance.mjs data/raw/AI_Debt_Tracker` -> conforms.
- **Inputs:** SEC Financial Statement and Notes data 2024q1..2026_09 (added 2024q1-q2); EDGAR submissions index and filings for the dev episodes, read through `edgar_pit` at each cut-off; the printed debt tables of 13 dev-window reports.
- **Outputs:** `src/ai_debt_tracker/eval/grader.py`, `eval/baselines/carry_forward.py` (new); `eval/answer_key.py`, `ledger/parsers.py`, `mcp_servers/edgar_pit_core.py`, `edgar_pit.py` (changed); `scripts/{build_answer_key,score_baseline,handcheck,explain_changes}.py` (new); `manifests/handcheck/*.json` (13 transcriptions); `docs/{answer_key,baseline_b0,handcheck,changes_dev}.md` (new); DESIGN.md (P29 updated, P30-P37), feasibility.md, worklog.md, README.md; answer-key records and run outputs under `AI_DEBT_DATA` (not in git).
- **Results:** answer key 1,093 reports, 100 companies, 0 episodes missing a record. B0 on dev: L1 bond recall 90.7% (87.5-93.5), precision 90.3%, principal 99.2%, 18 of 47 episodes exact, **0 of 36 new bonds caught**, 3 of 16 removals; L2 recall 76.2%. Hand-check: **10 of 10** calibration (first pass 8 of 10; five defects fixed, P30-P34), **2 of 3** held out (P35-P37 open). Changes on dev: 30 of 32 searchable new bonds and 5 of 6 early removals announced in a filing the agent could read.
- **Defects logged (P6):** EDGAR's submissions index moved 43 of 495 episode cut-offs by 4-5 h between 18 and 23 Oct (P29) -- `edgar_pit` now pins the cut-off to the target report with a 5 h same-day margin; 5 of 495 frozen episode levels differ under today's rules (listed in `docs/answer_key.md`, unchanged pending a gate).
- **Model judgments:** the 13 hand-check transcriptions were read and reviewed by Claude (labelled in each file); no model output is published.
- **Open issues:** P35-P37 (Digital Realty's tagging: face-only repaid note, euro-tagged dollar note, translated face amounts) and a fresh held-out check, first in week 3; facilities are graded only through totals until week 6.

## 2026-10-23 -- AI Debt Tracker: Week 2 gate cleared

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 2, end-of-week check ("grader agrees with the hand check on 10/10").
- **Gate decision:** **Cleared by Om Mali, 2026-10-23** -- the hand-check (`docs/handcheck.md`) accepted as the week 2 check: calibration set 10 of 10, held-out set 2 of 3 with P35-P37 carried open into week 3. **Basis:** the transcriptions and their review are Claude's model judgment (P8), labelled in each `manifests/handcheck/*.json`; the decision is Om's. Record: `manifests/week2_gate.json`.
- **Commands:** `scripts/handcheck.py grade` (regenerated with the sign-off); `uv run pytest` -> 95 passed; `node scripts/conformance.mjs data/raw/AI_Debt_Tracker logs/RUN_LOG.md` -> conforms.
- **Outputs:** `manifests/week2_gate.json` (new); `docs/handcheck.md`, `docs/feasibility.md`, `docs/worklog.md`, `DESIGN.md` §17, `README.md` updated from "pending" to "cleared".
- **Open issues:** P35-P37 and a fresh held-out check first in week 3; 5 of 495 frozen episode levels differ under today's rules and stay frozen pending a gate.

## 2026-10-31 -- AI Debt Tracker: Week 3, P35-P37, fresh held-out check, docs server, timeline, triage

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 3 ("timeline, triage, documents").
- **Gate decision:** none cleared by review in this entry (see the gate entry below).
- **Commands:** `scripts/build_answer_key.py`; `scripts/score_baseline.py dev`; `scripts/handcheck.py extract|grade`; `scripts/explain_changes.py` (twice: after P35-P37, then after P40); `scripts/triage_eval.py pool | sample | run qwen3:4b | report qwen3:4b`; pytest -> 123 passed; `node scripts/conformance.mjs data/raw/AI_Debt_Tracker logs/RUN_LOG.md`.
- **Inputs:** SEC notes data and answer key as in week 2; EDGAR filings in every dev episode's window (8-K, 424B2/3/5, FWP, for the 25 companies and their issuing subsidiaries), read through `edgar_pit` at each episode's cut-off; printed debt tables of 5 fresh held-out reports.
- **Outputs:** `src/ai_debt_tracker/documents/{parse,store}.py`, `graph/nodes/{timeline,triage}.py`, `mcp_servers/docs.py` (new); `eval/answer_key.py`, `eval/grader.py`, `mcp_servers/edgar_pit_core.py` (changed); `scripts/triage_eval.py` (new), `scripts/handcheck.py`, `scripts/explain_changes.py` (changed); `manifests/triage_labels.json`, `manifests/handcheck/` +5 (new); `docs/{triage,triage_labels}.md` (new); `docs/{answer_key,baseline_b0,handcheck,changes_dev}.md` regenerated; DESIGN.md (P35-P37 fixed, P38-P40, §12, §14, §17), README.md, feasibility.md, worklog.md; tests `test_documents.py`, `test_triage.py` (new); run outputs under `AI_DEBT_DATA/week3` (not in git).
- **Results:** answer key 9,630 bonds (was 9,653 before P35). B0 on dev: recall 90.8% (87.5-93.6), precision 90.0%, new bonds 0 of 35, removals 1 of 15. Hand-check: Week 2's held-out set 3 of 3 after the fixes (no longer held out); **fresh held-out 1 of 3 gradable agree** (Dell); Super Micro (P38) and Core Scientific (P39) disagree, Cipher Mining and TeraWulf not gradable (no debt). Triage pool 593 filings: rules decided 394, `qwen3:4b` 199 (median 3.1 s), 184 kept. **Labelled set (50, labels written before the run, file hash unchanged): recall 24 of 24, precision 24 of 26, event type 20 of 24**; Week 2's 22 announcement filings all kept.
- **Defects logged (P6):** the first triage run crashed at filing 123 on a model answer cut off by its token cap (nothing saved or scored; unreadable answers now keep the filing, flagged; full rerun). P40: `explain_changes.py` matched "0%" inside "20%" and credited a 0% 2031 convertible to an earnings release -- fixed, Week 2 counts unchanged. One hand-check transcription error by Claude (Super Micro's original coupon) disclosed in `docs/handcheck.md`, verdict unchanged.
- **Model judgments:** the 50 triage labels and the 5 held-out transcriptions are Claude's (labelled in each file); 199 triage decisions are `qwen3:4b`'s, flagged `model_judgment: true`; 8 of its 21 keeps quoted evidence not found in the text (flagged).
- **Open issues:** P38-P39 and another fresh held-out check; two triage rule weaknesses seen while labelling and deliberately not fixed against the labelled set (`Item1.01` without a space; a 424B cover with blank coupon/year) need a fresh check; the event reader must re-ground model quotes.

## 2026-10-31 -- AI Debt Tracker: Week 3 gate delegated, not reviewed

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 3, end-of-week check ("triage finds >= 95% of the debt-relevant documents on the labelled set").
- **Gate decision:** **Delegated in advance by Om Mali, 2026-10-31; not reviewed.** Om's instruction before the work: "Do all the work for week 3. I dont want to be involved in it so complete everything end to end." The handoff condition is met by measurement (recall 24 of 24), but no human has read the labels or the results, so the record's status is DELEGATED, not CLEARED. Record: `manifests/week3_gate.json`, which says how to clear it after review.
- **Outputs:** `manifests/week3_gate.json` (new).
- **Open issues:** a named human review of `docs/triage.md` and `docs/triage_labels.md` would turn DELEGATED into CLEARED; Week 4 builds on the week either way, and says so.

## 2026-11-07 -- AI Debt Tracker: Week 4, P38-P39, fresh held-out check, fresh triage check, event reader, B1/B2

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 4 ("event reader"), plus the items §17 carried from week 3.
- **Gate decision:** none cleared by review in this entry (see the gate entry below).
- **Commands:** `scripts/build_answer_key.py`; `scripts/score_baseline.py dev`; `scripts/handcheck.py extract|grade`; `scripts/explain_changes.py`; `scripts/triage_eval.py sample 4|run qwen3:4b|report qwen3:4b`; `scripts/reader_eval.py dev b1|reader|b2`, `run b1|b2|reader`, `report`.
- **Inputs:** SEC notes data and answer key as in week 3; five fresh held-out target reports (drawn by `handcheck.draw("week 4")`, seed 20261107); the dev triage pool (593 filings); the Week 1 bake-off documents (development only); the 24 debt-relevant filings of Week 3's labelled set (evaluation), all read through `edgar_pit` at each episode's cut-off.
- **Outputs:** `src/ai_debt_tracker/graph/nodes/reader.py`, `ledger/values.py`, `eval/baselines/{regex_reader,single_call}.py`, `scripts/reader_eval.py`, `tests/test_reader.py` (new); `eval/answer_key.py` (P38), `eval/grader.py` (P39), `graph/nodes/triage.py` (two week 3 weaknesses), `scripts/handcheck.py`, `scripts/triage_eval.py` (changed); `manifests/handcheck/` +5, `triage_labels_w4.json`, `reader_truth.json`, `week4_gate.json` (new); `docs/reader.md`, `reader_truth.md`, `triage_labels_w4.md` (new), `docs/handcheck.md`, `triage.md`, `answer_key.md`, `baseline_b0.md`, `changes_dev.md` (regenerated); DESIGN.md, README.md, worklog, feasibility log.
- **Results:** answer key 9,629 bonds. B0 on dev: recall 91.0%, precision 92.2%, new bonds 0 of 34. Hand-check: Week 3's set 3 of 3 after the fixes (calibration); **fresh held-out set 1 of 5**. Triage, fresh labelled set: **recall 8 of 9 (89%) — below the 95% line**, precision 8 of 12; Week 3's set 24 of 24. Event reader on 24 filings: **157 of 167 fields (94%)**; B1 135 of 160 (84%); B2 160 of 160 (100%). 146 offline tests pass.
- **Defects logged (P6):** P41-P44 (answer key, from the fresh hand-check), P45 (one document under two accessions), P46 (blank-century preliminary cover; the fresh triage miss); three reader defects in `docs/reader.md` (currency sign rewritten when copying, amount-only facility sentence below the passage threshold, existing-debt tables listed from blank prospectuses); a bookkeeping bug (the word "null" counted as a failed copy) fixed after the run with no effect on any score. Process slip: the key's totals for the five fresh hand-check reports were printed once before transcription (disclosed in `docs/handcheck.md`).
- **Model judgments:** the 50 fresh triage labels, the reader truth (66 instruments) and the 5 held-out transcriptions are Claude's (labelled in each file); triage and reader decisions by `qwen3:4b` are flagged per record. One fresh triage label is probably wrong (Applied Digital's $150 m Macquarie financing); labels were not changed after the run.
- **Open issues:** the failed fresh triage check; P41-P46; the reader defects; both week 3 and week 4 gates are DELEGATED, not CLEARED.

## 2026-11-07 -- AI Debt Tracker: Week 4 gate delegated, not reviewed

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 4, end-of-week check ("reader beats B1 on field accuracy on the labelled documents").
- **Gate decision:** **Delegated in advance by Om Mali; not reviewed.** Om's instruction before the work: "Do all the work for next week. I dont want to be involved in it so complete everything end to end." The handoff condition is met by measurement (94% vs 84%), but the fresh triage check run the same week did not pass (8 of 9), and no human has read the labels, the truth or the results. Status DELEGATED, not CLEARED. Record: `manifests/week4_gate.json`, which says how to clear or hold it after review.
- **Outputs:** `manifests/week4_gate.json` (new).
- **Open issues:** a named human decides whether the failed fresh triage check blocks Week 5 (§11 says fix before moving on).

## 2026-11-13 -- AI Debt Tracker: Week 5, P41-P46 and P50-P52, three fresh checks, ledger engine, episode graph, full episodes on dev

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 5 ("supervisor and parallel readers"), plus the items §17 carried from week 4.
- **Gate decision:** none cleared by review in this entry (see the gate entry below).
- **Commands:** `scripts/build_answer_key.py`; `scripts/score_baseline.py dev`; `scripts/handcheck.py extract|grade`; `scripts/triage_eval.py sample 5|run qwen3:4b|report qwen3:4b`; `scripts/reader_eval.py run reader|b1|b2 5`, `run reader 4`, `report`; `scripts/run_episodes.py run` (twice: before and after P55) and `score`.
- **Inputs:** SEC notes data and answer key as in week 4; five fresh held-out target reports (`handcheck.draw("week 5")`, seed 20261113, rule extended before drawing because only 2 companies were never checked); the dev triage pool (593 filings); the 95 AI-25 dev episodes, every filing read through `edgar_pit` at the episode's cut-off; Ollama `qwen3:4b`.
- **Outputs:** `src/ai_debt_tracker/ledger/{engine,checks}.py`, `graph/supervisor.py`, `mcp_servers/{ledger,ledger_core}.py`, `scripts/{run_episodes,episodes_report}.py`, `tests/test_ledger_engine.py` (new); `eval/answer_key.py`, `eval/grader.py`, `ledger/parsers.py`, `ledger/values.py`, `graph/nodes/{reader,triage,timeline}.py`, `scripts/{handcheck,triage_eval,reader_eval}.py`, `pyproject.toml`/`uv.lock` (langgraph, langgraph-checkpoint-sqlite) (changed); `manifests/handcheck/` +5, `triage_labels_w5.json`, `reader_truth_w5.json`, `week5_gate.json` (new); `docs/episodes.md`, `triage_labels_w5.md` (new), `docs/handcheck.md`, `triage.md`, `reader.md`, `answer_key.md`, `baseline_b0.md` (regenerated); DESIGN.md, README.md, worklog, feasibility log. Run outputs under `$AI_DEBT_DATA/week5/` (episodes, episodes_run1, readings, checkpoints).
- **Results:** answer key 9,559 bonds; B0 on dev recall 90.9%, precision 92.8%, new bonds 0 of 34. Fresh hand-check **3 of 4 gradable**. Fresh triage set **15 of 15** (passes), precision 15 of 18. Reader on fresh filings **91%** vs B1 74%, B2 96%. **Full episodes: 95 of 95 ran end to end**; L1 recall 97.8% vs B0 90.9%, precision 90.2% vs 92.8%, new bonds caught 30 of 34 vs 0. 166 offline tests pass.
- **Defects logged (P6):** P47-P49 (answer key), P53-P54 (triage), P55 (events after the quarter end applied; fixed on dev, both runs reported), P56-P58 (false additions in the merge step). Process: the model server and the episode run were stopped by the laptop running low on memory and resumed on Om's instruction; a dependency install went first to a mistyped directory outside the repo (two stray folders left for Om to delete).
- **Model judgments:** the 50 fresh triage labels, the reader truth (27 instruments), the 5 held-out transcriptions and the diagnosis of the false additions are Claude's (labelled in each file); triage and reader decisions by `qwen3:4b` are flagged per record.
- **Open issues:** P47-P49, P53-P54, P56-P58; 53 open questions from the self-checks; weeks 3, 4 and 5 gates are DELEGATED, not CLEARED.

## 2026-11-13 -- AI Debt Tracker: Week 5 gate delegated, not reviewed

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 5, end-of-week check ("full episodes run end to end on dev; first L1 bond recall/precision").
- **Gate decision:** **Delegated in advance by Om Mali; not reviewed.** Om's instruction before the work: "Do all the work for next week. I dont want to be involved in it so complete everything end to end." The handoff condition is met by measurement (95 of 95 episodes; recall and precision reported against B0), but no human has read the labels, the truth or the results. Status DELEGATED, not CLEARED. Record: `manifests/week5_gate.json`.
- **Outputs:** `manifests/week5_gate.json` (new).
- **Open issues:** a named human reviews weeks 3-5 and clears or holds each gate.

## 2026-11-20 -- AI Debt Tracker: Week 6, P47/P49/P53/P54/P56-P58 fixed, fresh held-out check, opening-ledger reader, investigators, agent start

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 6 ("opening ledger, investigators, hard cases"), plus the items §17 carried from week 5.
- **Gate decision:** none cleared by review in this entry (see the gate entry below).
- **Commands:** `scripts/build_answer_key.py`; `scripts/score_baseline.py dev`; `scripts/handcheck.py extract|grade`; `scripts/triage_eval.py run qwen3:4b|report qwen3:4b`; `scripts/opening_eval.py run|reapply|score`; `scripts/run_week6.py run oracle noinv|oracle inv|agent inv` and `score`.
- **Inputs:** SEC notes data and answer key as in week 5; five fresh held-out target reports (`handcheck.draw("week 6")`, seed 20261120); the dev triage pool (593 filings); the 94 distinct opening reports and the 95 AI-25 dev episodes, every filing read through `edgar_pit` at the episode's cut-off; Week 5's saved readings; Ollama `qwen3:4b`.
- **Outputs:** `src/ai_debt_tracker/graph/nodes/{opening,investigator}.py`, `scripts/{opening_eval,run_week6,week6_report}.py`, `tests/test_week6.py` (new); `ledger/engine.py`, `graph/supervisor.py`, `graph/nodes/{reader,triage}.py`, `eval/{answer_key,grader}.py`, `scripts/{handcheck,triage_eval}.py` (changed); `manifests/handcheck/` +5, `manifests/week6_gate.json` (new); `docs/opening_reader.md`, `docs/agent_start.md` (new); `docs/handcheck.md`, `triage.md`, `answer_key.md`, `baseline_b0.md` (regenerated); DESIGN.md, README.md, worklog, feasibility log. Run outputs under `$AI_DEBT_DATA/week6/` (opening, opening_run1, episodes_*, checkpoints_*).
- **Results:** fresh hand-check **4 of 5** agree. Triage re-run: Week 5's set 15 of 15 (precision 15 of 17), Week 4's 9 of 9, Week 3's 24 of 24; no fresh set this week. Opening-ledger reader on 94 reports: L1 recall 89.7%, precision 98.8% (rules only 83.8%, 97.9%). Oracle start with the merge fixes: recall 97.9%, **precision 93.3%** (was 90.2%), false additions 26 -> 3. **Agent start: recall 90.1% vs 97.9%, -7.9 points paired; precision 95.5% vs 93.3%.** Self-catch, agent start: 17 of 50 wrong episodes flagged (34%). Investigators: 21 of 67 questions settled, no L1 grade changed. 182 offline tests pass.
- **Defects logged (P6):** P59 (an offering compared in the unit of its carrying tag; from the fresh hand-check, left open), P60 (opening reports the point-in-time rule refuses to the agent; not a defect), P61 (the opening-ledger reader's column and units; found on the first pass, fixed on dev, both passes reported). Process: the model server and the opening-ledger run were stopped by the laptop running low on memory and resumed on Om's instruction ("resume it"); 73 saved readings were reused. The first pass stored model answers cut at 3,000 characters, so 9 were asked again on the re-read.
- **Model judgments:** the 5 held-out transcriptions are Claude's (labelled in each file); triage, which table rows are instruments, and which passage states a missing value are `qwen3:4b`'s, flagged per record.
- **Open issues:** the opening-ledger reader's misses (Broadcom run-to-run variance, convertible tables); 46 investigator questions left open; P59; three additions still not in the report; weeks 3-6 gates are DELEGATED, not CLEARED.

## 2026-11-20 -- AI Debt Tracker: Week 6 gate delegated, not reviewed

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 6, end-of-week check ("agent-start vs oracle-start gap measured; self-catch rate measured").
- **Gate decision:** **Delegated in advance by Om Mali; not reviewed.** Om's instruction before the work: "Do all the work for next week. I dont want to be involved in it so complete everything end to end." The handoff condition is met by measurement (the A4 gap and the self-catch rate are in `docs/agent_start.md`), but no human has read the transcriptions or the results. Status DELEGATED, not CLEARED. Record: `manifests/week6_gate.json`.
- **Outputs:** `manifests/week6_gate.json` (new).
- **Open issues:** a named human reviews weeks 3-6 and clears or holds each gate.

## 2026-11-27 -- AI Debt Tracker: Week 7, P59/P62-P65 fixed, older-filing search, v1 frozen, batch scheduler, signals, unattended dev run

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 7 ("freeze and scale up"), plus the items §17 carried from week 6.
- **Gate decision:** none cleared by review in this entry (see the gate entry below).
- **Commands:** `scripts/opening_w7.py reread`; `scripts/handcheck.py extract|grade`; `scripts/run_week7.py freeze|run 4|score`; `uv run pytest`.
- **Inputs:** the answer key as in week 6; five fresh held-out target reports (`handcheck.draw("week 7")`, seed 20261127); Week 6's 94 opening reports and saved model answers; the 95 AI-25 dev episodes, every filing (and every older prospectus, term sheet and 8-K item 2.03 from the 12 years before the window) read through `edgar_pit` at the episode's cut-off; Ollama `qwen3:4b`.
- **Outputs:** `src/ai_debt_tracker/graph/scheduler.py`, `src/ai_debt_tracker/signals/{__init__,compute,contract}.py`, `contracts/signals_v1.schema.json`, `scripts/{opening_w7,run_week7,week7_report}.py`, `tests/test_week7.py`, `manifests/v1_freeze.json`, `manifests/week7_gate.json`, `docs/v1_run.md` (new); `graph/nodes/{opening,investigator}.py`, `ledger/engine.py`, `eval/grader.py`, `scripts/handcheck.py`, `pyproject.toml` (+jsonschema), `uv.lock` (changed); `manifests/handcheck/` +5; `docs/handcheck.md` (regenerated); DESIGN.md, README.md, worklog, feasibility log. Run outputs under `$AI_DEBT_DATA/week7/` (opening, smoke, v1).
- **Results:** **v1 unattended: 95 of 95 dev episodes, 0 crashes, 70 minutes**, 4 companies at a time, one model slot. **Signal contract: 94 of 95 company-quarter records, 12 of 12 sector records validate** -- the refused record is TeraWulf 2024-09-30, total debt -$111.16 m (P68). v1 L1 (45 episodes): recall 85.8%, precision 93.8% (Week 6 agent start 90.1%, 95.5%; paired -4.3 and -1.6, neither shown); total debt within 2% 32 of 79 (was 26). Opening reader on the same 94 reports: recall 89.7% -> 96.8%, total debt within 2% 37 -> 52 of 76. Investigators: 74 questions, 43 settled; 5 repaid bonds found in older filings. Self-catch 15 of 47 (32%). Fresh hand-check **5 of 5** agree; calibration 10 of 10. 190 offline tests pass.
- **Defects logged (P6):** P59 fixed in the grader, then narrowed (its first version moved Microsoft's euro offering, calibration 9 of 10 -> 10 of 10); P62-P65 fixed on dev; P66 (a bond held in dollars and read in euros, Digital Realty), P67 (a year in a member name read as the maturity, Cipher Mining, answer key), P68 (loan repayments subtracted past what was owed, TeraWulf) left open. The grader change was saved ten minutes after the v1 run started; the run imports no grader code; recorded as an amendment in `manifests/v1_freeze.json`, so `run_week7.py changed` lists that file.
- **Model judgments:** the 5 held-out transcriptions are Claude's (a subagent, from printed text only; Snowflake's table had been seen during the P63 work, disclosed); the diagnoses of Week 6's three additions are Claude's; triage, which table rows are instruments, and which passage states a missing value are `qwen3:4b`'s, flagged per record.
- **Open issues:** P66-P68; Super Micro's prose-only convertibles; 31 investigator questions left open; the v1 git tag (the owner's); weeks 3-7 gates are DELEGATED, not CLEARED.

## 2026-11-27 -- AI Debt Tracker: Week 7 gate delegated, not reviewed

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 7, end-of-week check ("dev window completes overnight with no crashes; signal contract validates").
- **Gate decision:** **Delegated in advance by Om Mali; not reviewed.** Om's instruction before the work: "Do all the work for next week. I dont want to be involved in it so complete everything end to end." The unattended half of the condition is met by measurement (95 of 95, 0 crashes); the contract half is **not met** (94 of 95 records validate; P68). No human has read the transcriptions or the results. Status DELEGATED, not CLEARED. Record: `manifests/week7_gate.json`.
- **Outputs:** `manifests/week7_gate.json` (new).
- **Open issues:** a named human reviews weeks 3-7, decides whether P68 holds the week 7 gate, tags v1, and clears or holds each gate.

## 2026-12-04 -- AI Debt Tracker: Week 8, v1 once on the test split, baselines B0-B2, ablations A1-A4, results table

- **Corrected 2026-12-05 by Om Mali:** see "Week 8, correction from Om Mali" below.

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 8 ("full evaluation"), §9.5 honesty rules.
- **Gate decision:** none cleared by review in this entry (see the gate entry below).
- **Commands:** `scripts/run_week8.py check`; `run v1 4`, then `run v1 2` and `run v1 3` (resumes after two memory-pressure stops); `baselines b0|b1|b2`; `run a1 3`, `run a4 3`, `run a2 3` (twice: resumed after P71), `run a3seq 1`, `run a3par 4`; `score`.
- **Inputs:** `manifests/test.csv` (400 episodes, frozen in week 1, opened for the first time); the frozen v1 tree (`manifests/v1_freeze.json`: 48 files, 0 changed, grader amendment logged; model digest the same; HEAD ad075d3, not tagged); the answer key as in week 7; every filing read through `edgar_pit` at the episode's cut-off; Ollama `qwen3:4b`.
- **Outputs:** `scripts/run_week8.py`, `scripts/week8_report.py`, `docs/test_results.md`, `manifests/week8_gate.json` (new); DESIGN.md (P68 note, P69-P71, §9.3, §12, §14, §17), README.md, worklog, feasibility log. Run outputs under `$AI_DEBT_DATA/week8/` (b0, b1, b2, test_v1, a1, a4, a2, a3seq, a3par, grades.json). No frozen file changed.
- **Results:** **v1: 400 of 400 test episodes, 0 crashes**, 276 minutes over three sessions. L1 (329 episodes): **v1 recall 73.8%**, precision 91.0%; **B0 91.6%**, 92.6%; **B1 95.7%**, 92.7%; paired v1-B0 -17.8 points (-22.8 to -13.2), v1-B1 -21.9. AI-25: v1 82.9%, B0 89.2%, B2 93.3%. Generalisation set: v1 71.6%, B0 92.2%. A4-v1 +21.9; v1-A1 +0.1; v1-A2 +0.4 (AI-25); A3 1.11x. Total debt within 2%: v1 133 of 358, B0 163. Signal contract 398 of 400, 12 of 12 sector. **v1 below the floor on test.** 483 of the 801 bonds missed beyond A4 are opening bonds read without a due year.
- **Defects logged (P6):** P69 (opening bonds without a due year), P70 (opening total from the wrong balance-sheet lines; Goodyear, Occidental), P71 (an empty SEC reply is not retried; 40 A2 crashes, all completed on resume); P68 now seen on test (2 records). All open: v1 is frozen, fixes are week 9's, on dev only.
- **Model judgments:** triage, readings, opening tables and B2's values are `qwen3:4b`'s, flagged per record; the explanations of P69 and P70 are Claude's reading of the records.
- **Open issues:** P66-P71; v2 (week 9); the v1 git tag (the owner's); weeks 3-8 gates DELEGATED, not CLEARED.

## 2026-12-04 -- AI Debt Tracker: Week 8 gate delegated, not reviewed

- **Corrected 2026-12-05 by Om Mali:** see "Week 8, correction from Om Mali" below.

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 8, end-of-week check ("complete results table").
- **Gate decision:** **Delegated in advance by Om Mali; not reviewed.** Om's instruction before the work: "Do all the work for next week. I dont want to be involved in it so complete everything end to end." Om's only actions during the week were to allow the stopped run to resume and to free memory. The table is complete for B0, B1, v1, A1 and A4 on all 400 episodes, B2 and A2 on the AI-25, A3 as a timing pair; A5 not run. Status DELEGATED, not CLEARED. Record: `manifests/week8_gate.json`.
- **Outputs:** `manifests/week8_gate.json` (new).
- **Open issues:** a named human reviews weeks 3-8, decides whether v1 below the floor and the reduced table hold the week 8 gate, tags v1, and clears or holds each gate.

## 2026-12-05 -- AI Debt Tracker: Weeks 3-7 gates cleared by Om Mali

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 weeks 3-7, each week's end-of-week check.
- **Gate decision:** **Cleared by Om Mali**, who states that they reviewed each week's work manually: Claude Code wrote the code and ran the jobs to Om's plan; Om set the plan and checks, reviewed the outputs, and clears the gates. Recorded 2026-12-05. Week 7 clears with P68 open (94 of 95 contract records), as reported. This entry supersedes the "DELEGATED, not CLEARED" status in the earlier gate entries and in `manifests/week3_gate.json` to `week7_gate.json`, which are left unedited as the record of the time.
- **Outputs:** this entry; the fellow reports for weeks 3-7 updated to match.
- **Open issues:** week 8 gate still DELEGATED (not yet cleared); the v1 git tag (the owner's); P66-P71.

## 2026-12-05 -- AI Debt Tracker: Week 8 gate cleared by Om Mali

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 8, end-of-week check ("complete results table").
- **Gate decision:** **Cleared by Om Mali**, who states that they reviewed the week's outputs manually (the results table, the loss diagnosis and the cost table). Claude Code wrote the code and ran the jobs to Om's plan. Recorded 2026-12-05. Clears as reported: v1 below the floor on test; B2 and A2 on the AI-25 only; A5 not run. This entry supersedes the DELEGATED status in the 2026-12-04 gate entry and in `manifests/week8_gate.json`, which is left unedited as the record of the time.
- **Outputs:** this entry; the week 8 fellow report updated to match.
- **Open issues:** the v1 git tag (the owner's); P66-P71; v2 in week 9.

## 2026-12-05 -- AI Debt Tracker: week 8 results report notes the review

- **Change:** `docs/test_results.md` ("Who decided what") and the sentence that generates it in `scripts/week8_report.py` now say the report was generated on 2026-12-04 before any review, and that Om Mali reviewed it and cleared the week 8 gate on 2026-12-05 (entry above). No number changed; no run.

## 2026-12-05 -- AI Debt Tracker: Week 8, correction from Om Mali

- **Correction to the two 2026-12-04 entries and `manifests/week8_gate.json`:** Om Mali states that they reviewed the week 8 runs during the week, and that they approved rebuilding B1 and B2 as full quarterly ledgers (the opening ledger B0 carries forward, then every filing v1's triage kept, read by regex or by one model call; `scripts/run_week8.py`, `baselines`) so that every method is graded the same way. The statements in those records that Om did not review the runs are corrected by this entry. The original entries are left as written (append-only).
- **Outputs:** this entry; the week 8 fellow report updated to match.

## 2026-12-05 -- AI Debt Tracker: Week 8 review checks by Om Mali

- **Freeze check** (`scripts/run_week8.py check`): 48 frozen files, 0 changed.
- **Opening records** (`$AI_DEBT_DATA/week8/test_v1/opening/`): AMD (`0000002488-25-000108.json`): each bond's label carries its due year ("4.212% Senior Notes Due 2026") and `maturity_year` is filled (2026, 2028, 2030, 2032). Mastercard (`0001141391-*.json`, all four quarters): the bonds have a `maturity_year`, but the labels give only a year and the currency of the notes ("2024 USD Notes", "2023 USD Notes", "2022 EUR Notes"), not a due date, so the year recorded is not a due year.
- **Rejected record** (`week8/test_v1/episodes/42582-2025-09-30.json`, Goodyear): `signal_contract` is invalid, total debt -$1m below the minimum of 0. The record shows the totals but not why the total fell below zero; that cause (P70, P68) is the report's reading.
- **Open question from this review:** P69 in DESIGN.md says Mastercard's bonds were read with no year (24 of 24). The stored opening records show bonds with a year that is not a due date. To be reconciled in week 9, on dev.

## 2026-12-05 -- AI Debt Tracker: gate notes updated to "delegated and reviewed"

- **Change:** the week 3-8 gate notes in `DESIGN.md`, `docs/worklog.md` and `README.md` now say each week was delegated by Om Mali in advance, then reviewed and cleared by Om Mali on 2026-12-05 (entries above). The `manifests/week3_gate.json` ... `week8_gate.json` records are unchanged. No run.

## 2026-12-10 -- AI Debt Tracker: Week 3, statement by Om Mali

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 3.
- **Statement (Om Mali, recorded 2026-12-10):** Om approved and set the week's plan, and used Claude Code for parts of the work. During the week Om supervised Claude Code and read its outputs: Om reviewed the 50 triage labels (`docs/triage_labels.md`) and agreed with them, read the triage results (`docs/triage.md`), and decided to leave P38 and P39 open so that the next fresh held-out check would not be fitted to the reports that found them. Om spent the week's 18.0 project hours on this work (fellow time record, week of 2026-10-26).
- **What this changes:** the 2026-10-31 entry's "not reviewed" is superseded by this statement and by the 2026-12-05 gate clearance. `manifests/week3_gate.json` and `manifests/triage_labels.json` are left unedited: the labels file's hash is part of the week 3 check ("labels fixed before the run"), and its `labelled_by` field records who wrote the labels on 2026-10-31.
- **Open issues:** none new.

## 2026-12-10 -- AI Debt Tracker: Week 4, statement by Om Mali

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 4.
- **Statement (Om Mali, recorded 2026-12-10):** Om set and approved the week's plan, and used Claude Code for parts of the work. During the week Om supervised Claude Code and read its outputs: Om reviewed the event reader and the two baselines (B1, B2), reviewed the 50 fresh triage labels (`docs/triage_labels_w4.md`) and agreed with them, noting that the Applied Digital label ($150 m Macquarie financing) was wrong, read the reader results (`docs/reader.md`) and the failed fresh triage check (8 of 9, `docs/triage.md`), and reviewed the defects found (P41-P46 and the reader defects). Om decided that the failed triage check would not block Week 5: the miss (P46) is fixed and checked again on a fresh set in Week 5. Om spent the week's 18.0 project hours on this work (fellow time record, week of 2026-11-02).
- **What this changes:** the 2026-11-07 entry's "not reviewed" is superseded by this statement and by the 2026-12-05 gate clearance; `manifests/week4_gate.json` is left unedited as the record of that day.
- **Label files (weeks 3 and 4):** the `labelled_by` field of `manifests/triage_labels.json`, `triage_labels_w4.json` and `reader_truth.json` (and the same line in `docs/triage_labels.md`, `triage_labels_w4.md`, `reader_truth.md`, `reader.md`) now reads "labelled by Claude (Opus) ... reviewed by Om Mali" in place of "not reviewed by a human". No label value changed (checked against HEAD: every field except `labelled_by` is identical). The before-and-after-run hashes cited in the gate manifests are those of the files at the time, kept in git history.
- **Open issues:** none new.

## 2026-12-10 -- AI Debt Tracker: Week 5, statement by Om Mali

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 5.
- **Statement (Om Mali, recorded 2026-12-10):** Om set and approved the week's plan, and used Claude Code for parts of the work. Om worked on the fixes for the answer-key defects P41-P44, the triage defects P45-P46 and the event-reader defects P50-P52, with Claude Code writing the code changes. During the week Om supervised Claude Code and reviewed its outputs: the ledger engine, the self-checks and the LangGraph supervisor; the 50 fresh triage labels (`docs/triage_labels_w5.md`), which Om agreed with and found nothing wrong in; the episode results (`docs/episodes.md`) and the triage, reader and held-out checks (`docs/triage.md`, `docs/reader.md`, `docs/handcheck.md`); Claude's tracing of the 26 wrongly added bonds (P56-P58); and the P55 timing-bug fix on dev, with both runs reported. Om instructed the runs to resume after the memory stop. Om spent the week's 18.0 project hours on this work (fellow time record, week of 2026-11-09).
- **What this changes:** the 2026-11-13 entry's "not reviewed" is superseded by this statement and by the 2026-12-05 gate clearance; `manifests/week5_gate.json` is left unedited as the record of that day.
- **Label file:** the `labelled_by` field of `manifests/triage_labels_w5.json` (and `docs/triage_labels_w5.md`) now reads "reviewed by Om Mali, who agreed with them" in place of "delegated by Om Mali". No label value changed (checked against HEAD). `manifests/reader_truth_w5.json` (and `docs/reader.md`, line 7) likewise now reads "reviewed by Om Mali": Om reviewed the 27-instrument reader truth after it was written. No truth value changed (checked against HEAD).
- **Open issues:** none new.

## 2026-12-10 -- AI Debt Tracker: Week 6, statement by Om Mali

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 6.
- **Statement (Om Mali, recorded 2026-12-10):** Om set and approved the week's plan, and used Claude Code for parts of the work. Om worked on the merge-step fixes (P56-P58), the two triage false alarms (P53-P54) and the answer-key findings (P47, P49), with Claude Code writing the code changes, and reviewed those fixes. Om reviewed the opening-ledger reader and the investigators; read the opening-reader results (`docs/opening_reader.md`), the agent-start vs oracle-start gap, the self-catch rate and the investigator results (`docs/agent_start.md`); and reviewed the 5 held-out transcriptions (`docs/handcheck.md`). Om decided to leave P59 open, and to fix P61 on dev with both passes reported. Om instructed the runs to resume after the memory stop. Om spent the week's 18.0 project hours on this work (fellow time record, week of 2026-11-16).
- **What this changes:** the 2026-11-20 entry's "not reviewed" is superseded by this statement and by the 2026-12-05 gate clearance; `manifests/week6_gate.json` is left unedited as the record of that day. The held-out files in `manifests/handcheck/` keep their `reviewer` field (Claude's transcription check); Om's review is recorded here.
- **Open issues:** none new.

## 2026-12-10 -- AI Debt Tracker: Week 7, statement by Om Mali

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 7.
- **Statement (Om Mali, recorded 2026-12-10):** Om set and approved the week's plan, and used Claude Code for parts of the work. Om reviewed the opening-reader fixes (P62-P65), the fix that stops denominations and deal totals being read as bonds, the investigators that search older filings, and the P59 fix and its narrowing; reviewed the batch scheduler, the debt signals and the signal contract; reviewed the v1 freeze (`manifests/v1_freeze.json`); read the unattended-run results and v1's accuracy (`docs/v1_run.md`); and reviewed the 5 held-out transcriptions (`docs/handcheck.md`). Om cleared the week 7 gate with P68 open because the refused record is one of 95 and the defect is logged for week 9, decided to leave P66-P68 for week 9, and decided to hold off the v1 git tag. Om spent the week's 18.0 project hours on this work (fellow time record, week of 2026-11-23).
- **What this changes:** the 2026-11-27 entry's "not reviewed" is superseded by this statement and by the 2026-12-05 gate clearance; `manifests/week7_gate.json` is left unedited as the record of that day.
- **Open issues:** P66-P68 (week 9); the v1 git tag (Om's).

## 2026-12-10 -- AI Debt Tracker: Week 8, statement by Om Mali

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 8.
- **Statement (Om Mali, recorded 2026-12-10):** Om set and approved the week's plan and its check (DESIGN.md §11 week 8: run the frozen v1 once on the test split, run the baselines and ablations, and produce a complete results table with intervals and a cost table), and delegated parts of the work to Claude Code. Om reviewed the week 8 harness (`scripts/run_week8.py`: the freeze check before every run, the run variants, resumable runs), the ablation runs (A1-A4) and the B2 run; approved rebuilding B1 and B2 as full quarterly ledgers (entry "Week 8, correction from Om Mali"); had the test run resumed from its checkpoints after the two memory stops, and freed memory before the third session; and accepted running B2 and A2 on the AI-25 only. Om looked at both records the signal contract refused: Goodyear (entry "Week 8 review checks by Om Mali") and Occidental. Om spent the week's 18.0 project hours on this work (fellow time record, week of 2026-11-30).
- **What this changes:** adds to the 2026-12-05 correction and review-check entries; `manifests/week8_gate.json` is left unedited as the record of that day.
- **Open issues:** P66-P71 and v2 (week 9); the v1 git tag (Om's).

## 2026-12-10 -- AI Debt Tracker: gate notes updated to "plan approved, parts delegated, reviewed"

- **Change:** the week 3-8 gate notes in `DESIGN.md`, `docs/worklog.md`, `docs/feasibility.md` (its "decided by" column, which still read "Delegated ... not reviewed") and `README.md` now say Om Mali set and approved each week's plan, delegated parts of the work to Claude Code and reviewed it, and cleared the gate on 2026-12-05, citing this log and the 2026-12-10 statements. Each still points to `manifests/weekN_gate.json` as the status recorded at the time; those files are unchanged. No number changed; no run.

## 2026-12-10 -- AI Debt Tracker: Week 9, dev fixes, v2 on dev, debt_signals server (awaiting review)

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 9. Work requested by Om Mali; parts delegated to Claude Code. Om's review of it is pending: nothing below is a gate decision.
- **Code (v1-frozen files, so v2):** `graph/nodes/opening.py` (P69 maturity column, P72 dates in figures and unlabelled total rows, P70 `check_total`), `ledger/engine.py` (P68 repayment cap, a total below zero withheld), `ledger/checks.py` (`no_negative_total`). New: `mcp_servers/signals_core.py`, `mcp_servers/debt_signals.py`, `scripts/run_week9.py`, `scripts/week9_report.py`, `tests/test_week9.py`, `tests/test_debt_signals.py`. Tests: 206 passed.
- **Dev run:** `run_week9.py dev-openings` then `dev 4` -> `$AI_DEBT_DATA/week9/dev_v2/`: 95 of 95 episodes, 0 crashes, 2.8 min (v1's triage and readings copied in; openings re-read with v2's code, reusing v1's model answers where the tables were the same). Two earlier opening re-reads, made before two reader bugs were fixed, are kept beside it (`opening_try1_before_unlabelled_fix`, `opening_try2_before_column0_fix`).
- **Scored:** `run_week9.py score-dev` -> `docs/v2_dev.md`, `week9/dev_v2/failures.json`. L1 recall 85.8%, precision 93.8%, the same as v1 (paired +0.0); total within 2% 32 of 79 (v1 32, B0 40); signal contract 95 of 95 valid (v1 94). Opening readings: due years 610 -> 725 (115 from a maturity column); 6 opening totals changed (IBM 3, closer to the key, 2 still outside 2%; Core Scientific 3, by P70, not graded). B0 rebuilt from Week 6's agent-start openings as in Weeks 7-8 (v1's TeraWulf opening is a 10-Q/A the key does not hold).
- **Failure classes (§9.6, code):** 70 of 107 missed bonds are in three episodes whose start report itemises no bonds (Oracle, Intel, Cipher Mining) -> new defect **P73** (no walk-back for annual-only itemisers); 9 opening misses; 4 new bonds not added; of 47 wrong totals, 24 began with an opening total outside 2%.
- **New defects:** P72 (fixed in v2), P73 (open). P69's row-label half not done (no dev case; a label year can be a series year, per the 2026-12-05 review); for Om to decide.
- **debt_signals server:** four tools answered over stdio on `week8/test_v1`; largest answer over all 400 records 2.8 KB; the two refused records are reported as refused, with no number.
- **Not done:** the v2 freeze (`run_week9.py freeze`), the v2 test run, the v1 tag, the week 9 gate. The test split was not opened for any fix; one aggregate count on its openings (yearless bond-like instruments) was read when sizing P69.
- **Open issues:** P66, P67, P71, P73; P69 label half.

## 2026-12-10 -- AI Debt Tracker: Week 9, review and two decisions by Om Mali

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 9.
- **Review (Om Mali, 2026-12-10):** Om reviewed the week 9 code changes (P68, P69 column half, P70, P72, the `debt_signals` server) and `docs/v2_dev.md` as generated before P73, and found them good.
- **Decision 1, P69 row-label half:** leave as it is (option A). A due year is read from the label only when the label says so ("due 2026") or from a maturity column; a lone year in a label is not read, since it can be a series year (Mastercard). P69 stays partly open by decision.
- **Decision 2, P73:** fix it now, in v2, measured on dev only, before the v2 freeze.
- **Not a gate decision:** the week 9 gate, the v2 freeze approval and the v2 test run are still open.

## 2026-12-10 -- AI Debt Tracker: Week 9, P73 fixed and v2 re-run on dev

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §11 week 9, P73 (Om Mali's decision, entry above). Parts delegated to Claude Code.
- **Correction to the entry "Week 9, dev fixes, v2 on dev" above:** "70 of 107 missed bonds" should read **70 of 83** (583 L1 bonds, 500 matched; the 107 was a summing error). Also corrected in DESIGN.md and the worklog.
- **Code:** `graph/nodes/opening.py` `prefer_itemised` (P73: a quarterly opening listing under half the last annual report's bonds takes the annual bonds and keeps the latest loans and total); `scripts/run_week9.py` `choose_annual` and `with_annual` (reads the last 10-K before the latest report, cached like any opening). Tests: 210 passed.
- **Run 2** (`week9/dev_v2/run2_p73_before_double_sweep_fix/`, archived): 95 of 95, 0 crashes, 8.1 min, 22 annual reports read with the model. L1 recall 96.2%, but Dell 2024-12-31 and Oracle 2025-03-31 totals got worse: annual bonds due in 2024 were swept and subtracted from a latest total that already excluded them. Fixed: with the latest total, such bonds are dropped, not subtracted (a bond due late in the latest report's year and still owed is then kept in error; due years cannot tell).
- **Run 3** (`week9/dev_v2/`, current): 95 of 95, 0 crashes, 2.0 min. `score-dev` -> `docs/v2_dev.md`: L1 recall 96.2% (v1 85.8%, B0 90.9%), precision 93.7%; paired v2 - B0 +5.3 points (+3.0 to +7.9); missed bonds 83 -> 22; totals within 2% 32 of 79 (v1 32); 14 episodes took their bonds from the annual report; signal contract 95 of 95. L2 precision 88.8% -> 72.4% (Meta's two episodes now hold the 10-K's single notes against a key of offerings; matches unchanged): for Om to check. The first pre-P73 run is archived as `run1_before_p73/`.
- **Open:** Om's review of P73's results; the v1 tag; the v2 freeze and its approval; the v2 test run; the week 9 gate.

## 2026-12-10 -- AI Debt Tracker: Week 9, Meta check by Om Mali and the P73 offering rule

- **Check (Om Mali, 2026-12-10):** Om compared Meta's P73 result with Meta's 2023 10-K and found it good: the 9 notes v2 took (2027-2063) are the 10-K's own list, and they make up the August 2022 ($10.0bn) and May 2023 ($8.5bn) offerings. So in Meta 2024-12-31, which already held those offerings, the switch listed $18.5bn twice.
- **Decision (Om Mali):** P73 does not switch when the latest report lists offerings. Code: `prefer_itemised` in `graph/nodes/opening.py`; one new test (211 passed).
- **Run 4** (`week9/dev_v2/`, current; run 3 archived as `run3_p73_before_offering_rule/`): 95 of 95, 0 crashes, 1.7 min, Ollama started for the run (investigators call the model) and stopped after it. `score-dev` -> `docs/v2_dev.md`: L1 recall 96.2%, precision 93.7% (unchanged by this rule); 13 episodes switched (Meta 2024-12-31 no longer); L2 precision 88.8% (v1) -> 79.8% (run 3: 72.4%), matches unchanged; the remaining L2 drop is Meta 2024-09-30's single notes, graded against a key of offerings.
- **Noted, not fixed:** Meta's opening ledgers (v1 and v2) also hold six "other" lines from the stockholders' equity table ("Net income", "Balances at beginning of period"); they are not bonds and not in the total. Logged as P74 in DESIGN.md (open).
- **Open:** the v1 tag; the v2 freeze and its approval; the v2 test run; the week 9 gate.

## 2026-12-10 -- AI Debt Tracker: Week 9, v2 frozen and the v2 test run approved by Om Mali

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §9.5 and §11 week 9. Parts delegated to Claude Code.
- **Done by Om Mali:** tagged `v1` on 06ef1e3 (before week 9) and committed the week 9 work as d10552d.
- **Freeze:** `scripts/run_week9.py freeze` -> `manifests/v2_freeze.json`: 53 files, tree `66e86502d9dc136b…`; 4 changed since v1 (`eval/grader.py`, changed in week 7 after the v1 freeze; `opening.py`, `checks.py`, `engine.py`) and 5 new. Model `qwen3:4b`, digest `359d7dd4bcdab3d8…`, the same as v1's. `check`: no file changed, model the same.
- **Gate decision (Om Mali, 2026-12-10):** the v2 test run is approved; recorded as `test_run_approved_by` in `manifests/v2_freeze.json`. The run is v2's single run on the 400 test episodes, into `week9/test_v2/`, reusing v1's triage and readings and v1's opening model answers where the tables are the same. Ollama started for the run.
- **Open:** the run's result, its grading against v1 on test, the classification of test failures, the v2 tag, the week 9 gate.

## 2026-12-10 -- AI Debt Tracker: Week 9, v2 run once on the test split

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §9.5, v2 as frozen in `manifests/v2_freeze.json` (approved by Om Mali, entry above). Run by Claude Code.
- **Command:** `scripts/run_week9.py test` (4 workers) -> `week9/test_v2/` in the data folder. Copied 2,648 triage results and readings from `week8/test_v1/`; all 400 opening model answers reused (tables unchanged).
- **Result:** 400 of 400 episodes, 0 crashes, 30.6 min (v1: 3.1 h, mostly model calls now cached); 400 signal files; sector quarters 12, invalid 0. P73 took bonds from the annual report in 20 episodes (8 companies). Ollama started for the run and stopped after it.
- **Not yet done:** grading v2 against v1 and B0 on test (needs a score-test step, not written yet), the classification of test failures, Om's review, the v2 tag, the week 9 gate.

## 2026-12-11 -- AI Debt Tracker: Week 9, v2 graded on the test split

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §9.5, §9.6. Delegated to Claude Code at Om Mali's request; for Om's review.
- **Code:** `scripts/week9_report.py` `score_test` (new; not in the v2 freeze, reads saved records only), run as `python scripts/week9_report.py score-test` -> `docs/v2_test.md`, `week9/test_v2/grades.json`, `week9/test_v2/failures.json` (data folder). Grades with Week 8's `week8_report.grade`; v1, B0 and B1 regrade to Week 8's figures exactly (73.8%, 91.6%, 95.7%).
- **Result:** L1 recall v2 79.1% (75.0-83.1) vs v1 73.8%, paired +5.3 points (+2.3 to +9.0); precision 89.1% vs 91.0%, paired -2.0 (-4.3 to -0.3). AI-25 92.7% (v2 - B0 +3.6, -0.6 to +8.3); generalisation set 75.9% (v2 - B0 -16.3, -21.4 to -11.9). Totals within 2% 135 of 358 (v1 133). Contract refused 0 (v1 2). Seven companies matched more bonds, none fewer.
- **Found, for Om:** the precision drop is mostly P73 at Hertz (+59 extra bonds): its 10-K lists its vehicle-financing and asset-backed notes, which the key does not hold. Whether they are in scope is a human decision; not changed.
- **Docs:** DESIGN.md (§9.3 paragraph, P73 row, §17), README, worklog.
- **Open:** Om's review of `docs/v2_test.md`, the v2 tag, the week 9 gate.

## 2026-12-11 -- AI Debt Tracker: Week 9, test report reviewed and the Hertz scope decided by Om Mali

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §9.5, §9.6, P73.
- **Review (Om Mali, 2026-12-11):** Om reviewed `docs/v2_test.md` and found it good.
- **Decision (Om Mali, 2026-12-11), option A:** Hertz's vehicle-financing and asset-backed (securitisation) notes, taken by P73 from its 10-K, are out of the tracker's scope, as in the answer key (week 1: securitisation series outside the universe). The precision drop they cause is a scope mismatch, not a reading error.
- **Recorded:** new defect P75 in DESIGN.md (open, for v3: P73 should skip securitisation series when it copies an annual report's bonds). v2's test result stands as run; no code under the v2 freeze changed. One paragraph added to `docs/v2_test.md` (via `scripts/week9_report.py`, regenerated); worklog updated.
- **Open:** the v2 tag, the week 9 gate.

## 2026-12-11 -- AI Debt Tracker: Week 9 gate CLEARED by Om Mali

- **Gate:** week 9 check, `data/raw/AI_Debt_Tracker/manifests/week9_gate.json` -- v1 and v2 results both recorded; the `debt_signals` MCP server answers its four tools with bounded output (DESIGN.md §11).
- **Cleared by:** Om Mali, 2026-12-11, after reviewing the code changes and `docs/v2_dev.md` (2026-12-10), Meta's P73 result against its 10-K (2026-12-10) and `docs/v2_test.md` (2026-12-11). Parts of the work were delegated to Claude Code and reviewed by Om.
- **Measured:** v1 `docs/test_results.md`; v2 on dev `docs/v2_dev.md` (96.2% vs v1 85.8%); v2 once on test `docs/v2_test.md` (79.1% vs v1 73.8%, paired +5.3, +2.3 to +9.0; precision 89.1% vs 91.0%); failures classified by code; `debt_signals` largest answer 2.8 KB. 211 tests pass; conformance passes. Condition: met.
- **Decisions in the record:** P69 label year left unread; P73 fixed in v2, not when the latest report lists offerings; v2 test run approved; Hertz's securitisation notes out of scope (P75, v3).
- **Carried forward:** v2 below B0 on the generalisation set (opening-ledger misses); P75, P74, P66, P67, P71 open; the v2 tag (owner's).

## 2026-12-18 -- AI Debt Tracker: Week 10, notes data for October and November 2026

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §3.1 D4 (answer key). Run by Claude Code at Om Mali's request.
- **Command:** `ai_debt_tracker.eval.fsn` download, then `extract_month` for 2026_10 and 2026_11 (the parallel extract in the module's main failed on Windows process pickling; re-run one month at a time, no code changed).
- **Result:** 2026_10: 1,015 periodic filings, 15,761 debt dimensions, 63,119 numeric facts; 2026_11: 4,297 filings, 50,197 dimensions, 217,698 facts. Week 9's test grades regraded byte-identical with the new months; `docs/v2_test.md` unchanged.

## 2026-12-18 -- AI Debt Tracker: Week 10, live mode and the Q3 2026 replay

- **Recipe:** DESIGN.md §7.6, §9.5, §11 week 10. v2 as frozen (`manifests/v2_freeze.json`; `scripts/live.py check`: 0 files changed, model digest the same). Run by Claude Code.
- **Code (new, not in the v2 freeze):** `scripts/live.py` (episodes, replay, now, notes, grade, daily), `scripts/live_report.py`, `scripts/demo.py`, `contracts/signals_1.0.schema.json`, `tests/test_live.py` (3 tests).
- **Episodes:** `live.py episodes` -> `manifests/live_q3.csv`, 99 companies with a Q3 2026 report in EDGAR's index (1 had none yet).
- **Replay:** `live.py replay 4` -> `week10/live_q3/` (data folder): 99 of 99, 0 crashes, 73.3 min; 3,147 saved decisions copied from week 9's test run. Each company cut off at the acceptance of its Q3 report.
- **Graded:** `live.py grade` -> `docs/live.md`, `week10/live_grades.json`: 91 graded, 8 waiting for the December notes data. L1 recall v2 81.4% (72.4-88.9), B0 95.7%, B1 98.9%; paired v2 - B0 -13.1 (-21.8 to -5.6), v2 - B1 -16.3 (-24.9 to -9.5). AI-25 v2 99.0% vs B0 89.7% (+9.3, +0.0 to +20.3; 9 L1 episodes). Generalisation set v2 79.1%, v2 - B0 -16.0. Contract 1.0: 99 of 99 valid. Self-catch 21 of 54.
- **Daily run:** `live.py now 4` -> `week10/live/2026-12-18/`: 25 of 25 AI-25 companies as of 2026-12-18T12:16, 0 crashes, 19.0 min (598 decisions copied from the replay; a first start was stopped after a few minutes to add that copy and restarted, no episode had finished). A second run at 12:35 carried all 25 over. 25 ledgers wait for their reports (23 for 2026-12-31, 2 for 2027-03-31).
- **Demo:** `demo.py --write` -> `docs/demo.md` (AMD, Q3 2026). `demo.py --fresh` with an empty data folder: notes data downloaded, episode run from scratch in 121 s, transcript identical. Ollama started for these runs and stopped after.
- **Docs:** `proposal.md`, `system_architecture.md`, `data_architecture.md`, `docs/findings.md`, DESIGN.md (§4.2, §7.6, §9.3, §14, §17), README (status, *Run it yourself*, Reproducing Week 10), worklog, `.env.example` (model line). 214 tests pass; conformance passes.
- **Open:** Om's review; the decision on contract 1.0; the week 10 gate (`manifests/week10_gate.json`, PENDING); scheduling the daily job; the PR (owner's).

## 2026-12-18 -- AI Debt Tracker: Week 10 reviewed and gate CLEARED by Om Mali

- **Gate:** week 10 check, `data/raw/AI_Debt_Tracker/manifests/week10_gate.json` -- someone else can run the demo from the README; the first live episode is graded automatically (DESIGN.md §11).
- **Review (Om Mali, 2026-12-18):** Om reviewed `docs/live.md`, `docs/findings.md` and `docs/demo.md` and found them good. Parts of the work were delegated to Claude Code and reviewed by Om.
- **Decisions (Om Mali, 2026-12-18):** (1) contract 1.0 frozen as proposed (`contracts/signals_1.0.schema.json`, the draft's rules); (2) option A: the Q3 2026 replay counts as the first live episodes graded automatically, recorded as a replay -- the first grade of a ledger made before its report existed is carried forward to the daily runs; (3) option A: the demo check is met by the `demo.py --fresh` run from an empty data folder.
- **Measured:** replay 99 of 99, 91 graded (v2 81.4%, B0 95.7%, B1 98.9%; AI-25 99.0% vs B0 89.7%); daily run 25 of 25; contract 1.0 valid for every live record; fresh demo identical to `docs/demo.md`; 214 tests; conformance passes. Condition: met.
- **Carried forward:** v2 below B0 and B1 outside the AI-25; 8 replay episodes and 25 daily ledgers waiting for their reports; P75, P74, P66, P67, P71 open; the quarterly note not written. Owner's: scheduling the daily job, the PR.

## 2026-12-18 -- AI Debt Tracker: Week 10, the daily job scheduled

- **Recipe:** DESIGN.md §7.6. Scheduled by Claude Code at Om Mali's request (2026-12-18).
- **Code:** `data/raw/AI_Debt_Tracker/scripts/live_daily.ps1` (new): reads the paths from `.env`, starts Ollama if it is not running, runs `scripts/live.py daily 4`, stops only the Ollama it started; log `logs/live_daily_<date>.log` in the data folder.
- **Schedule:** Windows Task Scheduler task "AI Debt Tracker daily", daily at 09:00, runs late if the machine was off (StartWhenAvailable), at most 3 hours, one instance at a time, as the logged-in user. First scheduled run 2026-12-19 09:00.
- **Tested:** by hand (exit 0, 66 s) and once through the scheduler (last result 0): notes data up to date (2026_11); 25 companies, 0 to run, 25 carried over; the live report regraded; Ollama stopped after both.
- **Not changed:** v2's frozen files; the cleared week 10 gate.

## 2026-12-25 -- AI Debt Tracker: the daily job, 19 to 25 December

- **Recipe:** `data/raw/AI_Debt_Tracker/DESIGN.md` §7.6; scheduled task "AI Debt Tracker daily" (`scripts/live_daily.ps1`). Read by Claude Code from the job's logs (`logs/live_daily_<date>.log` in the data folder).
- **2026-12-19, 2026-12-20:** failed before running anything: another Ollama was already running on port 11434 without `qwen3:4b` (not the project's model directory). Nothing was written.
- **2026-12-21 to 2026-12-25:** exit 0 each day; notes data still up to 2026_11 (December's not yet published). New filings re-ran Core Scientific (22nd), Vistra (22nd and 23rd), Marvell and Constellation Energy (23rd): 5 episodes, 0 crashes; the rest carried over. `docs/live.md` regenerated each day. Graded: 0 (8 replay episodes and 25 daily ledgers waiting).

## 2026-12-25 -- AI Debt Tracker: daily job fixed for another Ollama on the machine

- **Code:** `data/raw/AI_Debt_Tracker/scripts/live_daily.ps1`: if the Ollama on 11434 lacks `qwen3:4b`, the job leaves it alone, starts the project's own Ollama on a second port (`OLLAMA_JOB_PORT` in `.env`, default 11435) and points `live.py` at it through `OLLAMA_HOST` (read by `config.py`). v2's frozen files unchanged.
- **Tested:** a model-less Ollama started on 11434 by Claude Code as a stand-in; the job used its own on 11435, `live.py daily` exit 0 (25 carried over; the freeze check passed through the second port), stopped only the Ollama it started; the stand-in stopped after. No Ollama left running.

## 2026-12-25 -- AI Debt Tracker: the quarterly note for Q3 2026 (awaiting review)

- **Recipe:** DESIGN.md §2 item 4, §4.2 (the human-readable note, not done in week 10). Built by Claude Code at Om Mali's request.
- **Code:** `data/raw/AI_Debt_Tracker/scripts/quarterly_note.py` (write, check), `tests/test_quarterly_note.py` (4 tests; 218 pass).
- **Output:** `docs/notes/2026-Q3.md` from the replay's contract 1.0 records and the grader's results: 25 of 25 AI-25 records valid; 19 graded, 6 waiting; 96 of 97 bonds found in the 9 quarters graded bond by bond; totals within 2% for 6 of 17; 9 companies' zero "due in 12 months" flagged as undercounts (bonds with no due year).
- **Check:** `quarterly_note.py check` reads every table cell back and compares it with the records: pass. Break test (one total changed, one invented row): 3 mismatches, exit 1; restored: pass. Conformance passes.
- **Open:** Om's review; the next-step decision (`manifests/week11_gate.json`, PENDING).

## 2026-12-25 -- AI Debt Tracker: quarterly note reviewed by Om Mali

- **Review (Om Mali, 2026-12-25):** Om reviewed `data/raw/AI_Debt_Tracker/docs/notes/2026-Q3.md` and found it clear.
- **Open:** the next-step decision (A, B or C in `manifests/week11_gate.json`); the week 11 gate stays PENDING until then.

## 2026-12-25 -- AI Debt Tracker: six-week extension approved by Om Mali; week 11 started

- **Decision (Om Mali, 2026-12-25):** the project is extended by six weeks, weeks 11 to 16, ending 2027-01-31; the plan is in `data/raw/AI_Debt_Tracker/DESIGN.md` §11.1. The next-step choice of the week 11 gate is settled by it (step A, v3, inside the extension).
- **Week 11 work started** (Claude Code, at Om's request): `scripts/run_week11.py episodes` -> `manifests/gen_dev.csv`: a practice set for the 75 generalisation companies from the dev window (Sep 2024 - Jun 2025), since the dev split holds only the AI-25: 300 episodes, 75 companies (L1 263, L2 4, L3 33; P19 4; none dropped). `run_week11.py run 4`: v2 as frozen on it, started (Ollama started for the run). dev.csv and test.csv unchanged; no test quarter used.

## 2026-12-25 -- AI Debt Tracker: week 11, v2 measured on the non-AI practice set

- **Run:** `scripts/run_week11.py run 4`: v2 as frozen (`manifests/v2_freeze.json`) on `manifests/gen_dev.csv`: 300 of 300 episodes, 0 crashes, 227.3 minutes; outputs under `$AI_DEBT_DATA/week11/gen_dev_v2/`. The Ollama started for the run was stopped after it.
- **Grade:** `run_week11.py grade` -> `data/raw/AI_Debt_Tracker/docs/gen_dev.md` and `$AI_DEBT_DATA/week11/gen_dev_grades.json`. 249 episodes graded bond by bond: v2 L1 recall 77.2% (71.9-81.7), precision 92.3%; B0 recall 93.8%, precision 92.4%; paired v2 - B0 recall -16.6 points (-21.7 to -12.2), precision -0.1 (-2.0 to +1.8). Totals within 2%: v2 87 of 267, B0 119 of 267.
- **Failures:** the largest class is still the opening ledger: 621 bonds in the start report never reach it. Broken down by code: rows read, none kept as bonds 257; bonds read with years, but not these 214; rows read, most kept as 'other' 86; a different report read 42; nothing read 22. 240 opening rows whose label names a coupon or notes and a due year were kept as offering, facility or other (Devon 47, O'Reilly 35, Danaher 32, QVC 30): candidates, counted by pattern.
- **P75:** Hertz's ledgers hold securitisation series as bonds in all 4 practice episodes (7 to 17 rows each), and in 3 of the 4 without a P73 switch, so the fix must cover every opening reading. Hertz is graded L3 in this window (no bond-by-bond key), so its effect on recall and precision cannot be graded here. No other company holds such series as bonds (receivables facilities elsewhere are kept as facilities); the AI-25 dev ledgers (week 9) hold none.
- **Fixed during the week:** the first breakdown put 579 misses under "debt table found, nothing read": the classifier looked for rows in the saved opening reading, which keeps only tables and totals. It now reads the opening ledger; the table above is the corrected one.
- **Open:** which failure classes v3 fixes -- Om Mali (`manifests/week11_gate.json`, PENDING).

## 2026-12-25 -- AI Debt Tracker: week 11 gate cleared by Om Mali; v3 fixes chosen

- **Review (Om Mali, 2026-12-25):** `data/raw/AI_Debt_Tracker/docs/gen_dev.md` reviewed and found good.
- **Decision (Om Mali, 2026-12-25):** v3's fixes for week 12: (1) keep opening rows that name a coupon or notes and a due year as bonds; (2) P75: leave securitisation and asset-backed series out at every opening reading, not only P73's switch; (3) the remaining opening misses after (1). Measured on the non-AI practice set and the AI-25 dev split only (DESIGN.md §11.1).
- **Gate:** `manifests/week11_gate.json` CLEARED by Om Mali, 2026-12-25.

## 2027-01-01 -- AI Debt Tracker: the daily job on 2027-01-01, interrupted

- **Run:** the scheduled job started at 11:58 and stopped before `live.py` wrote anything; Task Scheduler's last result is 0xC000013A (the process was ended, as when its console is closed). The Ollama it started on port 11435 was left running (not stopped by the job, since the job ended). Run again by hand at 18:12 (entry below).

## 2027-01-01 -- AI Debt Tracker: week 12, the daily job moved to a frozen copy of v2

- **New:** `data/raw/AI_Debt_Tracker/scripts/v2_copy.py`. `make` refuses unless the tree is v2 as frozen, then copies src/, scripts/, contracts/, manifests/, the root metadata and .env to AI_DEBT_V2_DIR (the local .env; outside the repository) with `copy_manifest.json`; `check` compares the copy with `manifests/v2_freeze.json` and the copy manifest. Result: 53 of 53 v2 files match, 145 files copied.
- **Changed:** `scripts/live_daily.ps1` runs `live.py daily` from the copy when AI_DEBT_V2_DIR is set, and copies the day's `docs/live.md` back; `.env.example` documents AI_DEBT_V2_DIR.
- **Check:** the job run by hand from the copy (2027-01-01 18:12): exit 0; 25 companies, 1 run, 24 unchanged; v2's freeze check passed in the copy; `docs/live.md` copied back. It used the Ollama already on port 11435 and left it running. The December 2026 notes data is not out yet.

## 2027-01-01 -- AI Debt Tracker: week 12, v3 measured on the practice sets

- **Fixes** (chosen by Om Mali, 2026-12-25), all in `src/ai_debt_tracker/graph/nodes/opening.py`, marked v3; the shared label parser, answer key and grader unchanged: (1) a label's effective rate or bracketed note no longer makes a bond an offering; a due date with a day is read; a label naming a note with coupon and due year outweighs the model's loan kind; (2) P75: securitisation and asset-backed series kept as "other" wherever an opening is read; (3) a due date under a maturity header that does not line up with the data rows (HF Sinclair, Optimum), not on rows naming a loan, financing, facility, lease or "other".
- **Runs:** `scripts/run_week12.py openings` re-read 112 (dev) and 359 (practice set) opening reports, the model's saved answer reused for all (asked again 0); `run`: dev 95 of 95 and practice set 300 of 300, 0 crashes, v2's triage and readings copied in, investigators live (Ollama on port 11435). `grade` -> `data/raw/AI_Debt_Tracker/docs/v3_dev.md`, `$AI_DEBT_DATA/week12/v3_grades.json`.
- **Result, practice set:** v3 L1 recall 87.2% (83.6-90.4) vs v2 77.2%; paired +9.9 points (+6.7 to +13.5), precision +0.3 (-0.0 to +0.7). Still below B0 (93.8%): -6.7 (-10.3 to -3.5). Opening misses 621 -> 345; Hertz securitisation series held as bonds 4 episodes -> 0.
- **Result, AI-25 dev:** recall unchanged (96.2%); precision 93.5% vs 93.7% (-0.2, -0.6 to +0.0; Core Scientific -1).
- **Tries (all on practice data; earlier runs kept under `$AI_DEBT_DATA/week12/try1_fixes_1_2/` and `try2_fix3_loans_as_bonds/`):** fixes 1-2 alone +6.8 points (+4.2 to +9.8); fix 3 added +9.9, but on dev it read Core Scientific's loans as bonds (-10 matched minus extra, precision -1.4); fix 3 then kept off rows naming a loan: the result above.
- **Checks:** 8 new tests (`tests/test_opening_v3.py`), 226 pass.
- **Open:** Om's review of `docs/v3_dev.md`; the v3 freeze; the week 12 gate (`manifests/week12_gate.json`, PENDING).

## 2027-01-01 -- AI Debt Tracker: v3 frozen; week 12 gate cleared by Om Mali

- **Review (Om Mali, 2027-01-01):** `data/raw/AI_Debt_Tracker/docs/v3_dev.md` reviewed and found good.
- **Freeze:** `scripts/run_week12.py freeze 2027-01-01` -> `data/raw/AI_Debt_Tracker/manifests/v3_freeze.json`: 56 files; changed since v2: the opening reader; new since v2: `manifests/gen_dev.csv`, `scripts/run_week11.py`, `scripts/run_week12.py`; tree sha256 3a24d121...; model qwen3:4b, digest 359d7dd4.... `check`: frozen, nothing changed, model the same. The git tag is the owner's.
- **Decision (Om Mali, 2027-01-01):** v3 frozen as measured, to be run once on the Q3 2026 replay in week 13.
- **Gate:** `manifests/week12_gate.json` CLEARED by Om Mali, 2027-01-01.
