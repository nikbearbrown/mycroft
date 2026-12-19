# System architecture

*The system as built and frozen as v2 (`manifests/v2_freeze.json`), plus week 10's live mode. [`DESIGN.md`](DESIGN.md)
§5–§7 is the plan; where the build differs from the plan, this page says so.*

## The shape

```
  EDGAR (sec.gov)                                          SEC notes data (monthly zips)
      │  only through edgar_pit: nothing accepted                   │  grading side only
      │  at or after the cut-off is ever returned                   ▼
      ▼                                                    eval/  answer key → grader
  ┌───────────────────────── one episode (company, quarter) ─────────────────────────┐   (never imported by
  │ opening ──► timeline ──► triage ──► read ×N (parallel, Send) ──► ledger ──► checks │    the agent; a test
  │  (model     (code)      (rules,      (model points at spans;      (code)    (code) │    enforces it)
  │  points at              qwen3:4b      code parses amounts,          ▲         │    │
  │  rows)                  for the       rates, dates)                 │         ▼    │
  │                         doubtful)                       next_round ◄── investigate ×N
  │                                                         (max 2 rounds)  (model + code)
  └──────────────────────────────────────────┬──────────────────────────────────────┘
                                             ▼
                      signals (code) → contract 1.0 check → published record
                                             │
                     debt_signals MCP server (read-only) → Mycroft agents
```

A **batch scheduler** runs several companies at once, with quarters in order within each company, and LangGraph's
SQLite checkpointer saves every step. A crash or a laptop sleep resumes where it stopped; week 8's test run was
stopped twice for low memory and finished from checkpoints.

## Layers

| Layer | Code | What it does | Model? |
|---|---|---|---|
| The one door to the SEC | `sec.py`, `edgar.py` | Rate-limited client (the SEC's declared `User-Agent`), on-disk cache of filed documents, the filing index per company | no |
| Point-in-time | `mcp_servers/edgar_pit_core.py` | `timeline`, `exhibits`, `fetch`, all refusing anything accepted at or after the cut-off and the target report; every call logged | no |
| Documents | `documents/parse.py`, `store.py` | Filing HTML → addressable headings, sentences and table cells, so the model can cite instead of retype | no |
| Agent nodes | `graph/nodes/` | timeline, triage, reader, opening-ledger reader, investigator | triage (doubtful third), reader, opening, investigator |
| Ledger | `ledger/values.py`, `engine.py`, `checks.py` | Parse cited words into numbers; merge on the match key; apply events in date order; maturity sweep; self-checks | no |
| Episode graph | `graph/supervisor.py`, `scheduler.py` | The LangGraph graph, the batch scheduler, one GPU slot | — |
| Signals | `signals/compute.py`, `contract.py` | DESIGN.md §4.2 signals from the closing ledger; validated before writing | no |
| Grading | `eval/` | Answer key from the notes data, bond matcher, grader (L1/L2/L3), baselines B0, B1, B2 | B2 only (a baseline) |
| Harness | `scripts/` | Freezes, runs, reports; live mode (`live.py`, `live_report.py`) | — |

## Where LangGraph earns its place, and where it does not

It earns its place in three things:

- **the fan-out:** one `Send` per relevant filing, so readers run as parallel branches that append to one list;
- **the loop:** checks → investigators → ledger, at most two rounds, as a conditional edge;
- **checkpoints:** a 4.6-hour run on a laptop survived two forced stops.

It does not earn the parallel speed-up on this hardware. The GPU has one model slot (two ran out of memory in weeks 5
and 6), so model calls queue. The A3 ablation measured it: 16 episodes took 9.1 minutes one company at a time and 8.2
minutes four at a time, which is 1.11× faster. The overlap is fetching and parsing, not inference.

## Where the model sits, and why it never touches a number

The model (`qwen3:4b` through Ollama) makes four kinds of judgment. It was chosen in the week 1 bake-off by a rule set
in advance: 99% of fields, against 84% for the plan's `qwen3:8b` (`docs/bakeoff.md`).

1. **triage:** whether a doubtful filing is about debt;
2. **reading:** which passage states each bond's amount, rate and due date;
3. **the opening ledger:** which table rows are one instrument each;
4. **investigation:** which passage answers an open question.

In every case it returns *pointers* (sentence and cell ids). Code reads `$1.25 billion`, `4.750%` and `June 1, 2031`
from the cited text, applies events, does every sum and computes every signal. A model judgment is flagged as one
in the records (`decided_by`, `model_judgment: true` in every signal record).

## The read interfaces (MCP)

Four MCP servers (FastMCP, stdio) bind the same core classes the graph calls in-process:

| Server | Tools | For |
|---|---|---|
| `edgar_pit` | `timeline`, `exhibits`, `fetch` | Point-in-time EDGAR, cut-off set at start |
| `docs` | `sections`, `sentences`, `tables`, `search`, `span` | Addressable filings |
| `ledger` | `get`, `propose` (validated dry run), `open_questions` | The ledger; the agent proposes, code applies |
| `debt_signals` | `company_debt`, `maturity_wall`, `sector_index`, `unannounced` | **Read-only** for Mycroft: a summary first, pages of 20, a cursor; a record the contract refused is never served as a number |

The graph calls the core classes directly, because one process and one cache is simpler on a laptop. The servers
give one place to test each tool alone and let outside agents use them. **Difference from the plan:** DESIGN.md §6
lists a fifth server, `grader`. It was built as a package (`eval/`) instead, because the only caller is the
harness, and keeping it out of any server the agent could be pointed at is the stronger isolation.

`debt_signals` serves the run named by `AI_DEBT_SIGNALS_RUN` (a directory under `$AI_DEBT_DATA`). For the live
ledgers, that is `week10/live/<date>`.

## Scheduling and live mode

`scripts/live.py daily` is the daily job (DESIGN.md §7.6). Run once a day, it:

1. brings in any new month of the SEC's notes data;
2. runs v2, as frozen, on every AI-25 company as of now;
3. grades every ledger whose report has appeared.

For step 2, the opening ledger is the latest report and the quarter predicted is the next one. A company whose
filings have not changed since its last run is carried over, not run again.

It refuses to run if any frozen file or the model digest has changed. Ollama must be running. The schedule is the
owner's to set: a Windows Task Scheduler entry that starts Ollama, then the script, then stops Ollama.

`scripts/live.py replay` ran the same frozen v2 on the Q3 2026 reports with the episode cut-off, for the only
quarter nobody had seen ([`docs/live.md`](docs/live.md)).

## Tech stack

| Area | Stack |
|---|---|
| Language and environment | Python 3.13, `uv` (environment outside the repo) |
| Agent and tools | `langgraph` + `langgraph-checkpoint-sqlite`; `mcp` (FastMCP), held below 2.0 |
| Model | Ollama (`qwen3:4b`), called over its local HTTP API with the standard library |
| Documents | the standard library's HTML parser (no PDF reader: PDF exhibits are skipped) |
| Grading | `scipy` (Hungarian matching for bonds), `numpy` bootstrap intervals |
| Contract | `jsonschema` (Draft 2020-12) |
| Tests | `pytest` |

The plan (DESIGN.md §14) listed `langchain-ollama`, `langchain-mcp-adapters`, `selectolax`/`lxml`, `pdfplumber`,
`pandas` and `arelle-release`. None was needed, so none is a dependency (`pyproject.toml`).

## Testing

- **214 tests** on hand-made inputs (no network, no model): parsers, matcher, answer key, grader, documents,
  point-in-time refusals, triage rules, reader, engine (each P-numbered defect has a test), scheduler, signals,
  contract (including that 1.0 has the draft's rules), the `debt_signals` bounds, live mode's quarter rules.
- `node scripts/conformance.mjs` (repo root) on every JSON, YAML and JS file.
- The freezes (`manifests/v1_freeze.json`, `v2_freeze.json`) are the machine check that a run used the code it says
  it did. Runs refuse to start when a frozen file has changed.
- The adequacy check is human: a held-out hand-check of printed debt tables each week, and a gate cleared by a named
  person.
