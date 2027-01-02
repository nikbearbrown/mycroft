# AI Debt Tracker

The AI build-out is increasingly paid for with borrowed money. This agent keeps an always-up-to-date
ledger of every bond and loan that ~25 AI-sector companies (cloud, chips, data centres, power, AI
software) owe — principal, interest rate, due date — built from SEC filings as they appear, and turns
it into a quarterly signal for Mycroft: total debt, new borrowing, the maturity wall (how much falls
due in the next 12–24 months), and the average interest rate.

It is graded against each company's next quarterly report, which tags debt per instrument, and it
runs on local models only (Ollama on an 8 GB laptop GPU) — no paid APIs.

## Status

**Week 12 — 2027-01-01, gate cleared.** v3 (the opening-reader fixes chosen by Om Mali on 2026-12-25) finds 87.2% of bonds on the non-AI practice set against v2's 77.2% (+9.9 points, +6.7 to +13.5) and is level with v2 on the AI-25 dev split ([`docs/v3_dev.md`](docs/v3_dev.md)); reviewed by Om Mali and frozen as measured (`manifests/v3_freeze.json`) for one run on the Q3 2026 replay in week 13. The daily job runs v2 from a frozen copy, so v3's changes do not reach it. Week 12 gate cleared by Om Mali, 2027-01-01 (`manifests/week12_gate.json`).

**After the plan — 2026-12-25, gate cleared.** The daily job has run on its own since 19 December (see *The daily job*); nothing is graded yet, since the December notes data and the year-end reports have not appeared. The quarterly human-readable note is written: [`docs/notes/2026-Q3.md`](docs/notes/2026-Q3.md), every number pulled from the contract 1.0 records and checked against them by `scripts/quarterly_note.py check`. Week 11 gate cleared by Om Mali, 2026-12-25 (`manifests/week11_gate.json`).

**Week 10 — 2026-12-18, launch; gate cleared.** Live mode is built: `scripts/live.py` runs v2 **exactly as frozen** on the newest quarter and grades each ledger automatically when the company's next report and its answer key appear. On the Q3 2026 reports, which nobody used while building v2, it was replayed at each report's filing moment for 99 companies (99 of 99, 0 crashes) and 91 are graded so far ([`docs/live.md`](docs/live.md)): L1 recall **81.4%** against carry-forward's 95.7% and regex's 98.9% (paired v2 − B0 −13.1 points, −21.8 to −5.6); on the AI-25 **99.0%** against B0's 89.7% (+9.3, +0.0 to +20.3, 9 per-bond episodes; all 10 new bonds caught, B0 none). The same picture as the test split, one quarter later. The first daily run (the AI-25 as of 18 December, predicting 31 December) waits for its reports. Signal contract **1.0** is frozen (`contracts/signals_1.0.schema.json`, the draft's rules). The launch documents are written: [`proposal.md`](proposal.md), [`system_architecture.md`](system_architecture.md), [`data_architecture.md`](data_architecture.md), [`docs/findings.md`](docs/findings.md) and [`docs/demo.md`](docs/demo.md), from `scripts/demo.py`, which anyone can re-run from a fresh clone (*Run it yourself*, below). Om Mali set the plan, delegated parts of the work to Claude Code and reviewed it; Om froze contract 1.0, accepted the replay as the first live episodes graded automatically and the fresh-folder demo run as the demo check, and cleared the week 10 gate on 2026-12-18 (`manifests/week10_gate.json`).

**Week 9 — 2026-12-11, gate cleared.** The week's fixes were made and measured on dev only: P69's column half (a due year in its own column, read by code), P72 (header dates in figures), P70 (a total checked against the bonds read), P68 (a repayment capped at the loans held; a negative total withheld and flagged) and P73 (bonds taken from the annual report when the quarterly report does not list them, found by classifying the remaining failures). On the 95 dev episodes v2's L1 recall is **96.2%** against v1's 85.8% and carry-forward's 90.9% (paired v2 − B0 +5.3 points, +3.0 to +7.9), precision 93.7%, and the signal contract holds for 95 of 95 ([`docs/v2_dev.md`](docs/v2_dev.md)). These are dev numbers, where the fixes were made; the test run as v2 is the measurement. The read-only `debt_signals` MCP server answers its four tools with bounded output. Om Mali set the plan, delegated parts of the work to Claude Code and reviewed the code and the dev report; Om decided to leave a lone year in a bond's label unread and to fix P73 in v2. Om then approved the v2 freeze, and v2 ran once on the 400 test episodes ([`docs/v2_test.md`](docs/v2_test.md)): L1 recall **79.1%** against v1's 73.8% (paired +5.3 points, +2.3 to +9.0), precision 89.1% (v1 91.0%); level with carry-forward on the AI-25 (92.7%), still 16 points below it on the generalisation set. Om reviewed the test report, decided Hertz's vehicle-financing notes are out of scope (P75, for v3) and cleared the week 9 gate on 2026-12-11 (`manifests/week9_gate.json`).

**Week 8 complete — 2026-12-04.** The test split was opened for the first time and v1 ran on it **once**, exactly as frozen: **400 of 400 episodes, 0 crashes**, 276 minutes over three sessions (two stopped by the system for low memory and resumed from checkpoints). The complete results table — B0, B1, B2, v1 and ablations A1–A4, with paired bootstrap intervals and the cost table — is in [`docs/test_results.md`](docs/test_results.md). **v1 does not beat the floor on test:** L1 recall **73.8%** against carry-forward (B0) **91.6%** and regex (B1) **95.7%**, paired −17.8 and −21.9 points; precision 91.0% (B0 92.6%). Started from B0's opening ledger (A4), the same run reaches 95.7%: the loss is the opening ledger, and 483 of the 801 bonds it costs are opening bonds read without a due year (P69). On the AI-25 v1 is level with B0 (82.9% vs 89.2%, interval crosses zero); on the 75-company generalisation set it is far behind (71.6% vs 92.2%). The investigators (A1) and the exhibits (A2) change no grade the interval can show; parallelism on one GPU buys 1.11× (A3). The signal contract held for 398 of 400 records; the two refused are wrong opening totals (P70) taken below zero (P68). Om Mali set and approved each week's plan for Weeks 3 to 8, delegated parts of the work to Claude Code and reviewed it, and cleared each gate on 2026-12-05 (`logs/RUN_LOG.md`; `manifests/week3_gate.json` … `week8_gate.json` keep the status of the time); the v1 git tag is not made.

**Week 7 — 2026-11-27.** The tracker is frozen as **v1** (`manifests/v1_freeze.json`: 48 files hashed, the model digest, the settings; the git tag is the owner's to make) and ran the whole dev window unattended through the new batch scheduler: **95 of 95 episodes, 0 crashes, 70 minutes**, four companies at a time on one model slot, every decision made fresh. It now computes the §4.2 signals per company-quarter and for the sector, checked against a draft signal contract (`contracts/signals_v1.schema.json`): **94 of 95** company-quarter records and 12 of 12 sector records validate. The one refused record is a real defect: TeraWulf's total debt went below zero because three loan repayments were subtracted past what was owed (P68, open) — so the contract half of the week 7 check is **not met**. v1 accuracy on the 45 L1 episodes: recall **85.8%**, precision 93.8% (Week 6's agent start 90.1%, 95.5%; paired differences not shown either way); total debt within 2% on **32 of 79** (was 26). The opening-ledger reader's fixes (P62–P64) lift its recall on the same 94 reports from 89.7% to 96.8% and its total debt within 2% from 37 to 52 of 76; denominations and deal totals no longer become questions (P65); investigators now search 12 years of older filings and found 5 repaid bonds the opening ledger did not hold. A fresh held-out hand-check agrees on **5 of 5** reports, after P59 was fixed and narrowed. Om Mali set and approved each week's plan for Weeks 3 to 7, delegated parts of the work to Claude Code and reviewed it, and cleared each gate on 2026-12-05 (`logs/RUN_LOG.md`); transcriptions and labels are Claude's model judgment, reviewed by Om Mali. Weeks 1–2 gates: `manifests/week1_gate.json`, `manifests/week2_gate.json`.

- [`docs/findings.md`](docs/findings.md) — what ten weeks showed: the headline, AI-25 vs the rest, what helped and what did not, the live replay, and what none of it shows.
- [`docs/notes/2026-Q3.md`](docs/notes/2026-Q3.md) — the quarterly note on the AI-25's debt, Q3 2026: by group, who borrowed, every company, and how far to trust each number.
- [`docs/live.md`](docs/live.md) — week 10: v2 on the Q3 2026 reports (replay) beside B0 and B1, and the daily live runs waiting for their reports.
- [`docs/demo.md`](docs/demo.md) — one company-quarter end to end (AMD, Q3 2026), written by `scripts/demo.py`.
- [`proposal.md`](proposal.md), [`system_architecture.md`](system_architecture.md), [`data_architecture.md`](data_architecture.md) — the launch documents.
- [`docs/v2_dev.md`](docs/v2_dev.md) — week 9: v2's fixes measured on dev beside v1 and B0, the changed opening totals, and the remaining failures by class (§9.6).
- [`docs/v2_test.md`](docs/v2_test.md) — week 9: v2 run once on the test split beside v1, B0 and B1; where the change came from; the remaining failures by class (§9.6).
- [`docs/test_results.md`](docs/test_results.md) — the test split, run once: v1 against B0, B1, B2 and the ablations; where v1 loses recall; cost; the Week 8 check.
- [`docs/v1_run.md`](docs/v1_run.md) — v1 unattended over the dev window: the Week 7 check, accuracy against Week 6 and B0, the opening reader, investigators, signals, cost.
- [`docs/agent_start.md`](docs/agent_start.md) — agent start vs oracle start, the merge fixes, investigators, self-catch; the Week 6 check.
- [`docs/opening_reader.md`](docs/opening_reader.md) — the opening-ledger reader against the 94 reports it read.
- [`docs/episodes.md`](docs/episodes.md) — full episodes on dev against B0; the Week 5 check.
- [`docs/reader.md`](docs/reader.md) — the event reader against B1 and B2, on a fresh set (Week 5) and Week 4's.
- [`docs/reader_truth.md`](docs/reader_truth.md) — what each of the 24 filings announces, labelled before any run.
- [`docs/triage_labels_w5.md`](docs/triage_labels_w5.md), [`triage_labels_w4.md`](docs/triage_labels_w4.md) — the fresh 50-filing triage sets (Weeks 5, 4).
- [`docs/triage.md`](docs/triage.md) — triage on all three labelled sets, and over the dev pool.
- [`docs/triage_labels.md`](docs/triage_labels.md) — Week 3's 50 labelled filings and why each label.
- [`docs/answer_key.md`](docs/answer_key.md) — the answer key for every report, with its anomalies.
- [`docs/baseline_b0.md`](docs/baseline_b0.md) — baseline B0 (carry forward) scored on dev.
- [`docs/handcheck.md`](docs/handcheck.md) — the grader against printed debt tables, with four held-out sets.
- [`docs/changes_dev.md`](docs/changes_dev.md) — which bond changes were announced in a filing.

- [`DESIGN.md`](DESIGN.md) — data sources, problems and fixes (P1–P71), agents, MCP servers,
  models, evaluation, ten-week plan.
- [`docs/feasibility.md`](docs/feasibility.md) — every go/no-go check with its pass line and result,
  including the Week 1 re-runs.
- [`docs/universe_v1_review.md`](docs/universe_v1_review.md) → [`universe_v1.json`](universe_v1.json)
  — measured grading level, subsidiaries and coverage for the 25 companies (frozen).
- [`manifests/`](manifests) — `generalisation.csv` (75 companies), `dev.csv` (95 episodes),
  `test.csv` (400 episodes), all frozen; `week1_gate.json` (who cleared it, and on what basis);
  `bakeoff_truth_corrections.json`.
- [`docs/answer_key_week1.md`](docs/answer_key_week1.md) — the answer key for 10 companies.
- [`docs/bakeoff.md`](docs/bakeoff.md), [`docs/bakeoff_set.md`](docs/bakeoff_set.md) — the model
  bake-off and its 29 documents, each checked.
- [`docs/worklog.md`](docs/worklog.md) — what was done, week by week.

## Where things live

The repo holds code, documents and small manifests. Everything bulky lives in a local directory
**outside the repo**, configured in `.env` (gitignored):

| What | Configured by | In git? |
|---|---|---|
| Code, docs, manifests, small fixtures | this folder | yes |
| Filing cache, SEC monthly notes zips, run outputs | `AI_DEBT_DATA` (optionally reached through a `data` link in this folder) | no |
| Python environment | `UV_PROJECT_ENVIRONMENT` | no |
| Package cache | `UV_CACHE_DIR` | no |
| Model weights (`qwen3:4b`) | `OLLAMA_MODELS` | no |

One-time setup (PowerShell, from this folder):

```powershell
Copy-Item .env.example .env        # then fill in EDGAR_NAME / EDGAR_EMAIL and the local paths
# optional: let scripts find the data directory without AI_DEBT_DATA set
New-Item -ItemType Junction -Path data -Target <your AI_DEBT_DATA directory>
```

The scripts read `.env` automatically (`scripts/_localenv.py`); variables already set in the shell
win.

**Running Ollama against the project's model directory.** Ollama reads `OLLAMA_MODELS` from its own
environment, so start it with that set:

```powershell
$env:OLLAMA_MODELS = "<your models directory>"; ollama serve
```

**Python environment** (uv, outside the repo through `UV_PROJECT_ENVIRONMENT`):

```powershell
$env:UV_PROJECT_ENVIRONMENT = "<your venv directory>"; $env:UV_CACHE_DIR = "<your uv cache>"
uv sync                      # Python 3.11+, installs mcp (<2), scipy, langgraph (+ SQLite checkpointer) and pytest
uv run pytest                # 214 offline tests: parser, matcher, answer key, grader, B0, edgar_pit's cut-off rule,
                             # document parsing and store, timeline, triage rules, value parsers, event reader, B1,
                             # ledger engine, self-checks, ledger server, the episode graph on fakes,
                             # the batch scheduler, signals and the signal contract, debt_signals, live mode
```

## Run it yourself

From a fresh clone, the demo runs the frozen v2 on one company-quarter and grades it ([`docs/demo.md`](docs/demo.md) is
the transcript it writes). You need Python 3.11+ with `uv`, [Ollama](https://ollama.com), about 3 GB of disk for the
model and 200 MB for the data, and an internet connection to sec.gov.

```powershell
Copy-Item .env.example .env       # fill in EDGAR_NAME and EDGAR_EMAIL (the SEC refuses requests without them) and AI_DEBT_DATA
uv sync                           # the environment (set UV_PROJECT_ENVIRONMENT first to keep it outside the repo)
ollama pull qwen3:4b              # the model v2 is frozen with
ollama serve                      # in another window; leave it running
$env:PYTHONPATH = "src;scripts"
uv run python scripts/live.py check            # is this the v2 tree, and is the model v2's?
uv run python scripts/demo.py --fresh          # one episode from scratch: downloads two months of the SEC's notes data
                                               # (~110 MB), reads the filings, builds the ledger, grades it, queries debt_signals
uv run pytest                                  # the offline tests
```

`demo.py` without `--fresh` reads the saved live-replay run instead (on the machine that ran it). The model's digest
can differ if Ollama has re-published `qwen3:4b`; `demo.py` says so, and the run is then not v2 as frozen.

## Reproducing Week 1

Run in this order; each step reads the previous one's output (`PYTHONPATH=scripts` lets the
scripts share helpers):

```powershell
$env:PYTHONPATH = "scripts"
uv run python -m ai_debt_tracker.eval.fsn 2024_07 2026_09 3   # SEC notes data -> debt subset (2.8 GB zips, ~10 min)
uv run python scripts/review_universe.py                        # -> universe_v1.json, docs/universe_v1_review.md
uv run python scripts/select_generalisation.py                  # -> manifests/generalisation.csv
uv run python scripts/build_splits.py                           # -> manifests/dev.csv, manifests/test.csv
uv run python scripts/load_answer_key.py                        # -> docs/answer_key_week1.md
uv run python scripts/f1_matching.py dev                        # F1 re-run
uv run python scripts/bakeoff.py build                          # -> docs/bakeoff_set.md
uv run python scripts/bakeoff.py run qwen3:8b                   # Ollama running (see above)
uv run python scripts/bakeoff.py run qwen3:4b
uv run python scripts/bakeoff.py report                         # -> docs/bakeoff.md
```

The frozen steps (`review_universe.py`, `select_generalisation.py`, `build_splits.py`) now refuse to
overwrite their outputs; `--refreeze` exists only for use with a new, logged gate decision.

## Reproducing Week 2

```powershell
$env:PYTHONPATH = "scripts"
uv run python -m ai_debt_tracker.eval.fsn 2024_01 2024_06 2     # earlier notes data (prior 10-Ks)
uv run python scripts/build_answer_key.py                       # -> docs/answer_key.md
uv run python scripts/score_baseline.py dev                     # -> docs/baseline_b0.md
uv run python scripts/handcheck.py grade                        # -> docs/handcheck.md (transcriptions in manifests/handcheck/)
uv run python scripts/explain_changes.py                        # -> docs/changes_dev.md
```

**The `edgar_pit` MCP server** (point-in-time EDGAR for the agent): one process per episode,
configured by the environment. It refuses the target report and anything accepted after it, and
logs every call to `$AI_DEBT_DATA/logs/edgar_pit_access.jsonl`. Start it from the episode's target
report — not from a timestamp, because EDGAR's acceptance times have moved by hours (P29):

```powershell
$env:EDGAR_PIT_TARGET = "<cik>:<target_adsh>"                   # both columns of manifests/*.csv
uv run python -m ai_debt_tracker.mcp_servers.edgar_pit          # stdio; tools: timeline, exhibits, fetch
```

## Reproducing Week 3

```powershell
$env:PYTHONPATH = "scripts"
uv run python scripts/build_answer_key.py                       # after the P35-P37 fixes
uv run python scripts/score_baseline.py dev
uv run python scripts/handcheck.py grade                        # incl. the fresh held-out set (HOLDOUT_W3)
uv run python scripts/explain_changes.py
uv run python scripts/triage_eval.py pool                       # every candidate filing in every dev window (~600)
uv run python scripts/triage_eval.py sample 3                   # the 50-filing labelled set; refuses once labelled
uv run python scripts/triage_eval.py run qwen3:4b               # Ollama running; rules first, model for the rest
uv run python scripts/triage_eval.py report qwen3:4b            # -> docs/triage.md, docs/triage_labels.md
```

**The `docs` MCP server** reads a filing as addressable pieces — headings `h3`, sentences `s12`,
tables `t2`, rows `t2.r4`, cells `t2.r4.c1` — so the agent cites ids instead of retyping numbers.
It is started like `edgar_pit` (same environment, same point-in-time rule: every document is opened
through `edgar_pit`, and the target report is refused). Document keys are
`<cik>/<accession>/<file name>`, the file name coming from `edgar_pit`'s `exhibits` tool:

```powershell
$env:EDGAR_PIT_TARGET = "<cik>:<target_adsh>"
uv run python -m ai_debt_tracker.mcp_servers.docs               # tools: sections, sentences, tables, search, span
```

## Reproducing Week 4

```powershell
$env:PYTHONPATH = "scripts"
uv run python scripts/build_answer_key.py                       # after the P38-P39 fixes
uv run python scripts/score_baseline.py dev
uv run python scripts/handcheck.py extract                      # fetches the fresh held-out reports (HOLDOUT_W4)
uv run python scripts/handcheck.py grade                        # graded once; transcriptions in manifests/handcheck/
uv run python scripts/explain_changes.py
uv run python scripts/triage_eval.py sample 4                   # the fresh labelled set; refuses once labelled
uv run python scripts/triage_eval.py run qwen3:4b               # -> $AI_DEBT_DATA/week4/
uv run python scripts/triage_eval.py report qwen3:4b            # -> docs/triage.md, triage_labels*.md
uv run python scripts/reader_eval.py dev reader                 # development on the bake-off documents only
uv run python scripts/reader_eval.py run b1                     # then b2, reader: once each, after the truth exists
uv run python scripts/reader_eval.py report                     # -> docs/reader.md, docs/reader_truth.md
```

The event reader (`graph/nodes/reader.py`) is a function of a filing's parsed documents; Week 5 wires it into
the episode graph.

## Reproducing Week 5

```powershell
$env:PYTHONPATH = "src;scripts"
uv run python scripts/build_answer_key.py                       # after the P41-P44 fixes
uv run python scripts/score_baseline.py dev
uv run python scripts/handcheck.py extract                      # the fresh held-out reports (HOLDOUT_W5)
uv run python scripts/handcheck.py grade                        # graded once
uv run python scripts/triage_eval.py sample 5                   # third fresh set, one copy per document; refuses once labelled
uv run python scripts/triage_eval.py run qwen3:4b               # -> $AI_DEBT_DATA/week5/
uv run python scripts/triage_eval.py report qwen3:4b
uv run python scripts/reader_eval.py run reader 5               # then b1, b2 (fresh set); `run reader 4` re-runs Week 4's set
uv run python scripts/reader_eval.py report
uv run python scripts/run_episodes.py run                       # every AI-25 dev episode; resumes from checkpoints
uv run python scripts/run_episodes.py score                     # -> docs/episodes.md (with B0, paired)
uv run python -m ai_debt_tracker.mcp_servers.ledger             # the ledger MCP server (stdio)
```

On an 8 GB laptop, start Ollama with `OLLAMA_NUM_PARALLEL=1` and `OLLAMA_MAX_LOADED_MODELS=1`, and run one model job at a
time: the first Week 5 run was stopped by the machine running low on memory and resumed from the saved episodes.

## Reproducing Week 6

```powershell
$env:PYTHONPATH = "src;scripts"
uv run python scripts/build_answer_key.py                       # after P47
uv run python scripts/score_baseline.py dev                     # graded with P49
uv run python scripts/handcheck.py extract                      # the fresh held-out reports (HOLDOUT_W6)
uv run python scripts/handcheck.py grade                        # graded once
uv run python scripts/triage_eval.py run qwen3:4b               # after P53, P54 -> $AI_DEBT_DATA/week6/
uv run python scripts/triage_eval.py report qwen3:4b
uv run python scripts/opening_eval.py run                       # the opening-ledger reader on every opening report
uv run python scripts/opening_eval.py reapply                   # after P61: re-read with the saved model answers
uv run python scripts/opening_eval.py score                     # -> docs/opening_reader.md
uv run python scripts/run_week6.py run oracle noinv             # then: oracle inv, agent inv (one model job at a time)
uv run python scripts/run_week6.py score                        # -> docs/agent_start.md (with Week 5 and B0, paired)
```

## Reproducing Week 7

```powershell
$env:PYTHONPATH = "src;scripts"
uv run python scripts/opening_w7.py reread                      # P62-P64 on Week 6's 94 opening reports -> $AI_DEBT_DATA/week7/opening/
uv run python scripts/handcheck.py extract                      # the fresh held-out reports (HOLDOUT_W7)
uv run python scripts/handcheck.py grade                        # graded once
uv run python scripts/run_week7.py freeze                       # -> manifests/v1_freeze.json (hashes, model digest, settings)
uv run python scripts/run_week7.py run 4                       # v1, unattended: refuses to start if a frozen file changed; resumes
uv run python scripts/run_week7.py score                        # -> docs/v1_run.md (with Week 6 and B0, paired)
```

## Reproducing Week 8

```powershell
$env:PYTHONPATH = "src;scripts"
uv run python scripts/run_week8.py check                        # the tree, the grader amendment and the model digest against v1_freeze.json
uv run python scripts/run_week8.py baselines b0                 # B0 on all 400 test episodes -> $AI_DEBT_DATA/week8/b0/
uv run python scripts/run_week8.py run v1 3                     # v1, once; refuses on a changed tree; resumes from checkpoints
uv run python scripts/run_week8.py baselines b1 b2              # B1 (all 400) and B2 (AI-25) over the filings v1's triage kept
uv run python scripts/run_week8.py run a1 3                     # no investigators (reuses v1's saved model answers)
uv run python scripts/run_week8.py run a4 3                     # oracle start
uv run python scripts/run_week8.py run a2 3                     # main documents only, AI-25
uv run python scripts/run_week8.py run a3seq 1                  # A3 timing: 4 companies, one at a time ...
uv run python scripts/run_week8.py run a3par 4                  # ... and four at a time
uv run python scripts/run_week8.py score                        # -> docs/test_results.md
```

## Reproducing Week 9

```powershell
$env:PYTHONPATH = "src;scripts"
uv run python scripts/run_week9.py dev-openings                 # re-read the dev opening reports with v2's code -> $AI_DEBT_DATA/week9/dev_v2/
uv run python scripts/run_week9.py dev 4                        # v2 on the 95 dev episodes (v1's triage and readings reused)
uv run python scripts/run_week9.py score-dev                    # -> docs/v2_dev.md (v2 beside v1 and B0, failure classes)
uv run python scripts/run_week9.py freeze                       # -> manifests/v2_freeze.json (a person then sets test_run_approved_by)
uv run python scripts/run_week9.py check                        # the tree against the v2 freeze
uv run python scripts/run_week9.py test 4                       # v2 once on the test split; refuses without the approval
uv run python scripts/week9_report.py score-test                # -> docs/v2_test.md (v2 beside v1, B0 and B1 on test, failure classes)
uv run python -m ai_debt_tracker.mcp_servers.debt_signals       # the read-only signal server (stdio); AI_DEBT_SIGNALS_RUN picks the run
```

## The daily job

`scripts/live_daily.ps1` is the job Windows Task Scheduler runs once a day (task **AI Debt Tracker daily**, 9:00, and as soon as the
machine is on if it was off then). It reads every path from `.env`, starts Ollama with `OLLAMA_MODELS` if it is not already running,
runs `scripts/live.py daily` (new notes data → v2 on every AI-25 company with new filings → grading, `docs/live.md`), and stops only
the Ollama it started. If another Ollama without the project's model is already running (the desktop app, say), the job leaves it
alone and starts its own on port 11435 (`OLLAMA_JOB_PORT` in `.env`). From week 12 it runs v2 from a frozen copy outside the repository (`AI_DEBT_V2_DIR` in `.env`, made and checked by `scripts/v2_copy.py make | check`), so changes to this repository's code cannot stop it; the day's `docs/live.md` is copied back. A day with no new filings takes about a minute. Its log is `$AI_DEBT_DATA/logs/live_daily_<date>.log`.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\live_daily.ps1      # run it by hand
Get-ScheduledTask -TaskName "AI Debt Tracker daily" | Get-ScheduledTaskInfo    # last run, result (0 = ok), next run
Disable-ScheduledTask -TaskName "AI Debt Tracker daily"                        # pause it (Enable-ScheduledTask to resume)
```

The job refuses to run if v2's frozen code or the model has changed; it never changes code, clears a gate or writes to `data/verified/`.

## Reproducing Week 10

```powershell
$env:PYTHONPATH = "src;scripts"
uv run python scripts/live.py notes                             # any newer month of the SEC's notes data (the answer key's source)
uv run python scripts/live.py episodes                          # -> manifests/live_q3.csv: the Q3 2026 episode of each company, from EDGAR's index
uv run python scripts/live.py check                             # the tree and model against the v2 freeze (live mode refuses otherwise)
uv run python scripts/live.py replay 4                          # v2 on the Q3 2026 reports, cut-off at each report -> $AI_DEBT_DATA/week10/live_q3/
uv run python scripts/live.py now 4                             # the daily run on the AI-25, as of now -> $AI_DEBT_DATA/week10/live/<date>/
uv run python scripts/live.py grade                             # every live ledger with a report graded (v2, B0, B1) -> docs/live.md
uv run python scripts/live.py daily 4                           # notes, now, grade: the job to schedule once a day
uv run python scripts/demo.py --write                           # -> docs/demo.md
$env:AI_DEBT_SIGNALS_RUN = "week10/live/<date>"; uv run python -m ai_debt_tracker.mcp_servers.debt_signals   # serve the live ledgers
```

## The quarterly note

```powershell
$env:PYTHONPATH = "src;scripts"
uv run python scripts/quarterly_note.py write 2026-09-30     # -> docs/notes/2026-Q3.md, then checks it
uv run python scripts/quarterly_note.py check 2026-09-30     # every table cell read back against the contract 1.0 records
```

## Reproducing the feasibility numbers (Week 0)

```powershell
python scripts/probe_debt_filings.py                                  # filing counts, tagging detail
python scripts/spike_f1_f3_matching_and_headroom.py                   # F1 matching, F3 headroom
python scripts/spike_f2_f4_announcements_and_model.py qwen3:8b all    # F2 announcements, F4 model (Ollama running)
```
