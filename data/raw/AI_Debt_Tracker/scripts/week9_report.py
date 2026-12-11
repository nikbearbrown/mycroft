"""Week 9 reports: v2 against v1 and B0 on the dev split (`docs/v2_dev.md`) and on the test split (`docs/v2_test.md`).

  score_dev   grades `$AI_DEBT_DATA/week9/dev_v2/` (v2, this week's code) and `$AI_DEBT_DATA/week7/v1/` (v1, as run in
              Week 7) on the same 95 AI-25 dev episodes against the answer key, with B0 rebuilt from the same opening
              report; the opening readings on their own (the same reports, graded against their own key records); the
              signal contract; the self-checks. Paired 95% bootstrap intervals on the same episodes (§9.5).
  score_test  grades v2's single test run (`$AI_DEBT_DATA/week9/test_v2/`) with Week 8's grading (`week8_report.grade`)
              against v1's test run and Week 8's B0 and B1 on the same 400 episodes, overall, AI-25 and generalisation
              set; classifies v2's and v1's failures (§9.6). Run: `python scripts/week9_report.py score-test`. This
              script is not in the v2 freeze: it only reads the run's saved records.

Every number in the written report comes from these files; nothing is typed by hand.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from ai_debt_tracker import config
from ai_debt_tracker.eval.grader import summarise
from episodes_report import pct
from week6_report import Records, _selfcatch, _total_ok, grade_all, l1_pair, load as load6, manifest, pts

ROOT = Path(__file__).resolve().parents[1]
D = config.data_dir()
V1, V2 = D / "week7" / "v1", D / "week9" / "dev_v2"
NAMES = {"v1": "v1 (Week 7, as run)", "v2": "**v2** (this week's code)", "b0": "B0 (carry forward)"}


def load(d: Path) -> dict:
    out = {}
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        r = json.loads(p.read_text(encoding="utf-8"))
        out[r["episode"]] = r
    return out


def opening_grades(cache: Path, rec, only: set | None = None) -> dict:
    """The run's opening readings, each graded against the key's record of the report it read; `only` keeps
    the comparison to the same report files."""
    from opening_eval import grade_reading
    res, tot = [], []
    for p in sorted((q for q in (cache / "opening").glob("*.json") if only is None or q.name in only)):
        r = json.loads(p.read_text(encoding="utf-8"))
        try:
            target = rec(r["adsh"])
        except Exception:  # noqa: BLE001 — a report the key does not hold is not graded
            continue
        if not target.get("instruments") and not target.get("totals"):
            continue
        g = grade_reading(target, r) | {"episode": r["adsh"]}
        res.append(g)
        if "total_debt" in g["l3"]:
            tot.append(g["l3"]["total_debt"]["ok"])
    s = summarise(res)
    years = sum(bool(i.get("maturity_year")) for p in (q for q in (cache / "opening").glob("*.json") if only is None or q.name in only)
                for i in json.loads(p.read_text(encoding="utf-8"))["instruments"])
    col = sum(bool(i.get("maturity_year_from")) for p in (q for q in (cache / "opening").glob("*.json") if only is None or q.name in only)
              for i in json.loads(p.read_text(encoding="utf-8"))["instruments"])
    p70 = sum("replaced_total" in (json.loads(p.read_text(encoding="utf-8")).get("totals_source") or {})
              for p in (q for q in (cache / "opening").glob("*.json") if only is None or q.name in only))
    return {"summary": s, "reports": len(res), "total_ok": sum(tot), "total_graded": len(tot),
            "with_due_year": years, "year_from_column": col, "p70_replaced": p70}


def changed_totals(rec, v1: Path = V1, v2: Path = V2) -> list[dict]:
    """Every opening report whose chosen total differs between v1 and v2, graded against the key where it can be."""
    from opening_eval import grade_reading
    out = []
    for p in sorted((v2 / "opening").glob("*.json")):
        b, q = json.loads(p.read_text(encoding="utf-8")), v1 / "opening" / p.name
        if not q.exists():
            continue
        a = json.loads(q.read_text(encoding="utf-8"))
        if (a.get("totals") or {}).get("total_debt") == (b.get("totals") or {}).get("total_debt"):
            continue
        row = {"adsh": b["adsh"], "period": b.get("period"), "v1": (a.get("totals") or {}).get("total_debt"),
               "v2": (b.get("totals") or {}).get("total_debt"), "why": (b.get("totals_source") or {}).get(
                   "replaced_source") and "P70" or "P72", "truth": None, "e1": None, "e2": None}
        try:
            t = rec(b["adsh"])
            g1, g2 = grade_reading(t, a)["l3"].get("total_debt"), grade_reading(t, b)["l3"].get("total_debt")
        except Exception:  # noqa: BLE001 — not in the key: not graded
            g1 = g2 = None
        if g1 and g2:
            row |= {"truth": g2["truth"], "e1": g1["error_pct"], "e2": g2["error_pct"]}
        out.append(row)
    return out


# §9.6 — every remaining failure in one class, by code. A class names what the records show; the §9.6 name beside it
# is the taxonomy entry it falls under. Where code cannot tell (a missed filing vs a filing that never existed),
# the class says so and the episode list is what a human reads.
TAXONOMY = {
    "opening: bond in the start report, not in the opening ledger": "(reading the opening debt note; not in §9.6's list)",
    "opening: the start report itemises no bonds (annual-only itemiser), bond not in the opening ledger":
        "(reading the opening debt note; not in §9.6's list)",
    "new bond in the quarter, not added": "missed announcement / unannounced debt",
    "bond held at the start, removed or changed by the agent": "repayment of unknown bond / partial redemption "
                                                                "treated as full",
    "bond added that the report does not hold": "tranche split / wrong document family / answer-key problem",
    "bond kept that the report no longer holds": "tender result missed / repayment missed",
    "bond in the opening ledger the key does not hold": "(reading the opening debt note) / answer-key problem",
    "total wrong: the opening total was already outside 2%": "(reading the opening debt note)",
    "total wrong: the opening total was right, the quarter's changes were not": "draw/capacity confusion / "
                                                                               "partial redemption / unannounced debt",
    "total wrong: no opening total to check": "(needs a human)",
}


def classify(run: dict, grades: dict, man: dict, rec) -> dict:
    """Every L1 miss and extra, and every total outside 2%, in one TAXONOMY class (code only; first match wins)."""
    from ai_debt_tracker.eval.grader import TOTAL_TOL, _bond_cost, _close, assign, truth_bonds
    from ai_debt_tracker.eval.answer_key import grading_level
    from opening_eval import grade_reading
    cls = {k: {"items": 0, "episodes": set()} for k in TAXONOMY}

    def put(k, ep, n=1):
        if n:
            cls[k]["items"] += n
            cls[k]["episodes"].add(ep)
    for ep, g in grades.items():
        r, e = run[ep], man[ep]
        target, start = rec(e["target_adsh"]), rec(e["start_adsh"])
        if "l1" in g:
            truth = truth_bonds(target)
            prev = truth_bonds(start) if grading_level(start)["level"] == "L1" else []
            opening = [i for i in r.get("opening_ledger") or [] if i.get("kind") == "bond"]
            bonds = [i for i in r["ledger"]["instruments"] if i.get("kind") == "bond"]
            matched = {a for a, _ in assign(truth, bonds, _bond_cost)}
            in_prev = {a for a, _ in assign(truth, prev, _bond_cost)}
            prev_in_open = {a for a, _ in assign(prev, opening, _bond_cost)}
            t2p = dict(assign(truth, prev, _bond_cost))
            in_open = {a for a, _ in assign(truth, opening, _bond_cost)}
            for k in range(len(truth)):
                if k in matched:
                    continue
                if not prev:          # the start report is L3: there is no itemised start to place the bond against
                    put("opening: the start report itemises no bonds (annual-only itemiser), bond not in the opening "
                        "ledger" if k not in in_open else "bond held at the start, removed or changed by the agent", ep)
                elif k not in in_prev:
                    put("new bond in the quarter, not added", ep)
                elif t2p[k] not in prev_in_open:
                    put("opening: bond in the start report, not in the opening ledger", ep)
                else:
                    put("bond held at the start, removed or changed by the agent", ep)
            extra = g["l1"]["extra"]
            if extra > 0:
                cols = {c for _, c in assign(truth, bonds, _bond_cost)}
                un = [i for c, i in enumerate(bonds) if c not in cols]
                in_start = {c for _, c in assign(prev, un, _bond_cost)}
                kinds = ["bond added that the report does not hold" if str(i.get("id", "")).startswith("new-")
                         else "bond kept that the report no longer holds" if c in in_start
                         else "bond in the opening ledger the key does not hold" for c, i in enumerate(un)]
                # the grader excuses some unmatched bonds (offerings, unkeyed instruments): count only `extra` of
                # them, added bonds first
                for k in sorted(kinds, key=lambda x: x != "bond added that the report does not hold")[:extra]:
                    put(k, ep)
        t = g["l3"].get("total_debt")
        if t is not None and not t["ok"]:
            try:
                st = rec((r.get("opening") or {}).get("adsh"))
            except KeyError:          # an opening report the key does not hold (e.g. a 10-Q/A with no debt table)
                st = None
            ot = (r.get("opening_totals") or {}).get("total_debt")
            sk = (grade_reading(st, {"instruments": [], "totals": {"total_debt": ot}})["l3"].get("total_debt")
                  if st and ot is not None else None)
            if sk is None:
                put("total wrong: no opening total to check", ep)
            elif not sk["ok"]:
                put("total wrong: the opening total was already outside 2%", ep)
            else:
                put("total wrong: the opening total was right, the quarter's changes were not", ep)
    return {k: {"items": v["items"], "episodes": sorted(v["episodes"])} for k, v in cls.items()}


def classify_md(c: dict, run_name: str) -> list[str]:
    L = [f"## Remaining failures, classified (§9.6) — {run_name}", "",
         "Each failure is put in one class by code (first match wins); the §9.6 entry it falls under is beside it.",
         "The classes say where in the pipeline a failure arose, not why — that is a human reading of the episodes",
         "listed in the run's record.", "",
         "| Class (code) | §9.6 entry | Items | Episodes |", "|---|---|---|---|"]
    L += [f"| {k} | {TAXONOMY[k]} | {v['items']} | {len(v['episodes'])} |" for k, v in c.items()]
    return L + [""]


def contract_and_checks(run: dict) -> dict:
    bad = [r["episode"] for r in run.values() if not r["signal_contract"]["valid"]]
    neg = [r["episode"] for r in run.values() if (r["ledger"].get("meta") or {}).get("total_below_zero") is not None]
    capped = sum(1 for r in run.values() for q in (r["checks"].get("questions") or [])
                 if q.get("type") == "repayment_above_loans_held")
    flags = Counter(f["check"] for r in run.values() for f in r["checks"]["flags"])
    return {"invalid": bad, "withheld_below_zero": neg, "repayments_capped": capped, "flags": dict(flags)}


def score_dev() -> int:
    man = manifest()
    runs = {"v1": load(V1 / "episodes"), "v2": load(V2 / "episodes")}
    if not runs["v2"]:
        print("no v2 dev episodes yet: run `run_week9.py dev` first")
        return 2
    common = sorted(set(runs["v1"]) & set(runs["v2"]))
    runs = {k: {ep: v[ep] for ep in common} for k, v in runs.items()}
    rec = Records({int(e["cik"]) for e in man.values()})
    # B0 is rebuilt from Week 6's agent-start openings, as in Weeks 7 and 8 (grade_all takes B0 from its first
    # run): v1/v2 sometimes open a filing with no debt table, which the answer key does not carry.
    a6 = load6("agent_inv")
    first = {"b0src": {ep: a6[ep] for ep in common if ep in a6}}
    grades = grade_all({**first, "v2": runs["v2"], "v1": runs["v1"]}, man, rec)
    grades.pop("b0src")
    sums = {k: summarise(list(v.values())) for k, v in grades.items()}
    same = {q.name for q in (V1 / "opening").glob("*.json")}
    op1, op2 = opening_grades(V1, rec), opening_grades(V2, rec, same)
    op2["annual_new"] = sum(q.name not in same for q in (V2 / "opening").glob("*.json"))
    op2["changed"] = changed_totals(rec)
    fails = classify(runs["v2"], grades["v2"], man, rec)
    (D / "week9" / "dev_v2" / "failures.json").write_text(json.dumps(fails, indent=1), encoding="utf-8")
    cc = {k: contract_and_checks(v) for k, v in runs.items()}
    sc = {k: _selfcatch(runs[k], grades[k]) for k in runs}
    summary = json.loads((V2 / "run_summary.json").read_text(encoding="utf-8"))
    write(runs, grades, sums, op1, op2, cc, sc, summary, len(common), fails)
    print(json.dumps({k: {kk: vv for kk, vv in s.get("l1", {}).items() if kk in ("recall", "precision")}
                      for k, s in sums.items()}, indent=1, default=str))
    return 0


def _row(name, s, g):
    l1 = s.get("l1", {})
    ch = l1.get("changes", {})
    new = f"{round(ch['added_recall'][0] * ch['added'])} of {ch['added']}" if ch and ch.get("added") else "—"
    gone = f"{round(ch['removed_recall'][0] * ch['removed'])} of {ch['removed']}" if ch and ch.get("removed") else "—"
    ok, n = _total_ok(g)
    return (f"| {name} | {l1.get('episodes', 0)} | {pct(l1['recall']) if l1 else '—'} | "
            f"{pct(l1['precision']) if l1 else '—'} | {new} | {gone} | {ok} of {n} |")


def _m(usd):
    return "—" if usd is None else f"${usd / 1e6:,.0f}m"


def _e(x):
    return "—" if x is None else f"{x:+.1f}%"


def write(runs, grades, sums, op1, op2, cc, sc, summary, n, fails):
    p73 = {"switched": sorted(f"{r['company']} {r['quarter_end']}" for r in runs['v2'].values()
                              if r.get('opening_bonds_from'))}
    rec_v1, pre_v1 = l1_pair(grades["v2"], grades["v1"])
    rec_b0, pre_b0 = l1_pair(grades["v2"], grades["b0"])
    o1, o2 = op1["summary"].get("l1", {}), op2["summary"].get("l1", {})
    sess = summary.get("sessions", [])
    L = ["# v2 on dev — Week 9's improvement round, measured before the test split",
         "",
         "> Generated by `scripts/run_week9.py score-dev` (`scripts/week9_report.py`). Dev split only; the test split",
         "> was not opened for any of this. Model judgments are flagged in every record (P8).",
         "",
         "## What changed (v1 → v2)",
         "",
         "- **P69** — a due year printed in its own column (a header naming the maturity) is read by code when the",
         "  label states none. Found on IBM's dev reports (`3.4% | 2024 | $1`).",
         "- **P72** — header dates in figures (`6/30/2024`) name the period-end column; v1 read IBM's amounts from the",
         "  prior year-end column. An unlabelled subtotal row (`$56,531 | $56,546`) is read from its period-end cell.",
         "- **P70** — a chosen total under half of the bonds read (with a coupon and a due year) is replaced by their",
         "  sum, and the record keeps both numbers.",
         "- **P68** — a loan repayment moves total debt by no more than the loans held (opening loans plus loans drawn",
         "  in the window); the rest becomes an open question. A total below zero is withheld (null) and flagged by a",
         "  new self-check, `no_negative_total`.",
         "- **P73** — when the latest report is quarterly and lists under half the bonds of the last annual report,",
         "  the opening ledger takes its bonds from the annual report (bonds due before the quarter end are swept, as",
         "  B0 does) and keeps the latest report's loans and total. Found by this report's failure classes (Oracle,",
         "  Intel, Cipher Mining); decided by Om Mali on 2026-12-10. Not when the latest report lists offerings: they",
         "  hold the annual report's notes already.",
         "",
         "## How v2 was run on dev",
         "",
         f"{summary['completed']} of {summary['episodes']} episodes, {len(summary['crashes'])} crashes, "
         f"{sum(s['wall_seconds'] for s in sess) / 60:.1f} minutes over {len(sess)} session(s). v1's triage decisions",
         "and readings were copied in (that code did not change); every opening report was re-read with v2's code,",
         "reusing v1's model answer where code offered the model the same tables; the investigators ran live. So the",
         "difference below is the code's, apart from the investigators' run-to-run variance. For P73 each quarterly",
         f"opening was checked against the last annual report ({op2['annual_new']} annual reports v1 never opened were "
         f"read); the bonds came from the annual report in {len(p73['switched'])} episode(s): "
         f"{', '.join(p73['switched']) or 'none'}.",
         "",
         "## Episodes (graded like Week 7)",
         "",
         "| Run | L1 episodes | L1 recall | L1 precision | New bonds caught | Removed caught | Total debt within 2% |",
         "|---|---|---|---|---|---|---|",
         _row(NAMES["v2"], sums["v2"], grades["v2"]),
         _row(NAMES["v1"], sums["v1"], grades["v1"]),
         _row(NAMES["b0"], sums["b0"], grades["b0"]),
         "",
         f"Paired on the same {n} episodes (L1 ones): v2 − v1 recall {pts(rec_v1)}, precision {pts(pre_v1)};",
         f"v2 − B0 recall {pts(rec_b0)}, precision {pts(pre_b0)}.",
         "",
         "Offering-level episodes (L2, graded per offering): " + "; ".join(
             f"{k} recall {pct(sums[k]['l2']['recall'])}, precision {pct(sums[k]['l2']['precision'])}"
             for k in ("v2", "v1", "b0") if sums[k].get("l2")) + ".",
         "L2 episodes whose grade changed: " + ("; ".join(
             f"{runs['v2'][ep]['company']} {runs['v2'][ep]['quarter_end']} — matched {grades['v1'][ep]['l2']['matched']} "
             f"of {grades['v1'][ep]['l2']['truth']} both times, ledger units {grades['v1'][ep]['l2']['ledger']} → "
             f"{grades['v2'][ep]['l2']['ledger']}" + (" (P73: bonds from the annual report)"
                                                      if runs['v2'][ep].get('opening_bonds_from') else "")
             for ep in sorted(grades["v2"]) if "l2" in grades["v2"][ep] and "l2" in grades["v1"].get(ep, {})
             and grades["v2"][ep]["l2"]["ledger"] != grades["v1"][ep]["l2"]["ledger"]) or "none") + ".",
         "An L2 key holds offerings, not single notes, so notes listed one by one count against precision even when",
         "they are real. Om Mali checked Meta's 2023 10-K on 2026-12-10: the notes are its own debt note's list. A",
         "latest report that lists offerings is not switched (Meta 2024-12-31 had listed $18.5 bn twice).",
         "",
         "## The opening readings on their own",
         "",
         "The same report files for both (the annual reports read for P73 are not in this table).",
         "",
         "| Code | Reports | L1 recall | L1 precision | Total debt within 2% | Instruments with a due year |",
         "|---|---|---|---|---|---|",
         f"| v1 | {op1['reports']} | {pct(o1['recall']) if o1 else '—'} | {pct(o1['precision']) if o1 else '—'} | "
         f"{op1['total_ok']} of {op1['total_graded']} | {op1['with_due_year']} |",
         f"| **v2** | {op2['reports']} | {pct(o2['recall']) if o2 else '—'} | {pct(o2['precision']) if o2 else '—'} | "
         f"{op2['total_ok']} of {op2['total_graded']} | {op2['with_due_year']} ({op2['year_from_column']} from a "
         f"maturity column, P69) |",
         "",
         f"P70 replaced {op2['p70_replaced']} opening total(s). Every opening total that changed:",
         "",
         "| Report | Period | v1 total | v2 total | Fix | Key's total | v1 error | v2 error |",
         "|---|---|---|---|---|---|---|---|",
         *[f"| {c['adsh']} | {c['period']} | {_m(c['v1'])} | {_m(c['v2'])} | {c['why']} | {_m(c['truth'])} | "
           f"{_e(c['e1'])} | {_e(c['e2'])} |" for c in op2["changed"]],
         "",
         "A total is graded only where the key holds one; '—' means the key has none for that report.",
         "",
         "## Signal contract and self-checks",
         "",
         "| Run | Records refused by the contract | Totals withheld below zero (P68) | Loan repayments capped (P68) | "
         "Self-catch (wrong episodes flagged) |",
         "|---|---|---|---|---|",
    ]
    for k in ("v2", "v1"):
        c, s = cc[k], sc[k]
        L.append(f"| {NAMES[k]} | {len(c['invalid'])} {('(' + ', '.join(c['invalid']) + ')') if c['invalid'] else ''} | "
                 f"{len(c['withheld_below_zero'])} | {c['repayments_capped']} | {s['caught']} of {s['wrong']} |")
    L += [""] + classify_md(fails, "v2 on dev") + [
          "The episodes in each class are in `week9/dev_v2/failures.json` (data folder).",
          "",
          "## Limits",
          "",
          "- Dev is where these fixes were found, so these are not independent estimates; the test split, run once as",
          "  v2 after a human approves the freeze, is the measurement (§9.5).",
          "- The dev split is the AI-25 only. Week 8's largest loss (P69) was in the generalisation set, which has no",
          "  dev episodes: how much P69 recovers there is known only from the test run.",
          "- P69 reads a due year from a maturity column only. A year in the row label is still read by the existing",
          "  label parser; labels that name a series year ('2024 USD Notes') are not read as a due year (decided by",
          "  Om Mali on 2026-12-10: a lone year in a label is left unread).",
          "- P73 does not recover bonds issued between the annual report and the window: the filings in between are",
          "  not read.",
          ""]
    (ROOT / "docs" / "v2_dev.md").write_text("\n".join(L), encoding="utf-8")


# ------------------------------------------------------------------------------------ the test split
T1, T2, W8 = D / "week8" / "test_v1", D / "week9" / "test_v2", D / "week8"
TNAMES = {"v2": "**v2** (Week 9, run once)", "v1": "v1 (Week 8, as run)", "b0": "B0 carry forward",
          "b1": "B1 regex, applied naively"}


def score_test() -> int:
    import week8_report as w8
    man = w8.manifest()
    runs = {"v2": load(T2 / "episodes"), "v1": load(T1 / "episodes"), "b0": load(W8 / "b0"), "b1": load(W8 / "b1")}
    if len(runs["v2"]) < len(man):
        print(f"v2 holds {len(runs['v2'])} of {len(man)} test episodes: run `run_week9.py test` first")
        return 2
    rec = Records({int(e["cik"]) for e in man.values()})
    grades = w8.grade(runs, man, rec)
    (T2 / "grades.json").write_text(json.dumps(grades, default=str), encoding="utf-8")
    same = {q.name for q in (T1 / "opening").glob("*.json")}
    op1, op2 = opening_grades(T1, rec), opening_grades(T2, rec, same)
    op2["annual_new"] = sum(q.name not in same for q in (T2 / "opening").glob("*.json"))
    op2["changed"] = changed_totals(rec, T1, T2)
    fails = {k: classify(runs[k], grades[k], man, rec) for k in ("v2", "v1")}
    (T2 / "failures.json").write_text(json.dumps(fails, indent=1), encoding="utf-8")
    cc = {k: contract_and_checks(runs[k]) for k in ("v2", "v1")}
    sc = {k: _selfcatch(runs[k], grades[k]) for k in ("v2", "v1")}
    summary = json.loads((T2 / "run_summary.json").read_text(encoding="utf-8"))
    frz = json.loads((ROOT / "manifests" / "v2_freeze.json").read_text(encoding="utf-8"))
    write_test(w8, runs, grades, man, op1, op2, cc, sc, summary, frz, fails)
    print(json.dumps({k: {kk: vv for kk, vv in summarise(list(g.values())).get("l1", {}).items()
                          if kk in ("recall", "precision", "episodes")} for k, g in grades.items()}, indent=1,
                     default=str))
    return 0


def _companies(runs, grades, eps) -> list[dict]:
    """Per company, L1 bonds matched and extra (counted against precision) by v1 and v2 on the same episodes, where
    either differs; largest change first."""
    out = {}
    for ep in eps:
        a, b = grades["v1"].get(ep, {}), grades["v2"].get(ep, {})
        if "l1" not in a or "l1" not in b:
            continue
        r = runs["v2"][ep]
        c = out.setdefault(r["company"], {"company": r["company"], "universe": r["universe"], "truth": 0, "v1": 0,
                                          "v2": 0, "x1": 0, "x2": 0, "p73": 0})
        c["truth"] += b["l1"]["truth"]
        c["v1"] += a["l1"]["matched"]
        c["v2"] += b["l1"]["matched"]
        c["x1"] += a["l1"]["extra"]
        c["x2"] += b["l1"]["extra"]
        c["p73"] += bool(r.get("opening_bonds_from"))
    return sorted((c for c in out.values() if c["v1"] != c["v2"] or c["x1"] != c["x2"]),
                  key=lambda c: (-abs(c["v2"] - c["v1"]) - abs(c["x2"] - c["x1"]), c["company"]))


def _table(w8, keys, grades, eps) -> list[str]:
    L = [w8.HEAD]
    for k in keys:
        g = {ep: x for ep, x in grades[k].items() if ep in eps}
        if g:
            L.append(w8._row(TNAMES[k], summarise(list(g.values())), g))
    return L


def write_test(w8, runs, grades, man, op1, op2, cc, sc, summary, frz, fails):
    ai25 = {ep for ep, e in man.items() if e["universe"] == "ai25"}
    gen = {ep for ep, e in man.items() if e["universe"] == "gen"}
    alle = set(man)
    p73 = sorted(f"{r['company']} {r['quarter_end']}" for r in runs["v2"].values() if r.get("opening_bonds_from"))
    o1, o2 = op1["summary"].get("l1", {}), op2["summary"].get("l1", {})
    comp = _companies(runs, grades, alle)
    up, down = [c for c in comp if c["v2"] > c["v1"]], [c for c in comp if c["v2"] < c["v1"]]
    more = [c for c in comp if c["x2"] > c["x1"]]
    ch = op2["changed"]
    graded = [c for c in ch if c["e1"] is not None]
    better = sum(abs(c["e2"]) < abs(c["e1"]) for c in graded)
    worse = sum(abs(c["e2"]) > abs(c["e1"]) for c in graded)
    within = lambda x: abs(x) <= 2  # noqa: E731
    fixed = sum(within(c["e2"]) and not within(c["e1"]) for c in graded)
    broken = sum(within(c["e1"]) and not within(c["e2"]) for c in graded)
    L = ["# v2 on the test split — Week 9's improvement round, measured once",
         "",
         "> Generated by `python scripts/week9_report.py score-test`. v2 is the code frozen in",
         f"> `manifests/v2_freeze.json` (tree `{frz['tree_sha256'][:16]}…`, {len(frz['files'])} files, model",
         f"> {frz['model']['name']} with the same digest as v1), run once on the test split after Om Mali approved the",
         "> run. v1 and the baselines are Week 8's runs, graded here again with the same grader on the same 400",
         "> episodes. Model judgments are flagged in every record (P8).",
         "",
         "## How v2 was run",
         "",
         f"{summary['completed']} of {summary['episodes']} episodes, {len(summary['crashes'])} crashes, "
         f"{summary['wall_seconds'] / 60:.1f} minutes, {summary.get('workers')} workers. As on dev, v1's triage",
         "decisions and readings were copied in (that code did not change) and every opening report was re-read with",
         "v2's code, reusing v1's model answer where code offered the model the same tables; the investigators ran",
         "live. So the difference below is the code's, apart from the investigators' run-to-run variance.",
         f"For P73, {op2['annual_new']} annual reports v1 never opened were read; the bonds came from the annual report",
         f"in {len(p73)} episode(s): {', '.join(p73) or 'none'}.",
         "",
         "## Results",
         "",
         "### All test episodes (AI-25 and the generalisation set)",
         "", *_table(w8, ["v2", "v1", "b0", "b1"], grades, alle), "",
         "### AI-25 only",
         "", *_table(w8, ["v2", "v1", "b0", "b1"], grades, ai25), "",
         "### The generalisation set only (75 companies outside AI, never seen in development)",
         "", *_table(w8, ["v2", "v1", "b0", "b1"], grades, gen), "",
         "Intervals are 95% bootstrap over episodes. 'Principal right' is over the bonds matched.",
         "",
         "### Paired differences (same episodes, 95% bootstrap)",
         "",
         "| Comparison | All | AI-25 | Generalisation set |",
         "|---|---|---|---|",
         *[f"| {name} | " + " | ".join(w8.paired(a, b, grades, eps) or "—" for eps in (alle, ai25, gen)) + " |"
           for a, b, name in (("v2", "v1", "v2 − v1"), ("v2", "b0", "v2 − B0"), ("v2", "b1", "v2 − B1"))],
         "",
         "## Where the change came from",
         "",
         f"L1 bonds per company where v1 and v2 differ: {len(up)} companies matched more, {len(down)} fewer; "
         f"{len(more)} listed more bonds the key does not hold (extra, counted against precision).",
         "",
         "| Company | Set | Key's bonds (all quarters) | Matched v1 → v2 | Extra v1 → v2 | P73 episodes |",
         "|---|---|---|---|---|---|",
         *[f"| {c['company']} | {'AI-25' if c['universe'] == 'ai25' else 'generalisation'} | {c['truth']} | "
           f"{c['v1']} → {c['v2']} ({c['v2'] - c['v1']:+d}) | {c['x1']} → {c['x2']} ({c['x2'] - c['x1']:+d}) | "
           f"{c['p73'] or ''} |" for c in comp],
         "",
         "P73's extra bonds are bonds of the annual report's debt table that the key does not hold. Most are Hertz's",
         "vehicle-financing and asset-backed notes: real debt, but securitisation series, which the key leaves out by",
         "design. Om Mali decided on 2026-12-11 that they are out of the tracker's scope too, so this part of the",
         "precision drop is a scope mismatch, not a reading error; P73 skipping such series is P75, for v3 (v2's",
         "result stands as run).",
         "",
         "### The opening readings on their own",
         "",
         "The same report files for both (the annual reports read for P73 are not in this table).",
         "",
         "| Code | Reports | L1 recall | L1 precision | Total debt within 2% | Instruments with a due year |",
         "|---|---|---|---|---|---|",
         f"| v1 | {op1['reports']} | {pct(o1['recall']) if o1 else '—'} | {pct(o1['precision']) if o1 else '—'} | "
         f"{op1['total_ok']} of {op1['total_graded']} | {op1['with_due_year']} |",
         f"| **v2** | {op2['reports']} | {pct(o2['recall']) if o2 else '—'} | {pct(o2['precision']) if o2 else '—'} | "
         f"{op2['total_ok']} of {op2['total_graded']} | {op2['with_due_year']} ({op2['year_from_column']} from a "
         f"maturity column, P69) |",
         "",
         f"{len(ch)} opening totals changed (P70 replaced {op2['p70_replaced']}; the rest are P72's header-date and "
         f"subtotal rules). Of the {len(graded)} the key can grade, {better} moved closer to the key and {worse} "
         f"further; {fixed} came inside 2% and {broken} left it. The full list is in `week9/test_v2/grades.json` "
         "and the opening files (data folder).",
         "",
         "## Signal contract and self-checks",
         "",
         "| Run | Records refused by the contract | Totals withheld below zero (P68) | Loan repayments capped (P68) | "
         "Self-catch (wrong episodes flagged) |",
         "|---|---|---|---|---|",
         *[f"| {TNAMES[k]} | {len(cc[k]['invalid'])} | {len(cc[k]['withheld_below_zero'])} | "
           f"{cc[k]['repayments_capped']} | {sc[k]['caught']} of {sc[k]['wrong']} |" for k in ("v2", "v1")],
         "",
         "## Remaining failures, classified (§9.6)",
         "",
         "Each failure is put in one class by code (first match wins); the §9.6 entry it falls under is beside it.",
         "The classes say where in the pipeline a failure arose, not why — that is a human reading of the episodes",
         "listed in `week9/test_v2/failures.json` (data folder).",
         "",
         "| Class (code) | §9.6 entry | v1 items | v2 items | v2 episodes |",
         "|---|---|---|---|---|",
         *[f"| {k} | {TAXONOMY[k]} | {fails['v1'][k]['items']} | {fails['v2'][k]['items']} | "
           f"{len(fails['v2'][k]['episodes'])} |" for k in TAXONOMY],
         "",
         "## Limits",
         "",
         "- This is v2's single run on the test split. The fixes were found on dev; nothing here was tuned on test.",
         "- v1's numbers are Week 8's run graded again; the investigators' answers differ run to run, so a small",
         "  part of any v2 − v1 difference is that variance, not the code.",
         "- B0 and B1 are Week 8's baseline runs, unchanged.",
         "- P69 reads a due year from a maturity column only, not a lone year in a row label (decided by Om Mali on",
         "  2026-12-10). P73 does not recover bonds issued between the annual report and the window.",
         "- Open defects not addressed in v2: P66, P67, P71, P74, and P75 (found by this run) (DESIGN.md).",
         ""]
    (ROOT / "docs" / "v2_test.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    import sys
    cmd = sys.argv[1] if len(sys.argv) > 1 else "score-test"
    sys.exit(score_test() if cmd == "score-test" else score_dev() if cmd == "score-dev" else 2)
