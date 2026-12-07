---
status: DRAFT          # DRAFT | SPECIFIED | RUNNABLE-SAMPLE | RUNNABLE-LIVE | VERIFIED
todos_open: 0
last_gate: "G4, 2026-12-05, logs/RUN_LOG.md#2026-12-05"
attestation: null
recipe_version: 0.1.0
---

# Insider Signal Agent — Recipe

> Mycroft recipe. Canonical specification for the insider-trading (SEC Form 4) signal
> pipeline. Governed by `SNICKERDOODLE.md` (P1–P8). Where this recipe and a script
> disagree, the disagreement is a logged defect (P6) — neither silently wins.

---

## Purpose & Overview

Turn public SEC Form 4 filings into a sourced **STRONG / WATCH / SKIP** decision per
company. The question: do **open-market purchases** by insiders — especially several
insiders buying the same stock within a short window — show market-adjusted signal,
and how much of insider buying is noise that should be skipped?

Most Form 4 activity is routine compensation (grants, option exercises, tax-withholding
sales) and carries no information about the insider's view. The value of this recipe is
the **honest skip rate**: say how much is filtered out and why, and show the residual
set with every number traced to its filing.

- **Domain owner:** Gomathy S. (Fellow, Humanitarians AI)
- **Release approver (G6):** Gomathy S. (self-attestation during development; external review pending).
  Decided by Gomathy S. on 2026-11-03 (`logs/RUN_LOG.md#2026-11-03`). Until an external
  reviewer is named, every attestation and report must say it is a self-attestation.
- **This is research, not financial advice.** Nothing in this pipeline places a trade.

---

## Source Inventory

| Source | Type | Layer | Notes |
|---|---|---|---|
| SEC Insider Transactions Data Sets | Bulk quarterly ZIP (tab-delimited, UTF-8) | `data/raw/` | **v1 primary.** Forms 3/4/5 incl. amendments, Jan 2006 → latest quarter (2026 Q3 as of 2026-11-03). |
| SEC EDGAR Form 4 filings (individual XML) | Per-filing documents in EDGAR Archives | `data/raw/` | v1: spot-check sample only (G2 audit) and report links. v2: near-real-time ingest. |
| Yahoo Finance via `yfinance` | Live API | `data/raw/` → `data/verified/` | Daily adjusted closes for the stock and SPY. Not authoritative — see Risks. |

Only INGEST and ENRICH touch the network (P2). SIGNALS, AGENT and REPORT read **only**
from `data/verified/`.

### SEC data options compared

| | A. Insider Transactions Data Sets (bulk) | B. Individual Form 4 filings | C. EDGAR latest-filings feed |
|---|---|---|---|
| What it is | Quarterly ZIP per quarter: data extracted by SEC from the XML part of Forms 3, 4, 5, flattened into 8 tables (SUBMISSION, REPORTINGOWNER, NONDERIV_TRANS, NONDERIV_HOLDING, DERIV_TRANS, DERIV_HOLDING, FOOTNOTES, OWNER_SIGNATURE) | One XML document per filing in EDGAR Archives, located through the quarterly/daily full-index files or the `data.sec.gov` submissions API | A rolling feed of filings as they are accepted |
| Coverage | Jan 2006 → latest completed quarter | Full history, same-day | Recent filings only |
| Freshness | Quarterly. Filings made after 5:30 pm ET on a quarter's last business day appear in the next quarter's posting | Same day | Minutes |
| Requests needed | One per quarter (~12 for a 3-year study) | At least one per filing — many thousands per quarter | Polling |
| Parsing | Already tabular, SEC-defined keys | We write and maintain an XML parser against SEC's Ownership XML technical specification | Index only; still fetch each filing |
| Caveats (SEC's own) | "as filed", may contain "redundancies, inconsistencies, and discrepancies"; SEC "cannot guarantee the accuracy"; "not a substitute for such filings" | The filing itself is the record | Not a history |

**Recommendation for v1: option A, the bulk data sets**, with a small option-B sample for
verification. Reasons:

1. **The research question is historical.** A backtest does not need same-day data, so
   the quarterly lag costs nothing in v1.
2. **Fair access is easy to respect.** About a dozen downloads versus thousands of
   per-filing requests.
3. **Fewer parser bugs.** SEC has already extracted the fields and defined the keys
   (`ACCESSION_NUMBER`, `NONDERIV_TRANS_SK`); we parse tab-delimited text, not hand-rolled XML.
4. **Provenance is cleaner (P3).** Each quarterly ZIP is a fixed artifact we can hash;
   every row still carries `ACCESSION_NUMBER`, which links back to the original filing
   for the report.
5. **The caveats are handled, not ignored.** SEC says the data sets are not a substitute
   for the filings, so the G2 audit checks a random sample of rows against their
   individual Form 4 XML (option B), and the report links every signal to the filings
   themselves, not to the data set.

Option B (with C to discover new filings) becomes the v2 ingest once the method is
validated, if the project moves to monitoring.

---

## SEC fair-access rules (INGEST must follow these)

From SEC's "Accessing EDGAR Data" page (checked 2026-11-03):

- **Rate limit:** "Current max request rate: 10 requests/second." SEC may lower it.
  This pipeline defaults to **1 request/second** and refuses any setting ≥ 10.
- **User-Agent:** declare one with contact info, in SEC's sample form
  `Sample Company Name AdminContact@<sample company domain>.com`. INGEST reads it from
  `SEC_USER_AGENT` (the same variable `verification-layer/datasources/edgar.py` uses) and
  **refuses to run** if it is unset or lacks an email address.
- **Efficient scripting:** download only what is needed; send `Accept-Encoding: gzip, deflate`;
  never re-download a quarter whose recorded SHA-256 already matches; no crawling.
- **On 403 / 429:** stop, back off, and log. Do not retry in a tight loop. Repeated refusals
  are a blocker for the human, not something to work around.

---

## Inputs & Dependencies

| Input | Required | Approval gate |
|---|---|---|
| `SEC_USER_AGENT` env var (name + contact email) | yes | INGEST refuses without it |
| Quarter range for the study | yes | **2023 Q2 – 2026 Q3** (14 quarters). Decided 2026-11-03 as 2023 Q1 – 2026 Q3; changed by Gomathy S. on 2026-11-04, before any returns were computed, because SEC's 10b5-1 flag (`AFF10B5ONE`) is blank on most 2023 Q1 filings (4,934 of 6,074 buys unknown). The 2023 Q1 download stays on disk (G1 covers it) but is not part of the study. |
| `data/raw/form345/<YYYY>q<N>_form345.zip` | yes | G1 |
| `data/verified/insider_buys.csv` | yes | G2 |
| `data/verified/enriched_buys.csv` | yes | G3 |
| `ANTHROPIC_API_KEY` | optional | enables the LLM research note; without it no notes are written (logged). AI notes are out of scope for v1 (decided 2026-12-05) |

---

## Pipeline Stages

### 1. INGEST — SEC Insider Transactions Data Sets → `data/raw/`

`ingest.py --quarters 2023q2:2026q3`

- Downloads each quarterly ZIP. The download URL is read from SEC's data-set page, **not
  assembled from a pattern**: SEC hosts recent quarters under different folders
  (`/files/datastandardsinnovation/...` for 2026 Q3, `/files/structureddata/...` for
  earlier quarters, as of 2026-11-03).
- Writes `data/raw/form345/manifest.json`: per quarter, `source_url`, `retrieved_at`,
  `sha256`, `bytes`, `http_status`, `user_agent_set`. The User-Agent value is not stored,
  because it holds a personal email.
- Appends every HTTP request to `data/raw/form345/request_log.jsonl` (timestamp, URL,
  status, elapsed) so the G1 check can prove the rate limit was respected.
- **Checkpoint/resume:** a quarter whose ZIP exists and whose hash matches the manifest is
  skipped; an interrupted download is discarded, never half-kept.
- Labor: AI executes. Human approves the quarter range and the live fetch (G1).

### 2. PARSE — Form 4 data and transaction codes → `data/raw/parsed/`

`parse.py`

- Joins SUBMISSION ⋈ REPORTINGOWNER ⋈ NONDERIV_TRANS on `ACCESSION_NUMBER`.
- Keeps `DOCUMENT_TYPE` in {`4`, `4/A`}; Forms 3 and 5 are out of scope for v1.
- Classifies every transaction row by `TRANS_CODE`, using SEC's Trans Code List:

| Code | SEC meaning | Treatment |
|---|---|---|
| **P** | Open market or private purchase of non-derivative or derivative security | **Candidate buy** (see filter below) |
| S | Open market or private sale | excluded (sales are out of scope for v1) |
| A | Grant, award or other acquisition pursuant to Rule 16b-3(d) | excluded — compensation |
| M | Exercise or conversion of derivative security exempted pursuant to Rule 16b-3 | excluded — option exercise |
| X | Exercise of in-the-money or at-the-money derivative security | excluded — option exercise |
| O | Exercise of out-of-the-money derivative security | excluded — option exercise |
| F | Payment of exercise price or tax liability by delivering or withholding securities | excluded — tax withholding |
| C, D, E, G, H, I, J, L, U, W, Z | conversion, disposition to issuer, expirations, gift, discretionary 16b-3(f), other, small acquisition, tender, will/descent, voting trust | excluded |

- **A row counts as a buy only if all hold:** `TRANS_CODE = 'P'`; `TRANS_ACQUIRED_DISP_CD = 'A'`;
  it is in **NONDERIV_TRANS** (Table I — derivative purchases are excluded in v1);
  `TRANS_SHARES > 0`; `TRANS_PRICEPERSHARE > 0`; `EQUITY_SWAP_INVOLVED` is not true; and
  `TRANS_DATE` is not after `FILING_DATE` (otherwise excluded as `trans_date_after_filing`,
  decided by Gomathy S. on 2026-11-04: a trade dated after its own filing is a filing error, and
  11 such buys halted G2 on the full period).
- Code P covers **private** as well as open-market purchases, and the code alone cannot
  separate them. **Private-purchase rule (decided by Gomathy S., 2026-11-04, registered in
  `PRE_REGISTRATION.md` Rule 1):** the flag is the footnote rule PARSE implements
  (`private_purchase_flag`, plus `espp_or_drip_flag` for employee stock purchase plans and
  dividend reinvestment); no price-vs-market test is used. Flagged buys **stay in
  `data/verified/insider_buys.csv` with their flags but are excluded from cluster detection
  and scoring.** Reason: these purchases are set by an offering or a plan rather than chosen
  by the insider in the market, so they say little about the insider's view, while keeping
  them in the verified file keeps the record complete and auditable.
- **10b5-1 plans:** SEC added `AFF10B5ONE` to SUBMISSION for 2023+ data. Pre-planned
  purchases are less informative; they are kept, flagged, **may join clusters, but a cluster
  containing one cannot score STRONG** (`PRE_REGISTRATION.md` Rule 1). How `unknown` is
  treated for STRONG is not yet registered.
  Confirmed in the 2026 Q3 file (2026-11-03): the column exists, with mixed values
  `1`/`true` (plan), `0`/`false` (no plan) and blank. PARSE normalizes these to
  true / false / unknown. Unknown is reported in the audit and is not treated as "no plan".
- Every excluded row is counted by reason in the parse audit. Nothing is dropped silently.
  Each excluded row gets one reason: the first check it fails, in the order code → acquired →
  shares → price → equity swap → trade date after filing.
- **Implemented (2026-11-03, `parse.py` at `86c002c`):** PARSE flags qualifying buys, without
  excluding them, using footnotes attached to the transaction's own fields (not the holdings
  columns): `private_purchase_flag` for offering / private-placement / issuer wording, and
  `espp_or_drip_flag` for employee stock purchase plan or dividend reinvestment. These
  patterns are the registered flag definitions; changing one is a pre-registration amendment.

### 3. GIGO — conformance checks, raw → verified promotion

`conformance.py` → `data/verified/insider_buys.csv` + `data/verified/conformance-audit.md`

Checks that **halt** the run (verification stack, layer 1):

| Check | Pass condition |
|---|---|
| Required columns | every field named in `DATA_CONTRACT.md` is present in each table |
| Keys | `ACCESSION_NUMBER` non-null; (`ACCESSION_NUMBER`, `NONDERIV_TRANS_SK`) unique |
| Dates | `FILING_DATE`, `TRANS_DATE` parse as `DD-MON-YYYY`; `TRANS_DATE` ≤ `FILING_DATE` |
| Codes | `TRANS_CODE` is in SEC's list; `TRANS_ACQUIRED_DISP_CD` ∈ {A, D} |
| Buys file purity | every row of `insider_buys.csv` meets the PARSE buy filter |
| Identity | `ISSUERCIK` and `RPTOWNERCIK` non-null (entity = CIK, never a name — see `DATA_CONTRACT.md` at repo root) |
| Hash | the ZIP's SHA-256 matches `manifest.json` |

Findings that are **reported, not halted on** (layer 2, the audit): rows excluded by
reason and code; amendments found and how they were resolved; blank or `NONE` trading
symbols; late filings (`TRANS_TIMELINESS = 'L'`); `TRANS_DATE` → `FILING_DATE` lag
distribution; joint filings (one accession, several reporting owners).

**Spot-check against the filings:** the audit samples **N = 25** rows (decided by Gomathy S.,
2026-11-04; enough to surface a systematic mismatch between the data set and the filings for
25 requests at 1/s) at random, fetches their individual Form 4 XML (within fair-access limits) and records
per row whether code, shares, price and date match. Mismatches are listed in the audit
for the human. They do not silently correct the data.

**Promotion rule:** `data/verified/insider_buys.csv` is written **only** when every halting
check passes (exit 0). On failure, nothing in `data/verified/` changes.

**Implemented (2026-11-04, `conformance.py`):**
- Date and code checks apply to the rows being promoted. Problems in other Form 4 rows (2026 Q3:
  2 sales/other rows dated after their filing, 4 blank codes) never enter `data/verified/` and are
  reported in the audit instead. `AFF10B5ONE` is a required column, since the study period is 2023+.
- Buy-filter purity re-derives the buys from the raw tables with its own filter (not
  `parse.classify`) and requires the result to equal the buys file exactly.
- Spot-check sample: seed derived from the source ZIP hashes (reproducible, not hand-picked).
  Each filing is fetched as `<accession>.txt` from `/Archives/edgar/data/<ISSUERCIK>/…`, then
  the owner's CIK path on a 404; cached in `data/raw/filings/`. In 2026 Q3 all 25 resolved on
  the issuer path, which is early evidence for the REPORT `[verify]` below (G5 still checks it).
- Mismatches are classed as **rounding only** (the data set rounds shares and price to 2
  decimals) or **other**.
- Outputs are written to a staging folder and then moved into `data/verified/`; a failure
  writes its audit to `data/raw/conformance/` instead.

**Amendments (4/A):** `DATE_OF_ORIG_SUB` links an amendment to its original. The verified
file keeps the original row and records the amendment as a separate dated event, so a
backtest can use only what was public on a given date (see Look-ahead Rule).
Matching a 4/A to its original accession is fixed by `PRE_REGISTRATION.md` (TODO 3, closed
2026-11-05): **Rule 2**: a 4/A buy that repeats a buy in its original (same owner, trade date,
shares, price) counts once, at the original's filing date; **Rule 2a**: with several candidate
originals, link only if exactly one holds an identical buy, else `multiple`, its own event;
**Rule 2b**: a 4/A whose original is not found in the study period, or that has no
`DATE_OF_ORIG_SUB`, is its own event at its own filing date (`none_in_study` /
`no_date_of_orig_sub`). Implemented in `conformance.py` (`match_amendments`), across every
quarter of the run.

### 4. ENRICH — prices and market-adjusted returns → `data/verified/enriched_buys.csv`

`enrich.py`

- **Event date** = `FILING_DATE`, the first day the market could know (not `TRANS_DATE`).
- **Entry** = adjusted close on the **first trading day after** `FILING_DATE`. The data
  set gives the filing date but not the acceptance time, so a filing accepted after the
  close could not have been traded the same day. Entering the next day avoids that.
- **Exit** = adjusted close N trading days after entry: **primary N = 21 trading days, one
  secondary window of 63** (decided by Gomathy S., 2026-11-09, `PRE_REGISTRATION.md` Rule 7,
  before any prices were fetched). Reason: about one month and one quarter of trading, with only
  one secondary window, declared in advance, to limit multiple comparisons.
- `stock_return = exit / entry − 1`; `spy_return` over the **identical** window;
  `abnormal_return = stock_return − spy_return`.
- Missing prices (delisted, renamed, foreign, bad symbol) are recorded with a reason
  (`price_status`). They are not dropped and not filled in.
- Gate G3 checks price coverage: **minimum 80% of in-scope buys priced** (decided by Gomathy S.,
  2026-11-09, `PRE_REGISTRATION.md` Rule 8; denominator changed to in-scope buys on 2026-11-13 by
  Rule 10, logged under Amendments). Reason: below that, missing prices (often delistings)
  could bias the results more than the signal being measured. Every report shows both coverage
  figures: over in-scope buys and over all buys.
- **Instrument type (`PRE_REGISTRATION.md` Rule 10, decided by Gomathy S. 2026-11-13):**
  `share_types.py` classifies each `SECURITY_TITLE`. In scope: common stock, ordinary shares,
  shares of beneficial interest, LP common units, depositary / ADR shares for common or ordinary
  shares, and named share equivalents (subordinate voting, registered, titles ending in STOCK).
  Everything else (preferred, debt, warrants, rights, options, convertibles, foreign-exchange
  listings, unclassifiable titles) is out: it keeps its row with `rule10_scope` /
  `rule10_reason` and is excluded from clustering, scoring and coverage. Reason: the study
  measures buys of common-equivalent shares, decided by instrument type, not by coverage.
- **Reporting periods (`PRE_REGISTRATION.md` Rule 11, 2026-11-13):** results for 2023 Q2 –
  2024 Q2 (in-scope coverage below 80%) are reported separately from 2024 Q3 – 2026 Q3, and combined.

**Implemented (2026-11-09, `enrich.py`):**
- A trading day is a day with a SPY bar. Entry is the first SPY day strictly after `FILING_DATE`;
  exits are exactly 21 and 63 SPY days later. A stock with no bar on the entry or exit day is
  not priced for it (`no_bar_on_entry_date`, `no_bar_on_exit_date`); nothing is carried forward.
- One row per verified buy in `enriched_buys.csv`; each window has its own columns and
  `window_status_<N>d` (`closed`, `not_yet_closed`, …). Every `price_status` value is listed in
  the `enrich.py` docstring.
- Symbols are used as filed, normalized only mechanically (spaces trimmed, upper case,
  `BRK.B` → `BRK-B`). Placeholders (`NONE`, `N/A`, `NA`, …), several symbols in one field, and
  other shapes (`NASDAQ:DHC`, `AXIA3`) are reported, not mapped. The symbol is not checked
  against the issuer CIK; the audit counts symbols filed by more than one issuer.
- Prices are cached in `data/raw/prices/` (re-runs make no requests); requests go in batches of
  40 with threads off and a 3 s pause; a refusal backs off 60 s and retries once, then halts (exit 3).
- **Ticker sanity check (`PRE_REGISTRATION.md` Rule 9, decided by Gomathy S. 2026-11-09):** the
  filed price must be within 25% of the stock's unadjusted close on `TRANS_DATE` (or the last bar
  before it), splits undone using Yahoo's split history; otherwise `price_mismatch_vs_filing`, with
  no prices or returns. Reason: a large gap between what the insider paid and the market price
  usually means the filed symbol points at a different security, so its returns would not be the
  insider's. Split histories are fetched only for symbols with a priced buy.
- Halting checks: input hash (G2), SPY present, cache consistent, every status present, look-ahead
  (entry, exit and returns recomputed), Rule 9 recomputed, coverage ≥ 80%. The audit reports no
  return statistics.

### 5. SIGNALS — insider cluster buys → `data/verified/clusters.json`

`signals.py`

Clusters, scores and labels are fixed by **`PRE_REGISTRATION.md` Rule 13** (registered by
Gomathy S., 2026-12-05, before any cluster, score or return was computed); the backtest by
**Rule 14**. Where this summary and the registered text differ, the registered text governs.

- **Cluster:** ≥ 2 **distinct** insiders at the same company (`ISSUERCIK`) whose eligible buys
  have `FILING_DATE`s within a **30-day** window anchored on the first member's filing (inclusive
  at d₀ + 30; if no cluster forms, the next filing becomes the anchor). Filings whose owner-CIK
  sets overlap count as one insider.
- **Signal date** = the `FILING_DATE` of the filing that completes the cluster (the day it
  became knowable). Returns for scoring validation start from this date, using ENRICH's
  entry rule. The label is fixed at the signal date; later members are recorded but change nothing.
- **Joint filings:** all reporting owners on one filing count as **one insider**, so a joint
  filing cannot form a cluster by itself (decided by Gomathy S., 2026-11-04,
  `PRE_REGISTRATION.md` Rule 5). Reason: the owners of a joint filing (e.g. a fund and its
  managing members) report one decision, and counting them separately would let one decision
  look like agreement among insiders.
- **Other cluster inputs** (`PRE_REGISTRATION.md`, 2026-11-04): buys with more than 30 calendar
  days between trade and filing (Rule 3) and buys priced below $1.00 (Rule 4) are excluded from
  clustering and scoring; flagged buys are excluded (Rule 1); repeated 4/A buys count once
  (Rule 2); buys at fund or `unknown` issuers are excluded (Rule 12). All of them stay in
  `data/verified/`.
- **Role weight** (Rule 13; a model of judgment, labeled as such): CEO 3 · CFO 3 · director 2 ·
  other officer 1.5 · 10% owner 1 · other 0.5; highest role wins. CEO and CFO are matched by title
  words (CEO / CHIEF EXECUTIVE / PRINCIPAL EXECUTIVE OFFICER; CFO / CHIEF FINANCIAL / PRINCIPAL
  FINANCIAL OFFICER, co- and interim included, even without the officer flag; titles with FORMER
  excluded); other roles come from `RPTOWNER_RELATIONSHIP`. Reason (TODO 7, Gomathy S.,
  2026-12-05): CEOs and CFOs see the most company information, directors somewhat less, and 10%
  owners may buy for investment reasons, so the weights fall in that order; titles are free text,
  so CEO and CFO are matched by title words.
- **Size factor** (Rule 13; purchase value = shares × price, summed per insider up to the signal
  date): under $25K → 0 · $25K to under $100K → 1 · $100K to under $1M → 2 · $1M and over → 3; no
  size relative to holdings. Reason (TODO 8, Gomathy S., 2026-12-05): small token purchases show
  little conviction, so buys under $25K score zero and larger buys score higher in steps; size
  relative to holdings is left out to keep the measure simple and robust.
- **Score** = Σ over distinct insiders up to the signal date of (role weight × size factor).
- **T_strong** (Rule 13) = the nearest-rank 90th percentile of the signal-date scores of all
  clusters in the full study period, computed from scores only. Limitation, stated with every
  result: the threshold uses scores from the whole period. Reason (TODO 9, Gomathy S.,
  2026-12-05): the 90th percentile ties STRONG to the data instead of an arbitrary number, and it
  is computed from scores only, never returns, so it can't be tuned to the outcome.
- **Labels** (Rule 13):
  - **STRONG**: score ≥ T_strong **and** score > 0 **and** (≥ 3 insiders **or** ≥ 2 including
    a CEO or CFO) **and** no member with a 10b5-1 plan or unknown plan status (Rules 1, 6).
  - **WATCH**: a cluster that does not meet STRONG.
  - **SKIP**: every eligible buy not in a cluster.
- G4 checks that the values in code match `PRE_REGISTRATION.md`.
- Outputs the counts at every step: qualifying buys → clusters → STRONG / WATCH / SKIP, and
  the **skip rate** (SKIP ÷ qualifying buys).

### 6. AGENT — LangGraph pipeline with gates → `logs/run_*.json`

`langgraph_pipeline.py`

```
conformance_gate ──(fail)──→ END                      never analyze unverified data
      │
      ↓
cluster_node ──→ score_node ──(0 STRONG and 0 WATCH)──→ review_packet
                     │
                     ↓
              research_node (LLM, optional) ──→ review_packet
                                                     │
                                                     ↓
                                      attestation_gate (human; LangGraph interrupt)
                                        │                         │
                                  (attested)                (not attested)
                                        ↓                         ↓
                                  report_node                 END — nothing reported
```

- Shared typed state with an **append-only run-log reducer**. Each node appends what it
  read, what it wrote, and its counts.
- `research_node` writes at most one short note per STRONG/WATCH signal. Every note is
  labeled **"model judgment"** (P8), may cite only fields present in state, and may not
  introduce a number.
- `attestation_gate` pauses the graph with a LangGraph interrupt and waits for a named
  human. Resuming requires an attestation record at
  `logs/attestations/insider-signal-agent-<run_id>.md` in the SNICKERDOODLE format (Tested
  table, Did not test, Broke during testing). The gate checks that the file exists and
  names the run id. It does not judge the content; the human does.
- **No signal is reported before attestation.** Until then the only human-facing output is
  the review packet, marked `NOT ATTESTED — NOT A REPORT`.
- **Checkpointer** (TODO 10, closed 2026-12-05): in-memory (`InMemorySaver`) for tests, SQLite
  (`langgraph-checkpoint-sqlite`, `logs/checkpoints/agent.sqlite`, gitignored) for real runs. Reason
  (confirmed by Gomathy S., 2026-12-05): an in-memory checkpointer keeps tests fast and
  leaves nothing on disk, while SQLite keeps a paused run's exact state in a local file, so the
  attestation gate can be resumed later from a new process.

**Implemented (2026-12-05, `langgraph_pipeline.py`, LangGraph 1.2.8):**
- `conformance_gate` re-checks, without reading any return: G2 (`insider_buys.csv` hash = the
  G2-cleared hash = `conformance_summary.json`; promoted, no failed check), G3 (`enriched_buys.csv`
  likewise; `enrich.py --check` is not re-run because it recomputes returns), Rule 12
  (`fund_lookup.csv` hash), G4 (`signals.check_prereg`; `clusters.json` hash = the G4-cleared hash;
  its recorded inputs and `signals.py` hash match; no return-like key). Any failure ends the run.
- `cluster_node` and `score_node` are one node, `cluster_score`: clusters and labels come from
  `clusters.json` (SIGNALS, Rule 13); the node copies listed fields only.
- `research_node` drops any note with a digit and prefixes "Model judgment:". With no model
  available it writes no notes (logged). The earlier mismatch with Stop Conditions (rule-based
  notes) was resolved 2026-12-05 by the owner: no notes without a model; AI notes are out of
  scope for v1.
- The review packet and the report list clusters, labels, members and filing links; no returns.
- `attestation_gate` also checks the record's form: run id named, self-attestation stated,
  Recipe and By lines, a Ran / Saw / Expected table with rows, a non-empty Did not test.
  `report_node` re-checks the record before writing.

### 7. REPORT — sourced report → `reports/signal_report_<run_id>.md`

`report_node` (inside the pipeline) and `server.py` (MCP tools, week 9).

Required sections:
1. **Run header** — run id, recipe version, quarters, data-set hashes, attestation path.
2. **Funnel** — Form 4 rows → code P → qualifying buys → clusters → STRONG / WATCH /
   SKIP, with the skip rate and every exclusion reason with counts.
3. **Signals table** — company, ticker, signal date, insiders (name, role), purchase
   value, score, label, abnormal return (if the window has closed), and **filing links**.
4. **Per-signal sources** — every filing in the cluster as
   `https://www.sec.gov/Archives/edgar/data/<ISSUERCIK>/<ACCESSION_NUMBER without dashes>/`.
   [verify] the issuer-CIK path resolves for Form 4 filings on a sample at G5.
5. **Model notes** — research notes, labeled as model judgment.
6. **Limits** — what this run did not test (copied from the attestation).

Every number traces report → run log → script → recipe → filing (P3).

---

## Look-ahead Rule

**Use only information that was public on the filing date.** Concretely:

- The event date is `FILING_DATE`, never `TRANS_DATE` (insiders have up to two business
  days to file, and late filers longer).
- Trading starts the first trading day **after** `FILING_DATE`.
- A cluster on date *d* includes only filings with `FILING_DATE` ≤ *d*.
- An amendment (4/A) affects signals only from its own `FILING_DATE` onward. It never
  rewrites a past signal in the backtest.
- Role, title, ticker and company identity are taken **as filed**, not from today's data.
- Thresholds, windows and weights are fixed in `PRE_REGISTRATION.md` before outcomes are
  computed. Changing them after seeing results voids the backtest, and the change is logged.
- The universe includes companies that were later delisted. Missing prices are reported as
  missing, so survivorship shows up in the coverage numbers instead of being hidden.

---

## Risks

- Survivorship risk: 8,808 buys have no price data (8,832 before the 2026-11-20 retry), concentrated in older quarters. They likely include delisted companies, plus some listed securities Yahoo did not return. Missing delisted stocks can bias results upward. Must be reported with the backtest.
  (Added by Gomathy S., 2026-11-12; updated 2026-11-20 after the one-time retry of `no_data`
  symbols, which recovered 4 symbols / 24 buys. Original 2026-11-12 counts by quarter: 1,800 of
  7,964 in 2023 Q2, falling to 64 of 5,115 in 2026 Q3, source `enriched_buys.csv` `fa146273…5bde`;
  current file `bd5fdf25…aaafd`.)
- Known limitation: 32 symbols are used by more than one issuer (729 buys); Rule 9 catches large price gaps but not all reuse.
  (Added by Gomathy S., 2026-11-20. Counted as `symbol_used` values with more than one `issuer_cik` in `data/verified/enriched_buys.csv` SHA-256 `7868d1b3…0c04e`; symbols are never mapped or renamed.)

---

## Phase Gates

Lifecycle: `DRAFT → SPECIFIED → RUNNABLE-SAMPLE → RUNNABLE-LIVE → VERIFIED`

| Gate | What it checks | Test command | Cleared by |
|---|---|---|---|
| **G1 Ingest** | every requested quarter's ZIP present; SHA-256 recorded in `manifest.json` with source URL, time, User-Agent; `request_log.jsonl` shows ≤ the configured rate and no unhandled 403/429 | `python ingest.py --verify` | Gomathy S. — [TO] technical owner; approves the quarter range and the live fetch |
| **G2 Parse + conformance** | all halting checks in GIGO pass; `conformance-audit.md` written, including exclusion counts and the filing spot-check; only then raw → verified | `python parse.py && python conformance.py` (exit 0) | Gomathy S. — [TO]; reads the audit before promotion |
| **G3 Enrich** | price coverage over in-scope buys (Rule 10) ≥ the defined minimum, with coverage over all buys reported; every unpriced buy has a `price_status` reason; windows use the look-ahead rule | `python enrich.py --check` | Gomathy S. — [PF] proof of fitness |
| **G4 Signals** | cluster and label counts plus the skip rate logged; thresholds in code match `PRE_REGISTRATION.md` | `python signals.py --check-prereg` | Gomathy S. with reviewer — [IJ] interpretive judgment |
| **G5 Agent / review packet** | graph completes to the attestation gate; every signal has ≥ 2 filing links; a seeded random sample of 25 filing links resolves on sec.gov (AI notes out of scope for v1, decided 2026-12-05) | `python langgraph_pipeline.py --no-llm`, then `python link_check.py` on the review packet | Gomathy S. — [EI] external interface |
| **G6 Attestation** | attestation record exists in SNICKERDOODLE format for this run and recipe version; only then is the report written | human review of the review packet → `logs/attestations/insider-signal-agent-<run_id>.md` | named reviewer (see Release approver above) — [PA] policy/approval |

Capacity labels (as in `congressional-signals`): [TO] technical owner · [PF] proof of
fitness · [PA] policy/approval · [IJ] interpretive judgment · [EI] external interface.

Every gate decision is logged in `logs/RUN_LOG.md` with who, what and when (P4).

---

## Output Contract (P5 — two customers, twice)

| Customer | Artifact | Location |
|---|---|---|
| Agent / audit | full run state, provenance, run log | `logs/run_<run_id>.json` |
| Human / reviewer | review packet (pre-attestation) | `reports/review_packet_<run_id>.md` |
| Human / reader | attested signal report | `reports/signal_report_<run_id>.md` |

---

## Stop Conditions

- `SEC_USER_AGENT` unset or without an email → HALT before any request.
- Configured request rate ≥ 10/s → HALT (config error).
- Repeated 403/429 from SEC → HALT, log, hand to the human.
- Any G2 halting check fails → HALT; `data/verified/` unchanged.
- Price coverage below the G3 minimum → HALT at G3, flag a data-quality issue.
- Thresholds in code ≠ `PRE_REGISTRATION.md` → HALT at G4.
- No attestation at G6 → no report; the review packet stays a draft.
- No model available (`--no-llm` or `ANTHROPIC_API_KEY` missing) → no research notes, logged (not a halt).
- Any signal reported without a logged attestation → contract violation (P4/P8).

---

## Tests

`tests/` follows `verification-layer/tests/`: stdlib `unittest` only, no network and no
live model, small trimmed fixtures in `tests/fixtures/`, and a module docstring per test
file stating what the file pins down. Planned coverage: buy filter per transaction code,
date parsing, amendment handling, look-ahead (a 4/A filed later cannot change an earlier
signal), cluster windows at the 30-day boundary, joint filings, scoring against the
pre-registration file, rate-limit and User-Agent refusal, and the attestation gate
refusing to report without a record.

Run: `cd insider-signals && python -m unittest discover -s tests`

---

## CLI Reference (planned — scripts not yet written)

```bash
export SEC_USER_AGENT="Gomathy S. <contact email>"
python ingest.py --quarters 2023q2:2026q3     # INGEST     (G1: --verify)
python parse.py                               # PARSE
python conformance.py                         # GIGO       (G2)
python enrich.py                              # ENRICH     (G3: --check)
python fund_lookup.py                         # fund issuers (Rule 12; --finalize-only rebuilds offline)
python signals.py                             # SIGNALS    (G4: --check-prereg)
python langgraph_pipeline.py --no-llm         # AGENT      (G5) → review packet
# human writes logs/attestations/... → resume   (G6) → report
```

---

## [TODO]

Open items (counted in `todos_open`): none.

Closed 2026-12-05 (`langgraph_pipeline.py`, logged in `logs/RUN_LOG.md`; reason confirmed by
Gomathy S., 2026-12-05):

- ~~10. [TODO: DEV] LangGraph checkpointer for the attestation interrupt~~ → in-memory for tests,
  SQLite for real runs (AGENT stage above).

Closed 2026-11-03 (decisions by Gomathy S., logged in `logs/RUN_LOG.md`):

- ~~[TODO: APPROVE] Named reviewer who clears G6~~ → Gomathy S. (self-attestation during development; external review pending).
- ~~[TODO: DEFINE] Study period~~ → 2023 Q1 – 2026 Q3, so the 10b5-1 flag is available for every quarter.
  **Revised 2026-11-04 → 2023 Q2 – 2026 Q3**: the flag turned out to be blank on most 2023 Q1 filings.

Closed 2026-11-04 (decisions by Gomathy S., logged in `logs/RUN_LOG.md`):

- ~~1. [TODO: DEFINE] Private-purchase flag rule, and whether flagged rows are excluded~~ →
  footnote flags as implemented; flagged buys kept in verified, excluded from clustering and
  scoring (`PRE_REGISTRATION.md` Rule 1).
- ~~2. [TODO: DEFINE] Spot-check sample size N~~ → 25.
- ~~6. [TODO: DEFINE] Joint-filing rule for clusters~~ → one filing counts as one insider
  (`PRE_REGISTRATION.md` Rule 5).

Closed 2026-11-05 (decision by Gomathy S., logged in `logs/RUN_LOG.md`):

- ~~3. [TODO: DEV] 4/A → original accession matching rule~~ → `PRE_REGISTRATION.md` Rules 2,
  2a and 2b; implemented in `conformance.py` (`match_amendments`).

Closed 2026-11-09 (decision by Gomathy S., logged in `logs/RUN_LOG.md`):

- ~~4. [TODO: DEFINE] Return window N (primary) and at most one secondary window~~ → 21 trading
  days primary, 63 secondary (`PRE_REGISTRATION.md` Rule 7).
- ~~5. [TODO: DEFINE] Minimum price coverage for G3~~ → 80% of verified buys
  (`PRE_REGISTRATION.md` Rule 8).

Closed 2026-12-05 (decisions by Gomathy S., logged in `logs/RUN_LOG.md`; values and reasons in
SIGNALS above):

- ~~7. [TODO: DEFINE] Role weights and title → role mapping~~ → `PRE_REGISTRATION.md` Rule 13.
- ~~8. [TODO: DEFINE] Size buckets and whether relative size is used~~ → Rule 13; relative size not used.
- ~~9. [TODO: DEFINE] T_strong~~ → Rule 13: nearest-rank 90th percentile of all clusters' scores.

**Fund issuers** (raised by Gomathy S. on 2026-11-04): **implemented 2026-12-05** in
`fund_lookup.py`. For every issuer of an in-scope eligible buy it asks EDGAR's submissions API
which fund-type forms the issuer has filed and marks it a fund if any criterion holds: (a) a
fund-type name, (b) an N-CSR, N-CSRS, N-CEN or N-PORT filed since the study began, (c) an N-54A
(BDC election) in force during the study period, (d) Schedule 12 (issuers named with a cited SEC
filing). A failed lookup is `unknown`, never "not a fund". Output: `data/verified/fund_lookup.csv`
(one row per issuer; 508 funds of 4,005, 0 unknown, `logs/RUN_LOG.md#2026-12-05`). Fund and
`unknown` issuers' buys are excluded from clustering, scoring and the backtest by
`PRE_REGISTRATION.md` Rule 12 (registered 2026-12-05).

Also open, but not counted as recipe TODOs: complete `PRE_REGISTRATION.md` (created
2026-11-04 with Rules 1–6 and 2a; Rule 2b added 2026-11-05; Rules 7–9 added 2026-11-09; Rules 10–11 2026-11-13; Rules 12–14 2026-12-05) before week 8;
DEV for each script listed in the CLI reference.
