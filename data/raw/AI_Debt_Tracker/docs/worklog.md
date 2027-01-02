# Worklog

Newest first.

---

## 2027-01-01 — Week 12: fixing the agent's reading of existing debt; gate cleared

**The daily job is protected.** It now runs v2 from a frozen copy outside the repository, checked against v2's freeze,
so this week's code changes cannot stop it. It was run by hand from the copy (the scheduled run this morning was
interrupted before it started reading).

**The fixes** (Om's choice, 25 December), all in the opening reader:
- rows that clearly name a bond are kept as bonds: an effective rate or a note in brackets no longer makes a bond look
  like a group of bonds, and a due date with a day ("September 15, 2024") is read;
- Hertz-style securitisation notes are not bonds, wherever the opening is read;
- a due date in its own column is read when the heading does not line up with the rows, but never on a loan.

**Result on practice data only.** Outside AI, v3 finds 87% of bonds against v2's 77% (+9.9 points, interval +6.7 to
+13.5), still 6.7 points below copying forward. On the AI-25 it is level with v2. The third fix first turned Core
Scientific's loans into bonds; it was narrowed and re-run. All three tries are kept.

**Reviewed and frozen.** Om reviewed `docs/v3_dev.md` and approved freezing v3 as measured (`manifests/v3_freeze.json`)
for its one run on new reports in week 13; week 12 gate cleared by Om Mali, 2027-01-01.

## 2026-12-25 — Week 11: testing the agent on practice data for the other companies; gate cleared

**Why.** Every fix so far was made on the AI-25 only, because the practice (dev) data held no other companies. The
75 other companies appeared only in the final test, so v3's fixes for them had nowhere to be tried first.

**What was built.** A practice set for those 75 companies from the same earlier quarters (Sep 2024 – Jun 2025):
300 episodes, `manifests/gen_dev.csv`, made by `scripts/run_week11.py` from the answer key and EDGAR. No test quarter
is used.

**What was run.** v2, unchanged, on all 300: no crashes, about 3.8 hours. Graded beside B0 (carry the last report
forward): v2 finds 77% of bonds, B0 94%; both are about 92% precise. So outside the AI-25, v2 is still about 17
points below the simple baseline, as in the week 9 test.

**Why it misses** (`docs/gen_dev.md`). Most misses are in the opening ledger, the bonds the company already had:
621 bonds. In many cases the agent read the right rows but did not keep them as bonds; Devon's "5.25% due September
15, 2024" and O'Reilly's "Senior Notes due 2026" are examples (240 such rows). Hertz's securitisation notes (P75)
appear in all four of its practice quarters, not only where the week 9 annual-report switch applies.

**Decided (Om Mali, 25 December).** The report is good; v3 fixes, in week 12: bond rows kept as bonds, Hertz-style securitisation notes left out at every opening reading, then the remaining opening misses. Week 11 gate cleared.

---

## 2026-12-25 — After the plan: the quarterly note and a sturdier daily job (awaiting review)

**The daily job's first week.** It ran on its own from 19 to 25 December. The first two days failed before running
anything: another Ollama was already running on the machine without the project's model. From 21 December it ran
every morning and re-ran four companies on new filings (Core Scientific, Vistra, Marvell, Constellation Energy), with
no crashes. Nothing is graded yet: the December notes data is not published, and the daily ledgers wait for the
year-end reports.

**Fix.** When the Ollama on the usual port lacks the model, the job now starts the project's own on a second port and
points the tracker at it; it still stops only what it started. Tested with a model-less stand-in on the usual port.

**The quarterly note** (`docs/notes/2026-Q3.md`, `scripts/quarterly_note.py`), the plan's one deliverable not done in
week 10. A short note on the AI-25's debt for Q3 2026, every number pulled by code from the contract 1.0 records and the
grader's results, and checked against them by reading the note back. It opens with how far to trust the numbers: 96 of
97 bonds found where graded bond by bond, but totals within 2% for only 6 of 17, and nine zeros in "due in 12 months"
that are undercounts (bonds read without a due year).

**Open.** Om's review of the note, and the next step: a v3 round on dev (P75 and the opening ledger outside the AI-25)
or keep v2 running and wait for the Q4 grades (`manifests/week11_gate.json`, PENDING).

---

## 2026-12-18 — Week 10: live mode, the Q3 2026 replay, contract 1.0 and the launch documents; gate cleared

**Live mode.** `scripts/live.py` runs v2 exactly as frozen (it refuses if a frozen file or the model digest has changed)
and `scripts/live_report.py` grades by code. The SEC's notes data for October and November 2026 brought in; the week 9
test grades regrade byte-identical with it.

**The Q3 2026 replay.** `docs/live.md`. The Q3 2026 reports were filed after the test split was built and nobody used
them while building v2. 99 companies, each cut off at the moment its report was accepted: 99 of 99, 0 crashes, 73.3
minutes. 91 graded: **L1 recall 81.4%** against carry-forward's 95.7% and regex's 98.9% (paired v2 − B0 −13.1 points,
−21.8 to −5.6). AI-25: 99.0% against B0's 89.7% (+9.3, +0.0 to +20.3, 9 per-bond episodes), all 10 new bonds caught.
Generalisation set: 79.1%, 16 points behind B0. The same picture as the test split, one quarter later. 8 December
filers wait for the December notes data. Contract 1.0: 99 of 99 valid.

**The daily run.** The AI-25 as of 18 December (25 of 25, 0 crashes, 19 minutes), predicting the quarter ending 31
December (two companies' fiscal years: March 2027). A second run the same day carried all 25 over, run again: none.
Graded automatically when the Q4 2026 reports appear.

**Contract 1.0.** `contracts/signals_1.0.schema.json`: the draft's rules, only the version changed (a test checks it).
Live mode stamps v2's records 1.0 and validates them; the draft file is kept.

**Launch documents.** `proposal.md`, `system_architecture.md`, `data_architecture.md`, `docs/findings.md`, and
`docs/demo.md` from the re-runnable `scripts/demo.py` (AMD's Q3 2026: four new bonds caught, B0 none). The README has a
*Run it yourself* section; `demo.py --fresh` was run against an empty data folder to check it.

**Delegated; review next.** Om Mali set the plan and delegated parts of the work to Claude Code. Om's review, the
decision on contract 1.0, the week 10 gate (`manifests/week10_gate.json`, pending) and the PR are next.

**Reviewed; gate cleared.** Om reviewed `docs/live.md`, `docs/findings.md` and `docs/demo.md` and found them good. Om froze
contract 1.0, accepted the replay as the first live episodes graded automatically (recorded as a replay) and the fresh-folder
demo run as the demo check, and cleared the week 10 gate. Next, the owner's: scheduling the daily job and the PR.

**The daily job scheduled.** At Om's request: `scripts/live_daily.ps1`, run by Windows Task Scheduler ("AI Debt Tracker
daily", 9:00). Tested by hand and through the scheduler: no new filings, all 25 companies carried over, Ollama stopped after.

---

## 2026-12-11 — Week 9: v2 frozen and run once on the test split; gate cleared

**Frozen and approved.** Om tagged v1 and committed the week's work, then approved the v2 test run; `run_week9.py freeze`
wrote `manifests/v2_freeze.json` (53 files; the model digest the same as v1's) with Om's approval in it.

**v2 on test.** `docs/v2_test.md`. 400 of 400 episodes, 0 crashes, 30.6 minutes (v1's triage and readings reused).
**L1 recall 79.1%** against v1's 73.8% (paired +5.3 points, +2.3 to +9.0); precision 89.1% (v1 91.0%, −2.0 points).
AI-25 92.7%, level with carry-forward; the generalisation set 75.9%, still 16 points below it. The gain is seven
companies (Gilead and Carnival from the reader fixes, Oracle and Intel from P73); none lost bonds. The precision drop
is mostly Hertz: P73 took its annual report's vehicle-financing notes, which the key does not hold. The biggest
failure class is still bonds in the start report missing from the opening ledger (626, v1 749). Scored by a new
`score_test` in `scripts/week9_report.py` (not in the freeze); v1, B0 and B1 regrade to Week 8's numbers exactly.

**Delegated and reviewed.** Om delegated the freeze, the run and the scoring to Claude Code; Om's review of the test
report is next, with the v2 tag and the week 9 gate.

**Reviewed; Hertz decided.** Om reviewed `docs/v2_test.md` and found it good. Om decided that Hertz's
vehicle-financing (securitisation) notes are out of scope, as in the answer key: P75, for v3; v2's result stands.
Om cleared the week 9 gate (`manifests/week9_gate.json`). Next: the v2 tag, made by Om when committing.

---

## 2026-12-10 — Week 9 (in progress): dev fixes, P73, v2 on dev, the signal server

**What changed.** The four week 9 fixes, made on dev only: P69's column half (a due year printed in its own column is
read by code), P72 (found while fixing P69: IBM's header dates are in figures, `6/30/2024`, so v1 read the prior
year-end column), P70 (a total under half of the bonds read is replaced by their sum, both kept) and P68 (a loan
repayment cannot take more than the loans held; a total below zero is withheld and flagged). Then P73 (below). 20
new tests; 210 pass.

**Failures classified (§9.6), then P73.** With the first four fixes, L1 on dev was the same as v1's (85.8%): they
change records the dev grader does not reach (IBM is graded on totals; Core Scientific's replaced totals have no key
total). Classifying what was left showed 70 of the 83 missed bonds at companies whose quarterly report does not list
bonds one by one (Oracle, Intel, Cipher Mining): v1 never walks back to the annual report, as B0 does. Om decided to
fix it now (P73): a quarterly opening listing under half the annual report's bonds takes its bonds from the annual
report and keeps the latest total. The first P73 run subtracted Dell's and Oracle's 2024 notes a second time (the
latest total already left them out); fixed. Om then checked Meta's 2023 10-K: in Meta 2024-12-31 the switch listed
the 10-K's notes beside the offerings that hold them ($18.5 bn twice), so a latest report that lists offerings is no
longer switched. Every earlier run is archived.

**v2 on dev.** `docs/v2_dev.md`. 95 of 95 episodes, 0 crashes. **L1 recall 96.2%** (v1 85.8%, B0 90.9%; paired
v2 − B0 +5.3 points, +3.0 to +7.9), precision 93.7%; missed bonds 83 → 22 of 583. Meta 2024-09-30 now lists the 10-K's single notes against a key of offerings (Om checked them), so L2 precision
is 79.8% (v1 88.8%) with the same matches. The signal contract holds for 95 of 95 (v1: 94). Dev is where all this was tuned; the test split,
run once as v2, is the real measurement.

**The `debt_signals` server.** Four read-only tools (`company_debt`, `maturity_wall`, `sector_index`, `unannounced`),
summary first, pages of 20; a record the contract refused is reported as refused, never as a number. Checked over
stdio on Week 8's test run: the largest answer is 2.8 KB.

**Delegated and reviewed.** Om set the week's plan, delegated parts of the work to Claude Code, and reviewed the
code changes and the dev report (2026-12-10). Om decided to leave a lone year in a bond's label unread (it can be a
series year) and to fix P73 in v2. Om checked Meta's P73 results against its 10-K. Next: the v1 tag, the v2 freeze approval and the test
run.

---

## 2026-12-04 — Week 8: the test split, run once

**What ran.** `scripts/run_week8.py` checks the frozen tree before every run (48 files, 0 changed; the grader amendment
logged; the model digest the same; HEAD `ad075d3`, no tag) and refuses on any change. **v1 ran once on the 400 test
episodes** (the AI-25's 100 and the generalisation set's 300, quarters to June 2026): **400 of 400, 0 crashes**, 276
minutes. It took three sessions: the system stopped Ollama and the run twice for low memory (after 34 and 81 episodes).
Each time Om allowed a restart (and closed other programs for the third); the resume skipped finished episodes and
continued the rest from their checkpoints, so each episode ran once to completion — one test pass. B0 carries the last
itemised report forward. B1 and B2, document-level in weeks 4–5, became episode ledgers: B0's opening ledger, then the
filings v1's triage kept, read by regex or by one `qwen3:4b` call per document, applied naively. A1 (no investigators)
and A4 (oracle start) reuse v1's saved model answers; A2 (main documents only) re-reads every kept filing without
exhibits; A3 times 4 companies one at a time and four at a time. B2 and A2 ran on the AI-25 only, and A5 is not run
because v1 is `qwen3:4b` throughout (§11's buffer rule). A2 lost 40 episodes in one 7-second window when SEC's
submissions index answered with an empty body (P71); all 40 completed on resume.

**The result.** `docs/test_results.md`. On the 329 L1 episodes **v1's recall is 73.8%** against **B0's 91.6%** and
**B1's 95.7%** (paired −17.8 and −21.9 points); precision 91.0% (B0 92.6%). v1 is below the floor. Started from B0's
opening ledger (A4) the same readings reach 95.7%, so the loss is the opening ledger. A code diagnosis puts each
episode's misses beyond A4 (801 bonds) in one class: **483 are in 81 episodes whose opening bonds were read without a due
year** (P69). Mastercard's 24 bonds and Gilead's 19 were all found, with coupon and amount, but none with its year;
the grader pairs on the year, so each is a miss, not an extra, and precision does not move. The rest: no debt table found
(78), no bonds read (43), a different opening report (38), bonds read with years but missed (159). The AI-25 holds up
better (v1 82.9% vs B0 89.2%, interval crosses zero) than the generalisation set (71.6% vs 92.2%). Claude's reading: the opening reader
was tuned on the AI-25's dev reports and does not carry to other companies' tables. B2 reaches 93.3% on the AI-25. The
investigators (+0.1 points) and the exhibits (+0.4) change nothing the interval can show; parallelism buys 1.11× on one
GPU. The signal contract held for 398 of 400 records; Goodyear's and Occidental's opening totals were summed from the
wrong balance-sheet lines (P70) and repayments took them below zero (P68).

**Delegated and reviewed.** Om set and approved the plan; parts of the work were delegated to Claude Code and reviewed by Om, who cleared the gate on 2026-12-05 (`logs/RUN_LOG.md`, statements 2026-12-10);
`manifests/week8_gate.json` keeps the DELEGATED status of the time. P69, P70, P68 are week 9's fixes, made on dev only, with the test split run once more as v2.

---

## 2026-11-27 — Week 7: v1 frozen and run unattended over the dev window

**Week 6's leftovers.** The opening-ledger reader's misses had three causes, each fixed on dev. A debt table continued on
the next page is a second table the model often named nothing from (Broadcom: 23 of about 40 notes); code now reads such
a table when at least three rows state a coupon and a year (P62). Snowflake's convertible notes sit in a table of
carrying and fair values that was scored off-topic, under a header starting "Principal" (P63). Total debt came from
whatever row the model named, often long-term debt without its current portion; now only a row labelled total debt or
principal is kept, and otherwise code sums the balance sheet's debt lines (P64). On the same 94 reports, with Week 6's
model answers reused wherever the tables are unchanged (13 asked again): **recall 89.7% → 96.8%**, precision 98.8% →
99.1%, **total debt within 2% 37 → 52 of 76**. Most of Week 6's 24 maturity questions were denominations ("$2,000") or a
deal's total; the engine now records those instead of asking (P65). Investigators now search prospectuses, term sheets
and new-obligation 8-Ks from the 12 years before the window for a repaid bond the opening ledger did not hold (Dell's
5.85% 2025 notes, found in a 2023 424B3). P59 is fixed in the grader: an amount kept in a translated currency is graded at
face. Its first version also moved Microsoft's euro offering (€4.1 bn deal against $2.7 bn left) and dropped the
calibration set to 9 of 10, so it was narrowed to a carrying/face ratio of 0.8–1.6 (10 of 10 again). A **fresh held-out
hand-check** (seed 20261127): **5 of 5 agree**, four of them totals-only; Snowflake's table had been seen during the P63
work, which `docs/handcheck.md` discloses. Week 6's three unexplained additions: Applied Digital's is the key's (no
maturity, the P39 kind), Digital Realty's is the agent's (P66, the same bond held in dollars and read in euros), Cipher
Mining's is the key's (P67, "Convertible Notes, 2023" read as the due year).

**Built.** A batch scheduler (`graph/scheduler.py`): one company per thread, its quarters in order, four companies at a
time, the model behind one slot; a crash is recorded with its traceback and the run goes on. The §4.2 signals, computed by
code from each closing ledger (`signals/compute.py`): total debt with its split, net new borrowing, a maturity wall at
year resolution, average coupon, debt due against cash; capex and the unannounced share are stated as not computed. A
draft signal contract (`contracts/signals_v1.schema.json`, checked with `jsonschema`). **v1 frozen**
(`manifests/v1_freeze.json`): 48 files hashed, the model digest and the settings; the run refuses to start on a changed
tree. The git tag is Om's to make.

**The week 7 check.** v1 ran the whole dev window unattended, from the agent's own choice of opening report, with nothing
reused from earlier weeks: **95 of 95 episodes, 0 crashes, 70 minutes.** The signal contract refused **1 of 95**
company-quarter records (12 of 12 sector records pass): TeraWulf's total debt for September 2024 came out at −$111 m,
because three 8-Ks each reported a loan repayment ($183.5 m in all) against $72.3 m owed (P68). That is the contract
doing its job, and the contract half of the check is not met. Accuracy (45 L1 episodes): **recall 85.8%, precision
93.8%** against Week 6's agent start at 90.1% and 95.5% — paired, −4.3 and −1.6 points, with intervals that cross zero;
total debt within 2% on **32 of 79** (was 26). Investigators: 74 questions, 43 settled; 5 repaid bonds found in older
filings. Self-catch: 15 of 47 wrong episodes flagged (32%).

**Process.** The P59 narrowing was saved ten minutes after the v1 run started. The run imports no grader code, so its
results stand, but the frozen hash no longer matches; the freeze manifest records the amendment. Ollama was run limited
to one model and one slot and stopped after the run.

**Gate (P4):** Om set and approved the plan; parts of the work were delegated to Claude Code and reviewed by Om, who cleared the gate on 2026-12-05 (`logs/RUN_LOG.md`, statements 2026-12-10), with P68 open;
`manifests/week7_gate.json` keeps the DELEGATED status of the time. Git and the v1 tag are Om's.

---

## 2026-11-20 — Week 6: reading the opening ledger, investigators, and the merge fixes

**Week 5's leftovers.** The merge step no longer adds bonds that are not there: a launch notice with no coupon folds
into the priced bond that follows it (P57), a bond named with no amount becomes a question instead of an addition
(P56), and the banks' option to buy more is recorded, not added (P58). With the same readings and B0's opening ledger,
the bonds added that the target report does not hold fell from **26 to 3**, and L1 precision rose from 90.2% to
**93.3%** (recall 97.9%, new bonds caught 31 of 34). Against B0, paired: recall +7.0 points, precision +0.5 (−0.2 to
+1.4) — the precision loss is gone. Loans: a draw counts in total debt, a new commitment does not, and a repayment
reduces it. P53 and P54 fixed in triage; the 593-filing pool re-run: every labelled set still at full recall, Week 5's
precision now 15 of 17. There is no fresh triage set this week, which is stated in the report. P47 (a convertible-only
filer's total) and P49 (the ladder graded on 10-K targets only) fixed; the key and B0 rebuilt (reports with no
total-debt tag 139 → 126). A **fresh held-out hand-check** (seed 20261120), graded once: **4 of 5 agree**. Alphabet
disagrees because its euro offering is keyed at the dollar carrying amount (P59, left open). Week 5's TeraWulf now
agrees.

**The opening-ledger reader** (`graph/nodes/opening.py`). Code scores the report's tables as debt tables; `qwen3:4b`
names the rows that are one instrument and their kind; code reads each value from the cited cell and the row's label
with the answer key's own parser, and the period-end column is taken from the header when the header settles it. On
the 94 distinct opening reports of the dev episodes: **L1 recall 89.7%, precision 98.8%**; with no model, 83.8% and
97.9%. The first pass found two code defects (P61: a rate column read as the amount at Salesforce; units lost from a
caption the parser cut at Super Micro). They were fixed on dev and every report re-read with the model's saved answer.
Both passes are reported (first pass: recall 89.4%, precision 96.5%). Nine stored answers had been cut at 3,000
characters and were asked again, and Broadcom's came back different (36 → 22 and 36 → 40 bonds): the model's pointing
is not the same from run to run. P60: four opening reports (Core Scientific's amendments, two late Super Micro
reports) are refused to the agent by the point-in-time rule.

**Investigators** (`graph/nodes/investigator.py`), one per open question, wired into the graph with a loop back to the
ledger (at most two rounds). Each answer is an amendment to one event, citing a passage or the ledger row it matched.
67 questions in 19 episodes: 21 settled (17 bonds named with no amount that the opening ledger already held, 2 the model judged not offered in the filing; 2 exits matched on a
looser key), 46 left open. Every maturity question stayed open. **A1: no L1 grade changed**; most of what they settled the
merge step had already kept out.

**The week 6 check.** Three runs over the 95 dev episodes, each 95 of 95. **Agent start vs oracle start (A4): L1 recall
90.1% vs 97.9%, −7.9 points paired (−15.3 to −2.0); precision 95.5% vs 93.3%.** Against B0, which still borrows the key's
ledger, the agent is level on recall (−0.9 points) and ahead on precision (+2.6). Total debt within 2%: agent 26 of 79,
oracle 44, B0 40. **Self-catch rate:** the checks flagged 17 of the 50 agent-start episodes that ended wrong (34%), and 11
of 36 that ended right; oracle start 16 of 39 (41%). The gap comes from a few companies: Broadcom (the opening reader found 23 instruments
where the report holds about 40, in two quarters), Snowflake and Super Micro (convertible tables not found), Core Scientific (P60).

**Process.** The laptop ran low on memory again and the model server and the opening-ledger run were stopped; Om said
"resume it", and the jobs were restarted one at a time with Ollama limited to one model and one slot. The 73 readings
saved before the stop were reused. The model server was stopped once the runs finished.

**Gate (P4):** Om set and approved the plan; parts of the work were delegated to Claude Code and reviewed by Om, who cleared the gate on 2026-12-05 (`logs/RUN_LOG.md`, statements 2026-12-10);
`manifests/week6_gate.json` keeps the DELEGATED status of the time. Git is Om's.

---

## 2026-11-13 — Week 5: full episodes, from filings to a ledger

**Week 4's leftovers.** The four answer-key defects (P41 half a total-debt pair, P42 one bond under two members, P43 a
range of maturity years, P44 an L1 level with no keyed bond — now graded on totals only) are fixed; the key holds
9,559 bonds. Week 4's held-out set re-grades 4 of 4 gradable (a calibration now). A **fresh held-out set** was drawn
after the fixes (seed 20261113). Only 2 of the 25 companies had never been hand-checked, so the rule was extended before
drawing: then one never-checked report per company. Graded once: **3 of 4 gradable agree** (Alphabet, IBM, Vistra).
TeraWulf disagrees: its total is tagged only as convertible debt, which the key does not read (P47). Applied Digital
again has no keyed bond (P48). The key's "due in 12 months" in 10-Qs is the next calendar year (P49, noted). B0 on dev:
recall 90.9%, precision 92.8%, new bonds 0 of 34 (45 L1 episodes now, P44).

**Triage, third fresh check.** P46 (a cover blank down to the century) and P45 (one document under several accessions:
same day, form, file name and text is one filing) fixed. A third 50-filing set was drawn from the filings in neither
earlier set, one copy per document, and labelled before the run (15 debt-relevant). **Recall 15 of 15 — passes**;
precision 15 of 18. Two false alarms are new rule weaknesses, logged and not fixed: a mini-tender for *shares* read as a
debt tender (P53), and an FWP for shares naming the concurrent notes (P54).

**The reader, fresh.** The three Week 4 defects fixed: a rewritten currency sign is read from the filing's own words
(P50), an amount-only facility sentence is a passage (P51), and table-read existing notes on a blank cover are set aside
(P52). On the 15 fresh debt filings, truth labelled before any run: **reader 91%, B1 74%, B2 96%** of fields; extras
reader 5, B2 15. P50 fired twice; P52 never fired on a real filing (Equinix's extras went away because P51 changed the
passages).

**The build: whole episodes.** `ledger/engine.py` (merge events on the match key, sweep matured bonds by B0's rule,
apply new issues, add-ons and partial or full redemptions; a new bond with no year or an exit of an unknown bond
becomes an open question; an uncited change is rejected), `ledger/checks.py` (six self-checks), the `ledger` MCP server
(get as of a date, a dry-run `propose`, open questions), and `graph/supervisor.py`: a LangGraph graph, timeline →
triage → one `Send` per relevant filing → ledger → checks, with SQLite checkpoints. **95 of 95 dev episodes ran end to
end — the week 5 check.** With B0's opening ledger (oracle start), L1 recall **97.8%** vs 90.9% (+6.9 points, paired),
precision **90.2%** vs 92.8% (−2.6), **new bonds caught 30 of 34** vs 0. The first run applied bonds priced after the
quarter end (P55); fixed on dev and re-run from the saved readings, both runs reported. The 26 false additions left are
existing notes read from a prospectus (P56), launch announcements with no coupon that cannot merge with the priced bond
(P57), and the banks' option read as a bond (P58).

**Process.** The laptop ran low on memory mid-run and the model server and the episode run were stopped; Om said
"resume it", and they were restarted one job at a time with Ollama limited to one model and one slot. A dependency
install first went to a mistyped directory outside the repo (the shell dropped the backslashes in the path); it was
reinstalled correctly and the two stray folders are left for Om to delete.

**Gate (P4):** Om set and approved the plan; parts of the work were delegated to Claude Code and reviewed by Om, who cleared the gate on 2026-12-05 (`logs/RUN_LOG.md`, statements 2026-12-10);
`manifests/week5_gate.json` keeps the DELEGATED status of the time. Git is Om's.

---

## 2026-11-07 — Week 4: reading debt announcements into cited facts

**Week 3's leftovers.** P38 (an over-allotment member is a component of its base bond; 19 such members in the key,
all Super Micro and TeraWulf) and P39 (a printed bond that is one of the key's instruments with no maturity is set
aside, neither matched nor extra) are fixed; Week 3's Super Micro transcription error is corrected in the file and
recorded. Week 3's held-out set now agrees 3 of 3 — a calibration. A **fresh held-out set** of five reports was
drawn by the same rule (seed 20261107) and graded once: **1 of 5 agree** (Amazon's five totals). Four new
answer-key defects, each a different filer's tagging: half a total-debt pair (P41, Constellation), one bond under
two members (P42, Marvell), a member naming a range of years (P43, Intel — the other 34 bonds and all five totals
agree), and an L1 level with nothing keyed (P44, Applied Digital). Left open. A slip: the key's totals for the five
reports were printed once before the transcriptions were written; disclosed in `docs/handcheck.md`. The key now holds
9,629 bonds; B0's recall is 91.0%, precision 92.2% (the P39 rule stops counting its carried bonds that the key
cannot key as extras), new bonds caught 0 of 34.

**Triage, checked fresh.** The two weaknesses seen in Week 3 are fixed (`Item1.01` without a space; a preliminary
cover with coupon and year blank). A fresh 50-filing set was drawn from the filings not in Week 3's set (seed
20261107) and labelled before the run. Result: **recall 8 of 9 — below the 95% pass line.** The miss is IBM's euro
preliminary prospectus, whose cover is blank down to the century (`€ % Notes due`) and whose contents list
"Preferred Stock" (P46) — the Week 3 fix covered one blank form, not its neighbour. Not fixed against the set.
Precision 8 of 12; one false alarm is probably a labelling error (Applied Digital's $150 m Macquarie financing,
in an earnings release). One document is in both sets: Dell's term sheet filed under both co-issuers (P45). With
9 positives this is a small check. Week 3's set, re-scored on the new run: 24 of 24.

**The event reader.** `graph/nodes/reader.py`: code picks the passages that state debt terms; `qwen3:4b` lists the
instruments and, for each value, copies the words and cites the passage id; code checks the words are in the
passage and parses them (`ledger/values.py`). Baselines B1 (regex) and B2 (one call, the model types the numbers,
the bake-off prompt). Developed on the 25 bake-off documents not in the evaluation set (three rounds, 95% → 96% of
fields, extras 25 → 10), then run once on the 24 debt-relevant filings of Week 3's set, whose 66 instruments were
labelled before any run (`manifests/reader_truth.json`; 51 of 51 labelled new bonds found in the next report's XBRL
with the same coupon and year). **Reader 157 of 167 fields (94%), B1 84% — the check passes. B2: 160 of 160.**
The reader is not more accurate than asking the model; it is traceable. Of 24 copies the grounding check refused,
8 were currency signs the model rewrote (€ → $), the rest the word "null" written as text (bookkeeping, fixed).

**Gate (P4):** Om set and approved the plan; parts of the work were delegated to Claude Code and reviewed by Om, who cleared the gate on 2026-12-05 (`logs/RUN_LOG.md`, statements 2026-12-10);
`manifests/week4_gate.json` keeps the DELEGATED status of the time and records the failed fresh triage check.
Git is Om's.

---

## 2026-10-31 — Week 3: finding the debt news (timeline, triage, documents)

**Week 2's leftovers first.** P35–P37, Digital Realty's own tagging, are fixed in the answer key and
grader: a face-only bond due by the report's year in a report that tags balances elsewhere is repaid
(P35); face and carrying in different units leave the currency unknown (P36); principal is scored only
in a known currency (P37). Week 2's held-out set now agrees 3 of 3 — but it is no longer held out, so a
**fresh held-out set** of five dev reports was drawn by seed before reading and graded once: **1 of 3**
gradable agree (Dell's totals exactly). Super Micro's key double-counts an over-allotment option (P38) and
Core Scientific's small notes have no maturity anywhere in the XBRL (P39); both are diagnosed and left
open, not tuned away. Cipher Mining and TeraWulf had no debt at those dates, so they are not counted. The
check also caught a mistake by the checker: a Super Micro coupon was transcribed from the notes' original
terms (disclosed; the verdict does not change). The key now holds 9,630 bonds (was 9,653); B0's recall is
90.8%, new bonds caught still 0 of 35, removals 1 of 15.

**The `docs` server.** A filing becomes addressable pieces — headings `h3`, sentences `s12`, tables
`t2`, rows `t2.r4`, cells `t2.r4.c1` — with bounded tools (`sections`, `sentences`, `tables`, `search`,
`span`), so the agent cites ids instead of retyping numbers. Every document is opened through
`edgar_pit` (a new internal `raw` call), so the point-in-time rule holds: a live test found Oracle's
4.200% 2029 notes sentence by search and was refused the episode's own target report.

**Timeline and triage.** The timeline gathers 8-Ks, 424B prospectuses and FWP term sheets in an episode's
window, for the company *and* its issuing subsidiaries (Equinix's euro notes come from a subsidiary
CIK), with co-filings removed. Over every dev window that is **593 candidate filings**. Triage decides
them with five rules — item 2.03/2.04, prospectus covers, term sheets, a debt announcement in the lead,
no debt words at all — and asks `qwen3:4b` only about the doubtful **199 (34%)**, at a median 3.1 s.

**The check.** 50 filings were drawn by seed (30 at random, 20 from filings with any debt word) and
labelled by Claude against a written definition **before** triage ran; the labels file's hash is
unchanged after the run. Result: **recall 24 of 24**, precision 24 of 26 (an Alphabet *share*
mini-tender and a TeraWulf acquisition were false alarms), event type right on 20. All 22 filings that
Week 2 found announcing a bond change are kept.

**What went wrong, and is recorded.** The first run crashed: a runaway model answer hit its token cap
and returned broken JSON. Unreadable answers now keep the filing (flagged) and the whole pool was rerun.
The report's first version showed one Week 2 announcement dropped; it was Week 2's error — "0%" matched
inside "escalates 20%" — now P40, fixed. 8 of the model's 21 keeps quoted text that isn't in the filing,
so the Week 4 reader must re-ground every fact. Two rule weaknesses seen while labelling (`Item1.01`
without a space; a prospectus cover with blanks) were deliberately not fixed against the labelled set.

**Gate (P4):** Om set and approved the plan; parts of the work were delegated to Claude Code and reviewed by Om, who cleared the gate on 2026-12-05 (`logs/RUN_LOG.md`, statements 2026-12-10);
`manifests/week3_gate.json` keeps the DELEGATED status of the time. Git is Om's.

---

## 2026-10-23 — Week 2: the answer key, the grader and the do-nothing baseline

**Housekeeping first.** Weeks 0–1 were committed; their three RUN_LOG entries had not reached
`logs/RUN_LOG.md`, so they were appended and `run_log_pending.md` and `universe_draft.json` moved to
`docs/archive/` (the scripts now read the draft from there).

**The answer key, for everyone.** `scripts/build_answer_key.py` builds a record for every 10-Q/10-K of
all 100 companies: **1,093 reports**, Jan 2024 – Sep 2026 (the 2024 Q1–Q2 notes files were added so
annual-only itemisers have a prior 10-K), every episode finding both its records. Anomalies are counted
in `docs/answer_key.md`, not hidden.

**The grader** (`eval/grader.py`): L1 per bond (currency, coupon ±0.01 pp, maturity year; principal
within 1% of face or 2% of carrying; one-to-one optimal assignment), L2 per offering (amounts within
1%, issue periods compatible, ledger bonds summed by issue period), L3 totals (within 2%), change
detection, and 95% bootstrap intervals. The suite grew from 65 to 95 tests.

**B0 on dev** (`docs/baseline_b0.md`): bond recall **90.7%**, precision 90.3%, principal 99.2% — and
**0 of 36 new bonds** caught, 3 of 16 removals, 18 of 47 L1 episodes exact. Two things had made it look
worse than it is: the notes data started after Intel's and Oracle's previous 10-Ks, and B0 refused
Intel's FY2023 10-K for itemising 79% (bar 80%). Fixed by adding the earlier data and letting B0 walk
back to the best-itemised recent report. L2 recall is 76.2% — the first figure, 91.7%, compared static
original deal sizes and was flattering.

**The hand-check found real bugs.** Ten dev reports' *printed* debt tables were transcribed (a model
judgment, every row reviewed) and graded against the key. First pass: **8 of 10**. Each disagreement
was a defect on our side: Oracle's repaid notes resurrected by their face tags (P30), AMD's two-bond
member read as a duplicate bond (P31), Broadcom's assumed VMware notes dropped with their
`BusinessAcquisition` axis (P32) and named by due date or misspelt `SeniorNots` (P33), an Equinix Swiss
franc note the XBRL calls dollars (P34), and Microsoft's offerings measured on original deal size.
After the fixes: **10 of 10**. Because those ten found the fixes, three more were held out, chosen
before reading and graded once: **2 of 3** — Digital Realty's own tagging (a face-only repaid note, a
euro-tagged dollar note, translated face amounts) is P35–P37, left open on purpose for Week 3.

**Frozen means frozen.** A rerun of the selection scripts with the fixed parser swapped Molson Coors
for Post Holdings in the frozen generalisation set. The frozen files were restored from the commit,
the three scripts now refuse to overwrite a frozen artifact without `--refreeze`, and
`docs/answer_key.md` lists the 5 of 495 episode levels today's rules would grade differently.

**EDGAR's clock moved.** The same rerun showed 43 of 495 episode cut-offs shifted by 4–5 hours in
EDGAR's own index since 18 October (9 filers, Eastern → UTC). `edgar_pit` now pins the cut-off to the
target report (`for_episode`, `EDGAR_PIT_TARGET`) and keeps a 5-hour margin on the cut-off day (P29).

**Changes explained, properly** (`docs/changes_dev.md`): with the grader's change list, `edgar_pit`'s
view at each cut-off, and exits counted only when named next to the bond, **30 of 32** searchable new
bonds and **5 of 6** early removals were announced. The first run under-counted four because it searched
for rounded coupons (3.62% for 3.625%); fixed.

**Gate (P4):** Om Mali accepted the hand-check as the Week 2 check the same day
(`manifests/week2_gate.json`). Week 3 starts with P35–P37 and a fresh held-out check. Git is Om's.

---

## 2026-10-18 (later) — Week 1 gate cleared on the basis of Claude's review

Om asked Claude to do the review on Om's behalf, since it needs financial reading Om does not
have. The record says exactly that: the review is a model judgment (`docs/week1_review.md`), and
the decision to accept it is Om's (`manifests/week1_gate.json`).

- **Bake-off set:** all 29 passages are genuine announcements. 6 rows had truth values the
  document contradicts, all caused by using the next report as truth: euro notes reported in
  dollars, pricing releases quoted before the banks' extra allotment, a floating-rate spread taken
  as a coupon, and one 8-K with no amount. These are corrected in
  `manifests/bakeoff_truth_corrections.json` and the scorer applies them. Re-scored: `qwen3:4b`
  **99%**, `llama3.1:8b` 91%, `qwen3:8b` 88%; the order did not change. Lesson for the Week 2 grader:
  an announcement and the next report can both be right about different moments, so the event
  reader must score against the document and the ledger against the report.
- **Universe:** 14 companies' levels checked against their own tagging; all hold. The two 4–4 ties
  were resolved on substance rather than by the default: Meta → L2 (it tags every offering when it
  tags at all) and TeraWulf → L1 (it has itemised 100% since its first bond). Final: L1 15, L2 4, L3 6.
- **Generalisation set:** no banks, insurers, REITs or AI companies among the 75.
- **Frozen:** `universe_v1.json`, `manifests/generalisation.csv`, `dev.csv`, `test.csv`; model `qwen3:4b`.
  The scripts read the gate file, so re-running them keeps the record consistent.
- **Still Om's:** branch, commit, and copying `docs/run_log_pending.md` into `logs/RUN_LOG.md`.

---

## 2026-10-18 — Week 1: universe measured, answer key loaded, `edgar_pit`, F1 re-run, bake-off

**Set-up.** `.env` now carries the SEC identity (Om Mali, university email — local only, gitignored).
`qwen3:4b` pulled into the project's models directory. Ollama stays at 0.34.0 (Om's call: keep
Week 0 and Week 1 speeds comparable; 0.40.6 is out). A uv project (`pyproject.toml`, `uv.lock`) with
the environment outside the repo; `mcp` held below 2.0 because 2.x renamed FastMCP and
`langchain-mcp-adapters` (week 5) targets 1.x.

**The answer key, at scale.** `eval/fsn.py` downloads the SEC notes data for July 2024 –
September 2026 and keeps only the debt part, for every filer: 2.8 GB of zips → 170 MB. The SEC
publishes only the last 12 months as monthly files; older months are quarterly (P28).
`eval/answer_key.py` turns one filing into instruments (coupon, maturity, face, carrying, class)
and totals. Loaded for 10 companies chosen to cover every hard case: 87 reports, 1,833 instrument
records (`docs/answer_key_week1.md`).

**The member parser** (`ledger/parsers.py`) reads the filer's label first, then the name: number
words and typos (`ThreePointTwoFieveZero…`, P20), years glued to coupons (`A20319.00SeniorNotes`),
offerings (P18), facilities and buckets. Over one month's 6,547 bond-like labels it gives a full
key for 2,189 of them; what remains is mostly securitisation series, outside the universe. It
also fixes P17 at the source: when the bulk data rounds 9.625% to 9.63, the member name usually
keeps 9.625, and the key uses that.

**The universe was measured, and member counts turned out to mislead.** The first pass agreed with
the Week 0 probe. Looking at the instruments showed why that was wrong:
- Microsoft's 13 members are `IssuanceOfLongTermDebtOne…Thirteen`: issuance groups, not bonds (P22).
- Oracle's 10-Qs tag only that quarter's new bonds, 4–14 of ~56 (P23). Intel's 10-Qs tag almost none.
- IBM tags maturity-year buckets (P24). Digital Realty and Oracle tag subtotals next to the bonds (P26).
- Total debt hides under several tags (P25).
So a report's level is now decided by **coverage**: itemised instruments must account for ≥ 80% of
total debt for L1. Result: **L1 14, L2 3, L3 8** (draft 21 / 3 / 1). Issuing co-registrants found
from filing headers for Dell, Equinix, Digital Realty, Vistra and Constellation. Every 10-Q/10-K on
EDGAR in the window is in the notes data. `universe_v1.json` is **proposed**, not frozen
(`docs/universe_v1_review.md`).

**Generalisation set and splits.** 75 US non-financial, non-AI companies chosen by a written rule
(`scripts/select_generalisation.py`) from 496 that tag per bond in ≥ 3 of 4 test reports, at most
3 per SIC major group. Episodes: **dev 95**, **test 100 AI + 300 generalisation**, none dropped,
7 downgraded to L3 by the P19 check. Each episode's cut-off is the target's EDGAR acceptance time
from the submissions index. The notes data's own `accepted` field is hours off for the same
filing, so it is never used for cut-offs (P29). All proposed.

**`edgar_pit`** (`mcp_servers/edgar_pit_core.py` + a thin FastMCP binding): timeline / exhibits /
fetch, refusing the target report and anything accepted at or after the cut-off, failing closed
on undatable filings, logging every call. 14 offline tests, plus a structural test that nothing
outside `eval/` imports the answer key. Smoke-tested live over stdio on CoreWeave's June 2026
episode: 477 filings visible, target refused, 8-K and exhibits read. The bake-off reads all its
documents through it.

**F1 re-run on dev — pass where per-bond grading applies.** New matcher (`ledger/matcher.py`:
name → normalised name → label → key → year + amount, unambiguous only). L1-graded episodes: dev
93.4%, test 90.7%. All episodes: dev 85.0%, test 82.2%, the gap being Intel's and Oracle's 10-Q
tagging. Being honest about where the gain came from: the Week 0 method scores 92.1% on the same
dev L1 episodes. The matcher adds a point or two; grading each episode at its true level does
the rest.

**F4 bake-off — the smaller model won.** 29 dev-window announcements (FWP 8, 424B 8, 8-K 13; the
dev window had too few redemption notices and credit agreements to include), found and read
through `edgar_pit` at each episode's cut-off. Truth comes from the next report's XBRL. Earnings
releases are excluded, and no deal appears in more than 2 documents. The task is harder than Week 0's on
purpose: the spike's prompt named the coupon to look for, so its 33/33 coupon score was built in;
here the model gets only the document. Results (`docs/bakeoff.md`): **`qwen3:4b` 138/145 = 95% of
fields, 29/29 valid JSON, median 6.1 s, max 12.6 s**; `llama3.1:8b` 88%; `qwen3:8b` 84%. Both 8B
models had runaway answers that looped on their own instrument list until the output cap (the
first `qwen3:8b` run had one loop for 10 minutes before the cap existed). Even with runaways left
out, `qwen3:8b` reaches 89% against 95%: it also labels new issues as "redemption" or "exchange"
(action 40/54). By the rule set in advance, the pick is `qwen3:4b`. That reverses §8.2's main pick
and is provisional until the set is attested. Caveats: 29 documents and 12 companies is small;
one prompt; thinking off; zero-coupon convertibles answered as `null` rather than 0 cost a coupon
point each.

**Waiting on a human (P4):** freeze the universe and the generalisation set (or override with a
reason); attest the bake-off set and confirm the model; commit, and append
`docs/run_log_pending.md` to `logs/RUN_LOG.md`.

---

## 2026-10-16 (evening) — Week 0 closed: professor approval, local setup, qwen3:8b test

**F0 — professor approved** the project for Mycroft.

**Local data directory** created outside the repo, with `data`, `ollama-models`, `venv` and
`uv-cache`; the spike's cached SEC data (1.9 GB) moved there; a gitignored `data` link in this folder
points to it.

**F4 re-run with `qwen3:8b`** (pulled into the local models directory, 4.9 GB; thinking off),
one naive call per document on all 33 real single-bond announcements: valid JSON 33/33, interest rate
33/33, maturity year 29/33, principal 7/13 → **87% of fields**, 3.7 s per document, ~43 tokens/s,
5.3 GB VRAM. **Pass, narrowly.** All 10 misses have causes the design already handles: multi-bond
filings cut into short excerpts, euro vs. dollar amounts, one mis-scaled "$2,000 million", and
answer-key rounding.

**Overall verdict: go.** The `logs/RUN_LOG.md` entry is waiting in `docs/run_log_pending.md` until
the project branch exists.

---

## 2026-10-16 (later) — Week 0: the feasibility spike, run on real data

Ran the go/no-go checks automatically instead of by hand, on **46 company-quarters** (23 companies ×
2 consecutive quarters, reports filed Dec 2025 – Sep 2026). Full table in `docs/feasibility.md`.

- **F2 announcements — pass.** 56 of 64 genuinely new bonds (87.5%) were found in an 8-K, prospectus
  or term sheet inside the window; 52 of those in 8-Ks.
- **F3 headroom — pass.** Carrying last quarter forward misses an announced change in 21 of 46
  company-quarters (46%).
- **F1 matching — partial.** 83% of instruments reappear under the same name or key. The misses have
  five specific causes, now P17–P21 in `DESIGN.md`: rounded rates in the bulk data, offering-level
  members (Alphabet, Amazon → L2), annual-vs-quarterly tagging detail (Intel 42 → 1), numbers
  spelled in words (Equinix), and bonds priced before quarter-end.
- **F4 model — partial (lower bound).** The old installed `llama3.1:8b`, one naive call per document:
  valid JSON 15/15, interest rate 15/15, maturity year 11/15, 3.7 s per document, 31.8 tokens/s.

**Verdict:** go, conditional on the professor's OK and a `qwen3:8b` re-run in week 1.

---

## 2026-10-16 — Week 0: design and feasibility before commitment

**Chose the project** after checking which ideas fit Mycroft's "Using AI to Invest in AI": Mycroft
has no debt or credit agent, and AI-related borrowing is one of 2026's central AI-investing
questions.

**Wrote** `DESIGN.md` (data, answer key, agents, MCP servers, local models, evaluation, ten-week
plan) and `docs/feasibility.md` (what is verified, what is not, pass/fail lines).

**Verified against live SEC data** (`scripts/probe_debt_filings.py`):
- 25-company AI universe resolves on EDGAR (`universe_draft.json`).
- Jan 2025 – Sep 2026: 70 new-debt 8-Ks, 123 material-agreement 8-Ks, 130 prospectus supplements,
  63 term sheets, and 173 quarterly/annual reports to grade against.
- 23 of 25 companies tag debt per instrument; Meta per offering; Oracle totals only.
- The SEC's monthly notes data holds the per-instrument answer key in bulk; the quarterly
  statement-only files do not.

**Set up** the folder with all bulky files kept outside the repo.

**Open**
- F0: professor sign-off on fit and scope.
- F1–F4: bond matching across reports, how much change is announced, headroom over carry-forward,
  local model on the GPU.
