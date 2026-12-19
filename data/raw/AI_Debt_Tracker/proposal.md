# AI Debt Tracker — proposal

*Written at launch (week 10, December 2026) from the design ([`DESIGN.md`](DESIGN.md)) and the measured results. The
design is the full specification; this is the short case for the project and the honest statement of what it shows.*

## The problem

Building AI means data centres, chips and power, which cost hundreds of billions of dollars, and a growing share is
paid for with borrowed money. The big cloud companies sell record amounts of bonds, and the smaller "neocloud"
companies borrow against their data centres and chip contracts. Borrowing changes the risk. A company that pays for
AI from cash can slow down, but a company that borrows **must** pay interest and repay or refinance each bond when it
falls due.

So an investor wants to know, at any moment, how much each AI company owes, at what interest rate, and how much
falls due in the next year or two. The official answer comes only every three months, in the debt note of the
quarterly report. In between, new bonds, early repayments, buy-backs and new loans are each announced separately,
in different kinds of SEC filings, and a bond that simply reaches its due date is not announced at all. Today that
picture is pieced together by hand or bought from a data vendor.

Mycroft has about 99 recipes covering news, sentiment, talent, patents, funding, filings and portfolios. **None
tracks debt.**

## What this project builds

A local, free multi-agent system that reads the debt-related SEC filings of a frozen AI universe of 25 companies as
they appear, keeps a ledger of every bond and loan, and publishes debt signals for Mycroft:

- total debt;
- net new borrowing;
- the maturity wall (what falls due in the next 12 and 24 months);
- average coupon;
- debt due against cash;
- a sector-wide AI debt index.

Every number traces to a cited sentence or table cell in a filing. The model points at the text; code reads the
number.

The answer key is published later. Each company's next quarterly or annual report tags its debt in machine-readable
form (XBRL, collected monthly in the SEC's Financial Statement and Notes data). The agent only ever sees filings
accepted **before** that report, so every ledger can be graded by code against the official answer.

## Scope, and the honest version of it

**Supported:** arithmetic on disclosed facts.

- bonds and loans by principal, coupon, maturity and currency, as of a quarter end;
- changes announced in 8-Ks, prospectus supplements and term sheets, applied in date order;
- signals computed by code from the closing ledger, under a versioned contract (`contracts/signals_1.0.schema.json`).

**Not supported** (DESIGN.md §15):

- bond prices, yields and ratings (no free, redistributable source);
- off-balance-sheet financing as a graded number;
- foreign filers that report twice a year;
- trading advice.

Two contract fields are published as null with the reason:

- *debt vs capital spending*, because capital spending is not read;
- *the unannounced share*, because it needs the next report, which only the grader sees.

Securitisation and vehicle-financing notes (Hertz) are out of scope by decision, but v2 still takes them from annual
reports (P75, for v3).

## Prior art, stated up front

Commercial bond databases already track issuance and outstanding debt by hand and from feeds, and the SEC's XBRL data
already holds each report's tagged debt. This project does not compete with either on coverage. What it adds:

1. the **between-reports** picture, rebuilt from announcements alone;
2. a **measured** accuracy against the next official report, with baselines and confidence intervals;
3. a read-only MCP server so other Mycroft agents can ask for the numbers with their provenance.

The evaluation shape (frozen splits, point-in-time cut-off, a grader the agent cannot reach) follows the Private AI
Valuation Agent in this repository.

## What was actually measured

All numbers come from the harness. The tables are in [`docs/test_results.md`](docs/test_results.md) (week 8),
[`docs/v2_test.md`](docs/v2_test.md) (week 9) and [`docs/live.md`](docs/live.md) (week 10), and are summarised in
[`docs/findings.md`](docs/findings.md).

| | L1 bond recall on the test split (400 episodes, 329 graded at L1) |
|---|---|
| B0, carry last quarter forward | 91.6% |
| B1, a regex reader applied naively | 95.7% |
| v1 (week 7, frozen) | 73.8% |
| **v2** (week 9, frozen; fixes made on dev only) | **79.1%** (75.0–83.1) |

- **On the AI-25**, v2 is level with carry-forward: 92.7%, v2 − B0 +3.6 points (−0.6 to +8.3).
- **On the 75 non-AI companies** of the generalisation set, it is well below: v2 − B0 −16.3 points.
- **The loss is in reading the opening report**, not in tracking changes. Started from the report's tagged facts
  (oracle start, A4), v1 reaches 95.7%. With an agent start, v1 catches 157 of 274 new bonds, against 0 for B0.

**The live replay** on the Q3 2026 reports, the only quarter nobody had seen, tells the same story a quarter later
([`docs/live.md`](docs/live.md)):

| | Graded | v2 L1 recall | v2 − B0, paired |
|---|---|---|---|
| All companies | 91 of 99 | 81.4% | −13.1 points (−21.8 to −5.6) |
| AI-25 | 9 per-bond episodes | 99.0% | +9.3 points (+0.0 to +20.3) |

## Method, in one paragraph

An episode is one company and one quarter.

- **Start:** the agent reads the previous report's debt table into an opening ledger.
- **Window:** it lists every filing from 30 days before that report's period end up to the moment the next report
  was accepted, triages them (rules, then `qwen3:4b` for the doubtful) and reads each relevant filing in parallel.
  The model points at passages and code parses the amounts, rates and dates.
- **Ledger:** a code engine applies the events in date order and retires bonds that fall due; code self-checks
  raise questions, and investigators look for the missing document (at most two rounds).
- **Grading:** a grader that is never connected to the agent compares the closing ledger with the next report's
  tagged debt, at L1 (per bond), L2 (per offering) or L3 (totals), depending on how the company tags its debt.

The splits are by time:

| Split | Quarters | Universe | Episodes |
|---|---|---|---|
| Dev | Sep 2024 – Jun 2025 | AI-25 | 95 |
| Test | Sep 2025 – Jun 2026 | AI-25 + 75 non-AI companies | 400 |
| Live | from Sep 2026 | AI-25 | as reports arrive |

Test was run once for v1 and once for v2.

## Why the design is shaped the way it is

- **The model never types a number.** A 4-billion-parameter model on a laptop misreads "$1.25 billion" often enough
  to matter. Pointing at a span and parsing it in code removes invented figures and keeps the output short.
- **Point-in-time is enforced by a server, not by care.** `edgar_pit` refuses anything accepted at or after the
  cut-off, and every refusal is logged.
- **The grader is in its own package.** Nothing outside `eval/` may import it; a test enforces this.
- **Two baselines, not one.** Carry-forward (B0) is the floor; the regex reader (B1) shows how much a simple reader
  gets. v2 not beating B1 is a finding, not a footnote.
- **Gates are human.** Every weekly gate was cleared by Om Mali and logged (`manifests/week*_gate.json`,
  `logs/RUN_LOG.md`). Nothing enters `data/verified/` without that gate.

## Cost

$0 in services:

- the SEC data is free and needs only a declared name and email in the `User-Agent`;
- the models run locally (`qwen3:4b` through Ollama on an 8 GB laptop GPU).

Run times:

| Run | Episodes | Wall time |
|---|---|---|
| v1 on the test split | 400 | 276 minutes |
| v2 on the test split, reusing v1's unchanged readings | 400 | 30.6 minutes |

The local data folder holds the SEC's notes data (about 4 GB of monthly zips), its debt subset and the filing cache.
