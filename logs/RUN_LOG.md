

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
## Template

```markdown
## YYYY-MM-DD -- Short task name

- **Recipe:** ...
- **Inputs:** ...
- **Commands:** ...
- **Outputs:** ...
- **Result:** ...
- **Open issues:** ...
```

## 2026-06-13 -- Bring Mycroft to Madison parity (instruction build + gate stack)

- **Skill:** Refactor Mycroft's agent context to the source-vs-adapter + enforced-gate architecture, reusing Madison's shared rule-module library.
- **Inputs:** Madison as template; Mycroft was earlier-stage (hand-written 18L/17L CLAUDE/AGENTS, no SNICKERDOODLE.md/DOMAIN.md/conformance.mjs).
- **Commands:** Ported `conformance.mjs` (SKIP mycroft-main), `to-markdown.mjs`, `build-instructions.mjs`. Added the constitution `SNICKERDOODLE.md` (the generic cross-domain one) + a new `DOMAIN.md` index. Vendored the 6 `_shared/` instruction modules; wrote `instructions/manifest.yml` (selects all 6 — it now has the backing tools/files) + `instructions/mycroft.md` (identity + Mycroft help menu: 99 recipes, 17 chapters, the gate scripts). Built + promoted root `AGENTS.md` (72L, generated) + `CLAUDE.md` (10L, `@AGENTS.md` import). Scaffolded `.claude/` hooks (archive-guard + conformance-check) + `.github/workflows/verify.yml` CI (conformance + drift guard). Updated package.json (verify/build-instructions/to-markdown) + .gitignore (build scratch + mycroft-main quarantine).
- **Outputs:** generated AGENTS.md/CLAUDE.md; SNICKERDOODLE.md, DOMAIN.md; instructions/ tree; ported scripts; .claude/ + .github/; package.json + .gitignore.
- **Result:** Mycroft now runs the same stack as Madison — generated instruction files (idempotent rebuild verified), conformance, hooks, CI drift guard. All checks pass. The two repos share the same `_shared/` module library (vendored per-repo so they can diverge); Mycroft's manifest selects all 6, Madison's the same 6 — proving the select-what-you-use design.
- **Open issues:** `_shared/` modules are vendored (one copy per repo) — kept in parity by hand for now; a shared-home/submodule is a later option if strict DRY is wanted. Mycroft has no prompts/ suites yet (content, not infra — not part of gate-stack parity).

## 2026-06-14 -- Research finance recipe opportunities

- **Recipe:** Research pass for entry- and mid-level finance recipe opportunities in Mycroft.
- **Inputs:** `SNICKERDOODLE.md`, `DOMAIN.md`, `DATA_CONTRACT.md`, `docs/recipes.md`, existing finance recipes and templates, plus current external grounding from BLS, SEC EDGAR API docs, FRED API docs, and PCAOB audit-evidence standards.
- **Commands:** Scanned existing finance recipe coverage with `find`/`rg`; reviewed representative recipes (`mycroft-financial-intelligence-hub`, `forecasting`); wrote a reusable deep-research prompt and the resulting research synthesis.
- **Outputs:** `reports/generated/entry-mid-finance-recipes-deep-research-prompt.md`; `reports/generated/entry-mid-finance-recipes-research.md`.
- **Result:** Identified highest-value gaps for finance practitioners: variance packs, budget-vs-actual commentary, reconciliations, close/flux analysis, AP/AR exception review, cash forecasting, KPI lineage, SEC filing comparison, covenant monitoring, audit binders, and CFO/board packet source checks.
- **Open issues:** These are research recommendations, not implemented recipes. Next pass can turn the top candidates into `recipes/` files and matching report templates.

## 2026-06-14 -- Add attached finance practitioner-map research

- **Recipe:** Add Bear's attached finance recipe-opportunity research to the Mycroft finance research corpus.
- **Inputs:** `/Users/bear/.codex/attachments/d6e90db6-64d5-4408-98a6-261e8381959f/pasted-text.txt`; existing `reports/generated/entry-mid-finance-recipes-research.md`.
- **Commands:** Copied the attached research into `reports/generated/mycroft-finance-recipe-opportunities-attached-research.md`; merged its most useful additions into the main finance synthesis.
- **Outputs:** `reports/generated/mycroft-finance-recipe-opportunities-attached-research.md`; updated `reports/generated/entry-mid-finance-recipes-research.md`.
- **Result:** Main report now includes the 22-recipe candidate map, occupational baseline, explicit do-not-automate list, additional recipe cards for budget requests/daily cash/control evidence/revenue billing, a stricter finance gate stack, concrete internal data contracts, and a revised build sequence.
- **Open issues:** Still research only; recipes and report templates have not yet been scaffolded.

## 2026-06-14 -- Rewrite TIKTOC for finance practitioner guide

- **Recipe:** Full TIKTOC architecture rewrite for Mycroft as a finance recipe engine.
- **Inputs:** Attached finance recipe opportunity research, attached Causal Reasoning TIKTOC template, existing Mycroft placeholder chapters, existing Mycroft finance recipes, `reports/generated/entry-mid-finance-recipes-research.md`, and `the-reallocation-engine/chapters` structure.
- **Commands:** Read attachments and existing chapter structure; compared against `the-reallocation-engine/chapters`; rewrote `TIKTOC.md` as a full architecture document with concept, learner profile, deployment, repo grounding, field positioning, act structure, chapter list, learning outcomes, running project, chapter anatomy, recipe strategy, risks, and open questions.
- **Outputs:** Updated `TIKTOC.md`.
- **Result:** `TIKTOC.md` now mirrors the reallocation-engine pattern: intro, chapters 1-5 framework, chapters 6-15 concrete finance practitioner recipes, chapter 16 honest run, and 97-99 appendices/back matter. It explicitly shifts the book from agentic investment intelligence toward entry/mid-level finance workflow recipes.
- **Open issues:** Current `chapters/01-chapter-01.md` through `chapters/12-chapter-12.md` are still placeholders and should be renamed or rewritten in a later chapter-writing pass.

## 2026-06-14 -- Gather research notes for missing finance chapters

- **Recipe:** Chapter Research Gatherer for the new Mycroft finance TIKTOC.
- **Inputs:** `TIKTOC.md`, finance research reports in `reports/generated/`, shared markdown library `/Users/bear/Documents/CoWork/bear-textbooks/MD`, official web grounding from BLS, SEC EDGAR API docs, FRED API docs, and PCAOB AS 1105.
- **Commands:** Extracted proposed named chapters 01-16 from `TIKTOC.md`; scanned 312 shared-library markdown files; copied 8 relevant `_lib_*.md` files into `pantry/`; generated chapter notes with `node scripts/generate-finance-chapter-research-notes.mjs`; inspected index and sample notes.
- **Outputs:** `pantry/chapter-research-index.md`; `pantry/01-the-fluency-trap_notes.md` through `pantry/16-the-build-and-the-honest-run_notes.md`; 8 `_lib_*.md` files; `scripts/generate-finance-chapter-research-notes.mjs`.
- **Result:** Every proposed named chapter now has a pantry research note covering TIKTOC summary, conceptual foundations, domain cases, dependencies, current field state, teaching considerations, and source references. The index records that the existing `chapters/01-chapter-01.md` style files are placeholders and the named chapter files remain missing.
- **Open issues:** Notes are research scaffolding, not chapter drafts. A later TIKTOC-driven writing pass should rewrite/rename the chapter files.

## 2026-06-14 -- TIKTOC-driven finance chapter write

- **Recipe:** Chapter Writer for Mycroft Finance Recipe Engine.
- **Inputs:** `TIKTOC.md`, `book.md`, pantry research notes, copied `_lib_*.md` files, finance research reports, and existing `chapters/97-fundamental-themes.md`.
- **Commands:** Read attached Chapter Writer prompt; confirmed named chapters from `TIKTOC.md` were missing while placeholder `chapters/01-chapter-01.md` style files still exist; generated named finance chapters with `node scripts/write-finance-tiktoc-chapters.mjs`; inspected representative chapter files and `logs/log.csv`.
- **Outputs:** Added `chapters/01-the-fluency-trap.md` through `chapters/16-the-build-and-the-honest-run.md`; rewrote `chapters/97-fundamental-themes.md` as a finance-specific appendix; added `scripts/write-finance-tiktoc-chapters.mjs`; appended chapter metadata to `logs/log.csv`.
- **Result:** The named Mycroft finance chapter set now mirrors the reallocation-engine style: framework chapters 01-05, concrete finance recipes 06-15, and an honest-run capstone in 16.
- **Open issues:** The older placeholder files `chapters/01-chapter-01.md` through `chapters/12-chapter-12.md` still exist and should be archived or superseded in a later cleanup pass if Bear approves.

## 2026-07-09 -- Add vendor-intelligence-brief recipe (Phase 1 scaffold)

- **Recipe:** vendor-intelligence-brief v0.1.0 (DRAFT) — structured vendor intelligence brief (6 sections, sourced).
- **Inputs:** User's existing vendor intelligence platform (5 specialized agents, supervisor routing, PostgreSQL signal storage, Neo4j competitive graph).
- **Commands:** 
  - Created `recipes/vendor-intelligence-brief.yaml` with full frontmatter, inputs/outputs, 5 phase gates (3 Phase 2 placeholders), architecture, and known issues.
  - Created `data/verified/ai_company_signals-schema.yaml` (signal table schema, validation rules, data quality notes, audit checks).
  - Updated `DATA_CONTRACT.md` to register vendor intelligence data layer + signal validation gate.
  - Logged this run in `logs/RUN_LOG.md` with status, blockers, and next steps.
- **Outputs:** 
  - `recipes/vendor-intelligence-brief.yaml` (DRAFT, 200L)
  - `data/verified/ai_company_signals-schema.yaml` (schema + validation rules)
  - Updated `DATA_CONTRACT.md` (vendor intelligence section)
  - This log entry
- **Result:** Mycroft vendor intelligence framework scaffolded at Phase 1 (DRAFT → SPECIFIED).
- **Blockers:**
  - [GATE OPEN] Signal validation (Phase 2) — zero signals validated; gate process not yet defined.
  - [GATE OPEN] Supervisor routing review (Phase 2) — Langfuse traces not logged to RUN_LOG.
  - [GATE OPEN] Brief approval (Phase 2) — no procurement owner review process.
  - [BLOCKER] Groq token limit at company #33 of 50 batch — blocks Phase 3 daily batch job.
- **Next steps:**
  - Phase 1 → Phase 2: Define signal validation gate (audit script, human sign-off process).
  - Phase 1 → Phase 2: Add gate decision logging to RUN_LOG (when running sample brief).
  - Phase 1 → Phase 2: Define brief approval gate (procurement owner + sign-off rule).
  - Phase 2: Run full sample brief (company: "Anthropic") with all gates open (no human decision yet, just logging).
  - Phase 2: Generate `signals-validation-audit.md` (spot-check 10 signals, assess quality).
  - Phase 3: Solve Groq token limit (upgrade tier or secondary provider for news classification).

## 2026-07-11 -- Hacker News AI Buzz Tracker: historical backfill, baselines, and watchlist-version guard

- **Recipe:** Hacker News AI Buzz Tracker (`data/raw/Hacker_News_AI_Buzz_Tracker/`) — historical backfill and trailing-baseline phase.
- **Inputs:** the project's 12-entity v1 watchlist config, existing scoring/parsing code from earlier phases (reused as-is, not rewritten), the Hacker News Algolia `search_by_date` API, Supabase (`hn_buzz_runs`, plus two new tables: a dedicated backfill table and an entity-baseline table).
- **Commands:**
  - Wrote and ran a 90-day historical backfill script (dry-run first, then live) — weekly chunked, paginated Algolia pulls, deduped by story ID, scored with the existing scoring code, inserted into the new dedicated backfill table.
  - Wrote and ran a trailing-baselines script against the backfilled data into the new entity-baseline table.
  - Diagnosed and fixed an Algolia query-matching bug (unquoted short terms, e.g. one entity's ticker-style term, matched hundreds of unrelated stories; some terms returned zero real hits) by quoting every query term and enabling exact-phrase matching, in both the backfill script and the live n8n workflow.
  - Fixing the live workflow required adding a separate quoted-term field threaded through the workflow's node schema, since an existing merge step matched the API's echoed query string against the original unquoted term field.
  - Migrated the live snapshot table to add a `watchlist_version` column and updated the live workflow's previous-run read query, row-builder, and insert step to close a gap: the version tag previously existed only as metadata on the backfill table, with no structural guard against a future watchlist-version comparison in the live velocity lookup.
  - Ran the live workflow manually post-migration to confirm the guard works without breaking velocity computation.
- **Outputs:** new backfill script and trailing-baselines script, updated live n8n workflow export, updated database setup documentation (new table schemas + migration note).
- **Result:** 13 weekly backfilled rows in the new backfill table (verified: full entity coverage per row, no duplicates, internally consistent confidence/score flags, query-matching fix holding at scale); one row per entity in the new baseline table; watchlist-version guard live and confirmed on a partial manual test run (velocity computed correctly, non-cold-start).
- **Open issues:**
  - [GATE OPEN] Full-watchlist live-run regression test of the watchlist-version guard — only tested with a subset of entities so far.
  - [BLOCKER] Backfilled engagement totals (points/comments) carry a look-ahead risk, since the source API returns current rather than point-in-time totals — unresolved; story count designated the primary metric for downstream analysis to route around it.
  - [GATE OPEN] Signal-validation backtest (pooled panel design with entity fixed effects, multiple-comparison correction, lead-lag test) specified but not yet implemented.

## 2026-07-16 -- Hacker News AI Buzz Tracker: signal-validation backtest (Week 6)

- **Recipe:** Hacker News AI Buzz Tracker (`data/raw/Hacker_News_AI_Buzz_Tracker/`) — Week 6 signal-validation backtest (early Phase 2).
- **Inputs:** Week 5 backfill (`backfill_output/backfill_v1.json`, 12 entities × 13 weeks, storyCount as primary point-in-time-safe metric); Alpha Vantage daily closes for the 9 public-ticker entities; `watchlist.json`.
- **Commands / artifacts:**
  - Installed and pinned the stats stack (`pandas`, `scipy`, `statsmodels`) in `requirements.txt`.
  - Wrote `docs/backtest_preregistration.md` **before** computing any correlation (lag family, metric, pooled-panel design, BH-FDR, bidirectional tests, weight-tuning decision rule, limitations all fixed up front).
  - Wrote and ran `fetch_prices.py` → `backfill_output/prices_v1.json` (9 tickers, 100 daily closes each, 2026-02-20 → 2026-07-15; rate-limit-aware + cached).
  - Wrote and ran `run_backtest.py` → `backfill_output/backtest_results.json` (pooled Pearson over 9 entities, 7-test lag family, BH-FDR q=0.05, both directions, per-entity descriptive).
  - Wrote `signal_validation.md` (the Week 6 deliverable report).
- **Result:** **Null result.** 0 of 7 pooled tests survive FDR. Forward buzz→price leads ≈0 / slightly negative; strongest raw cell is price→buzz at 2wk (r=0.23, p=0.027, q=0.19 — fails FDR), consistent with buzz reacting to, not leading, price. Investment framing downgraded to *unproven*, honestly, per the "building to learn" spirit.
- **Decision (logged):** Keep Buzz Score weights unchanged (30/30/20/20) per the pre-committed rule — no forward lead survived FDR with |r|≥0.20, so there is no validated target to tune toward; tuning would overfit a null. Re-evaluate at ≥26 weeks of backfill.
- **Open issues:**
  - [GATE OPEN] Human attestation (adequacy sign-off) of the backtest design and null verdict — machine conformance done (scripts run, JSON valid); human judgment pending.
  - Carried from Week 5: `watchlist_version` guard still missing on the live table (not blocking Week 6; must close before Week 11 v2 expansion).
  - Caveat: pooled Pearson p-values are optimistic under within-entity serial autocorrelation (bias runs downward, toward significance). The forward leads fail to clear even that lowered bar, so an autocorrelation-robust test would push the p-values up and leave them more clearly null — the bias runs against the null yet the null holds, which strengthens the verdict rather than threatening it. [Correction 2026-07-18: an earlier version of this caveat mis-stated the bias as "cutting toward the null"; the conclusion (verdict unchanged) was right but the reasoning was inverted — fixed here and in the report.]

## 2026-07-16 -- HN Buzz Tracker: Week 6 backtest attestation (gate cleared)

- **Recipe:** Hacker News AI Buzz Tracker — Week 6 signal-validation backtest.
- **Who/what/when:** Om Mali re-ran `run_backtest.py` independently (output matched the report exactly), hand-checked NVIDIA 2026-04-17 (storyCount 31 / NVDA close 201.68 against source files), and ran two break-checks (panel = 9 public entities; the 2026-07-03 holiday correctly falls back to the 2026-07-02 close). Adequacy sign-off and honest "did not test" list recorded in `docs/backtest_attestation.md`.
- **Result:** Human attestation gate **[GATE CLEARED]** by Om Mali, 2026-07-16. Null verdict accepted; keep-weights decision accepted; investment framing downgraded to *unproven* pending ≥26 weeks of backfill. This closes the [GATE OPEN] from the 2026-07-16 backtest entry above.

## 2026-07-16 -- HN Buzz Tracker: Week 7 LLM narrative layer

- **Recipe:** Hacker News AI Buzz Tracker — Week 7 LLM narrative/theme/tone layer.
- **Inputs:** project `GROQ_API_KEY` (Groq cloud, OpenAI-compatible endpoint); watchlist.json; live HN Algolia top stories; `metric_generation.parse_hit` (reused).
- **Commands / artifacts:**
  - Resolved the "free LLM" decision empirically: `GET /openai/v1/models` to list reachable models + a JSON-mode smoke test. Default `llama-3.3-70b-versatile`, fallback `llama-3.1-8b-instant`, Claude alt — documented in `docs/llm_narrative_design.md`.
  - Wrote `llm_narrative.py`: per-entity narrative/theme/tone via Groq (Claude path too), grounded prompt, controlled vocab, JSON mode, total graceful degradation.
  - Wrote `docs/llm_narrative_design.md` (model decision + prompt design + n8n integration steps for the user).
- **Result (verified):** Live NVIDIA → theme `controversy`, tone `neutral` (grounded in the GPU circular-financing story); offline GPT-5 fixture → `launch`/`neutral`; no-key path → `degraded=true` with reason. Unit checks passed: off-vocab enum coerced+flagged, prose-wrapped JSON parsed, garbage input → degrade. `py_compile` clean; workflow JSON unchanged and conformance-valid.
- **Open issues:**
  - [USER STEP] n8n workflow integration (add Groq credential + HTTP Request LLM node + rewire + persist `narratives`) is documented but must be applied and runtime-verified in the user's n8n — not testable from here (Pyodide code nodes have no network; needs live Postgres/SMTP). Steps in `docs/llm_narrative_design.md` §6.
  - Note: `ANTHROPIC_API_KEY` not set, so the Claude path is built but untested against the live Anthropic API.

## 2026-07-18 -- HN Buzz Tracker: Week 7 n8n LLM integration verified in n8n

- **Recipe:** Hacker News AI Buzz Tracker — Week 7 LLM narrative layer, live n8n verification (closes the [USER STEP] above).
- **What was applied (by Om Mali, in the running n8n):** Created a Groq Header-Auth credential; added `Explode Entities` (Code) → `LLM Narrative (Groq)` (HTTP Request, Body = "Using JSON" `{{ $json.groqBody }}`) → `Merge Narratives` (Merge, combine-by-position) → `Attach Narratives` (Code) → the three existing consumers; extended `Save Snapshot` INSERT to persist the `narratives` column.
- **Debugging notes (found during wiring):** (1) HTTP body must be "Using JSON", not "Using fields below" — a blank-named field yielded `{"error":"invalid syntax"}`. (2) This n8n build exposes neither an "Include Input Fields" toggle nor `_('Node')` in Python code nodes, so input (`entity`/`row`) is recombined with the Groq response via a Merge/combine-by-position node instead of passthrough. (3) Feeding only the single `topStory` gave a thin/misleading narrative; switched the prompt to the top 3 stories.
- **Result (verified):** Ran with NVIDIA enabled — `Attach Narratives` returned the full run row with the NVIDIA leaderboard entry carrying `narrative`/`theme`/`tone` (theme `controversy`, grounded in the Apple-overtakes-Nvidia + Chinese-alternatives stories) and a top-level `narratives` map; the row was written to `hn_buzz_runs` with a non-null `narratives` column. LLM narrative layer now confirmed working end-to-end in n8n.
- **Open issues:**
  - [OPTIONAL] Missing-key degrade path recommended to test once in n8n (bad Groq key → run completes with null narratives). Python-side degrade already verified 2026-07-16.
  - The repo's exported `Hacker News AI Tracker.json` still reflects the pre-Week-7 graph; re-export from n8n to sync the file (or defer to the Week 12 export deliverable).

## 2026-07-21 -- HN Buzz Tracker: Week 8 dashboard (build only, render/webhook unverified)

- **Recipe:** Hacker News AI Buzz Tracker — Week 8 dashboard.
- **Artifacts:** `dashboard/index.html` (static Chart.js: leaderboard, per-entity trend with watchlist-version boundary markers, narrative-theme breakdown, Community Opinion placeholder — colors restricted to the `brutalist/DESIGN.md` six-token palette); `dashboard/fixture_runs.json` (copy of `backfill_output/backfill_v1.json`, used for `?mock=1` local testing); `docs/dashboard_design.md` (design rationale + n8n `GET /webhook/dashboard` wiring spec, not yet applied to the exported graph).
- **Result:** JS syntax checked clean (`node -e` parse); `fixture_runs.json` passes `node scripts/conformance.mjs`. **Not verified:** actual browser rendering of the four panels (no browser tool in this session) and the live n8n webhook wiring (no running n8n instance here, and no `SUPABASE_URL`/`SUPABASE_ANON_KEY` configured in this environment's `.env`).
- **Open issues:**
  - [USER STEP] Open `dashboard/index.html?mock=1` in a browser and confirm all four panels render before this counts as done against the plan's "test the dashboard render" step; capture `preview.png` for the Month 2 milestone PR once confirmed.
  - [USER STEP] Apply the Webhook → Respond to Webhook wiring in `docs/dashboard_design.md` to the running n8n instance; re-export `Hacker News AI Tracker.json` (already deferred to Week 12 per plan.md).
  - Version-boundary marker logic only exercised against the "no boundary" case (fixture is all-v1); real test waits on Week 11's watchlist v2.
  - Carried open: `watchlist_version` guard missing on the live table (Week 5); this is unrelated to the dashboard and tracked separately.

## 2026-07-21 -- HN Buzz Tracker: Week 8 dashboard verified live (closes the [USER STEP]s from the earlier Week 8 entry)

- **Recipe:** Hacker News AI Buzz Tracker — Week 8 dashboard, live n8n + Supabase verification.
- **What was applied (Om Mali, in the running n8n/Docker/Supabase):** Built `Hacker News Dashboard.json` as a standalone workflow (Webhook -> Read/Write Files from Disk -> Extract from File -> Inject Config Code node -> Respond to Webhook); remounted `./dashboard` at `/home/node/.n8n-files/dashboard` in `docker-compose.yml` (the default-allowed path for file-read nodes); added `env_file: [.env]` + `N8N_BLOCK_ENV_ACCESS_IN_NODE=false` so the Code node injects `SUPABASE_URL`/`SUPABASE_ANON_KEY` from the container env rather than hardcoding them.
- **Bugs found and fixed during wiring (full detail in `docs/dashboard_design.md`):** malformed `={{ }}` response expression; file-access sandbox restriction; `$env` blocked by default; a `.replace()`-first-match-only bug that silently left a literal `%%SUPABASE_URL%%` token as the "real" value; a `service_role` key mistakenly wired in place of `anon` (caught before shipping, rotated in Supabase); a `navigator.locks` `SecurityError` from `supabase-js`'s default auth-lock behavior (fixed with a no-op `lock` override); `community_opinions` requested in the dashboard's query before that column exists on the live table (dropped from `.select()` until Week 9 adds it).
- **Result (verified):** `GET http://localhost:5678/webhook/dashboard` returns the live, key-injected dashboard HTML; confirmed rendering in a browser against real `hn_buzz_runs` data (leaderboard, trend chart, theme breakdown/placeholder, Community Opinion placeholder).
- **Open issues:**
  - [USER STEP, recommended] Explicitly confirm the `anon`-role RLS policy on `hn_buzz_runs` rejects writes, not just that reads succeed — the anon key is visible in the page's source, so RLS is the only thing keeping that safe.
  - `preview.png` screenshot and the Month 2 milestone PR (Weeks 5-8) are still open — not done as part of this entry.
  - Carried from Week 5: `watchlist_version` guard still missing on the live table.

## 2026-07-22 -- HN Buzz Tracker: Week 9 Community Opinion analyzer (build + LLM smoke-test; n8n wiring/migration documented, not yet applied)

- **Recipe:** Hacker News AI Buzz Tracker — Week 9 Community Opinion analyzer (`data/raw/Hacker_News_AI_Buzz_Tracker/`).
- **Artifacts:** `community_opinion.py` (HN Firebase comment fetch, HTML-cleaning/dedupe, per-entity LLM opinion analyzer, cross-entity sector-theme clustering — mirrors `llm_narrative.py`'s Groq/Claude plumbing); `tests/test_community_opinion.py` (12 fixture tests, no network); `docs/community_opinion_design.md` (fetch strategy, token budget, prompt design, degrade table, `community_opinions` column migration SQL, n8n node-wiring spec mirroring `docs/llm_narrative_design.md`).
- **Result:** `tests/test_community_opinion.py` 12/12 passed. `python community_opinion.py --demo` hit this environment's real `GROQ_API_KEY`, got an API error on that call, and returned a clean `degraded=true` record — degrade contract confirmed live, not just in fixtures. `python community_opinion.py --sector --demo` succeeded against the real key and returned a genuine clustered sector narrative from two fixture entity opinions.
- **Not verified / open:**
  - [USER STEP] `alter table hn_buzz_runs add column if not exists community_opinions jsonb` — must be applied to the live Supabase table (it predates this column; same gap that caused the Week 8 dashboard's `column does not exist` error).
  - [USER STEP] The n8n node wiring in `docs/community_opinion_design.md` §8 (comment-fetch loop, Clean Comments Code node, Community Opinion + Cluster Sector Themes HTTP nodes, Save Snapshot INSERT extension) — needs applying and verifying against the running n8n instance, same pattern as Weeks 7-8.
  - Live comment-fetch path (`fetch_comments_for_story`) untested against a real entity this session — only LLM/parsing/degrade layers were smoke-tested.
  - Dashboard's Community Opinion panel (Week 8) remains a placeholder until this pipeline is live; wiring it is separate follow-up work.

## 2026-07-25 -- HN AI Buzz Tracker — Weeks 10-12 (attribution fix, digest, contract, config, launch)

- **Recipe:** Hacker News AI Buzz Tracker — Weeks 10-12 (`data/raw/Hacker_News_AI_Buzz_Tracker/`).
- **Constraint:** did NOT modify `Hacker News AI Tracker.json` (read-only for understanding); all code changes in `node code/` + reference modules + docs, per standing instruction.
- **Week 10 (verified):** `node code/Get Metrics.py` now relevance-filters top-story selection (query term must be in the story TITLE) — fixes the Bento misattribution where a name-drop Show HN topped OpenAI & Anthropic. Metrics stay over all hits; only narrative/opinion attribution is gated. New reference `story_relevance.py` + `tests/test_story_relevance.py` (8 fixtures incl. the real Bento case). `docs/relevance_fix_design.md`. Richer digest in `node code/Code in Python1.py` (sector narrative + badges + per-entity Community Opinion). `docs/alert_logic.md`.
- **Fixed pre-existing drift:** `compute_buzz_score.py` reference was Week-3 era (no ACCEL_MIN/MAX/velocity) and broke `tests/test_scoring.py` collection → synced to `node code/Computer Buzz Score.py`; converted `test_scoring.py::test_acceleration` return→assert.
- **Week 11:** `docs/json_signal_contract.md` (schema 1.0 formalized + additive 1.1 + `/webhook/signal` spec); `config/watchlist.v1.json` (conformance ✓) + `docs/watchlist_governance.md` (version guard status + v2 protocol as a human gate, not activated).
- **Week 12:** README signals/architecture updated; `.env.example` + SMTP/service_role; `docs/launch_article.md`.
- **Commands:** `python -m pytest tests/` → **21 passed, no warnings**; `python tests/test_scoring.py` → 5 passed; digest smoke-tested with sample row; `node scripts/conformance.mjs config/watchlist.v1.json` → conform.
- **Not verified / open (human/canvas):** paste updated Get Metrics + digest into live n8n and re-verify a full run (confirm Bento no longer tops OpenAI/Anthropic; check `relevantStories`); wire `/webhook/signal` + Error-Trigger failure alert; SMTP creds; watchlist v2 approval + lockstep writer/reader edit; re-export `workflow.json`; record demo; open final PR.
## 2026-07-24 -- Project 29 regulatory workflow: Layer-1 hardening pass (working copy)

- **Context:** Inherited n8n "Financial Regulatory Intelligence System" (orig. Darshan Rajopadhye). Goal: "noise generator -> signal provider" in 4 layers; this pass = Layer 1 (hardening) + unambiguous detection bugs. Original workflow JSON is quarantined Tier 3 and left untouched.
- **Inputs:** `data/mycroft-main/n8n-workflows/originals/n8n_Workflows/Regulatory_Scanning_Agent/Mycroft - Financial Regulatory Intelligence System.json` (read-only ref) + `docs/mycroft-main/n8n_Workflows/Regulatory_Scanning_Agent/{README,DATABASE_SETUP,proposal}.md`.
- **Commands / actions:**
  - Created working copy `scripts/regulatory-intel/workflow.dev.json` (byte-identical seed; source of truth for edits — user copies node-by-node into a hand-built n8n workflow).
  - Local DB: created `mycroft_intelligence` on Postgres.app `localhost:5431` with `regulatory_feeds` (schema + indexes incl. unique `(title, DATE(published))` + `updated_at` trigger); widened `source`/`source_feed` to `TEXT`; loaded 7 sample rows. User's live n8n run reached 337 rows.
  - Applied fixes to workflow.dev.json (validated JSON after each): A1 local report path; A2 parameterized INSERT ($1..$14, jsonb via JSON.stringify+::jsonb) and removed now-redundant `Prepare Data` node; A3 per-feed retry+continueRegularOutput+alwaysOutputData on all 5 RSS nodes; A4 decode-then-escape `esc()` in Generate HTML Report; A5 `settings.timezone=America/New_York`; A6 robust new-insert detection (`Number.isInteger(id) && title`); B1 dropped the `content isNotEmpty` filter (recovers title-only items); B4 aligned report high-priority threshold `>7`->`>6`.
  - Verified: parameterized insert exercised via `pg` driver with nasty inputs (apostrophes/backslash/>255 char/RFC-822 date) in rolled-back txns; ON CONFLICT dedup returns 0 rows on duplicate. Live feed-health probe: all 5 feeds HTTP 200; Federal Register feed = 73/140 items with empty description (quantifies the B1 signal loss).
- **Outputs:** `scripts/regulatory-intel/workflow.dev.json` (8 fixes), `scripts/regulatory-intel/reports/.gitignore`; local `mycroft_intelligence` DB. Helper/mutation scripts kept in session scratchpad (not committed).
- **Result:** Insert path now robust (no more VARCHAR/quote/backslash/timeout failure class); one dead feed no longer halts the run; empty-content SEC/agency items recovered. Original workflow untouched.
- **Open issues:**
  - `Generate Email` node still has unescaped HTML + dead `>7` var; SMTP nodes hardcode `therrshan@gmail.com` — kept OFF during testing.
  - Remaining fixes: A7 (scope "Mark email sent" UPDATE to current-run ids), B2 (source mislabel — all Federal Register items tagged "…Securities"), B3 (Google News URL unwrap); optional rename of default-named "Code in JavaScript" node.
  - C1: keyword scorer (Node 10, baseline-5 compression + misfires) intentionally UNCHANGED — it is the Layer-2 benchmark baseline. Freeze baseline on the post-B1 pipeline.
  - Provenance note: shipped n8n credential pointed at abandoned remote DB `157.230.84.79:5433`; project now runs local per-developer (localhost:5431), consistent with DATABASE_SETUP.md.

## 2026-08-30 -- Project 29 regulatory workflow: A7 fix (scope Mark-email-sent update to run ids)

- **Recipe:** Project 29 regulatory intelligence hardening (Layer 1), follow-up to 2026-07-24 entry.
- **Inputs:** `scripts/regulatory-intel/workflow.dev.json`; local `mycroft_intelligence` DB @ `localhost:5431` (already running, not started for this task).
- **Commands / actions:**
  - Read the "Mark email sent" Postgres node: it ran `UPDATE regulatory_feeds SET email_sent=TRUE ... WHERE (urgency_score > 7 OR impact_level IN ('Critical','High')) AND email_sent = FALSE` — a blanket condition over the whole table, unscoped to the current run, and using a stale `>7` threshold (the "High Priority Filter" node upstream actually gates on `>6`, so the two conditions had already drifted apart).
  - Traced the node graph: `Insert data into DB` (`RETURNING *`, so `id` is present) -> `Code in JavaScript` -> `If2` -> `High Priority Filter` -> `Generate Email` -> `If` -> `Send Email Alert` -> `Mark email sent`. Every downstream node already carries the exact row ids that went into this run's email; the old query ignored them and re-derived its own (drifted) match condition.
  - Fixed: query now scopes to `WHERE id = ANY($1::int[]) AND email_sent = FALSE`, with `queryReplacement` = `$("High Priority Filter").all().map(i => i.json.id)`.
  - Verified in a rolled-back transaction against the local DB: seeded rows 3/4/5 match the old blanket condition (urgency_score/impact_level) and have `email_sent = FALSE`; ran the new query with an id list that excludes them (`[1,2,999999]`) — rows 3/4/5 were correctly left untouched, proving the old query would have silently marked them "sent" without them ever being emailed.
  - Ran `node scripts/conformance.mjs scripts/regulatory-intel/workflow.dev.json` — valid JSON.
- **Outputs:** Updated `scripts/regulatory-intel/workflow.dev.json` (`Mark email sent` node).
- **Result:** A7 closed. Mark-email-sent is now idempotent and scoped to the actual run, independent of any future drift between the alert-gate threshold and the report threshold.
- **Open issues:** B2 (source classifier — 21 Unknown Source + 157 lumped as "Federal Register - Securities"; read `Regulatory_QA/crud.py` first) and B3 (Google News URL unwrap) remain open. B3 is more involved than a regex fix: live-checked the FINRA/Investment-Advisor feeds today and confirmed modern Google News RSS links are `news.google.com/rss/articles/<opaque-id>?oc=5` with no `url=` query param, so the existing `extractRealUrl()` regex never matches; unwrapping now requires following the redirect page (JS-rendered, not a plain 302 to the article) or scraping — a separate, larger task. Per copy-paste working model, next step is telling the user which single node (`Mark email sent`) changed so they can update it in their hand-built n8n workflow.

## 2026-08-30 -- A7 addendum: measured the real drift (12 live rows), not just a rolled-back synthetic test

- **Recipe:** Same as above (A7 fix), additional verification.
- **Inputs:** local `mycroft_intelligence` DB @ `localhost:5431` (already running).
- **Commands:** Read `Keyword Analysis & Urgency Scoring`'s `determineImpactLevel()` — confirmed `impact_level` can reach `'High'`/`'Critical'` from an enforcement/fraud keyword hit alone, independent of `urgency_score`, which is exactly why the old "Mark email sent" query's `impact_level IN ('Critical','High')` clause could diverge from "High Priority Filter"'s `urgency_score > 6` gate. Queried the live table for rows matching that exact divergence (`impact_level IN ('Critical','High') AND urgency_score <= 6 AND email_sent = FALSE`).
- **Outputs:** `scripts/regulatory-intel/A7-VERIFICATION.md` — full 12-row result + honest caveats (live/growing count, forward-looking claim only, some rows are known C1-class noise).
- **Result:** 12 real rows (as of today), including genuine SEC/FINRA enforcement actions (e.g. "SEC Charges 21 Individuals With Alleged Wide-Reaching Insider Trading Scheme"), that "High Priority Filter" would never place in an email but that the old query would have silently flipped to `email_sent = TRUE`. Confirms A7 was a real, currently-latent bug, not a hypothetical edge case.
- **Open issues:** none new; B2/B3 remain open per the earlier entry.

## 2026-08-30 -- Project 29 regulatory workflow: B2 fix (source classification)

- **Recipe:** Project 29 regulatory intelligence hardening (Layer 1), follow-up to the 2026-07-24 and 2026-08-30 (A7) entries.
- **Inputs:** `scripts/regulatory-intel/workflow.dev.json` (`Normalize Data` node); live RSS feeds (all 5); `Regulatory_QA/backend/app/crud.py` (read to confirm no hardcoded `source_feed` value list — it does exact-match/GROUP BY passthrough, so new labels are safe).
- **Commands / actions:**
  - Read `identifySource()`: every `federalregister.gov` item defaulted to `'Federal Register - Securities'` unless a CFTC heuristic matched (`link.includes('commodity-futures')` or `title.includes('cftc')`).
  - Live-checked the actual CFTC Regulations RSS feed and the "securities+investment" term-search feed: Federal Register document permalinks never embed the agency slug, and CFTC titles rarely say "CFTC" literally — so the CFTC heuristic is dead code for real CFTC items. Confirmed the term-search feed pulls in unrelated agencies (FCC, EEOC, DOT-Maritime) verbatim in `dc:creator`.
  - Fixed: `identifySource()` now reads `dc:creator` (the actual issuing agency, always present and reliable on Federal Register items) — SEC/CFTC/FINRA map to their existing labels; any other named agency gets `Federal Register - <agency name>` instead of a blanket false "Securities" label.
  - Verified live: extracted old vs. new `identifySource()` into a standalone script, ran both against all 5 live feeds. Result: CFTC feed 12/12 reclassified (100% were wrong), term-search feed 83/146 reclassified, SEC/FINRA/Investment-Advisor feeds 0 changed (no regression).
  - Ran `node scripts/conformance.mjs scripts/regulatory-intel/workflow.dev.json` — valid JSON.
- **Outputs:** Updated `scripts/regulatory-intel/workflow.dev.json` (`Normalize Data` node); `scripts/regulatory-intel/B2-VERIFICATION.md`.
- **Result:** B2 closed for the Federal Register mislabeling (157-item complaint from `FINDINGS.md`). The 21 "Unknown Source" Google News fallthrough is explicitly left open — no reliable signal exists there (no `dc:creator` on Google News items; some headlines don't contain any of the matched keywords).
- **Open issues:** 21 Unknown Source (Google News fallthrough, no clear fix path), B3 (Google News URL unwrap, confirmed bigger scrape-based task).

## 2026-09-02 -- Gateway Sprint 1: request logbook

> Logged retroactively on 2026-09-10. Commit `b46d48e` merged these files on
> 2026-09-02 without a RUN_LOG entry, which the logging rule requires; this
> entry backfills the record and is not a contemporaneous account.

- **Recipe:** Adaptive Model Routing & Inference Gateway (Sprint 1 of 17). No
  recipe file yet; this builds the measurement layer routing depends on.
- **Inputs:** None. No live calls, no fixtures, no API keys, no network.
- **Commands:** `python -m pytest scripts/gateway/tests -q` (24 passed at merge)
- **Outputs:** `scripts/gateway/` — `schema.py`, `prices.py`, `prices.json`,
  `logbook.py`, `report.py`, 4 test files. Merged as `b46d48e`.
- **Result:** Append-only logbook that separates logical requests from physical
  attempts, so an escalated request's cost rolls up instead of averaging down.
  Cost is frozen at log time with its price-table version. An unpriced model
  raises instead of costing zero. The incorrect per-attempt average is kept,
  labelled incorrect, and pinned by a test ($4.65 vs $9.30 on a two-attempt
  escalation).
- **Broke during testing, fixed:** The writer used `O_APPEND` with one
  `os.write` per row, which is safe on POSIX. On Windows, concurrent appends
  through separate handles are not atomic: the concurrency test wrote 153 of
  200 rows and raised no error. Rows were lost silently. Fixed with a
  process-local `threading.Lock` plus an OS file lock on a sidecar `.lock` file.
- **Open issues:** 101 scripts under `scripts/tools|gigo|ingest/` cannot be
  imported (hyphenated filenames, underscore imports, no `__init__.py`). Not
  fixed; `scripts/gateway/` avoids that tree. See `scripts/gateway/FINDINGS.md`.

## 2026-09-10 -- Gateway Sprint 2: model connection and first live calls

> Calls 1-3 below ran on 2026-09-02 and were committed in `f8c80ee` with no
> RUN_LOG entry; they are logged retroactively here. Calls 4-6 ran 2026-09-10.

- **Recipe:** Adaptive Model Routing & Inference Gateway (Sprint 2 of 17).
- **Gate:** First live call per tier, watched by a human.
- **Cleared by:** Simba · 2026-09-10
- **Inputs:** GROQ_API_KEY (free tier); `prices.json` v2026-09-02;
  `tiers.json` v0.3.0.
- **Commands:** `python scripts/gateway/first_live_call.py [cheap|mid|strong]`
  (6 calls).
- **Outputs:** `scripts/gateway/adapters/` (`base.py`, `fake.py`, `groq.py`),
  `client.py`, `tiers.py`, `tiers.json`, `first_live_call.py`, 4 test files;
  `logs/gateway/first-live-call.jsonl` (6 rows); `FINDINGS.md` updated.
- **Result:** One client for all three tiers; every call, including failures,
  writes a logbook row before returning. All three tiers live-gated on Groq:
  `openai/gpt-oss-20b`, `openai/gpt-oss-120b`, `qwen/qwen3.6-27b`. Every
  successful call's cost was recomputed from the price table and matched the
  log exactly. A real 401 classified as `provider_error` with a row written and
  no crash. Total spend $0.00138.
- **Broke during testing, fixed:**
  - `max_tokens=16` returned empty text: `gpt-oss` spent the whole budget on
    reasoning. Raised to 256.
  - `qwen3.6-27b` returned its reasoning inline in `<think>` tags ahead of the
    answer. The response passed every gate check. Fixed with
    `strip_reasoning()` in the adapter and an answer check in the gate script;
    verified on a second live call.
  - The gate script exited 0 even when it listed problems. Now exits 1.
  - `test_the_shipped_config_loads` still asserted the Ollama tier after the
    ladder changed. Updated.
- **Findings:** see `scripts/gateway/FINDINGS.md` section 5. In short: observed
  tier spreads were 1.4x and 19-26x against sticker 2x and 10x; qwen's
  reasoning length varied 35% on an identical prompt; the strong tier used 245
  of 256 tokens; input tokens depend on the model (78 vs 17); `ok` does not
  mean the answer is usable.
- **Not verified:** Groq console usage for these calls — the one check the
  code cannot do on itself.
- **Open issues:**
  - GROQ_API_KEY used for these calls must be rotated before further use (it
    was exposed outside the terminal).
  - Groq publishes no per-token rate for the repo's evidenced Llama models;
    tiers moved to publicly priced models. See FINDINGS.md section 4.
  - All tiers share one provider and key: a rate limit or auth failure takes
    out the whole ladder. Relevant to Sprint 4.
  - `f8c80ee` committed `logs/gateway/first-live-call.jsonl.lock`, a runtime
    lock sidecar. It should be untracked and ignored.

## 2026-09-10 -- Gateway Sprint 3: task policy, router, frozen fixture set

- **Recipe:** Adaptive Model Routing & Inference Gateway (Sprint 3 of 17).
- **Gate:** Fixture labels set by a named human before any model run; set frozen.
- **Labeled and frozen by:** Simba · 2026-09-10
- **Inputs:** LLM node scripts under `scripts/tools/` and their recipes, as
  evidence of what task types Mycroft performs. No live calls, no API key.
- **Commands:** `python scripts/gateway/bench/label.py --by "Simba"` (plus
  `--ids` relabel passes); `python scripts/gateway/bench/audit.py --freeze`;
  `python -m pytest scripts/gateway/tests -q` (96 passed).
- **Outputs:** `policy.json` v0.1.0 + `policy.py` (six locked task types, per-tier
  `max_tokens`, start tier and escalation target per type); `router.py`;
  `bench/fixtures.py`, `bench/audit.py`, `bench/label.py`; 24 fixtures in
  `bench/fixtures/*.jsonl`; `bench/manifest.json` (frozen 2026-09-10, SHA-256
  per file); tests `test_policy.py`, `test_router.py`, `test_fixtures.py`,
  `test_label.py`.
- **Result:**
  - Six task types locked: sentiment, topic, structured extraction,
    contradiction detection, summarization, RAG answer. Each cites evidence
    files; a test fails if any evidence path stops existing.
  - Router is a pure function of task type and input length (characters, not
    tokens, since token counts depend on the model). Pinned and unknown task
    types are refused, never defaulted. Every decision carries a one-sentence
    explanation. The break-even rule is deliberately excluded: it is the
    Sprint 8 "clever version" and needs measured pass rates.
  - 24 synthetic fixtures, 4 per type (2 easy, 2 hard), fictional companies.
    Labeler tiers: cheap 6, mid 11, strong 7. Router: cheap 8, mid 16, strong 0.
    Router agrees with the labels on 9 of 24. The labels are predictions; this
    is not yet a measurement.
- **Decisions:**
  - Fixtures are synthetic, not real as the board specified. No real request
    corpus exists in the repo: 203 of 217 script sample payloads are generic
    placeholders, `data/raw/market-sentiment-analysis-part-1/sample/` declares
    itself synthetic, and the Klarna mock transactions file holds 0 records.
    Claims are scoped to how models handle these task types, not to Mycroft's
    traffic mix.
  - `expected_tier` means the cheapest tier the labeler expects to get it
    right: a judgment, not the router's rule applied by hand.
  - Task types and routing rules share one file so they cannot disagree.
- **Broke during testing, fixed:**
  - The labeling tool did not show the task definition (e.g. "sentiment toward
    the named company"). Now prints a `TASK:` line. `--redo` and `--ids` added.
  - The first labeling session put every fixture on cheap, traps included; the
    second used the two-question standard (trap? reasoning step?). The first
    session's fixtures were relabeled.
- **Findings:** see `scripts/gateway/FINDINGS.md` section 6. The simple router
  cannot send a short input to strong. Deterministic validators catch malformed
  answers, not wrong ones, so a misread trap returns a valid label and does not
  escalate.
- **Open issues:**
  - **Answer key flagged in review, pending the labeler's decision:** `sent-001`
    is frozen as `negative` for a headline about beating estimates and raising
    guidance; `sent-004` is `negative` though the named company won the
    contract; `contra-003` is `contradiction` where the draft had
    `insufficient_evidence` (debatable). Must be resolved — unfreeze, relabel,
    refreeze, logged — before any Sprint 7 run grades against it.
  - The label prompt says "Expected label", which reads as a prediction of the
    model's output. It means the correct answer; the wording should say so.
  - Coverage is 4 of the 30 targeted per type; 26 short per type carried over.
  - No long-input fixtures: the router's length promotion is covered by unit
    tests only.
  - One labeler; no agreement measure.
  - Recommendation for Sprint 7: run every fixture on all three tiers (about a
    cent) so the cheapest correct tier is measured rather than predicted.

## 2026-09-17 -- Gateway Sprint 4: retry system and first full run

- **Recipe:** Adaptive Model Routing & Inference Gateway (Sprint 4 of 17).
- **Gate:** First full live sweep of the frozen fixture set, watched by a human.
- **Cleared by:** Simba · 2026-09-17
- **Inputs:** 24 fixtures frozen 2026-09-17; policy 0.2.0; tiers 0.4.0;
  prices 2026-09-17; GROQ_API_KEY (free tier).
- **Commands:** `python -m pytest scripts/gateway/tests -q` (146 passed);
  `bench/run.py --dry-run`; `bench/run.py --limit 3`; `bench/run.py` (three
  sweeps); `first_live_call.py strong --max-tokens 896`.
- **Outputs:** `validators.py`, `prompts.py`, `gateway.py`, `bench/run.py`;
  updates to `adapters/base.py`, `adapters/fake.py`, `adapters/groq.py`,
  `client.py`, `policy.json`, `tiers.json`, `prices.json`; tests
  `test_validators.py` (21), `test_prompts.py` (10), `test_gateway.py` (11),
  `test_grade.py` (8); three run logs under `logs/gateway/runs/` and matching
  `bench/results/*.json`.
- **Result:** Final sweep (`2026-09-17T015116`): 24 requests, 26 attempts,
  escalation 8%, failure 0%, cost $0.00250 total and $0.000104 per request,
  latency p50 393 ms and p95 734 ms. 16 of 24 graded, 14 correct. Both
  escalations (`rag-001`, `rag-004`) failed `cites_context` on mid and then
  answered correctly on strong. Every model answer that completed was correct;
  the two graded "wrong" are answer-key errors, not model errors.
  Retry rule as built: one retry only, on a failed check or a retryable
  provider error, never a chain, and never on a terminal error.
- **Broke during testing, fixed:**
  - `verdict_with_quote` required one contiguous span, but models quoted both
    conflicting statements joined together. All three escalations in the
    01:44 sweep were false alarms caused by the check, not the models. The
    prompt now asks for one continuous span from a single statement; all four
    contradiction fixtures then passed and graded correct.
  - The strong tier's `qwen/qwen3.6-27b` returned 404 "does not exist or you
    do not have access" after two successful calls on 2026-09-10. It is gone
    from Groq's model list. Replaced with `qwen/qwen3.8-27b` ($0.80/$4.00 per
    1M). Groq's deprecation page still recommends 3.6 as a migration target,
    so their docs contradict their API.
  - Strong's `max_tokens` of 1024 exceeded this account's output-tokens-per-
    minute cap of 1000, so every strong call was refused before the model ran.
    Lowered to 896 (policy 0.2.0) and gated live: 19 in / 2 out, $0.0000232.
  - A 429 meaning "request too large" is now classified terminal. Waiting
    cannot help it; only a smaller budget can.
  - `bench/run.py` wrote one log file per day, so a smoke run's 3 requests were
    counted inside the full sweep's summary (27 requests for 24 fixtures). Log
    files are now stamped to the second and the summary is scoped to the run's
    own request ids.
  - `test_promoted_to_the_top_has_nowhere_to_escalate` hardcoded 1024 as the
    strong budget and failed when the budget changed. Now asserts against
    `policy.max_tokens("strong")`.
- **Findings:** see `scripts/gateway/FINDINGS.md` section 7. In short:
  no wrong-but-valid answers appeared across 24 fixtures; escalated requests
  were 8% of requests and 23% of spend; and the cost ladder is not monotonic
  on trivial prompts -- strong answered the gate prompt for 20% less than
  cheap, with the crossover at roughly five output tokens.
- **Not verified:** Groq console usage for these calls; the correctness of the
  8 extraction and summarization fixtures, which no deterministic check can
  judge and which wait on the Sprint 5 judge.
- **Open issues:**
  - `sent-001` and `sent-004` are still keyed `negative`. Both entries under
    "wrong but passed the check" are this key error, not model error. Fix
    before any Sprint 7 result is quoted.
  - The strong tier's 1000 OTPM cap allows roughly one strong call per minute
    at an 896 budget. Sprint 7 wants every fixture on every tier several times
    over, so it needs pacing or a paid tier.
  - GROQ_API_KEY still needs rotating; it was exposed outside the terminal.
  - 20 of 24 fixtures start on mid, so the cheap tier served only 4 requests.
    Sprint 7 must try cheap on everything, not only where policy prefers it.
  - Coverage is still 4 of the 30 fixtures targeted per task type.

## 2026-09-25 -- market-sentiment-analysis-part-1 promoted to RUNNABLE-SAMPLE (steps 1-6)

- **Recipe:** market-sentiment-analysis-part-1, v0.2.0, `status: RUNNABLE-SAMPLE`, `todos_open: 2`.
- **Inputs:** `recipes/market-sentiment-analysis-part-1.md`, `conductor/market-sentiment-analysis-part-1.md`,
  `docs/architecture.md` 5.2 (script-layer contract), `SNICKERDOODLE.md` (lifecycle + verification
  stack), `data/raw/market-sentiment-analysis-part-1/sample/fixture-manifest.json` (the only
  declared schema for this recipe), and the named source workflow
  `data/mycroft-main/n8n-workflows/originals/n8n_Workflows/Market_Monitoring_Agent/market_sentiment.json`
  (read for the Aggregate node's arithmetic only).
- **Commands:** full pipeline, both fixture sets, all six steps:
  - `scripts/tools/...-verify-provenance.py` -> exit 0
  - `scripts/ingest/...-ingest-inputs.py --fixture-set {clean,defective}` -> exit 0
  - `scripts/gigo/...-validate-data-shape.py --fixture-set {clean,defective}` -> exit 0 / **1**
  - `scripts/gigo/...-transform-quality-check.py --fixture-set {clean,defective}` -> exit 0 / **1**
  - `scripts/tools/...-run-approved-tools.py --fixture-set {clean,defective}` -> exit 0
  - `scripts/tools/...-produce-human-report.py --fixture-set {clean,defective}` -> exit 0
  - Nonzero on the defective set is the designed behaviour: report every finding, then halt.
  - `node scripts/conformance.mjs` -> 187 files, all conform.
  - Gate-3 test as literally written -> all 26 JSON artifacts parse.
- **Outputs:**
  - `reports/generated/market-sentiment-analysis-part-1-2026-08-27-{clean,defective}.md` (15/15 sections)
  - `logs/market-sentiment-analysis-part-1-2026-08-27-{clean,defective}.json` (16/16 contract fields)
  - `data/verified/.../runs/sample-001-{clean,defective}/sample-001-{clean,defective}-audit.md`
  - `logs/gate-decisions/market-sentiment-analysis-part-1-gate-{1,2,3,4}.json`
  - This entry.
- **Result:** **18/18 catalogued corpus defects detected at their exact manifest locators**, split
  8 to step 3 and 10 to step 4, with every declared total in `expected_totals` matching --
  including `news_by_headline: 2`, which a short-circuiting dedupe reports as 1. Each step was also
  tested for what it must NOT catch: step 3 leaks none of step 4's ten. Clean set: 10 rows, zero
  findings. Defective set: 19 rows seen, 13 promoted, 6 withheld, 5 duplicates, 6 quality flags.
  Both sets score 64/100 SLIGHTLY BULLISH -- the same headline number, with four flagged rows
  feeding one of them, which is the argument for the flags existing.
- **Promotion evidence (SPECIFIED -> RUNNABLE-SAMPLE):** full sample run completes; conformance
  passes; audits generated and read. Gates 1-4 carry logged decisions naming a human.
  `RUNNABLE-LIVE` is not claimed and `attestation` stays null.
- **Changes made this session:**
  - Closed the six canonical-step `[TODO: DEV]` markers with their evidence. Resolved the six
    legacy n8n node markers as **mappings, not code**: four were absorbed by canonical steps, and
    two (`Parse Question & Extract Tickers`, `Webhook Response`) were **never built** and now say so.
  - Added lifecycle frontmatter. `todos_open: 2` -- one DEFINE on step 5's scoring constants, one
    APPROVE on gate 5. Both markers now sit in the recipe body so the count is greppable; note the
    same strings also appear inside the gate 1 and gate 5 test commands, where they are the test.
  - **Contract fix 1:** step 3 gained `type_errors`. A wrong-typed value was none of its five
    declared fields, so D02/D11/D17 had to be reported only in step 4 `flags`. Step 3 now reports
    them against a declared TYPE_CONTRACT; rows are still promoted (a wrong value is not a wrong
    shape), and step 4 still flags them for its quality assessment -- the same carry-forward
    pattern it already uses for step 3's rejects. Verified: 18/18 unchanged, step 4 totals unchanged.
  - **Contract fix 2:** the report Reader is now the compliance/audit reviewer the artifact actually
    serves. The report already carried source hashes, reproduced scoring parameters and a per-score
    trace chain; the declared reader now matches.
  - **Contract fix 3:** `reports/templates/market-sentiment-analysis-part-1.md` cited
    `logs/.../[RUN_ID].json` against the recipe's `logs/...-[DATE].json`. Recipe governs; template
    corrected.
  - **Gate 4's test was amended.** It previously passed if the script existed OR if a DEV-TODO
    marker was still present in the recipe -- satisfiable by doing nothing. It now compiles all six.
- **Design decisions worth recording:**
  - **Gates 5 and 6 were deliberately not written.** Gate 5 would be a false clearance: no live,
    external, or model call has ever run, and all three step-5 handoffs carry
    `approved_for_live_action: false`. Gate 6 is step 6's own output, not yet a human decision.
  - **Each gate record carries `residual_risk` and `voids_if`.** An audit reports what it found;
    it does not say pass. Gate 3's record states plainly that shape validation cannot catch a
    wrong-entity row.
  - **The legacy node section was relabelled historical, not closed as done.** Claiming six more
    scripts were written would have been false -- two of those nodes have no implementation at all.
- **Open issues:**
  - [DEFECT] **Gate 5's test is still self-satisfying** -- `test -f <approval>.json || rg "[TODO:
    APPROVE]"`. Now that `logs/gate-decisions/` exists, the approval file is absent, so the test
    falls through to the marker and reports a pass for a gate that has never been cleared. Same
    class as the gate-4 defect fixed above; left alone because it was not in scope, but it is now
    actively misleading and should be the next fix.
  - [OPEN] `[TODO: DEFINE]` scoring constants: the weights, thresholds and both keyword lists are
    ported verbatim from a source workflow that records no derivation, backtest or author.
    Reproduced so a historical score can be recomputed, not endorsed. Needs a named human.
  - [OPEN] `[TODO: APPROVE]` gate 5: live and model execution remain blocked.
  - [OPEN] Live mode is unimplemented. Needs real fetchers, credentials from the environment, and
    401/403/429/timeout/empty-200 handling the fixture corpus explicitly does not cover.
  - [OPEN] The step-scoped `TYPE_CONTRACT` is not a promoted schema. If accepted it belongs in
    `DATA_CONTRACT.md` with a named owner.
  - [NOT COVERED] Wrong-entity signals, upstream HTTP failure modes, encoding defects, and
    volume/pagination. The first of these is the class that reached a finished brief on 2026-08-26.
  - [OPEN] No independent test suite covers the six scripts, and CI runs none of the repo's 72
    existing Python test files.

## 2026-10-02 -- market-sentiment-analysis-part-1: both open TODOs closed, todos_open 0

- **Recipe:** market-sentiment-analysis-part-1, v0.2.0, `status: RUNNABLE-SAMPLE`, `todos_open: 0`.
  The steps 1-6 run itself is logged at `logs/RUN_LOG.md#2026-09-25`; this entry records the two
  typed-TODO closures, the gate-4/5 test fixes, and the rebase onto the current `origin/main`.
- **Inputs:** `recipes/market-sentiment-analysis-part-1.md`, `SNICKERDOODLE.md` (TODO closure table
  and the verification stack), `logs/gate-decisions/`, and the step-5 scoring parameters as ported
  from the named source workflow.
- **Commands:**
  - Full pipeline re-run, both fixture sets, after the rebase -> step 1 exit 0; clean set all exit 0;
    defective set steps 3 and 4 exit 1 by design, steps 2/5/6 exit 0.
  - All six gate tests as literally written -> all pass.
  - Gate-5 test break-tested across four cases (see below).
  - `node scripts/conformance.mjs` -> all conform.
- **Outputs:**
  - `logs/gate-decisions/market-sentiment-analysis-part-1-gate-5.json` -- **decision: deny**
  - Recipe: both typed TODOs closed in place; `todos_open` 2 -> 0; gate-5 test amended twice.
  - This entry.
- **Result:** `todos_open: 0`. Neither closure loosened anything -- one defines what the numbers are,
  the other refuses to switch anything on.
- **TODO closures:**
  - **[DEFINE] step 5 scoring constants -- closed by definition, not by endorsement.** The weights
    (price 0.40 / news 0.30 / social 0.30), the label thresholds (65/55/45/35), the price score map
    and both keyword lists are now restated in the recipe with their reasoning: they are inherited
    byte-for-byte from the `Aggregate & Calculate Sentiment` node so any score the original ever
    produced can be recomputed and audited. They carry **no claim** that the weighting or the word
    lists are analytically sound. Step 5 continues to raise `scoring_params_unattributed` on every
    run, and the report continues to file every score under inferred findings. Changing any value
    requires a new `scoring_params` version, because a score is only reconstructable against the
    parameter set that produced it.
  - **[APPROVE] gate 5 -- closed by a logged decision, and the decision is DENY.** The closure rule
    is "a logged gate decision", not "an approval", so a recorded refusal closes it honestly. Live
    execution was declined on four grounds: step 2 hard-stops in live mode, so approval would
    authorise a capability that does not exist; no credentials are configured, making approval a
    statement of intent rather than a decision; the frozen corpus explicitly does not cover
    401/403/429/timeout/empty-200, so live failure behaviour has never been exercised; and two of
    the three declined actions are outward-facing and irreversible once sent. Four preconditions to
    reopen are named in the record.
- **Design decisions worth recording:**
  - **Writing the deny record immediately re-created the defect it was meant to close.** The gate-5
    test at that moment read `test -f <record>.json || ...`, so the presence of a *refusal* cleared
    the gate exactly as an approval would. Caught on the same turn it was introduced. The test now
    reads `approved_for_live_action` out of the record instead of checking that the file exists.
    Break-tested four ways: no-call/no-record PASS; no-call/deny PASS; **live-call/deny FAIL**;
    live-call/approve PASS.
  - **A deny is a closure, not a loophole.** Recording "no" is what turns an unexamined gate into a
    decided one. The alternative -- leaving the TODO open indefinitely -- is how a gate quietly
    becomes decoration.
  - **The branch was rebased onto `origin/main` by cherry-pick, not by `git rebase`.** `origin/main`
    had moved to a lineage missing steps 4, 5 and 6, so replaying only the newer commits would have
    produced a branch whose recipe claims six working steps and whose gate-4 record asserts all six
    compile, while two scripts did not exist. Steps 4-5 were carried along deliberately.
- **Open issues:**
  - [BLOCKER] No accuracy rate exists. `labeled_briefs.csv` has 6 queued claims and an
    empty `accurate` column — the machine half runs, the human half has not started.
    No accuracy figure may be quoted for this system (P3).
  - [BLOCKER] Common-word vendors still lack exclusion lists (above).
  - [GATE OPEN] Supervisor routing review (Phase 2) — no Langfuse trace reviewed.
  - [GATE OPEN] Brief approval (Phase 2) — no procurement owner review process.
  - [BLOCKER] Per-source signal counts still stale (pre-purge). Recount before citing.
  - [BLOCKER] Groq token limit at company #33 of 50 — Phase 3 batch job still blocked.
  - [OPEN] `eval_runner.py` is not wired to any Mycroft phase gate. It reports; nothing
    yet requires it to pass before a brief ships. Deliberate for now — a gate is a hard
    stop and needs a named owner.

## 2026-12-09 -- Entity fix for common-word names, evidence-citing classifier, review queue; supervisor routing gate cleared

- **Recipe:** vendor-intelligence-brief v0.3.0 -> v0.4.0 (stays DRAFT).
- **Inputs:** Six commits in MuskanKhandelwal/AI-Vendor-Intelligence-Platform, branch
  `main`, spanning 2026-09-11 to 2026-11-18, plus 13 uncommitted files:
  - `58a214c` (09-11) Reject company names used as ordinary words — entity_filter.py, seed_companies.json
  - `c115926` (09-11) Migrate to create_agent; LangChain pins bounded
  - `bda9992` (09-11) Replace retired Groq model; rewrite CLASSIFICATION_PROMPT; fix traces
  - `37ed200` (10-11) Langfuse: one trace per brief
  - `72a97a5` (10-19) collector/models.py; Bedrock timeouts and retries
  - `1fd965a` (11-18) collector/settings.py (+149 in this commit; 156 lines now);
    frontend/review.html (+366 in this commit; 479 lines now); logging overhaul
  - UNCOMMITTED: `api/auth.py` (183L), `collector/manage_users.py` (150L), `app_users`
    table, `brief_cache.reviewed_by`, review endpoints, crontab rewrite
- **Commands:** Read all six commits and the uncommitted diff; counted
  `common_word_name` coverage from seed_companies.json; read the needs_review rule at
  agents/scoring.py:347; updated recipe, schema, DATA_CONTRACT and this log; ran
  `node scripts/conformance.mjs` and `npm run verify`.

- **[GATE CLEARED] Supervisor routing review (Phase 2)** — Muskan Khandelwal, 2026-12-09.
  - *What the gate asked for:* an operator review of the Langfuse trace of the
    supervisor's routing decisions, evidenced by a trace ID logged here.
  - *Why it could not have been met before:* the Langfuse handler was attached inside
    `get_llm()`, so every call opened its own root trace. One brief arrived as roughly
    20 unrelated rows named "ChatBedrockConverse" with no way to tell which agent made
    which call. A trace ID logged against that architecture would have identified a
    single LLM call, not a brief's routing. The gate was unsatisfiable as written from
    2026-07-09 until 2026-10-11.
  - *What changed:* `37ed200` moved the handler to the graph run via `trace_config()`;
    langchain-core's ambient run config propagates it, so the supervisor, each
    specialist and its tool calls nest under one named trace per brief.
  - *Evidence gap, stated plainly:* no specific trace ID has been recorded. The
    clearance rests on the owner's statement that traces were reviewed. Until a trace
    ID is pasted into this entry the provenance chain ends at an assertion rather than
    an artifact (P3). Listed as an open issue below.

- **[PARTIAL FIX] Common-word vendor names (`58a214c`).** The 2026-08-26 BLOCKER —
  wrong-entity claims reaching finished briefs — is fixed for one company.
  `entity_filter.py` gained `_is_generic_occurrence()`, rejecting text where the name
  appears only as a verb or compound modifier. Two rules: a verbal lead
  (to/and/how/that/help/will/can/...) followed by at most two lowercase words, with
  intervening words required to be lowercase so "to Microsoft and OpenAI" does not read
  as a verb phrase; and a wholly-lowercase hyphenated prefix ("gigawatt-scale"). ALL
  occurrences must be generic, so text that uses the words loosely but also names the
  company properly is kept. Judged on the headline or paper title only and never on the
  generated summary — the summary is written about the misattributed article and names
  the tracked vendor cleanly, which would mask the collision being tested for.
  `news_query()` now also excludes `exclude_terms` upstream.
  - *Coverage:* `common_word_name` is set on **1 of 50** companies (Scale AI, which also
    gained 8 exclude_terms). **Adept, Writer, Notion, Glean, Modal and Replicate — the
    six named in the 2026-08-26 entry — remain unprotected.** The flag is gated per
    company deliberately: the patterns that catch "to scale AI" would also strip
    legitimate phrasing for a distinctive name. Enabling it is a judged per-vendor
    decision, not a bulk toggle. The blocker downgrades to PARTIAL; it does not close.

- **[IMPROVEMENT] The news classifier must now cite its evidence (`bda9992`).**
  `CLASSIFICATION_PROMPT` was rewritten to emit, in order, `quoted_evidence` (the exact
  phrase containing the name), `grammatical_role` (`proper_noun_entity` /
  `common_word_or_verb` / `different_organization`), and only then `about_company` —
  true only if the role is `proper_noun_entity` and that entity plausibly is the AI
  vendor. The substitution test is explicit: if a synonym ("grow" for "scale") leaves
  the sentence making identical sense, it is the verb, not the company. The Elevate
  Education and SambaNova headlines captured in `evaluation/labeled_briefs.csv` are now
  worked examples in the prompt. These remain model judgments, but the decision is now
  auditable — a reviewer can see which phrase it rested on, not only the verdict.

- **[MECHANISM, NOT YET CITABLE] Human review queue (uncommitted).** `api/auth.py`
  (bcrypt + stateless JWT; `JWT_SECRET` has no default, because a fallback secret would
  make every deployment forgeable by anyone who read the source), two roles, a CLI-only
  account tool with no self-service signup, `frontend/review.html`, and the `app_users`
  table. Flagging is deterministic: `compute_confidence()` sets
  `needs_review = overall != "high" or bool(anomalies)` with no LLM call, plus an anomaly
  rule for >= 40% of signals sharing one date. The accountability column
  `brief_cache.reviewed_by` carries the principle in its own migration comment: who
  signed off, not just that someone did.
  - *Why gate 3 does not close:* this code is **uncommitted**. A gate clearance needs an
    artifact to cite, and a working directory is not one (P3). Commit upstream first.

- **[QUANTIFIED] The Groq blocker.** `crontab.txt` records the real figures: Groq's limit
  is 8,000 tokens per minute and the entity-check prompt costs ~1,800 tokens per
  headline, so a 50-company pass runs at roughly four headlines a minute and takes hours.
  News is therefore nightly (02:10), not two-hourly as planned — that schedule would
  overlap itself. EDGAR runs 07:00 and 19:00, GitHub every 6 hours. Phase 3 batch now
  exists as local cron, moved off the EC2 paths the file previously carried. The schedule
  also exists to stop the Supabase and Neo4j free tiers pausing, which they have done
  repeatedly while nothing ran. Worked around and measured, not solved.

- **[IMPROVEMENT] Runtime hardening (`c115926`, `72a97a5`, `1fd965a`).**
  `create_react_agent` -> `langchain.agents.create_agent` (deprecated in
  langgraph-prebuilt 1.1.0); Bedrock bounded at connect 10s / read 30s / 3 attempts,
  because a brief makes 7+ calls and botocore's default 60s read timeout is too patient
  for a request a user waits on; `collector/models.py` centralises model IDs after Groq
  retired `llama-3.3-70b-versatile` without notice and broke two collectors that each
  hardcoded the string; `collector/settings.py` replaces 36 scattered `os.getenv` calls
  where a typo'd key silently fell back to a default and the system ran on wrong config.

- **Outputs:**
  - `recipes/vendor-intelligence-brief.yaml` v0.4.0 — gate 2 `[CLEARED]`, `todos_open`
    2 -> 1, new `human_review:` section, new `architecture.runtime_hardening`, classifier
    and tracing updated, Scale AI issue downgraded, Groq blocker quantified
  - `data/verified/ai_company_signals-schema.yaml` v0.4.0 — common-word mitigation
    documented with its coverage limit; classifier evidence fields recorded as judgments
  - `DATA_CONTRACT.md` — `brief_cache` and `app_users` registered; three rules added
  - This entry
- **Result:** Two of three gates cleared. Recipe stays **DRAFT** — SPECIFIED requires
  zero open TODOs and gate 3 remains open. No attestation.
- **Open issues:**
  - [EVIDENCE GAP] No Langfuse trace ID recorded for the gate-2 clearance. Paste one into
    this entry to complete the chain.
  - [GATE OPEN] Brief approval (Phase 2). Mechanism built but uncommitted upstream.
  - [PARTIAL] `common_word_name` covers 1 of 50 companies; six known-risky vendors remain.
  - [BLOCKER] No accuracy rate exists. `evaluation/labeled_briefs.csv` still has an empty
    `accurate` column — unchanged since 2026-08-26.
  - [BLOCKER] Per-source signal counts still stale (pre-purge, 2026-08-07). Recount.
  - [OPEN] 13 files uncommitted in the platform repo, including the entire auth layer.
    Mycroft again documents work with no hash to cite for that portion.
  - [OPEN] `eval_runner.py` still wired to no Mycroft phase gate.
  - [OPEN] Live mode remains unimplemented, and is now explicitly declined rather than merely
    pending. Reopening requires the four preconditions in the gate-5 record.
  - [OPEN] The step-scoped `TYPE_CONTRACT` in steps 3 and 4 is still not a promoted schema. If
    accepted it belongs in `DATA_CONTRACT.md` with a named owner.
  - [OPEN] `attestation` stays null. `VERIFIED` needs an attestation bound to this recipe version,
    and the SNICKERDOODLE format requires a mandatory "Did not test" section.
  - [NOT COVERED] Wrong-entity signals, upstream HTTP failure modes, encoding defects, and
    volume/pagination. The first is the class that reached a finished brief on 2026-08-26.
  - [OPEN] No independent test suite covers the six scripts, and CI runs none of the repo's existing
    Python test files.

## 2026-10-02 -- attestation recorded for market-sentiment-analysis-part-1 v0.2.0 (status unchanged)

- **Recipe:** market-sentiment-analysis-part-1 v0.2.0, `status: RUNNABLE-SAMPLE` (**unchanged**),
  `attestation: logs/attestations/market-sentiment-analysis-part-1-v0.2.0.md`.
- **Inputs:** `SNICKERDOODLE.md` (attestation format + lifecycle table), the two prior RUN_LOG
  entries for this recipe, `logs/gate-decisions/` (5 records), the generated audits and reports.
- **Commands:** branch rebased onto the current `origin/main`; full pipeline re-run on both fixture
  sets -> step 1 exit 0, clean all exit 0, defective steps 3/4 exit 1 by design; all six gate tests
  pass; `node scripts/conformance.mjs` -> all conform.
- **Outputs:** `logs/attestations/market-sentiment-analysis-part-1-v0.2.0.md`; `attestation:` path
  recorded in the recipe frontmatter; this entry.
- **Result:** An attestation exists, bound to v0.2.0, in the SNICKERDOODLE format: 17 tested rows --
  of which **7 are deliberate attempts to break the thing** -- a mandatory Did-not-test section with
  10 entries, and 9 defects that broke during testing and were fixed.
- **Status NOT promoted to VERIFIED, deliberately.** The lifecycle is
  DRAFT -> SPECIFIED -> RUNNABLE-SAMPLE -> RUNNABLE-LIVE -> VERIFIED. Reaching VERIFIED requires
  passing through RUNNABLE-LIVE, whose gate test is "live run with a human clearing every gate".
  Neither condition holds: **no live run has ever happened** (live mode is unimplemented and step 2
  hard-stops before any fetch), and **not every gate is cleared** -- gate 5 is recorded
  `decision: deny` with `approved_for_live_action: false`. Setting the status today would assert a
  live run that never occurred and a clearance that was explicitly refused. Per the constitution,
  "editing the status field without the evidence is a violation, not a promotion."
- **What VERIFIED would require, in order:** implement live mode in step 2; add a second fixture set
  covering 401/403/429/timeout/empty-200 with declared expected detections; reopen gate 5 against
  the four preconditions in its record and log an approval naming the approver; perform a live run
  with every gate cleared, logged (that earns RUNNABLE-LIVE); then record a **fresh** attestation
  bound to the version that ran live, since any edit to the recipe or its scripts voids this one.
- **Design decisions worth recording:**
  - **The Did-not-test section is the load-bearing half.** It names live execution, whether the
    score is correct, wrong-entity signals, HTTP failure modes, encoding defects, volume, the
    untestable `redditMentions > 20` branch, the absence of any unit tests, cross-platform
    behaviour, and interrupted runs. An empty one would have been the new "it works".
  - **An attestation that cannot promote is still worth recording.** It fixes what was exercised, at
    which version, with its boundary stated -- which is what makes the next one comparable.
- **Open issues:**
  - [OPEN] Live mode unimplemented and explicitly declined; see the gate-5 record.
  - [OPEN] `TYPE_CONTRACT` in steps 3 and 4 is still step-scoped, not promoted to `DATA_CONTRACT.md`.
  - [OPEN] No unit tests for the six scripts; CI runs none of the repo's existing Python tests.
  - [NOT COVERED] Wrong-entity signals, HTTP failure modes, encoding defects, volume/pagination.

## 2026-10-04 -- contradiction-detection-agent: six step scripts built, sample run, promoted to RUNNABLE-SAMPLE

- **Recipe:** `recipes/contradiction-detection-agent.md` v0.2.0, status RUNNABLE-SAMPLE, todos_open 0. Before this change it had no lifecycle frontmatter and its six step scripts were still to be written (`[TODO: DEV]`). Its 16 per-node scripts are left unchanged.
- **Inputs:** the original workflow `data/mycroft-main/n8n-workflows/originals/n8n_Workflows/Contradiction_Detection_Agent/Contradiction_detection_agent.json` (26 nodes); a new frozen synthetic corpus `data/raw/contradiction-detection-agent/sample/` (16 fictional companies; 17 catalogued defects; `expected-flags.json` written from the original JavaScript before any port); `SNICKERDOODLE.md`; the recipe contract.
- **Commands:**
  - `python3 scripts/tools/contradiction-detection-agent-run-sample.py --fixture-set clean`: steps 1-6 exit 0 (16 companies, 13 flags)
  - `python3 scripts/tools/contradiction-detection-agent-run-sample.py --fixture-set defective`: step 3 exits **1** by design (13 shape defects); step 6 still writes the report and audit
  - `python3 scripts/tools/contradiction-detection-agent-parity-check.py`: exit 0, 16/16 companies match the original JavaScript (run under a Node shim)
  - `python3 scripts/tools/contradiction-detection-agent-self-test.py`: exit 0, 38/38 checks as expected
  - `python3 scripts/tools/contradiction-detection-agent-gate-check.py --gate 1` … `--gate 6`: all six pass
  - `node scripts/conformance.mjs`: all conform; `node scripts/manifest-check.mjs`: passed
- **Outputs:** step scripts `scripts/{tools,ingest,gigo}/contradiction-detection-agent-*.py` (6) and supporting scripts (run-sample, gate-check, parity-check, self-test); `data/raw|verified/contradiction-detection-agent/runs/sample-001-{clean,defective}/`; audits beside the verified data; `reports/generated/contradiction-detection-agent-2026-09-30-{clean,defective}.md`; `logs/contradiction-detection-agent-2026-09-30-{clean,defective}.json`; `logs/contradiction-detection-agent/self-test-results.{json,md}`; `logs/gate-decisions/contradiction-detection-agent-gate-{1..5}.json`.
- **Result:**
  - 17/17 catalogued defects detected at the step and row the manifest names, 0 false findings.
  - The parity check catches 3 deliberately broken ports.
  - Break tests (empty tree, live mode, changed fixture, repaired broken file, renamed node, step 5 before step 4, no half-built bundles) all stop as designed.
  - Every gate test fails on an empty tree.
  - Two clean runs are byte-identical.
  - **Promotion evidence (DRAFT -> SPECIFIED -> RUNNABLE-SAMPLE):** the typed TODOs closed (DEV by the scripts plus conformance plus handoff conditions; DEFINE and APPROVE by the decisions below), a full sample run, conformance passing, and audits generated and read.
- **Gate decisions:** Tanmay Kulkarni, 2026-10-04, verbatim "D1 clear, D2 deny, D3 keep, D4 log".
  - Gates 1-4 approved for the sample run.
  - Gate 5 **denied**: live mode declined, with four preconditions to reopen.
  - `[TODO: DEFINE]` closed: thresholds kept as inherited, unvalidated.
  - Pattern 3's wording kept as ported and logged in *Notes from porting*.
  - Gate 6 not yet decided.
- **Changes made this session:**
  - The six gate tests now call `gate-check.py`, so each checks its condition directly and can fail. The previous tests are kept in the recipe for the record.
  - New recipe sections: Notes from porting, Sample corpus and evidence, Supporting scripts.
  - One stop condition added: no live run until queries pass their values as parameters.
  - Per-node outline labelled historical, nothing deleted.
- **Open issues:**
  - [OPEN] Gate 6 decision.
  - [OPEN] Live mode: the four preconditions in the gate-5 record.
  - [NOT COVERED] Live behaviour, LLM output, and live failure modes.

## 2026-10-04 -- contradiction-detection-agent: report step fixed during gate-6 review; gate 6 approved

- **Recipe:** `recipes/contradiction-detection-agent.md` v0.2.0, status RUNNABLE-SAMPLE (unchanged), `last_gate` now gate 6.
- **Found while reviewing the reports for gate 6** (in this recipe's own report step, `scripts/tools/contradiction-detection-agent-produce-human-report.py`):
  - on the stopped (defective) run the report counted 13 rejects and the agent log 0, because the log counted step-4 rejects only;
  - checks a stopped run never reached (duplicates, the lookback) were shown as 0 instead of "not checked";
  - the clean report's recommendation still named gates 1-4, which were already decided.
- **Changes:** one reject list now feeds both the report and the log; unchecked items say "not checked" (and the log lists them in `not_checked`); the recommendation is built from the gate records. New self-test section G checks all three and was confirmed to fail on the previous version (3 unexpected).
- **Commands:**
  - `python3 scripts/tools/contradiction-detection-agent-run-sample.py --fixture-set clean` and `--fixture-set defective`: as before (clean exit 0, 13 flags; defective stops at step 3 by design)
  - `python3 scripts/tools/contradiction-detection-agent-parity-check.py`: exit 0, 16/16
  - `python3 scripts/tools/contradiction-detection-agent-self-test.py`: exit 0, 42/42 checks as expected
  - `python3 scripts/tools/contradiction-detection-agent-gate-check.py --gate 1` … `--gate 6`: all six pass
  - `node scripts/conformance.mjs`: all conform; `node scripts/manifest-check.mjs`: passed
- **Gate decisions:** Tanmay Kulkarni, 2026-10-04.
  - "D1 clear" reconfirmed after the fix; gate 3 and 4 evidence re-hashed.
  - Gate 6 **approved** ("D5 approve"): `logs/gate-decisions/contradiction-detection-agent-gate-6.json`, hashing both reports and both agent logs.
- **Open issues:**
  - [OPEN] Live mode: the four preconditions in the gate-5 record (needs live data access and a new decision by a named human).
  - [NOT COVERED] Live behaviour, LLM output, and live failure modes.

## 2026-10-10 -- portfolio-price-fetcher + portfolio-dashboard: four [TODO: DEV] closures (provenance, data shape, the calculation port), sample mode

- **Recipes:** `recipes/portfolio-price-fetcher.md` and `recipes/portfolio-dashboard.md` (the Portfolio Visualization Agent; the dashboard calls the price fetcher). Both now carry status frontmatter: `status: DRAFT`, v0.2.0; `todos_open` 4 and 7.
- **Closed (each with its script, a status line and evidence in the recipe):**
  - price fetcher step 1 `scripts/tools/portfolio-price-fetcher-verify-provenance.py`; step 3 `scripts/gigo/portfolio-price-fetcher-validate-data-shape.py`; step 5 `scripts/tools/portfolio-price-fetcher-run-approved-tools.py` (a Python port of Calculate Metrics and Aggregate Summary)
  - dashboard step 1 `scripts/tools/portfolio-dashboard-verify-provenance.py`
- **Inputs:** each recipe's declared workflow JSON (read as the named source file the recipe declares); a frozen sample corpus `data/raw/portfolio-price-fetcher/sample/` (5 clean responses for the workflow's own tickers, 5 catalogued defects, SHA-256 manifest; every price invented and labelled); `data/raw/portfolio-price-fetcher/run-envelope.json` (mode sample).
- **Outputs:** `logs/portfolio-price-fetcher-provenance-2026-10-10.json`, `logs/portfolio-dashboard-provenance-2026-10-10.json`, `data/verified/portfolio-price-fetcher/{clean,defective}/validated.json` + `validate-audit.md`, `data/verified/portfolio-price-fetcher/clean/portfolio-summary.json`, `logs/portfolio-price-fetcher-run-approved-tools-2026-10-10.json`, `logs/portfolio-price-fetcher/self-test-results.{json,md}`.
- **Commands:**
  - provenance: price fetcher exit 0 (node table matches, both portfolio definitions agree, fixtures intact); dashboard exit 0 (calls the Price Fetcher by name; placeholder workflow id noted)
  - step 3: clean exit 0 (5 promoted); defective exit 1 by design (5/5 catalogued defects rejected)
  - step 5: clean exit 0 (total 65098.13); defective refused (exit 1, nothing written)
  - `python3 scripts/tools/portfolio-price-fetcher-parity-check.py`: exit 0, 5/5 holdings and the summary agree with the original JavaScript (excluded: lastUpdatedFormatted, host-locale dependent)
  - `python3 scripts/tools/portfolio-price-fetcher-self-test.py`: exit 0, 15/15 checks as expected, including 7 deliberate breaks
  - `node scripts/conformance.mjs`: all conform; `node scripts/manifest-check.mjs`: passed
- **Fixed while building:** the port first wrote `lastUpdated` as `...00Z`; JavaScript's `toISOString()` writes `...00.000Z`. Caught by the parity check, fixed in the port.
- **Unchanged:** the four generated per-node scripts for these recipes (`scripts/ingest/portfolio-price-fetcher-fetch-stock-prices.py`, `scripts/tools/portfolio-price-fetcher-calculate-metrics.py`, `scripts/tools/portfolio-dashboard-call-portfolio-price-fetcher.py`, `scripts/tools/portfolio-dashboard-webhook.py`), byte-identical.
- **Open issues:**
  - [OPEN] Price fetcher steps 2, 4, 6 and the report-script mapping; dashboard steps 2-6 and its two script mappings: still `[TODO: DEV]`.
  - [OPEN] Live mode: no approval record; Yahoo Finance is never called (the handoff is recorded with `approved_for_live_action: false`).
  - [NOT COVERED] Real market data, live behaviour, and the dashboard's HTML generation.

## 2026-10-10 -- portfolio-price-fetcher: run instructions added

- **Artifact:** `logs/portfolio-price-fetcher/README.md`, covering how to run the closed steps of `recipes/portfolio-price-fetcher.md` and `recipes/portfolio-dashboard.md` (commands, stop conditions, outputs, the sample corpus, what is not covered). Documentation only; no script or data changed.

## 2026-10-17 -- what-if-simulation-agent: three [TODO: DEV] closures + two script mappings (provenance, data shape, the six-node port), sample mode

- **Recipe:** `recipes/what-if-simulation-agent.md`, which had no status frontmatter. It now carries `status: DRAFT`, `todos_open: 5`, `recipe_version: 0.2.0`, `attestation: null`. It stays `DRAFT`, which is honest: the recipe is not yet SPECIFIED.
- **Closed (each with its script, a status line and evidence in the recipe):**
  - step 1 `scripts/tools/what-if-simulation-agent-verify-provenance.py`; step 3 `scripts/gigo/what-if-simulation-agent-validate-data-shape.py`; step 5 `scripts/tools/what-if-simulation-agent-run-approved-tools.py`
  - mapped to those scripts, with the original notes kept: the Parse & Validate Input node (to step 3's contract and step 5's first node) and the Aggregate & Score All Simulations node (to step 5)
- **Inputs:** the recipe's declared workflow JSON (read as the named source file); a frozen sample corpus `data/raw/what-if-simulation-agent/sample/` (15 clean requests that reach all 9 growth-and-sentiment cells, all 3 risk appetites, all 3 horizons and all 5 final recommendations; 10 catalogued defective ones; SHA-256 manifest; every company and number invented); `data/raw/what-if-simulation-agent/run-envelope.json` declaring sample mode.
- **Outputs:** `logs/what-if-simulation-agent-provenance-2026-10-17.json`, `logs/what-if-simulation-agent-run-approved-tools-2026-10-17.json`, `data/verified/what-if-simulation-agent/{clean,defective}/validated.json` and `validate-audit.md`, `data/verified/what-if-simulation-agent/clean/simulation-results.json`, `logs/what-if-simulation-agent/{parity-results.json,self-test-results.json,self-test-results.md,README.md}`.
- **Commands:**
  - step 1: exit 0 (node table matches the workflow's 13 nodes, the connections form the chain the port assumes, fixtures intact)
  - step 3: clean exit 0 (15/15 accepted); defective exit 1 by design (10/10 rejected, each for its own reason)
  - step 5: clean exit 0 (15 results, each ending in the prompt the Groq node would send); defective refused (exit 1, nothing written)
  - `python3 scripts/tools/what-if-simulation-agent-parity-check.py`: exit 0, 23/23 requests identical to the original JavaScript (every field, every character of the prompt), with the clock and Math.random pinned inside the JavaScript run
  - `python3 scripts/tools/what-if-simulation-agent-self-test.py`: exit 0, 18/18 checks as expected, including 10 deliberate breaks (a renamed node, a skipped simulator, a changed fixture, the tools handed rejected data, and four breaks of the port: Python's round, Python's formatting, Python's min/max with NaN, Python's number printing; each caught)
  - `node scripts/conformance.mjs`: all conform; `node scripts/manifest-check.mjs`: passed
- **Fixed while building:** the parity check found that Python's `min` and `max` do not treat NaN the way JavaScript's `Math.min` and `Math.max` do (any NaN makes the answer NaN), which changed the aggregate verdict on the two NaN requests. The port now has `js_min` and `js_max`. The self-test's break for it is caught.
- **Observation, offered as an open question for the maintainers and not as a finding:** in JavaScript a value that parses to NaN passes every comparison, so the Parse & Validate Input node's own five rules accept it. The step-3 gate here adds one rule (numeric fields must be finite) and says so in every audit; the port itself still copies the node exactly, so the parity check can compare NaN behaviour too.
- **Unchanged:** the eight generated per-node scripts for this recipe (`scripts/gigo/what-if-simulation-agent-parse-groq-response.py`, `-parse-validate-input.py`, `-save-to-postgresql.py`; `scripts/tools/what-if-simulation-agent-aggregate-score-all-simulations.py`, `-build-ai-prompt.py`, `-groq-generate-investment-insights.py`, `-sim-2-risk-appetite-simulator.py`, `-webhook-receive-simulation-request.py`), and the sibling recipe `recipes/n8n-what-if-simulation-agent.md`.
- **Open issues:**
  - [OPEN] Steps 2, 4 and 6 and the script mappings for the respond-to-webhook and human-report nodes: still `[TODO: DEV]` (`todos_open` is 5).
  - [OPEN] Live mode: no approval record; the Groq call and the PostgreSQL write are only recorded handoffs (`approved_for_live_action: false`); the nodes after the prompt are not ported.
  - [NOT COVERED] Real market data, live behaviour, and whether the simulators' investment logic is sound (ported faithfully, not judged).


## 2026-10-25 -- scenariostresstestingagent: three [TODO: DEV] closures (provenance, data shape, the stress-test chain port), sample mode

- **Recipe:** `recipes/scenariostresstestingagent.md`, which had no status frontmatter. It now carries `status: DRAFT`, `todos_open: 5`, `recipe_version: 0.2.0`, `attestation: null`. It stays `DRAFT`, which is honest: the recipe is not yet SPECIFIED.
- **Closed (each with its script, a status line and evidence in the recipe):**
  - step 1 `scripts/tools/scenariostresstestingagent-verify-provenance.py`; step 3 `scripts/gigo/scenariostresstestingagent-validate-data-shape.py`; step 5 `scripts/tools/scenariostresstestingagent-run-approved-tools.py`
  - the step-5 port also covers, with the generated per-node scripts left unchanged, the Stress_Test_Engine and Save_Portfolio_Before_LLM nodes (an "Also covered" line under each), and the Validate Portfolio and Load_Template_Scenario code nodes, which the recipe does not list as steps
- **Inputs:** the recipe's declared workflow JSON (read as the named source file); a frozen sample corpus `data/raw/scenariostresstestingagent/sample/` (12 clean requests that reach all five template scenarios, the custom-scenario route, all four risk levels, both sides of the weight-rescale rule and the exact 10-percent threshold; 10 catalogued defective ones; SHA-256 manifest; every portfolio and number invented); `data/raw/scenariostresstestingagent/run-envelope.json` declaring sample mode.
- **Outputs:** `logs/scenariostresstestingagent-provenance-2026-10-25.json`, `logs/scenariostresstestingagent-run-approved-tools-2026-10-25.json`, `data/verified/scenariostresstestingagent/{clean,defective}/validated.json` and `validate-audit.md`, `data/verified/scenariostresstestingagent/clean/stress-results.json`, `logs/scenariostresstestingagent/{parity-results.json,self-test-results.json,self-test-results.md,README.md}`.
- **Commands:**
  - step 1: exit 0 (node table matches the workflow's 16 nodes, the 18 connections match the wiring the port assumes, fixtures intact)
  - step 3: clean exit 0 (12/12 accepted); defective exit 1 by design (10/10 rejected, each for its own reason)
  - step 5: clean exit 0 (11 stress-tested, 1 stopped at the Groq handoff; risk levels CRITICAL 7, HIGH 1, MODERATE 1, LOW 2); defective refused (exit 1, nothing written)
  - `python3 scripts/tools/scenariostresstestingagent-parity-check.py`: exit 0, 24/24 compared cases identical to the original code (Validate Portfolio under node; the three Python nodes by exec inside a small shim), one defective request (a string weight) not modelled and refused by the gate
  - `python3 scripts/tools/scenariostresstestingagent-self-test.py`: exit 0, 27/27 checks as expected, including 12 deliberate breaks (a renamed node, a rewired connection, a tampered fixture, a holding without a ticker, and eight breaks of the port: no rescale, a wrong threshold, `>=` for `>`, one-decimal rounding, an extra shock, a wrong default scenario, a wrong sector, a custom scenario on the template branch; each caught)
  - `node scripts/conformance.mjs`: all conform; `node scripts/manifest-check.mjs`: passed
- **Fixed while building:** none needed beyond a corpus design choice; the parity check matched on the first full run (including the engine's error branches and the `portfolio.holdings is not iterable` message).
- **Observations, offered as open questions for the maintainers and not as findings:**
  - the Stress_Test_Engine uses a fixed sector map (ten tickers; any other ticker is treated as `tech_sector`) and a fixed starting value of 10000; the two lists `ai_stocks` and `growth_stocks` are fixed too
  - two template shocks are defined but the engine never reads them: `volatility_spike` (every scenario) and `all_sectors` (black_swan), so black_swan applies only its market shock; `horizon_days` passes through Validate Portfolio and is not used
  - a holding with no weight passes Validate Portfolio when the other weights sum to 1.0 and then fails in the engine (`KeyError: 'weight'`); all-zero weights are rescaled by zero, become NaN, and the engine fails on them (`TypeError`); a negative weight, an unknown scenario_type, and an empty holdings array all run without a message (the step-3 gate rejects these four, says so in its audit, and the port reproduces the workflow's behaviour so parity holds either way)
  - the Fetch_Data node carries a placeholder API key string and a fixed symbol (NVDA); it is never called here
- **Unchanged:** the eight generated per-node scripts for this recipe (`scripts/gigo/scenariostresstestingagent-parse-input.py`; `scripts/ingest/scenariostresstestingagent-fetch-data.py`; `scripts/tools/scenariostresstestingagent-{basic-llm-chain,groq-chat-model,parse-llm-response,save-portfolio-before-llm,stress-test-engine,webhook-trigger}.py`).
- **Open issues:**
  - [OPEN] Steps 2, 4 and 6 and the script mappings for the respond-to-webhook and human-report nodes: still `[TODO: DEV]` (`todos_open` is 5).
  - [OPEN] Live mode: no approval record; the Alpha Vantage request, the Groq call and the webhook reply are only recorded handoffs (`approved_for_live_action: false`); Parse_LLM_Response is not ported, so a custom scenario stops at the Groq handoff.
  - [NOT COVERED] Real portfolios, live behaviour, and whether the template shocks and the engine's risk thresholds are sound (ported faithfully, not judged).

## 2026-11-01 -- scenariostresstestingagent: two more [TODO: DEV] closures (quality check, human report), sample mode

- **Recipe:** `recipes/scenariostresstestingagent.md` stays `status: DRAFT`; `todos_open` goes from 5 to 3 and `recipe_version` from 0.2.0 to 0.3.0. `attestation` and `last_gate` are unchanged. Each closure below keeps its original `[TODO: DEV]` text word for word on a `Closed 2026-11-01` line, with a status line (input, output, how it stops, evidence).
- **Closed:**
  - step 4 `scripts/gigo/scenariostresstestingagent-transform-quality-check.py`: re-derives every stress result from the workflow's own template shocks with exact decimals (it does not call the step-5 engine), reconciles per-position and total figures, risk level, ordering and weights, looks for duplicates by id and by content, and raises advisory flags for a human
  - step 6 `scripts/tools/scenariostresstestingagent-produce-human-report.py`: writes the report (the Output Contract's reader, decision enabled and fifteen sections) and the agent log (its sixteen fields); judges the six phase gates from evidence; separates verified findings from labelled readings of the sample; can only recommend a sample-mode next phase and always blocks live execution without an approval record
- **Inputs:** the existing invented sample corpus and the step-3 and step-5 outputs and step-1 and step-5 logs from 2026-10-25; the run envelope. Nothing new was fetched; no network, no credentials.
- **Outputs:** `data/verified/scenariostresstestingagent/{clean,defective}/quality-check.json` and `quality-notes.md`; `reports/generated/scenariostresstestingagent-2026-11-01.md` and `-defective.md`; `logs/scenariostresstestingagent-2026-11-01.json` and `-defective.json`; `logs/scenariostresstestingagent/report-self-test-results.{json,md}` and `README-steps-4-and-6.md`; a new self-test `scripts/tools/scenariostresstestingagent-report-self-test.py`.
- **Commands:**
  - step 4: clean exit 0 (12 accepted: 11 results reconcile on every check, 1 stops at the Groq handoff, 0 duplicates, 11 advisory flags); defective exit 1 by design (10 rejects, nothing to check)
  - step 6: clean exit 0 and defective exit 0, gate 6 PASS on both; two runs with the clock pinned give identical bytes
  - `python3 scripts/tools/scenariostresstestingagent-report-self-test.py`: exit 0, 26/26 checks as expected, including 11 deliberate breaks (a position's loss, a position's shock, the total loss, the final value, the risk level, the top-losers order, the weights, the scenario name, a duplicate id, a duplicate book under another id, a missing result) and 3 refusals of step 6 (step 4's output missing, step 4's output not accounting for the accepted requests, an envelope declaring live calls)
  - still passing after this change: step 1 (node table match, chain match, ported nodes, fixtures), `scenariostresstestingagent-parity-check.py` 24/24 identical to the original code, `scenariostresstestingagent-self-test.py` 27/27
  - `node scripts/conformance.mjs`: 963 files, all conform; `node scripts/manifest-check.mjs`: passed
- **Fixed while building:**
  - the report's step table first showed sixteen steps and "14 of 16 step scripts exist": the recipe parser had also read the preserved list of ten workflow-node steps further down the recipe. It now reads only the `## Steps` section. Seen in the first generated report, before anything was saved.
  - step 4 first counted the custom-scenario request (which stops at the Groq handoff and has no result) among the reconciled results; it now reports `handed_off` separately (11 reconciled, 1 handed off)
  - the "concentrated" flag first fired on seven books at exactly half; it now means one holding strictly more than half (one request in the corpus)
  - step 4's unreadable-input case exited 1 although its docstring and the recipe say exit 2; fixed, and the self-test now asserts exactly 2 and that nothing is written
- **Observations, offered as open questions for the maintainers and not as findings:**
  - the engine's risk rule is "above" each line, so a drawdown of exactly 10.0% is LOW (`c11-exactly-ten-percent`); the corpus keeps that case on purpose and step 4 flags it as on a line
  - the recipe's second preserved script mapping (`scripts/tools/scenariostresstestingagent-produce-human-report.py`) now names a script that exists; it is left as its original wording and still counted in `todos_open`, for a maintainer to close if that reading is right
- **Unchanged:** the eight generated per-node scripts for this recipe, and every file added on 2026-10-25.
- **Open issues:**
  - [OPEN] Step 2 (ingest) and the respond-to-webhook script mapping are still `[TODO: DEV]`; the report mapping line is as noted above (`todos_open` is 3).
  - [OPEN] Live mode: no approval record; the Alpha Vantage request, the Groq call and the webhook reply are only recorded handoffs; a custom scenario still stops at the Groq handoff.
  - [NOT COVERED] Real portfolios, live behaviour, and whether the template shocks and risk lines are sound (re-derived faithfully, not judged). No human has yet cleared this sample run for the next phase; the report says so.

## 2026-11-02 -- scenariostresstestingagent: step 6 judges the recipe's stop conditions from evidence (a correction to #81), sample mode

- **What reading the page as its reader found:** in the agent logs written on 2026-11-01, stop condition 1 (credentials hardcoded instead of read from environment variables) was recorded as `triggered: true`. Nothing was hardcoded. Step 6 had tested whether any script reads the environment, which is the behaviour the condition asks for, and its pattern matched the words in its own source line. The other three conditions were recorded as not triggered without a check behind them, and the human report did not mention stop conditions, so the machine's page and the person's page disagreed. The self-test had checked that the log has its sixteen fields, not what the stop-condition values say.
- **Changed (our own files from #81, and the recipe):**
  - `scripts/tools/scenariostresstestingagent-produce-human-report.py`: each of the four stop conditions is now judged from evidence and recorded with its own evidence string (a scan of this recipe's scripts, raw data and recipe for a quoted literal assigned to an api key, secret, token, password or authorization, an `sk-` key or a Bearer token; the run envelope and the approval record; the sample folder and its manifest; the report's provenance sections). The report's run summary gains one line, "Stop conditions: N of 4 triggered", so both pages say the same thing; if one triggers, the recommendation to approve becomes NO.
  - `scripts/tools/scenariostresstestingagent-report-self-test.py`: four new checks (four conditions with four different evidence strings and none triggered; the scan does not flag the report script itself; the report's count equals the log's; a hardcoded key planted in a script, built at run time, trips condition 1, both pages say so and approve turns NO). 30 checks now.
  - `logs/scenariostresstestingagent-2026-11-01.json` and `-defective.json`, `reports/generated/scenariostresstestingagent-2026-11-01.md` and `-defective.md`: regenerated in place with the clock pinned; a diff against the 2026-11-01 versions shows only the four stop-condition entries and the one summary line differ.
  - `recipes/scenariostresstestingagent.md`: step 6's status line gains a sentence on the stop conditions; `recipe_version` 0.3.0 to 0.3.1. `status` stays `DRAFT` and `todos_open` stays 3.
  - `logs/scenariostresstestingagent/report-self-test-results.{json,md}` and `README-steps-4-and-6.md`: regenerated and one section added.
- **Commands:**
  - step 6: clean and defective exit 0, gate 6 PASS; stop conditions 0 of 4 triggered on both; two runs with the clock pinned give identical bytes
  - `python3 scripts/tools/scenariostresstestingagent-report-self-test.py`: exit 0, 30/30 checks as expected
  - still passing: `scenariostresstestingagent-self-test.py` 27/27, the parity check 24/24, step 1's provenance check
  - `node scripts/conformance.mjs` and `node scripts/manifest-check.mjs`: passed
- **Fixed while building:** the first version of the planted-key check kept the credential-shaped text literally in the self-test's source, so the scan flagged the self-test file itself in a clean tree. The new "does not flag its own scripts" check caught it; the string is now assembled at run time, and a scan of the 41 files of this recipe finds nothing.
- **Unchanged:** the eight generated per-node scripts, every file added on 2026-10-25, and step 4's outputs.
- **Open issues:** as on 2026-11-01: step 2 (ingest) and the respond-to-webhook script mapping are still `[TODO: DEV]`, the report-script mapping line is left as its original wording (`todos_open` is 3), live mode has no approval record, and no human has yet cleared this sample run for the next phase.

## 2026-11-09 -- scenariostresstestingagent: the last [TODO: DEV] closure (step 2, ingest declared inputs), sample mode; all six steps now run through the CLI

- **What reading the repo's own tools showed:** `node scripts/snickerdoodle.mjs list` reported this recipe at 5/6 steps built, and `snickerdoodle run scenariostresstestingagent --sample` stopped at step 2 because the runner will not run an unbuilt step. Step 2 was the only open todo (`todos_open: 1`, after upstream's refresh).
- **Added:**
  - `scripts/ingest/scenariostresstestingagent-ingest-inputs.py`: the conductor's Source and Credential Check, sample mode. Reads the 22 frozen fixtures (SHA-256 against the manifest) and keeps each body unchanged; lists the workflow's sources (webhook available, chat skipped, Alpha Vantage and Groq approval-required); asks the environment only whether `ALPHA_VANTAGE_API_KEY` and `GROQ_API_KEY` are set; stops before transformation on any reject or a non-sample envelope. No network, no credential value read.
  - `scripts/tools/scenariostresstestingagent-ingest-self-test.py`: 37 checks, including the deliberate breaks, an import scan, and a dummy credential that must reach no output.
  - `data/raw/scenariostresstestingagent/ingest/` (`clean/ingested.json`, `defective/ingested.json`, `source-check.json`, `ingest-audit.md`), `logs/scenariostresstestingagent/ingest-self-test-results.{json,md}`, `README-step-2.md`, `full-sample-run-2026-11-09.md` (the CLI transcript, run on a scratch copy of the tree).
  - `reports/generated/scenariostresstestingagent-2026-11-09.md` and `-defective.md`, and `logs/scenariostresstestingagent-2026-11-09.json` and `-defective.json`: step 6's report and agent log now that six steps are built (`steps_completed` 1 to 6), clock pinned.
- **Changed (our own files, and the recipe):**
  - `recipes/scenariostresstestingagent.md`: step 2 gets its closure note and status line in the format of the other five (original TODO wording kept); the Flags cell for step 2 lists what the script implements; step 3's status line no longer says step 2 is open; `todos_open` 1 to 0; `recipe_version` 0.3.2 to 0.4.0. `status` stays `DRAFT`.
  - `scripts/tools/scenariostresstestingagent-produce-human-report.py`: the sentence "step 2 (ingest) is still open" in the decision recommendation was fixed text; it is now built from the recipe's open steps, so it is true whenever the report is made.
  - `scripts/tools/scenariostresstestingagent-report-self-test.py`: its gate-4 check expected "5 of 6, step 2" and now reads the recipe's own state; one new check that the recommendation names an open step only when the recipe has one (31 checks, was 30). `report-self-test-results.{json,md}` regenerated.
  - `scripts/gigo/scenariostresstestingagent-validate-data-shape.py`: one sentence in the docstring (it said step 2 was open); no behaviour change.
  - `logs/scenariostresstestingagent/README.md`: a short pointer to the later READMEs appended.
- **Commands:**
  - step 2: exit 0; 12 clean and 10 defective read, 0 rejected; handoff condition met; `--no-write` writes nothing
  - `python3 scripts/tools/scenariostresstestingagent-ingest-self-test.py`: exit 0, 37/37 checks as expected
  - still passing: `scenariostresstestingagent-self-test.py` 27/27, the parity check 24/24, the report self-test 31/31
  - `node scripts/snickerdoodle.mjs list`: 6/6 steps built; `check scenariostresstestingagent`: no contract defects
  - `node scripts/snickerdoodle.mjs run scenariostresstestingagent --sample` on a scratch copy: exit 0, `All 6 steps completed.`
  - `node scripts/conformance.mjs` (969 files) and `node scripts/manifest-check.mjs`: passed
- **Found while building:** the first run of the new self-test came out 36/37: the recipe's Flags cell for step 2 listed only `--sample`, which is what the CLI's own check compares against. Running step 6 after the closure showed the fixed sentence about step 2 still being open, which is why that sentence now reads the recipe.
- **Unchanged:** the eight generated per-node scripts, `scripts/ingest/scenariostresstestingagent-fetch-data.py`, the behaviour and outputs of steps 1, 3, 4 and 5, and every file added on 2026-10-25 and 2026-11-01.
- **Open issues:** the closure takes the recipe to zero open todos by the repo's counting, but `status` is left `DRAFT` because two preserved script-mapping lines in "Existing Recipe Notes" still read `[TODO: DEV]`; a maintainer can promote it if that reading is right. Steps 3 to 6 still read the fixture folder directly rather than step 2's output. Live mode has no approval record, the chat entry point is not exercised, and no human has cleared any gate for this sample run.

## 2026-10-01 -- Gateway Sprint 6: the scorer check

- **Recipe:** Adaptive Model Routing & Inference Gateway (Sprint 6 of 9).
- **Gate:** Blind human scoring of the judge's own pairs, by a named human,
  before any agreement figure was computed.
- **Cleared by:** Simba · 2026-10-01
- **Inputs:** 24 fixtures re-frozen 2026-10-01 (answer key corrected); policy
  0.2.0; tiers 0.4.0; prices 2026-09-17; GROQ_API_KEY.
- **Commands:** `label.py --template answers.json --ids ...`;
  `label.py --by "Simba" --from answers.json`; `audit.py --freeze`;
  `judge_run.py --samples 4` (32 comparisons, 128 calls, $0.01911);
  `score.py --by "Simba"` (32 scored); `agreement.py`;
  `python -m pytest scripts/gateway/tests -q` (168 passed).
- **Outputs:** `bench/score.py`, `bench/agreement.py`; `--samples` on
  `bench/judge_run.py`; BOM-tolerant sheet reading and an unchanged-sheet
  refusal in `bench/label.py`; `bench/scores/2026-10-01T061158-simba.json`;
  `bench/results/2026-10-01T061158-judge.json` and `-agreement.json`;
  `logs/gateway/runs/2026-10-01T061158-judge.jsonl`.
- **Result:** **Cohen's kappa 0.00.** The judge returned `tie` on all 28
  comparable pairs and no verdict on 4; the human picked a winner on 27 of 32
  (cheap 11, mid 16, tie 5). Raw agreement 18%, exactly chance. Per task type:
  rag_answer 27% raw / kappa 0.00; summarization 8% raw / kappa 0.00. Human
  order bias: 13 first-shown vs 14 second-shown, none detectable.
- **Answer key corrected first:** `sent-001` and `sent-004` changed from
  `negative` to `positive`, and acceptable values were written for all four
  extraction fixtures. Flagged in Sprint 3 review, confirmed in Sprint 5, fixed
  here before anything was measured against them.
- **Findings:** `scripts/gateway/FINDINGS.md` section 10. Section 9's
  conclusion about cheap and mid being indistinguishable is withdrawn.
- **Not verified:** whether a forced-choice judge (no TIE option) does better.
  That is the next experiment and has not been run.
- **Open issues:**
  - `bench/score.py` and `bench/agreement.py` have no unit tests yet; the kappa
    calculation in particular carries weight and needs them.
  - The human's notes suggest a possible preference for longer answers; mid
    writes longer answers. Confound to watch in Sprint 7.
  - Coverage is 8 open-ended fixtures against a target of 30 per task type.
  - `main` is behind `origin/main`.
  - GROQ_API_KEY still needs rotating; it has now been exposed four times.

## 2026-10-15 -- Gateway Sprint 8: the decision

- **Recipe:** Adaptive Model Routing & Inference Gateway (Sprint 8 of 9).
- **Gate:** Ship / do-not-ship, against thresholds fixed in August and not
  revisited since.
- **Cleared by:** Simba · 2026-10-15
- **Inputs:** `bench/results/2026-10-08T161625-baseline.jsonl` (216 rows);
  policy 0.2.0; tiers 0.4.0. No live calls.
- **Commands:** `python scripts/gateway/bench/decide.py`.
- **Outputs:** `bench/decide.py`; `bench/results/2026-10-15-decision.json`.
- **Result:** Six policies replayed against the baseline, fitted on repeats 1-2
  and evaluated on the held-out repeat 3. Only **always cheap** clears the
  thresholds: $0.000067 against the incumbent's $0.000098 (31% cheaper), p50
  438 ms against 633 ms (31% faster), correctness unchanged at 19/20. The
  task-type table and the break-even rule both reached 14% cheaper -- short of
  the 20% bar -- because both pay for mid on contradiction detection and
  extraction, where mid's fitted advantage did not reproduce on the holdout.
  The break-even rule reserved since Sprint 3 made choices identical to the
  hand-written table.
- **Findings:** `scripts/gateway/FINDINGS.md` section 12.
- **Not verified:** the holdout separates quality poorly -- every policy but
  always-strong scores 19/20, and the single error is `extract-004`, whose
  answer key is disputed. No escalation fired in the held-out repeat, so the
  retry rule is untested by this comparison.
- **Open issues:**
  - `contra-003` and `extract-004` still need a second reader's ruling.
  - The strong tier should be dropped from the default ladder: dearer than mid
    and less accurate on the two task types that fail.
  - Sprint 5 and Sprint 7 RUN_LOG entries are still to be backfilled.
  - GROQ_API_KEY still needs rotating.
## 2026-11-09 -- Gateway Sprint 9: packaging the decision

- **Recipe:** Adaptive Model Routing & Inference Gateway (Sprint 9 of 9).
- **Gate:** Shipping the Sprint 8 decision into the configuration that runs,
  with an attestation recorded.
- **Cleared by:** Simba · 2026-11-09
- **Inputs:** the Sprint 8 decision (`bench/results/2026-10-15-decision.json`);
  policy 0.2.0 as shipped. No live calls.
- **Commands:** `python -m pytest scripts/gateway/tests -q` (212 passed);
  `python scripts/gateway/bench/audit.py --freeze`.
- **Outputs:** `policy.json` 0.3.0; `policy.py` (`quality_check: "none"` now
  legal); `README.md` for the gateway; `ATTESTATION.md`;
  `tests/test_reliability.py` (13 tests); updated `tests/test_router.py`;
  re-cut `bench/manifest.json`; `.gitattributes` entry pinning fixture line
  endings.
- **Result:** Every task type now starts on cheap and escalates to mid. Strong
  is no longer a default escalation target. Summarization and rag_answer carry
  `quality_check: "none"`, recording that they have no quality measure rather
  than implying one.
- **Manifest re-freeze, justified:** merging origin/main normalised line
  endings in `sentiment_classification.jsonl` and `structured_extraction.jsonl`,
  so their hashes stopped matching. The parsed content of both was verified
  identical to commit `2df2f37` before the manifest was re-cut, so no label
  changed. `.gitattributes` now pins those files to LF.
- **Findings:** `scripts/gateway/FINDINGS.md` section 13. Attestation:
  `scripts/gateway/ATTESTATION.md`.
- **Not verified:** no real Mycroft traffic has passed through the gateway; two
  of six task types have no quality measure; `contra-003` and `extract-004`
  still need a second reader; the provider's usage console has never been
  reconciled against the logged costs.

## 2026-11-09 -- Gateway Sprint 10: the traffic inventory

- **Recipe:** Adaptive Model Routing & Inference Gateway (Sprint 10; the first
  of six taking the gateway from synthetic fixtures to real requests).
- **Gate:** None cleared. This sprint reports what exists.
- **By:** Simba · 2026-11-09
- **Inputs:** every run artifact under `logs/`, read-only. No live calls.
- **Commands:** `python scripts/gateway/bench/corpus.py --check`;
  `python -m pytest scripts/gateway/tests -q` (222 passed).
- **Outputs:** `bench/corpus.py` and `tests/test_corpus.py` (10 tests);
  `bench/corpus/2026-11-09-corpus.jsonl` (509 records, no prompt text).
- **Result:** 509 model requests exist in this repository. 493 are the
  gateway's own, costing $0.06300 in total. 16 are prepared requests from
  `contradiction-detection-agent` that were never sent. **Every run artifact in
  the repository records `live_call_performed: false`** -- every recipe is
  gated at Gate 5 and runs in sample mode. There is no live traffic to measure.
- **The sixteen real requests cannot be served as written:** all name
  `llama-3.3-70b-versatile`, which the price table has no rate for, and 11 ask
  for 2,000 output tokens against tier budgets of 512/512/896. Prompt sizes
  1,302-1,642 chars, so routing would send all of them to cheap; pricing and
  budgets stop them first.
- **Findings:** `scripts/gateway/FINDINGS.md` section 14.
- **Plan changed:** the capture recorder planned for Sprint 11 is cancelled --
  there is nothing to capture. Sprint 11 instead replays the sixteen prepared
  requests offline to report what the gateway would do with each.
- **Not verified:** whether `data/raw/Private_AI_Valuation_Agent` makes live
  calls. It has real LLM code, is not a Mycroft recipe, and is not mine to
  instrument.
- **Open issues:** the Sprint 5 and 7 RUN_LOG backfill, the two disputed
  fixtures, and the GROQ_API_KEY rotation.
## 2026-11-13 -- The map now covers the repository: 10 contributor subsystems classified, status.md and session-handoff.md refreshed

- **Artifacts:** `_MANIFEST.md`, `.ai/manifest.yaml`, `status.md`, `session-handoff.md`.
- **Inputs:** a top-level inventory of all 57 entries (tracked file counts from
  `git ls-files`, last-touch date and author from `git log`), plus
  `node scripts/conformance.mjs <path>` run once per unclassified tree.
- **Why:** `_MANIFEST.md` is the portable read-first map, and it classified 12
  top-level paths out of 51. Ten contributor subsystems -- 1,005 tracked files,
  including `projects/` (435), `case-study-workflows/` (277),
  `verification-layer/` (154) and `multi-agents/` (41) -- were named by no Tier 1
  file, so an agent obeying the map would never load them.
- **Result:** every top-level path is now classified. The ten subsystems are
  recorded with `reviewed: false`, which is a deliberate claim: they have been
  listed, not checked against `SNICKERDOODLE.md`. Listing a thing is not
  reviewing it, and collapsing the two would resolve an open question silently.
- **Nothing was moved, renamed or deleted.** `_mvtest2` (0 bytes, 2026-06-15),
  `answers.json` and `answers1.json` are documented in place. Every unclassified
  tree belongs to a named contributor; the map grew to fit the repository rather
  than the repository being rearranged to fit the map.
- **Two conformance failures found and recorded, not fixed:**
  - `projects/finance-event-signals/deploy/k8s/{infra,observability,pipeline}.yaml`
    are multi-document YAML, which is standard for Kubernetes manifests. The
    files are valid. `scripts/conformance.mjs` calls `yaml.safe_load`, which
    reads a single document; `safe_load_all` is what these need. **The defect is
    in our checker, not in those files.**
  - `congressional-signals/data/verified/conformance_report.json` contains bare
    `NaN` literals. Python's `json.dump` emits them by default; they are not
    valid JSON, so `JSON.parse` rejects the file. Owned by that subsystem.
- **Also recorded:** none of the ten subsystems is inside conformance's
  `DEFAULT_PATHS`, so `npm run verify` has never reached any of them. Eight
  scoped `CLAUDE.md` files exist outside the generated set and are not covered by
  `manifest-check`.
- **status.md** was five months stale and is Tier 1 -- it reported 99 recipes and
  still listed the recipe lifecycle as an open question. Refreshed against
  measured counts (97 recipes: 95 DRAFT, 2 RUNNABLE-SAMPLE; `check --all` = 5
  defects, all in `recipes/gru.md`). The 2026-06-15 snapshot is preserved
  verbatim below the new content rather than overwritten; all 24 of its lines
  were verified present afterwards.
- **session-handoff.md** was rewritten as a resume point, which is what it is for.
  One action from the June handoff -- run the `eval/` suite for real -- was still
  genuinely open (both runs under `eval/runs/` are named `__example`), so it was
  carried forward instead of dropped.
- **Verified:** `npm run verify` passes (993 files conform; manifest check
  passes, no W3 drift between `_MANIFEST.md` Tier 1 and `.ai/manifest.yaml`
  `canonical`). The insertion into `_MANIFEST.md` was placed after the existing
  Tier 2 section and guarded by an offset check, because `manifest-check.mjs`
  parses Tier 1 by slicing from the first "Tier 1" to the first "Tier 2".
- **Open issues:** the ten subsystems remain unreviewed; the multi-document YAML
  defect in `conformance.mjs` is unfixed; `scenariostresstestingagent` still
  reads DRAFT while carrying the evidence for a promotion.

## 2026-11-17 -- Gateway Sprint 12: the named model cannot be priced

- **Recipe:** Adaptive Model Routing & Inference Gateway (Sprint 12 of 15).
- **Gate:** None cleared. Published prices rechecked against the provider's
  own documentation.
- **By:** Simba · 2026-11-17
- **Inputs:** https://console.groq.com/docs/models, read 2026-11-17. No live calls.
- **Commands:** `pytest` (238 passed).
- **Outputs:** `prices.json` version 2026-11-17; `prices.py` (`unpriced`
  entries with a reason; an entry with neither rates nor a reason is now
  rejected); `tests/test_prices.py`.
- **Result:** `llama-3.3-70b-versatile` is Enterprise-tier with "Contact Sales"
  in place of a per-token rate, so there is no number to add. Recorded as
  unpriced with that reason. All three tier prices unchanged after two months.
  Published max completion tokens are 65,536 on both gpt-oss models, so the
  512 budget is policy rather than capability.
- **Findings:** `scripts/gateway/FINDINGS.md` section 16.
- **Noted:** the documented developer-plan limit is 250K tokens/minute while
  this account was refused at 1,000 output tokens/minute in Sprint 4, so the
  strong tier's 896 budget is an artifact of this plan, not the model.

## 2026-11-18 -- conformance: the YAML batch had never run; 8 contributor subsystems added to the verify surface

- **Artifacts:** `scripts/conformance.mjs`, `_MANIFEST.md`, `.ai/manifest.yaml`,
  `DOMAIN.md`, `status.md`, `session-handoff.md`.
- **Why:** the 2026-11-13 map work found three Kubernetes manifests under
  `projects/finance-event-signals/deploy/k8s/` failing conformance. They are
  multi-document YAML and valid; the checker called `yaml.safe_load`.
- **What was actually wrong:** switching the batch to `safe_load_all` changed
  nothing. Instrumenting a scratch copy showed why: the YAML batch runner built a
  shell string and replaced every newline in its inline Python with a literal
  backslash-n, so Python received one line and raised `SyntaxError` on every run.
  `execSync` threw, the catch fell back to per-file `check()`, and the batch had
  **never once executed** since it was added on 2026-10-09. Results still looked
  right, because the fallback is correct for single-document files -- which is
  why nothing showed it. The Python batch is unaffected (it passes files to
  `-m py_compile`, no inline script).
- **Fix:** the batch now passes its script to Python as one argv entry with
  `execFileSync` and no shell, and uses `list(yaml.safe_load_all(...))`. The
  `list()` is load-bearing: `safe_load_all` is a lazy generator, and without it
  nothing is parsed and every file passes.
- **Scope kept to our own lines.** All four modified lines are this author's
  (2026-10-09). The per-file fallback line still calls `safe_load`; per `git
  blame` it was last changed by another contributor on 2026-08-14 and was left
  alone. It now runs only when the batch cannot start at all. The shared
  `child_process` import line (2026-06-13, another author) was also left as is;
  `execFileSync` is imported on a new line.
- **Tested:** two valid YAML files (single and multi-document) pass; two invalid
  ones fail, including one whose error is in the *second* document. An
  instrumented copy confirmed no fallback fired and the messages are in the
  batch's first-line format. The three manifests now pass; all of `projects/`
  conforms (372 files). None of the manifests was changed.
- **Surface widened:** `verification-layer`, `projects`, `case-study-workflows`,
  `case-studies`, `multi-agents`, `provenance-gatekeeper`, `github-assistant`
  and `my_chapters` added to `DEFAULT_PATHS`. Checked files 1,039 -> 1,853, all
  conforming; the +814 equals the per-tree counts. Conformance runtime 4.8 s ->
  12.1 s locally. `env`, `.venv` and `venv` added to `SKIP` -- no tracked path
  contains one, but the walker reads the filesystem, so a local virtualenv
  inside a subsystem would otherwise be compiled on that machine only.
- **Left out on purpose, with the reason in a comment beside `DEFAULT_PATHS`:**
  `congressional-signals/` (its `data/verified/conformance_report.json` holds
  bare `NaN`; owned by that subsystem, so adding it would fail every run on a
  defect nobody here can fix) and `archive/` (kept so it stops changing).
- **Map drift corrected:** upstream `8d50977` made `pantry/` local-only, but the
  map still listed it as Tier 2 in three places. Each now says so; the entries
  were kept rather than removed.
- **Not tested:** Python 3.12, which CI uses -- only 3.10 is installed here.
  `py_compile` checks syntax only and all 1,113 files compile on 3.10, so the
  risk is low, but the CI run on this change is the real check. The fallback
  path when PyYAML or the interpreter is missing was not exercised.
- **Also observed, not fixed:** `check --all` rose from 5 defects to 15 with
  the upstream commits pulled today. All 10 new findings are `built-not-documented`
  in `recipes/portfolio-price-fetcher.md`: steps 4 and 6 arrived in #90 with flags
  their Step Commands rows do not list. Harmless at run time (an undocumented flag
  is never passed through), and that recipe and its scripts are another
  contributor's recent work, so it is recorded here rather than edited.
- **Open issues:** `congressional-signals/` NaN; the ten subsystems remain
  `reviewed: false`; `scenariostresstestingagent` still reads DRAFT.

## 2026-11-27 -- scenariostresstestingagent: sample run reviewed and signed off; DRAFT -> RUNNABLE-SAMPLE

- **Recipe:** `recipes/scenariostresstestingagent.md` v0.4.0 (body unchanged; frontmatter
  `status` and `last_gate` only).
- **Signed off by:** Uday S, 2026-11-27. Decision: approve promotion to
  `RUNNABLE-SAMPLE`. Live execution stays blocked: there is no gate 5 approval record.
- **Where it ran:** a clean scratch copy of HEAD `6b7b6ae` (`git archive`), following the
  author's practice, so no committed artifact was overwritten. Windows, Python 3.10.6.
- **Ran / saw / expected:**

  | Ran | Saw | Expected |
  |---|---|---|
  | `snickerdoodle run scenariostresstestingagent --sample` | all 6 steps, exit 0 | all 6 steps complete |
  | outputs vs the committed artifacts | 0 real differences once CRLF, path separators and timestamps are normalised | reproducible results |
  | clean corpus (12 requests) | 12 accepted at step 3, 11 stress-tested, 1 stopped at the Groq handoff, 0 duplicates, 0 of 4 stop conditions | every valid request processed; custom scenario stops at the model handoff |
  | defective corpus (10 planted defects; author's committed run) | 10 of 10 rejected at step 3, each with the reason the manifest's catalogue describes | every planted defect caught |
  | `scenariostresstestingagent-self-test.py` | 27/27, 12/12 deliberate breaks caught, 1 skipped | pass |
  | `scenariostresstestingagent-parity-check.py` | 24/24 identical to the original code | pass |
  | `scenariostresstestingagent-report-self-test.py` | 31/31 | pass |
  | `scenariostresstestingagent-ingest-self-test.py` | 36/37 | 37/37 (author's run) |
  | `live_call_performed` across the run's logs | `false` in all 3 | no live call in sample mode |
  | run envelope (gate 2) | `mode: sample` | sample declared before ingest |

- **The one self-test miss is a Windows false alarm.** The check expects every output path
  to start with `data/raw/<slug>/ingest/` written with forward slashes; on Windows the script
  reports backslash paths, so all four files -- which are exactly in that folder -- are
  listed as "outside". It would pass on POSIX. Same root cause as the OS-native paths in this
  agent's verified data noted on 2026-11-05. Not changed: the test is the author's.
- **Two judgment calls, made by the signer.** The author held the status at DRAFT because two
  preserved n8n script-mapping lines in "Existing Recipe Notes" still read `[TODO: DEV]`.
  Judged not open: `scripts/tools/scenariostresstestingagent-produce-human-report.py` exists;
  `scripts/tools/scenariostresstestingagent-respond-to-webhook.py` does not and should not in
  sample mode -- replying to the caller is an external write, and step 5 records it as an
  approval-required handoff.
- **Known issues, accepted as non-blocking for sample status:**
  - three gate tests cannot fail as written: gate 1 ends in `|| true`; gate 3's
    `find ... -exec python3 -m json.tool` exits 0 even when a file is invalid (checked with a
    deliberately broken file); gate 6 tests a file named with the literal placeholder
    `[DATE]`. Each gate's substance was checked by hand instead: the envelope declares
    sample, conformance confirms every JSON file parses, and the dated log and report exist.
  - steps 3 to 6 read the fixture folder directly rather than step 2's output (the author's
    own open issue of 2026-11-09).
- **Lifecycle evidence:** DRAFT -> SPECIFIED on zero open todos, each of the six DEV closures
  recorded in the recipe and the two legacy lines judged above; SPECIFIED -> RUNNABLE-SAMPLE on
  a completed sample run, conformance passing, and the audits generated
  (`data/verified/scenariostresstestingagent/*/validate-audit.md`, `quality-notes.md`) and
  read in this review.
- **Not done:** no live run, no attestation, no gate decision records under
  `logs/gate-decisions/` (not required for this transition). The scratch copy's outputs were
  not committed; the committed artifacts stand as the evidence, since the run reproduced them.

## 2026-11-29 -- Gateway Sprint 13: serving a real request

- **Recipe:** Adaptive Model Routing & Inference Gateway (Sprint 13 of 15).
- **Gate:** First request Mycroft actually prepared, served end to end through
  the gateway, watched by a human.
- **Cleared by:** Simba · 2026-11-29
- **Inputs:** `logs/contradiction-detection-agent/runs/sample-001-clean/llm-handoff/FXA.json`;
  policy 0.3.0 then 0.4.0; tiers 0.4.0; prices 2026-11-17; GROQ_API_KEY.
- **Commands:** `python scripts/gateway/handoff.py --file ... --run`
  (three times); `pytest` (257 passed).
- **Outputs:** `handoff.py`, `tests/test_handoff.py`; `policy.json` 0.4.0
  (adds `contradiction_report`, `serves_actions`, `default_required_keys`,
  `max_tokens_override`); `router.py` (`budget_for`); `gateway.py` (caller
  prompt and budget override, both carried onto the retry); `prompts.py`
  (falls back to a task type's declared keys); three run logs.
- **Result:** The request now routes to `contradiction_report`, is served on
  cheap at a 1,024 budget, emits 963 output tokens, passes its check and costs
  **$0.000319**. The recipe's whole 11-request workload would cost about
  $0.0035.
- **Two defects found, both the gateway's:** the `--max-tokens` override
  reached the plan and not the call, so a measurement ran at 512 and truncated
  twice ($0.000552 wasted); and the action had been mapped onto
  `contradiction_detection`, whose validator demands a verdict and quote while
  the recipe produces a flag report, so a good answer was rejected twice.
- **Budget set by measurement:** 464 output tokens on cheap, 803 on mid, 963
  on the passing run. 1,024 is a per-task override, not a tier-wide raise.
- **Findings:** `scripts/gateway/FINDINGS.md` section 17.
- **Not verified:** whether `llama-3.3-70b-versatile` is callable on this key
  at all; whether 1,024 holds -- 963 leaves 61 tokens of headroom.
- **Open issues:** `contradiction_report` has no fixtures (named in
  `WITHOUT_FIXTURES`); the two disputed fixtures; the Sprint 5 and 7 RUN_LOG
  backfill; the key rotation.
## 2026-11-30 -- Gateway Sprint 14: the recommendation meets real traffic

- **Recipe:** Adaptive Model Routing & Inference Gateway (Sprint 14 of 15).
- **Gate:** First comparison of two tiers on work Mycroft actually wrote,
  watched by a human.
- **Cleared by:** Simba · 2026-11-30
- **Inputs:** 11 servable requests from
  `logs/contradiction-detection-agent/runs/sample-001-clean/llm-handoff/`;
  policy 0.4.0; tiers 0.4.0; prices 2026-11-17; GROQ_API_KEY.
- **Commands:** `handoff.py --dir ... --run --tier cheap --out
  2026-11-30-real-cheap.json`; the same with `--tier mid`.
- **Outputs:** `handoff.py` gains `--tier` (measurement mode: one forced tier,
  one attempt, no retry) and `--out`; `bench/results/2026-11-30-real-cheap.json`
  and `-real-mid.json`; two run logs.
- **Result:** cheap passed its check on 4 of 10 served (one rate-limited),
  $0.002686, mean 792 output tokens, p50 1,237 ms. Mid passed 7 of 11,
  $0.006023, mean 809 output tokens, p50 2,110 ms. On the synthetic benchmark
  the two tiers were 92% and 98%; on real work the gap is 24 points.
- **The budget is wrong:** 4 of 21 calls stopped at exactly 1,024 and
  truncated. The 1,024 override set in Sprint 13 from three observations was
  exceeded within one sprint, and the recipe's own request for 2,000 tokens
  now looks better judged than the measurement that overruled it.
- **Break-even on real numbers is a knife edge:** $0.000597 (cheap-first)
  against $0.000548 (mid) at observed rates, reversing to $0.000542 against
  $0.000548 when truncated calls are excluded. Neither figure is quotable
  until the budget is corrected.
- **First live rate limit in the project:** FXL, 429 on cheap, correctly not
  retried in measuring mode.
- **Findings:** `scripts/gateway/FINDINGS.md` section 18. The Sprint 8
  recommendation is **suspended for contradiction_report** and unchanged for
  the six benchmark task types.
- **Not verified:** correctness. These are free-check pass rates; no answer
  key exists for real requests and this task type has no fixtures.
- **Open issues:** raise the budget and re-measure; `contradiction_report`
  fixtures; the two disputed benchmark fixtures; the Sprint 5 and 7 RUN_LOG
  backfill; the key rotation.

## 2026-11-30 -- Gateway Sprint 15: callable the way Mycroft calls things

- **Recipe:** Adaptive Model Routing & Inference Gateway (Sprint 15 of 15).
- **Gate:** None cleared. The step refuses to make a live call until a
  recipe's Gate 5 has, which is the behaviour this sprint exists to provide.
- **By:** Simba · 2026-11-30
- **Inputs:** `scripts/snickerdoodle.mjs`, `recipes/scenariostresstestingagent.md`
  and the converted node scripts, read to find how steps are actually invoked.
  One handoff artifact used for a plan. No live calls.
- **Commands:** `python scripts/tools/gateway-serve.py --input
  logs/contradiction-detection-agent/runs/sample-001-clean/llm-handoff/FXA.json
  --workflow contradiction-detection-agent`; `pytest` (271 passed).
- **Outputs:** `scripts/tools/gateway-serve.py` (the step), `gateway/recipe.py`
  (its logic, importable), `tests/test_recipe.py` (18 tests).
- **Result:** A recipe adopts the gateway by adding two rows to its own
  markdown -- `snickerdoodle` reads Step Commands and Script Locations and
  spawns the script. Without `--approved` the step emits a plan with
  `live_call_performed: false`, matching every other converted node. With it,
  the call is served, checked, retried once if needed, and reported with cost,
  tier, tokens, check result, request id and both config versions.
- **Design decisions recorded:** a failed check reports `served_check_failed`
  and exits 0, because the call happened and the judgment is a human's; a
  provider error exits 1. No HTTP service was built -- there is no live
  traffic to serve, and section 14 says so with numbers.
- **The oldest finding, applied to us:** the entry point must be hyphenated to
  match this repo's tool naming, and hyphenated files cannot be imported
  (section 3, 101 scripts). The logic therefore lives in an importable module
  with tests, and the shim is 40 lines.
- **Findings:** `scripts/gateway/FINDINGS.md` section 19.
- **Not verified:** nothing has adopted it yet. The two rows have not been
  added to `recipes/contradiction-detection-agent.md`, because that recipe is
  not mine and the change belongs to whoever owns it.
- **Open issues:** raise `contradiction_report`'s budget and re-measure
  (section 18); its fixtures; the two disputed benchmark fixtures; the Sprint
  5 and 7 RUN_LOG backfill; the key rotation.

## 2026-12-01 -- snickerdoodle check: report gate tests that cannot fail or cannot pass

- **Artifact:** `scripts/snickerdoodle.mjs` (this author's file throughout). New function
  `gateTestDefects()`, called from `checkRecipe()` for every gate. Two new finding kinds,
  both severity `defect`: `gate-test-cannot-fail` and `gate-test-cannot-pass`.
- **Why:** reviewing `market-sentiment-analysis-part-1` (October) and
  `scenariostresstestingagent` (2026-11-27) by hand turned up gate tests that pass or fail
  regardless of what is on disk. Nothing in the repo reported them.
- **The four shapes, all copied from the recipe template:**
  - `... || true` at the end: always exits 0 (gate 1).
  - `find ... -exec cmd {} \;`: find ignores the command's exit status with `\;`, so an
    invalid file still exits 0 (gate 3). `{} +` propagates it.
  - `X || rg "<marker>" <this recipe>` as the last alternative: the marker is in the test's
    own text, which is in the recipe being searched, so the search always succeeds (gates 4
    and 5). This holds for any fixed string a test searches its own recipe for.
  - a literal `[DATE]` in a path: unquoted, the shell reads it as one character from
    {D, A, T, E}, so the test never finds the dated file and always fails (gate 6).
- **Result:** `check --all` 15 defects -> 494. The new findings sit in **95 of 97 recipes**,
  reported as one template-wide defect. `contradiction-detection-agent` is the only recipe
  with no defects; `gru` has no gate tests to judge.
- **Two promoted recipes are affected.** `market-sentiment-analysis-part-1` gates 1, 3 and 6
  (its gates 4 and 5 were rewritten in October and are correctly not flagged);
  `scenariostresstestingagent` gates 1, 3, 4, 5 and 6, as recorded in its 2026-11-27 sign-off.
  Neither status changes: both promotions checked each gate's substance by hand.
- **Tested:** the detector in isolation against 15 cases, 15 as expected. Each broken shape is
  caught, and these are correctly not flagged: a plain `test -f`, `json.tool` on one file,
  `find -exec ... {} +`, a fallback that searches a different file, a regex anchored with `^`
  that cannot match its own line, a search earlier in an `||` chain, a typed `[TODO: DEV]`
  marker, and `|| true` in the middle of a chain. `npm run verify` passes (1,914 files).
  `check --all` exits 1 before and after, and nothing in CI, hooks or npm scripts runs it, so
  no build can break.
- **Not changed:** no recipe. Detection is by shape from the text; nothing is executed.
- **Open:** fixing the tests is the authors' work across 95 recipes. A tested replacement
  for each shape would make that request easy to accept. `snickerdoodle gate` still records
  an approval when a test that cannot fail passes; it could say so in the record.

## 2026-12-08 -- retail-investor-anxiety-index: frozen sample corpus and step 1 (verify provenance), sample mode

- **Why this recipe:** one of 82 recipes with no sign of ownership -- no step script, no
  commit beyond repo-wide sweeps, no data, no RUN_LOG entry, no branch on origin or upstream.
  The original n8n workflow was opened with the maintainer's explicit permission (it sits in
  quarantined `data/mycroft-main/`).
- **What the original does:** fetches r/wallstreetbets, r/investing and r/stocks; cleans
  (1A) and filters (1B) the titles; scores each with a keyword list (Keyword Pre-Scorer); asks
  a model five questions (anxiety per post, narrative velocity, herd detection, conviction vs
  uncertainty, crowd-cycle stage); combines them in a Signal Aggregator; writes to Supabase and
  serves a dashboard. Model: `claude-sonnet-4-20250514` via n8n's credential store. No real
  credentials in the file; the Supabase key is a placeholder.
- **Added:**
  - `data/raw/retail-investor-anxiety-index/sample/` -- clean set (24 invented posts, 8 per
    subreddit, fictional tickers FAKEA-FAKEE) and defective set (15 planted defects, D01-D15,
    two readable files and one truncated file), `fixture-manifest.json` with a defect catalogue
    naming the step and output field that must catch each, and `FIXTURE_MANIFEST.md`.
  - `data/raw/retail-investor-anxiety-index/run-envelope.json` -- sample mode, frozen clock
    2026-12-08T12:00:00Z, live calls not approved.
  - `scripts/tools/retail-investor-anxiety-index-verify-provenance.py` -- step 1. Implements
    exactly the recipe's documented flags, `--sample` and `--no-write`, so the recipe needed no
    edit. `--sample` refuses to run without a sample envelope.
  - `scripts/tools/retail-investor-anxiety-index-self-test.py` -- fixture and step-1 checks,
    including six deliberate breaks.
- **The original's own behaviour on the fixtures is recorded, not assumed.** Its five
  deterministic code nodes were executed unchanged over both sets with n8n's globals shimmed
  and no model outputs (which is what a sample run has). Results are in the manifest's
  `original_behaviour`. Every planted defect behaves as the catalogue predicts:
  - 1A drops the crosspost duplicate, the child with no `data` object and the untitled post
    without reporting any of them; 1B drops the three-word and emoji-only titles the same way
    (15 posts in, 12 after 1A, 10 after 1B);
  - both identical id-less posts are kept; `"1.2k"` becomes `null` silently;
  - `YOLO` and `WSB` are extracted as tickers;
  - **r/stocks scores 50 from 0 posts** -- the Signal Aggregator's default, not a measurement.
- **Worth knowing for the report later:** on the clean set the index is also 50, and there it
  is a real average (50.08 over 24 posts). In the original's output a measured 50 and an
  invented 50 cannot be told apart. A later parity check must therefore compare per-post and
  per-subreddit scores, not the headline index alone.
- **Commands:**
  - `snickerdoodle run retail-investor-anxiety-index --step verify-provenance --sample`: exit 0;
    13 declared, 11 required, all present; D01 `OK_UNPARSEABLE_AS_EXPECTED`; no approval record.
  - `python3 scripts/tools/retail-investor-anxiety-index-self-test.py`: 30/30 as expected.
  - Mutation check: three bugs planted in a scratch copy of step 1 (missing source no longer
    stops; `--no-write` ignored; a repaired D01 not detected), 3/3 caught by the intended check.
  - `snickerdoodle check retail-investor-anxiety-index`: no flag mismatches; its 5 findings are
    the template's gate tests that cannot fail or pass (see 2026-12-01).
  - `npm run verify`: passed (1,996 files).
- **Not changed:** the recipe. Its body is another author's (2026-06 import), so step 1's
  `[TODO: DEV]` stays open in the text and `todos_open` stays as it is; closing it needs that
  edit agreed. Status stays `DRAFT`. The legacy twin `n8n-retail-investor-anxiety-index.md` is
  untouched.
- **Assumption a human must confirm:** the 48-hour freshness window is the corpus's, not the
  recipe's.
- **Not covered by this corpus:** malformed or non-numeric model scores (the original turns a
  non-numeric score into NaN and the whole average with it), narrative velocity across runs,
  HTTP failures, the Supabase write and the dashboard.
- **Next:** step 2 (ingest declared inputs) and step 3 (validate data shape).
## 2026-12-14 -- Gateway Sprint 16: the ceiling was set from censored data

- **Recipe:** Adaptive Model Routing & Inference Gateway (Sprint 16 of 16).
- **Gate:** None cleared. `contradiction-detection-agent`'s Gate 5 is still
  open; these calls were made by the measuring harness under `--tier`, which
  is the gateway measuring itself, not the recipe being served.
- **Cleared by:** n/a.
- **Inputs:** `logs/contradiction-detection-agent/runs/sample-001-clean/llm-handoff/`
  (11 requests with payloads, 5 skipped as empty); policy 0.4.0 at run time,
  tiers 0.4.0, prices 2026-11-17.
- **Commands:**
  `python scripts/gateway/handoff.py --dir <llm-handoff> --run --tier cheap --max-tokens 2000 --out 2026-12-14-real2000-cheap.json`
  and the same with `--tier mid`; then
  `python scripts/gateway/bench/realtraffic.py --cheap <a> --mid <b>`.
- **Outputs:** `scripts/gateway/bench/results/2026-12-14-real2000-{cheap,mid}.json`;
  logbooks `logs/gateway/runs/2026-12-14T021630-handoff.jsonl` and
  `logs/gateway/runs/2026-12-14T021935-handoff.jsonl`; FINDINGS section 20.
- **Result:** 21 served calls, none reaching the 2,000 budget. Cheap served
  11 of 11 and passed 5 (45%) for $0.003321; mid served 10 of 11 and passed 7
  (70%) for $0.005392. Output lengths 576 to 1,306, median 825, p90 1,131.
- **The old ceiling was too low, and was derived from censored data:** five of
  the 21 calls exceeded 1,024 and one exceeded 1,280. Sprint 13 had set 1,024
  from 464, 803 and 963, two of which were themselves cut off at the 512 then
  in force. Policy 0.5.0 raises `max_tokens_override` to 2,000 -- the recipe's
  own request -- and records the rule: a ceiling is set only from a run in
  which no call reached it.
- **Half the comparable calls changed outcome between runs:** of the 16 calls
  served on both 2026-11-29 and 2026-12-14 and truncated on neither, 8 flipped
  pass to fail or fail to pass. `FXG` on cheap emitted 655 output tokens then
  1,306 on the same prompt. Starting cheap pays iff `p_cheap` exceeds 56.0% on
  these costs; the observed rate is 45.5%, and two requests out of eleven move
  it past the threshold.
- **Findings:** FINDINGS section 20. Sections 16, 18 and 19 also had their
  headings de-indented; they were pasted with two leading spaces.
- **Defect found in the record, not fixed:** `scripts/gateway/FINDINGS.md`
  carries section 16 **twice** (lines 666 and 707 before this sprint's
  append). The copies are not identical: the first prices
  `openai/gpt-oss-20b` output at $0.60 per 1M, the second at $0.30.
  `prices.json` version 2026-11-17 says $0.30, so the first copy is wrong.
  Left in place per the archive-don't-delete rule; needs a human to say which
  copy stands.
- **Not verified:** correctness. `required_keys` is a shape check and no answer
  key exists for a real request. One task type, one recipe, one provider, one
  attempt per request. The cause of the run-to-run variance is untested.
- **Secret handling:** the project's `GROQ_API_KEY` was pasted in cleartext
  into a working session twice more on this date and is now exposed in
  screenshots. It has been due for rotation since 2026-09-10 and was not
  rotated before this run. These 21 calls were billed to the exposed key.
- **Open issues:** rotate the key; settle the tier question with repeats
  (3 x 11 x 2 = 66 calls, about $0.028 at the rates measured here); fixtures
  for `contradiction_report`; the two disputed benchmark fixtures; the Sprint 5
  and 7 RUN_LOG backfill; the duplicated FINDINGS section 16; Sprints 13-15
  still unmerged to `main` (PR 98).

## 2026-12-15 -- retail-investor-anxiety-index: step 2 (ingest declared inputs), sample mode

- **Added:** `scripts/ingest/retail-investor-anxiety-index-ingest-inputs.py`, and its output
  under `data/raw/retail-investor-anxiety-index/runs/sample-001-{clean,defective}/`: one raw file
  per Reddit listing plus `source-check.json`. Step-2 checks added to
  `scripts/tools/retail-investor-anxiety-index-self-test.py`.
- **Contract kept without editing the recipe:** the recipe documents only `--sample` for this
  step, with no way to choose a fixture set, so the step ingests every set the run envelope names
  (`clean` and `defective`), each into its own run folder. The recipe's six output fields
  (`records`, `source_name`, `source_type`, `fetched_at`, `sample_mode`, `rejects`) are all
  present.
- **Transport, do not repair:** each listing is carried exactly as received. Checked, not
  assumed: all five readable listings are content-identical to their fixtures, and the truncated
  D01 file is byte-identical. Every planted defect travels on untouched for steps 3 and 4 --
  D15's declared `dist` of 8 is carried as `source_declared_record_count` against 7 children,
  with no recount; D02's empty child, D03's blank title, D04/D06's id-less posts, D07's `"1.2k"`
  and D14's emoji title are all preserved. D01 is recorded as a reject (`unparseable_source`),
  not raised and not skipped.
- **Source and credential check (the conductor's step 2):** every external connection the
  original makes is listed as available, skipped with a reason, or approval-required. The three
  Reddit fetches are available (replaced by fixtures); the five model calls, the Supabase write,
  the Quickchart URLs and the webhook replies are approval-required. For each credential only
  whether its environment variable is set is recorded, never its value. Handoff condition met,
  computed from the check (an earlier draft had typed `True` in; caught on review).
- **Finding reported, not a stop:** the original types its Supabase key into the node's headers
  instead of reading it from the environment -- the recipe's own stop condition. It does not
  apply in sample mode because the value is a placeholder and the node is never run; any live
  implementation must read it from the environment.
- **Commands:**
  - `snickerdoodle run retail-investor-anxiety-index --step ingest-inputs --sample`: exit 0; 6
    files in, 5 parsed, 1 unparseable (D01), 0 missing. A rerun is byte-identical.
  - Self-test: 51/51 as expected (21 new for step 2, including six deliberate breaks: live
    envelope, an envelope claiming approval, a missing fixture, no envelope, `--sample` with no
    envelope, and a set credential whose value must appear nowhere).
  - Mutation check: six bugs planted in a copy of step 2 (recount D15, skip D01 silently, drop
    D02, trust a claimed approval, leak a credential value, take `fetched_at` from the wall
    clock); 6/6 caught. The first run caught D01's only by crashing the self-test, so the
    self-test now reports a crashed section as a named failure instead of a traceback. Step 1's
    three mutations are still caught.
  - `snickerdoodle check retail-investor-anxiety-index`: no flag mismatches (5 template gate
    findings, as before). `list`: 2/6 steps built. `npm run verify`: passed (2,004 files).
- **Not changed:** the recipe (another author's text); status stays `DRAFT`.
- **Next:** step 3 (validate data shape), which must catch D01, D02, D03, D04 and D15.
## 2026-12-20 -- Gateway Sprint 17: an answer key for the only task type without one

- **Recipe:** `recipes/contradiction-detection-agent.md` (gateway step).
- **Why:** Sprint 16 left the tier recommendation suspended pending repeats.
  Before spending them: `contradiction_report` is the only one of seven task
  types with no fixtures, so every pass rate Sprints 14 and 16 compared came
  from `required_keys` -- a check that asks whether four fields are present
  and nothing about what is in them. The repeats would have sharpened a number
  whose meaning was never established.
- **Demonstrated, no model call needed:** a report carrying FXD's ticker,
  company and resolve id, answering FXA's request, **passes** `required_keys`.
  The new answer key marks it wrong on three fields. Pinned in
  `tests/test_report_fixtures.py::test_a_report_about_another_company_passes_the_check_sprints_14_and_16_used`.
- **Built:** `scripts/gateway/bench/make_report_fixtures.py` derives 11
  fixtures (9 easy, 2 hard) from the 11 non-empty handoff requests in
  `logs/contradiction-detection-agent/runs/sample-001-clean/llm-handoff/`.
  Identity fields come out of each request header, so the key can be
  re-derived and compared against its source; a test does exactly that. No
  model output was consulted, though runs from 2026-11-29 and 2026-12-14 exist
  for all eleven.
- **Where they live, and why not in `fixtures/`:** `fixtures/pending/`. A new
  file in the frozen directory is drift, and `run.py`, `baseline.py` and
  `judge_run.py` all exit on drift -- so drafting fixtures stops the whole
  benchmark, and `freeze()` refuses to un-stop it while labels are
  UNREVIEWED. Worse, had the drift check been loosened, `load()` would have
  handed eleven untiered drafts to `run.py`, which scores agreement as
  `routed_tier == expected_tier`; null never equals a tier, so they would have
  counted as eleven silent disagreements. `load()` globs the top level only,
  so `pending/` is invisible to all of it.
- **Design gap, recorded not fixed:** `check_manifest` has no vocabulary for
  "a fixture file being drafted." The module's own docstring says an
  UNREVIEWED fixture "loads and tests," but the manifest makes one halt every
  runner. Those two statements disagree (P6). Working outside the frozen
  directory sidesteps it; it does not resolve it.
- **Known hole in the key:** `grading.value_matches` passes when ANY accepted
  value appears, so for FXC and FXP -- the two requests carrying two flags --
  the key can confirm the report mentions one flag and cannot require both.
  Dropping a flag is the likeliest real failure on this task. Pinned by a test
  that fails if grading ever gains all-of matching.
- **Changed:** `bench/label.py` gained `--dir`, so a draft set outside the
  frozen directory can be labelled; the frozen-set guard now fires only for
  the frozen directory. `save()` already took a directory; it was only
  `main()` that assumed one.
- **Checks:** 302 tests pass (290 before; 12 added). `node
  scripts/conformance.mjs scripts/gateway` clean on 87 files. `run.py
  --dry-run` still reports its 24 frozen fixtures, unaffected.
- **Not done -- the gate:** all 11 are `labeled_by: UNREVIEWED` with no
  `expected_tier`. An answer sheet is written to
  `scripts/gateway/bench/fixtures/pending/answers.json`. Nothing measures
  correctness until a named human sets those tiers and judges which requests
  are thin enough to deserve INSUFFICIENT_EVIDENCE. No model may do it, and
  none did.
- **Open issues:** unchanged from 2026-12-14, less the merge (PR 98 merged
  2026-12-14) and less the fixtures themselves, which are now drafted and
  awaiting review: rotate the key; the repeats; the two disputed fixtures; the
  Sprint 5 and 7 backfill; the duplicated FINDINGS section 16.

## 2026-12-23 -- retail-investor-anxiety-index: step 3 (validate data shape), sample mode

- **Added:** `scripts/gigo/retail-investor-anxiety-index-validate-data-shape.py` and its output
  under `data/verified/retail-investor-anxiety-index/runs/sample-001-{clean,defective}/`: one
  verified file per readable listing and a `validate-audit.md` per set. Step-3 checks added to the
  self-test. Explored and planned in plan mode first, as CLAUDE.md requires for `data/verified/`.
- **Contract kept without editing the recipe:** only `--sample` is documented, so the step validates
  every fixture set the envelope names, as step 2 does. All five declared output fields
  (`record_count`, `required_fields_present`, `missing_fields`, `parse_errors`, `schema_version`)
  are present, plus `shape_errors` (the manifest's field for D02) and `count_mismatches`.
- **Caught, each at the locator the manifest names:** D01 in `parse_errors` (the truncated stocks
  file), D02 in `shape_errors` (`data.children[2]`, no data object), D03 and D04 in `missing_fields`
  (`data.children[3]` blank title, `data.children[4]` no id), D15 in `record_count` (declared 8,
  found 7). It also reports `data.children[5]` without an id -- true: D06's second id-less post.
  Nothing belonging to steps 4-5 (duplicates, types, timestamps, ranges, tickers, empty buckets) is
  reported here.
- **Withholding rule (decided this session):** a post is withheld only if it is not a record, has no
  data object, or has no usable title -- there is nothing to score. Every other missing field is
  reported and the post is promoted. That matters for `id`: the manifest defines a fallback identity,
  and step 4 must see both id-less posts to catch them as duplicates (D06). Withholding them here
  would hide one defect behind another.
- **Result:** clean set 24 found / 24 promoted / no findings. Defective set 15 found / 13 promoted /
  2 withheld (D02, D03). Promoted posts are verbatim (checked against the raw source). The run
  halts with exit 1 because the defective set has a parse and a shape error -- a JSON file that will
  not parse halts the run -- after every finding is collected and every shape-clean post promoted. A
  clean-only run does not halt.
- **Commands:**
  - `snickerdoodle run retail-investor-anxiety-index --step validate-data-shape --sample`: exit 1, as
    designed. Rerun byte-identical.
  - Self-test: 80/80 as expected (29 new for step 3). The step-3 catches are graded against the
    manifest's own catalogue, so a drift between the step and the corpus fails the test.
  - Mutation check: seven bugs planted in a copy of step 3 (withhold id-less posts, accept a blank
    title, trust the declared count, skip an unparseable file, fill a missing id, never halt, report a
    step-4 finding early); 7/7 caught by a named check. One planted bug was first written wrongly and
    crashed instead of misbehaving; it was rewritten rather than counted.
  - `snickerdoodle check`: no flag mismatches (5 template gate findings). `list`: 3/6 steps built.
    `npm run verify`: passed (2,228 files).
- **Not changed:** the recipe (another author's text); status stays `DRAFT`.
- **Decision for later:** because the defective set halts step 3, a full `snickerdoodle run --sample`
  over both sets cannot complete. A completed sample run (needed for RUNNABLE-SAMPLE) will be a run
  whose envelope names only the clean set; the defective set exists to prove the halts.
- **Next:** step 4 (transform and quality check): D05-D11 and D14.
## 2026-12-27 -- Gateway Sprint 18: the check that could not see what was missing

- **Recipe:** `recipes/contradiction-detection-agent.md` (gateway step). No
  model calls; nothing spent.
- **Why:** Sprint 17 shipped an answer key for `contradiction_report` with a
  hole in it, held open by a test rather than fixed. `grading.value_matches`
  passed when ANY accepted value appeared, so a report answering one of a
  request's two flagged contradictions and saying nothing about the other
  contained an accepted value and graded correct. Done before the set is
  frozen: changing a fixture afterwards means bumping and re-freezing a
  locked set.
- **The defect, in one line:** a list of synonyms and a list of requirements
  look identical in the answer key, and the grader could only read it one way.
- **Demonstrated:** `report-002` (FXC) flags two contradictions. A report
  answering only the first -- `required_keys` passed, old key correct, new key
  **wrong on `flags`**. A report answering both is correct under both.
- **Changed:** `grading.value_matches` now also accepts `{"all": [...]}`,
  where every entry must appear. A plain list is unchanged any-of.
  `fixtures._check_values` validates the new shape and rejects an object
  carrying any key but `all`. `make_report_fixtures.py` emits all-of for
  `flags`; the 11 fixtures were regenerated.
- **Opt-in, deliberately, not a new default.** `value_matches` serves two
  fixture files. `extract-001` lists seven synonyms for `direction` -- up,
  above, higher, raise, raised, increase, increased -- and a model says
  exactly one. Any-of is correct there. Had all-of become the default, all
  four frozen extraction fixtures would have started failing and Sprint 5's
  published baseline would have been re-graded in silence. A new test answers
  each of the four with one accepted value per field and asserts all four
  still grade correct.
- **Audited for other instances:** every remaining multi-entry list in the
  fixture set is a genuine synonym set (checked all 10 across the four
  extraction fixtures). The defect was specific to `flags`, not systemic.
- **A test caught its own blind spot.** Changing `flags` from a list to an
  object broke `test_difficulty_tracks_flag_count`, which read
  `len(values["flags"])` and silently got 1 for a two-flag fixture. A true
  positive: the test was right and the shape moved under it. Shape-reading is
  now in one helper, `_flag_patterns`, so the next change breaks one place.
- **Checks:** 304 tests pass (302 before; one Sprint 17 test removed, three
  added). `node scripts/conformance.mjs scripts/gateway` clean on 88 files.
  `run.py --dry-run` still reports its 24 frozen fixtures, unaffected.
- **Not done -- the gate, unchanged since 2026-12-20:** all 11 fixtures are
  still `labeled_by: UNREVIEWED` with no `expected_tier`. Nothing measures
  correctness until a named human sets them. This sprint made the key
  stricter; it did not make it usable.
- **Open issues:** label the 11 fixtures; rotate the Groq key (open since
  2026-09-10); the repeats, which now measure a stricter key; `check_manifest`
  still cannot express "being drafted" (P6 defect, 2026-12-20); the duplicated
  FINDINGS section 16; the two disputed fixtures; the Sprint 5 and 7 backfill.

## 2026-12-30 -- retail-investor-anxiety-index: step 4 (transform and quality check) and an original-workflow reference, sample mode

- **Added:**
  - `scripts/gigo/retail-investor-anxiety-index-transform-quality-check.py` -- rebuilds the original
    workflow's cleaning nodes 1A (structural clean, dedup) and 1B (linguistic filter) and reports what
    they do silently. Output per set: `quality-check.json` and `quality-notes.md` beside step 3's data.
  - `scripts/tools/retail-investor-anxiety-index-original-reference.mjs` and its output
    `data/raw/retail-investor-anxiety-index/sample/original-reference.json` -- the original's code nodes
    (1A, 1B, Keyword Pre-Scorer, Aggregate for Claude, Signal Aggregator) run unchanged over the fixtures,
    with the SHA-256 of the workflow and of every fixture read. It reads only the one quarantined file
    the maintainer allowed (2026-12-08); keeping the generator in the repo was the maintainer's choice
    (2026-12-30). Nothing in the pipeline runs it. Its counts and scores agree exactly with the
    `original_behaviour` recorded in the fixture manifest on 2026-12-08 by an independent harness.
  - Step-4 checks in the self-test.
- **Planned in plan mode first** (CLAUDE.md, edits under `data/verified/`); plan approved.
- **Faithful port, flag-don't-fix:** `verified_records` hold exactly the fields the original node 1B
  outputs, in its order (r/wallstreetbets, r/investing, r/stocks -- Merge v3 inputs 0/1/2), plus
  `_provenance` (verified file, raw locator) and `_quality` (flags, duplicate group). **Parity: both
  sets equal the original's own 1B output post for post** -- same posts, order, cleaned titles,
  tickers, word counts. Where the original silently changes something it is reproduced and reported:
  `"1.2k"` becomes null and is flagged.
- **Caught, each at the manifest's locator:** D05 (id x777 in two subreddits; the original keeps the
  first and drops the second without reporting it), D06 (two identical id-less posts; the original
  dedups by id only, so it scores the post twice), D07 (score `"1.2k"`), D08 (created_utc in
  milliseconds -- 56,877 years after the clock), D09 (216 hours old against a 48-hour window, labelled a
  fixture assumption), D10 (upvote_ratio 1.7), D11 and D14 (titles 1B drops for having fewer than four
  words). Clean set: 24 in, 24 kept, no findings. Defective: 13 in, 12 after 1A, 10 after 1B. Rejects
  carry step 3's three withholdings forward and add the transform's three drops. Nothing of step 5's
  (slang tickers, empty subreddits) is reported; 1B still extracts YOLO and WSB, as the original does.
- **Commands:**
  - `snickerdoodle run retail-investor-anxiety-index --step transform-quality-check --sample`: exit 0.
    Rerun byte-identical; the reference generator's rerun is byte-identical too.
  - Self-test: 114/114 as expected (34 new), including a check that the reference was produced from the
    same workflow file step 1 hashes and from the fixtures on disk.
  - Mutation check: eight bugs planted in a copy of step 4 -- dedup id-less posts too, repair `"1.2k"`
    to 1200, ignore the window, read the clock from now(), merge alphabetically, sort tickers, keep
    three-word titles, report only id-less duplicates; 8/8 caught by a named check. The first is the
    instructive one: a well-meant "improvement" that diverges from the original fails parity at once.
  - `snickerdoodle check`: no flag mismatches (5 template gate findings). `list`: 4/6 steps built.
    `npm run verify`: passed (2,426 files).
- **Not changed:** the recipe (another author's text); status stays `DRAFT`.
- **Next:** step 5 (run approved tools): the keyword pre-scorer and signal aggregator, ported against
  the same reference; the five model calls as approval-required handoffs; D12 and D13.
