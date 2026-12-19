# Findings

*What ten weeks of building and measuring the AI Debt Tracker showed. Written at launch (week 10, 18 December 2026)
from the generated reports. Every number below is copied from one of them, and the report is named beside it:*

- [`test_results.md`](test_results.md): week 8, v1 and the baselines and ablations on the test split;
- [`v2_dev.md`](v2_dev.md) and [`v2_test.md`](v2_test.md): week 9;
- [`live.md`](live.md): week 10, the Q3 2026 replay and the daily runs;
- [`handcheck.md`](handcheck.md): the grader against printed debt tables.

*Model judgments are labelled. The readings of individual filings in this page are human judgments made by Om Mali,
or Claude's, where said.*

## The guards, and what they cost

Every result here was produced under the same rules:

- the agent could not see anything accepted at or after the next report (`edgar_pit`);
- the grader was a separate package the agent never imports;
- the test split was opened once per version (v1 in week 8, v2 in week 9);
- the Q3 2026 reports were read by nobody before the replay.

The cost is that the numbers are lower than a tuned system's would be, and some of them are not flattering.

## 1. The headline: tracking changes works; reading the starting report is the weak step

L1 bond recall on the 400 test episodes (329 graded per bond):

| | Recall | New bonds caught | Source |
|---|---|---|---|
| B0, carry last quarter forward | 91.6% | 0 of 274 | `test_results.md` |
| B1, regex reader applied naively | 95.7% | 140 of 274 | `test_results.md` |
| v1 | 73.8% | 157 of 274 | `test_results.md` |
| **v2** | **79.1%** (75.0–83.1) | 158 of 274 | `v2_test.md` |
| A4, v1 started from the report's tagged facts | 95.7% | 150 of 274 | `test_results.md` |

- **On new bonds, the agent beats both baselines.** It catches more new bonds than either: 158 against B1's 140
  and B0's 0.
- **Overall, it loses to both.** Paired on the same episodes, v2 − B0 is −12.5 points (−16.7 to −8.5) and v2 − B1 is
  −16.6 points (`v2_test.md`).
- **The loss is the opening ledger.** Given the previous report's tagged facts instead of reading them (A4), the
  same v1 reaches 95.7%: +21.9 points (+17.4 to +26.8).

**In short:** the event readers, the ledger engine and the maturity sweep do their job. The starting point is where
it goes wrong. The largest failure class after v2 is still 626 bonds that are in the start report but not in the
opening ledger, in 117 episodes (`v2_test.md`, §9.6 classes).

## 2. It works on the AI companies, not yet on the rest

| | AI-25 recall | Generalisation set recall (75 non-AI companies) |
|---|---|---|
| B0 | 89.2% | 92.2% |
| B1 | 96.0% | 95.6% |
| v1 | 82.9% | 71.6% |
| **v2** | **92.7%** | 75.9% |
| v2 − B0, paired | **+3.6 points** (−0.6 to +8.3) | −16.3 points (−21.4 to −11.9) |

On the AI-25, the universe the tracker is for, v2 is level with carry-forward: the interval crosses zero, so this
is not a win. On companies it was never developed on, it is far behind. The generalisation set's reports use debt
tables the opening-ledger reader was not built around: tables with the due year in the row label (P69's unread
half, left by decision), long lists across continued tables, and securitisation series.

## 3. One improvement round, made on dev only, moved test by five points

v2's fixes were found by classifying dev failures and measured on dev (95 episodes) before the test split was
opened again:

- **P69**, column half: a due year in its own column;
- **P70**: a chosen total checked against the bonds read;
- **P72**: header dates in figures;
- **P68**: repayments capped at the loans held, and a negative total withheld;
- **P73**: bonds taken from the annual report when the quarterly lists none.

| | Dev (where the fixes were made) | Test (run once) |
|---|---|---|
| v1 | 85.8% | 73.8% |
| v2 | 96.2% | 79.1% |
| v2 − v1, paired | +10.5 points | **+5.3 points** (+2.3 to +9.0) |

The dev gain overstates the test gain by half, which is why dev numbers are never reported as the result.

- **Where the gain came from:** seven companies matched more bonds and none fewer. Gilead +74, Carnival +43,
  Oracle +36 and Intel +33.
- **What it cost:** precision fell from 91.0% to 89.1% (paired −2.0, −4.3 to −0.3). Most of the drop is Hertz's
  vehicle-financing notes copied from its annual report. The key leaves those out, and Om Mali ruled them out of
  scope (P75, for v3).
- **The contract:** v2 refused no signal record (v1 refused 2 of 400).

## 4. What did not help

| Change | Measured effect (paired, L1 recall) | Source |
|---|---|---|
| Investigators (A1 removes them) | +0.1 points (−0.1 to +0.2) | `test_results.md` |
| Reading exhibits as well as main documents (A2 removes them, AI-25) | +0.4 points (−0.2 to +1.0) | `test_results.md` |
| Four companies in parallel instead of one (A3, 16 episodes) | 1.11× faster, not 4× | `test_results.md` |

- **Investigators:** they settle questions, finding 5 repaid bonds in older filings on dev in week 7, but too few
  for the interval to show.
- **Parallelism:** the laptop's GPU has one model slot, so the overlap is only fetching and parsing.

## 5. The self-checks catch about a third of what goes wrong

Of the 235 test episodes v2 got wrong, its code self-checks flagged 84 (36%). v1 flagged 81 of 239
(`v2_test.md`, `test_results.md`). A flag is useful as a review queue, but a clean run is not evidence of a right
ledger.

## 6. The answer key needed checking too

The grader was checked against printed debt tables every week, on sets drawn before reading (`handcheck.md`):

- the calibration set: 10 of 10;
- the fresh held-out sets, weeks 2 to 7: 2 of 3, 1 of 3 gradable, 1 of 5, 3 of 4 gradable, 4 of 5, 5 of 5.

Each disagreement was traced. Most were defects in the answer key built from XBRL, not in the agent's reading:

- an over-allotment member counted as a bond;
- euro notes tagged as dollar translations;
- a convertible-only filer's total.

These are logged as P30–P49 and fixed in code. The transcriptions are Claude's model judgment, reviewed by Om Mali.
A reader of these numbers should know that "the official answer" is itself a parsed data set with its own errors.

## 7. The live replay: the quarter nobody had seen

Live mode ran the frozen v2 on the Q3 2026 reports (filed September – December 2026) of 99 companies. Each
company's cut-off was the moment its report was accepted. 91 are graded so far; 8 filed in December wait for the
December notes data (`live.md`). It is a replay of reports that already existed, not a run made before they
appeared. Those reports were not used to build or test v2, so it is the cleanest out-of-sample check available
today.

| | All graded (L1 recall) | AI-25 | Generalisation set |
|---|---|---|---|
| B0 | 95.7% | 89.7% | 96.5% |
| B1 | 98.9% | 100.0% | 98.8% |
| **v2** | **81.4%** (72.4–88.9) | **99.0%** | 79.1% |
| v2 − B0, paired | −13.1 points (−21.8 to −5.6), 72 L1 episodes | +9.3 points (+0.0 to +20.3), 9 L1 episodes | −16.0 points (−25.1 to −8.0), 63 L1 episodes |

**It is the same picture as the test split, a quarter later.**

- **The AI-25:** v2 is at least level with carry-forward. Its interval touches zero, on only 9 per-bond episodes.
  It caught all 10 new bonds, and B0 caught none.
- **The non-AI companies:** it is still about 16 points behind.
- **B1:** the regex reader on the same filings is ahead overall and level on the AI-25 (v2 − B1 −1.0 points, −4.9 to +0.0).

Two more measures:

- **Precision:** 91.6% for v2 (B0 95.5%).
- **Totals within 2%:** 24 of 83 for v2 (B0 34 of 82).

Every signal record (99 of 99) passed contract 1.0, and the self-checks flagged 21 of the 54 wrong episodes.

The first truly live grades come from the daily runs. Started on 18 December 2026, they predict the quarter ending
31 December. They are graded automatically when the Q4 2026 reports and the notes data that holds them appear
(February – April 2027).

## What none of this shows

- **That the signals are right in the sense an investor needs.** Total debt is within 2% of the report in only 135
  of 358 graded test episodes for v2 (B0: 163).
- **Anything about prices, yields or credit risk.** These are out of scope.
- **That v2 would hold up on another quarter.** One replay quarter gives wide intervals, and the truly live grades
  start with the Q4 2026 annual reports.
- **That the model's judgments are calibrated.** They are labelled, not scored for confidence.
