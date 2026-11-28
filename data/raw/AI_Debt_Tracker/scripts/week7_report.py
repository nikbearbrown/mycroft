"""Week 7: score the v1 unattended dev run (`scripts/run_week7.py run`) → docs/v1_run.md.

Rows, all on the same AI-25 dev episodes and graded with this week's grader (P59):

  v1                    the unattended run: agent start, investigators with the older-filing search, everything live
  Week 6 agent start    `week6/episodes_agent_inv` re-graded (Week 6's code; readings reused from Week 5)
  Week 6 oracle start   `week6/episodes_oracle_inv` re-graded (the opening ledger borrowed from the key)
  B0                    carry forward, from B0's own opening report

Also: the opening-ledger reader on the same 94 reports as Week 6 with the model's answers held fixed
(`opening_w7.py`), the v1 run's own opening readings graded against their reports, the self-catch rate, the
investigators, P65, the signals and their contract, cost, and the run's own record (crashes, wall time).
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from ai_debt_tracker import config
from ai_debt_tracker.eval.grader import summarise, total_debt
from ai_debt_tracker.signals import contract
from episodes_report import pct
from week6_report import (Records, _l1_row, _selfcatch, _total_ok, additions, grade_all, l1_pair, manifest, pts,
                          wrong)

ROOT = Path(__file__).resolve().parents[1]
D = config.data_dir()
V1 = D / "week7" / "v1"
RUNS = {"agent6": D / "week6" / "episodes_agent_inv", "oracle6": D / "week6" / "episodes_oracle_inv",
        "v1": V1 / "episodes"}
NAMES = {"v1": "**v1** (agent start, unattended)", "agent6": "Week 6 agent start", "oracle6": "Week 6 oracle start",
         "b0": "B0 (carry forward)"}


def load(d: Path) -> dict:
    out = {}
    for p in sorted(d.glob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        out[r["episode"]] = r
    return out


def opening_numbers() -> dict:
    import opening_w7
    return opening_w7.numbers()


def v1_opening(rec) -> dict:
    """The v1 run's own opening readings (model asked afresh), graded against the reports they read."""
    from opening_eval import grade_reading
    res, totals = [], []
    for p in sorted((V1 / "opening").glob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        try:
            target = rec(r["adsh"])
        except Exception:  # noqa: BLE001 — a report the key does not hold (an amendment) is not graded
            continue
        if not target.get("instruments") and not target.get("totals"):
            continue
        g = grade_reading(target, r) | {"episode": r["adsh"]}
        res.append(g)
        if "total_debt" in g["l3"]:
            totals.append(g["l3"]["total_debt"]["ok"])
    s = summarise(res)
    return {"summary": s, "reports": len(res), "total_ok": sum(totals), "total_graded": len(totals)}


def cost(run: dict) -> dict:
    tri = [json.loads(p.read_text(encoding="utf-8")) for p in (V1 / "triage").glob("*.json")]
    rds = [json.loads(p.read_text(encoding="utf-8")) for p in (V1 / "readings").glob("*.json")]
    ops = [json.loads(p.read_text(encoding="utf-8")) for p in (V1 / "opening").glob("*.json")]
    inv = [f for r in run.values() for f in r.get("findings", [])]
    return {"filings_triaged": len(tri), "triage_model": sum(t.get("decided_by") == "model" for t in tri),
            "triage_min": sum(t.get("seconds") or 0 for t in tri) / 60,
            "filings_read": len(rds), "read_min": sum(r.get("seconds") or 0 for r in rds) / 60,
            "openings": len(ops), "opening_min": sum(o.get("seconds") or 0 for o in ops) / 60,
            "investigations": len(inv), "inv_min": sum(f.get("seconds") or 0 for f in inv) / 60,
            "older_opened": sum(r.get("cache", {}).get("older filings opened", 0) for r in run.values())}


def score() -> int:
    man = manifest()
    runs = {k: load(v) for k, v in RUNS.items()}
    runs = {k: v for k, v in runs.items() if v}
    rec = Records({int(e["cik"]) for e in man.values()})
    grades = grade_all(runs, man, rec)          # B0 from the first run's opening report: Week 6's, B0's own choice
    sums = {k: summarise(list(v.values())) for k, v in grades.items()}
    summary = json.loads((V1 / "run_summary.json").read_text(encoding="utf-8"))
    nums = opening_numbers()
    v1o = v1_opening(rec)
    write(runs, grades, sums, man, rec, summary, nums, v1o)
    print(json.dumps({k: {kk: vv for kk, vv in s.get("l1", {}).items() if kk in ("recall", "precision")}
                      for k, s in sums.items()}, indent=1, default=str))
    return 0


def write(runs, grades, sums, man, rec, summary, nums, v1o):
    v1 = runs["v1"]
    n_eps = len(man)
    sig_ok = sum(r.get("signal_contract", {}).get("valid", False) for r in v1.values())
    sector = json.loads((V1 / "sector_index.json").read_text(encoding="utf-8"))
    sect_bad = sum(bool(v) for v in sector["validation"].values())
    crashes = summary["crashes"]
    sessions = summary.get("sessions", [])
    wall = sum(s["wall_seconds"] for s in sessions)
    L = ["# v1 — the whole dev window, unattended — week 7\n",
         "> Generated by `scripts/run_week7.py score` (`scripts/week7_report.py`). The run: `$AI_DEBT_DATA/week7/v1/` "
         "(episodes, signal records, the sector index, the run log). What v1 is: `manifests/v1_freeze.json`. Intervals "
         "are 95% bootstrap over episodes; differences are paired.\n",
         "## The week 7 check\n",
         "DESIGN.md §11: *dev window completes overnight with no crashes; signal contract validates.*\n",
         f"- **Completed: {len(v1)} of {n_eps} dev episodes, {len(crashes)} crashes**, in {wall / 60:.0f} minutes of wall "
         f"time over {len(sessions)} session(s), {summary['workers']} companies at a time "
         f"(at most {summary['max_concurrent_companies']} ran together), one model slot. Nothing was reused from earlier "
         "weeks: every triage decision, reading, opening ledger and investigation was made in this run.",
         f"- **Signal contract** (`contracts/signals_v1.schema.json`, draft 1.0): **{sig_ok} of {len(v1)}** company-quarter "
         f"records validate; **{len(sector['records']) - sect_bad} of {len(sector['records'])}** sector-quarter records "
         "validate.\n"]
    bad_sig = {k: r["signal_contract"]["problems"] for k, r in sorted(v1.items())
               if not r.get("signal_contract", {}).get("valid", False)}
    if bad_sig:
        L.append("Records the contract refused (the check is not met while any is listed):\n")
        for k, probs in bad_sig.items():
            L.append(f"- `{k}` ({v1[k].get('company', '')}): {'; '.join(probs)}")
        L.append("\nA negative total is not a schema slip: the ledger subtracted more loan repayments than the opening "
                 "report held (P68, open; v1 is frozen). The record is still in the sector index, so that quarter's "
                 "sector total is understated by it.\n")
    if crashes:
        L.append("Crashes: " + "; ".join(f"{c['episode']}: {c['error'][:120]}" for c in crashes) + "\n")

    # ---- accuracy
    L += ["## Accuracy — every run on the same episodes\n",
          "| Run | Recall | Precision | Principal right | Exact | New bonds caught | Removed caught |",
          "|---|---|---|---|---|---|---|"]
    for k in ("v1", "agent6", "oracle6", "b0"):
        if k in sums and sums[k].get("l1"):
            L.append(_l1_row(NAMES[k], sums[k]))
    d6 = l1_pair(grades["v1"], grades["agent6"])
    db = l1_pair(grades["v1"], grades["b0"])
    do = l1_pair(grades["v1"], grades["oracle6"])
    L += ["", f"v1 against Week 6's agent start, paired: recall {pts(d6[0])}, precision {pts(d6[1])}.",
          f"v1 against B0, paired: recall {pts(db[0])}, precision {pts(db[1])}.",
          f"v1 against Week 6's oracle start (the opening ledger borrowed from the key): recall {pts(do[0])}, precision "
          f"{pts(do[1])}. This is what is left of the A4 gap.\n",
          "| Run | L2 offering recall | L2 precision | Total debt within 2% |", "|---|---|---|---|"]
    for k in ("v1", "agent6", "oracle6", "b0"):
        l2 = sums[k].get("l2")
        ok, n = _total_ok(grades[k])
        L.append(f"| {NAMES[k]} | {pct(l2['recall']) if l2 else '—'} | {pct(l2['precision']) if l2 else '—'} | {ok} of {n} |")
    L += ["", "Every row is graded with this week's P59 fix, so Week 6's rows differ slightly from "
          "[`agent_start.md`](agent_start.md). v1 reads the company's latest report the cut-off allows; Week 6 and B0 "
          "read B0's choice, which walks back by the answer key's itemisation for annual-only itemisers.\n"]

    # ---- the opening reader
    w6, w7 = nums["week6"]["model"], nums["week7"]["model"]
    vs = v1o["summary"].get("l1", {})
    L += ["## The opening-ledger reader (P62–P64)\n",
          "On the same 94 opening reports as Week 6, with the model's Week 6 answers reused wherever code offers it the "
          "same tables (13 reports whose candidate tables changed were asked again), so the difference is the code:\n",
          "| | Recall (L1) | Precision | Principal right | Exact | Total debt within 2% |", "|---|---|---|---|---|---|",
          f"| Week 6 | {pct(w6['l1_recall'])} | {pct(w6['l1_precision'])} | {pct(w6['l1_principal'])} | {w6['l1_exact']} | "
          f"{w6['total_ok']} of {w6['total_graded']} |",
          f"| **Week 7** (P62–P64) | {pct(w7['l1_recall'])} | {pct(w7['l1_precision'])} | {pct(w7['l1_principal'])} | "
          f"{w7['l1_exact']} | {w7['total_ok']} of {w7['total_graded']} |",
          f"| v1 run (model asked afresh; the agent's own choice of report) | {pct(vs['recall']) if vs else '—'} | "
          f"{pct(vs['precision']) if vs else '—'} | {pct(vs['principal_accuracy']) if vs else '—'} | "
          f"{vs.get('exact_episodes', '—')} | {v1o['total_ok']} of {v1o['total_graded']} |", "",
          "- **P62** — a debt table continued on the next page is a second table, and the model did not always list "
          "its rows (Broadcom: 23 of about 40 notes on one run). A candidate table the model named nothing from, with at "
          "least three rows stating a coupon and a year, is now read by code.",
          "- **P63** — Snowflake prints its convertible notes in a table of carrying values beside fair values, which "
          "the reader scored as off-topic; and its header starts with \"Principal\". Both fixed.",
          "- **P64** — total debt came from whatever row the model named (often long-term debt without the current "
          "portion). Now a row labelled total debt or principal is kept, and otherwise code sums the balance sheet's "
          "debt lines.",
          "These were found on Week 6's dev readings and fixed on dev, so the Week 7 row is not an independent estimate; "
          "the test split (week 8) is.\n"]

    # ---- investigators, P65
    lg = Counter(c["change"] for r in v1.values() for c in r["ledger"]["meta"]["log"])
    fs = [f for r in v1.values() for f in r.get("findings", [])]
    by = Counter((f["type"], "settled" if f.get("amendment") else "open") for f in fs)
    older = [f for f in fs if f["resolution"].startswith("found in an older filing")]
    left = Counter(q["type"] for r in v1.values() for q in r["checks"]["questions"])
    L += ["## Investigators and the questions\n",
          f"**P65** (engine): an amount with no coupon and no maturity is a denomination when under $1 m "
          f"({lg.get('denomination, not a bond (P65)', 0)} this run) or a deal's total when the same filing prices its "
          f"tranches ({lg.get('offering total, not a bond (P65)', 0)}); neither is a question any more.\n",
          "| Question | Investigated | Settled | Left open |", "|---|---|---|---|"]
    for t in sorted({t for t, _ in by}):
        L.append(f"| {t} | {by[(t, 'settled')] + by[(t, 'open')]} | {by[(t, 'settled')]} | {by[(t, 'open')]} |")
    L += ["", f"**The older-filing search** (code: prospectuses, term sheets and 8-Ks reporting a new obligation from "
          f"the 12 years before the window): {len(older)} exits of bonds the opening ledger did not hold were found in "
          f"an older filing and taken off total debt; "
          f"{sum(1 for f in fs if f['type'] == 'exit_of_unknown' and not f.get('amendment'))} stayed open. Open at the "
          f"end: " + ", ".join(f"{k} {v}" for k, v in left.most_common()) + ".\n"]
    if older:
        L.append("Found: " + "; ".join(f"{f['event']} → {f['resolution'][len('found in an older filing: '):]}"
                                       for f in older[:12]) + ".\n")

    # ---- self-catch
    sc = _selfcatch(v1, grades["v1"])
    sc6 = _selfcatch(runs["agent6"], grades["agent6"])
    L += ["## Self-catch rate\n",
          f"v1: of the {sc['wrong']} episodes that ended wrong, the checks flagged **{sc['caught']}** "
          f"({sc['caught'] / max(sc['wrong'], 1):.0%}); they flagged {sc['alarms']} of the {sc['right']} that ended right. "
          f"Week 6 agent start, re-graded: {sc6['caught']} of {sc6['wrong']}, and {sc6['alarms']} of {sc6['right']}.\n"]

    # ---- signals
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((V1 / "signals").glob("*.json"))]
    nc = Counter(k for s in recs for k in s["not_computed"])
    L += ["## Signals (DESIGN.md §4.2)\n",
          f"Computed by code from each closing ledger (`signals/compute.py`): {len(recs)} company-quarter records and "
          f"{len(sector['records'])} sector-quarter records. Not computed: "
          + ", ".join(f"{k} in {v}" for k, v in nc.most_common()) + ". The maturity wall is known to the year only; the "
          "contract says so.\n",
          "| Quarter end | Companies | Total debt ($ bn) | Bonds ($ bn) | Net new borrowing ($ bn) |", "|---|---|---|---|---|"]
    for s in sector["records"]:
        a = s["groups"]["all"]
        L.append(f"| {s['quarter_end']} | {a['companies']} | {a['total_debt_usd'] / 1e9:,.1f} | {a['bonds_usd'] / 1e9:,.1f} | "
                 f"{a['net_new_borrowing_usd'] / 1e9:+,.1f} |")
    L.append("\nQuarter ends differ by fiscal calendar, so a row holds only the companies whose quarter ended that day. "
             "These are the tracker's numbers, not the reports'; how far they are from the reports is the accuracy above.\n")

    # ---- cost
    c = cost(v1)
    L += ["## Cost\n",
          f"- Triage: {c['filings_triaged']} filings, {c['triage_model']} decided by the model, {c['triage_min']:.1f} model-minutes.",
          f"- Event reader: {c['filings_read']} filings, {c['read_min']:.1f} model-minutes.",
          f"- Opening-ledger reader: {c['openings']} reports, {c['opening_min']:.1f} model-minutes.",
          f"- Investigators: {c['investigations']} questions, {c['inv_min']:.1f} minutes; {c['older_opened']} older filings "
          "opened.",
          f"- Wall time: {wall / 60:.0f} minutes for {len(v1)} episodes.\n"]

    # ---- Week 6's three additions
    L += ["## The three additions Week 6 left undiagnosed\n",
          "- **Applied Digital, 2.75% 2030, $450 m** (Nov 2024 convertible): the bond is real and in the report; the key "
          "tags it as *Convertible Notes* with no maturity, so it cannot be keyed by year (the P39 kind). The grader's "
          "P39 rule already sets such a bond aside at L1; Week 6's list counted it by a simpler test. Not an agent error.",
          "- **Digital Realty, 3.875% 2033, €850 m**: the report holds this bond, keyed in dollars ($941 m, a translation "
          "with no currency in its label). The opening ledger held it in dollars; the reader read the euro note; the "
          "engine holds a bond only in the same currency, so it was added a second time. **P66, an agent defect, open** "
          "(v1 is frozen; it is a week 9 candidate).",
          "- **Cipher Mining, 1.75% 2030, $150 m** (May 2025 convertible): the key's member is *Convertible Notes, 2023*, "
          "and the key reads 2023 as its maturity year, so the bond cannot match. **P67, an answer-key defect, open.** The "
          "key's $172.5 m also includes the banks' option, which was exercised; the tracker's $150 m does not (P58 keeps "
          "an option out until it is exercised, and nothing in the window said it was).\n"]

    # ---- who decided what
    L += ["## Who decided what\n",
          "Which filings are about debt, what each announces, which table rows are instruments and which passage states "
          "a missing value are `qwen3:4b`'s judgments (P8), flagged in every record. Every number in a ledger and in a "
          "signal was parsed or computed by code from a cited passage, table cell or ledger row. The older-filing search "
          "is code. The diagnoses of Week 6's additions are Claude's reading, a judgment. Nothing here has been reviewed "
          "by a person.\n"]
    (ROOT / "docs" / "v1_run.md").write_text("\n".join(L) + "\n", encoding="utf-8")
