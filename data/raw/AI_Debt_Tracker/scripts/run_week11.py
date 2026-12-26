"""Week 11 (extension, DESIGN.md §11.1): a practice set for the non-AI companies, v2 measured on it, failures sorted.

The dev split holds only the AI-25 (the generalisation set was test-only from week 1), so version 3's work on the
companies outside AI has no practice data. This script builds it from the same dev window (Sep 2024 - Jun 2025
quarters), from the answer key and EDGAR exactly as `build_splits.py` builds dev, without touching dev.csv or test.csv.
No test quarter is used.

    episodes          -> manifests/gen_dev.csv (the 75 generalisation companies, dev-window quarters)
    check             the tree and model against the v2 freeze
    run [workers]     v2 exactly as frozen on gen_dev -> $AI_DEBT_DATA/week11/gen_dev_v2/
    grade             v2 and B0 graded on gen_dev; every failure classified (week 9's taxonomy, §9.6); the
                      opening misses broken down further -> week11/gen_dev_grades.json and docs/gen_dev.md

Every number in docs/gen_dev.md comes from these records; nothing is typed by hand. This script is not in the v2
freeze and changes none of v2's files, so the daily job keeps running.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

from ai_debt_tracker.edgar import load_filings
from ai_debt_tracker.eval.answer_key import AnswerKey, grading_level
from ai_debt_tracker.eval.grader import _bond_cost, assign, grade_episode, summarise, truth_bonds
from ai_debt_tracker.mcp_servers.edgar_pit_core import PointInTimeEdgar
from ai_debt_tracker.sec import SecClient
from review_universe import DEV, extracted_periods, nearest_quarter_end
from week6_report import Records, l1_pair, pts

import live
import live_report as lr
import run_episodes as w5
import week9_report as w9

ROOT = live.ROOT
W11 = live.D / "week11"
OUT = W11 / "gen_dev_v2"
MANIFEST = ROOT / "manifests" / "gen_dev.csv"
LOG = live.D / "logs" / "edgar_pit_week11.jsonl"
COLS = ["episode_id", "split", "universe", "company", "cik", "group", "quarter_end", "start_adsh", "start_form",
        "start_period", "target_adsh", "target_form", "target_period", "window_open", "cutoff", "target_level",
        "graded_level", "p19_downgrade", "start_members", "target_members"]


def members(g: dict) -> int:
    return sum(v for k, v in g["counts"].items() if k != "bond_keyed")


def load_manifest() -> list[dict]:
    with open(MANIFEST, encoding="utf-8") as f:
        return list(csv.DictReader(line for line in f if not line.startswith("#")))


# ------------------------------------------------------------------------------------ the episodes
def episodes() -> int:
    gen = live.companies("gen")
    ak = AnswerKey(extracted_periods(), {c["cik"] for c in gen})
    client = SecClient()
    rows, dropped = [], Counter()
    for co in gen:
        reports = ak.reports(co["cik"])
        edgar = load_filings(client, co["cik"])
        grades = {r["adsh"]: grading_level(ak.filing_record(r["adsh"])) for r in reports}
        n0 = len(rows)
        for start, target in zip(reports, reports[1:]):
            q = nearest_quarter_end(target["period"])
            if not DEV[0] <= q <= DEV[1]:
                continue
            if q == nearest_quarter_end(start["period"]):
                dropped["start and target map to the same quarter"] += 1
                continue
            ref = edgar.get(target["adsh"])
            if ref is None:
                dropped["target not in the EDGAR submissions index"] += 1
                continue
            g_s, g_t = grades[start["adsh"]], grades[target["adsh"]]
            p19 = members(g_s) >= 4 and members(g_t) < members(g_s) / 2
            sp = start["period"]
            rows.append({
                "episode_id": f"{co['cik']}-{q}", "split": "gen_dev", "universe": "gen", "company": co["name"],
                "cik": co["cik"], "group": co["group"], "quarter_end": q,
                "start_adsh": start["adsh"], "start_form": start["form"], "start_period": start["period"],
                "target_adsh": target["adsh"], "target_form": target["form"], "target_period": target["period"],
                "window_open": (date(int(sp[:4]), int(sp[4:6]), int(sp[6:])) - timedelta(days=30)).isoformat(),
                "cutoff": ref.accepted, "target_level": g_t["level"], "graded_level": "L3" if p19 else g_t["level"],
                "p19_downgrade": int(p19), "start_members": members(g_s), "target_members": members(g_t)})
        print(f"{co['name'][:34]:34s} {len(rows) - n0}", flush=True)
    rows.sort(key=lambda r: (r["company"], r["quarter_end"]))
    with open(MANIFEST, "w", encoding="utf-8", newline="") as f:
        f.write(f"# week 11 practice set for the generalisation companies, dev window {DEV[0]} - {DEV[1]}; built by "
                f"scripts/run_week11.py episodes from the answer key and EDGAR; not built: {dict(dropped) or 'none'}\n")
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"\n{len(rows)} episodes from {len({r['cik'] for r in rows})} companies; graded level "
          f"{dict(Counter(r['graded_level'] for r in rows))}; P19 {sum(int(r['p19_downgrade']) for r in rows)}; "
          f"not built {dict(dropped)}")
    return 0


# ------------------------------------------------------------------------------------ the run
def run(workers: int = 4) -> int:
    st = live.v2_state()
    if not st["ok"]:
        print("not the v2 tree or model — refusing:", json.dumps(st, indent=1))
        return 2
    eps = load_manifest()
    client = SecClient()

    def pit_for(e):
        return PointInTimeEdgar.for_episode(int(e["cik"]), e["target_adsh"], client=client, log_path=LOG)

    s = live.run_batch(eps, OUT, "v2-gen-dev", pit_for, client, workers)
    return 0 if not s["crashes"] else 1


# ------------------------------------------------------------------------------------ grading and failures
def opening_detail(run: dict, man: dict, rec) -> dict:
    """The 'bond in the start report, not in the opening ledger' misses, broken down by what the opening reading did."""
    out = Counter()
    by_co = Counter()
    for ep, r in run.items():
        e = man[ep]
        try:
            start = rec(e["start_adsh"])
        except Exception:  # noqa: BLE001
            continue
        if grading_level(start)["level"] != "L1":
            continue
        prev = truth_bonds(start)
        opening = [i for i in r.get("opening_ledger") or [] if i.get("kind") == "bond"]
        got = {a for a, _ in assign(prev, opening, _bond_cost)}
        miss = len(prev) - len(got)
        if miss <= 0:
            continue
        # The saved opening reading keeps its tables and totals, not its rows; the rows are the opening ledger.
        orr = r.get("opening_reading") or {}
        insts = r.get("opening_ledger") or []
        bonds = opening
        other = [i for i in insts if i.get("kind") == "other"]
        if (r.get("opening") or {}).get("adsh") != e["start_adsh"]:
            c = "read a different report than the start report"
        elif orr.get("error") or not orr.get("tables"):
            c = "no debt table found in the start report"
        elif not insts:
            c = "debt table found, nothing read from it"
        elif not bonds:
            c = "rows read, none kept as bonds"
        elif len(other) >= len(bonds):
            c = "rows read, most kept as 'other' instead of bonds"
        elif sum(i.get("maturity_year") is None for i in bonds) * 2 >= len(bonds):
            c = "bonds read, half or more without a due year"
        else:
            c = "bonds read with years, but not these"
        out[c] += miss
        by_co[r["company"]] += miss
    return {"classes": dict(out.most_common()), "companies": dict(by_co.most_common(12)), "total": sum(out.values())}


NAMED_BOND = re.compile(r"\d+(?:\.\d+)?\s*%.*?\bdue\b.*?\b(?:19|20)\d\d\b|\bnotes?\b.*?\bdue\b.*?\b(?:19|20)\d\d\b", re.I)
SECURITISATION = re.compile(r"\bHVF\b|vehicle|securiti[sz]|asset[- ]backed|\bABS\b|\bfleet\b", re.I)


def named_not_kept(run: dict) -> dict:
    """Opening-ledger rows whose label names a coupon or notes and a due year, but which were not kept as bonds."""
    kinds, by_co, eps = Counter(), Counter(), set()
    for ep, r in run.items():
        for i in r.get("opening_ledger") or []:
            if i.get("kind") != "bond" and NAMED_BOND.search(i.get("label") or ""):
                kinds[i.get("kind")] += 1
                by_co[r["company"]] += 1
                eps.add(ep)
    return {"kinds": dict(kinds.most_common()), "companies": dict(by_co.most_common(8)),
            "rows": sum(kinds.values()), "episodes": len(eps)}


def securitisation(run: dict, g: dict) -> dict:
    """P75: securitisation or asset-backed series the ledger holds as bonds (the answer key leaves them out)."""
    out = {}
    for ep, r in sorted(run.items()):
        rows = [i for i in (r.get("ledger") or {}).get("instruments", [])
                if i.get("kind") == "bond" and SECURITISATION.search(i.get("label") or "")]
        if rows:
            out[ep] = {"company": r["company"], "rows": len(rows), "usd": sum(i.get("principal") or 0 for i in rows),
                       "p73_switch": bool(r.get("opening_bonds_from")), "level": (g.get(ep) or {}).get("level")}
    return out


def grade() -> int:
    eps = load_manifest()
    man = {e["episode_id"]: e for e in eps}
    rec = Records({int(e["cik"]) for e in eps})
    run = lr.load(OUT / "episodes")
    g = {"v2": {}, "b0": {}}
    for ep, e in sorted(man.items()):
        if ep not in run:
            continue
        cik = int(e["cik"])
        target, start = rec(e["target_adsh"]), rec(e["start_adsh"])
        level = e["graded_level"]
        start_ch = start if grading_level(start)["level"] == "L1" else None
        g["v2"][ep] = grade_episode(target, run[ep]["ledger"], level, start_ch)
        base = lr.b0_ledger(rec, cik, e["start_adsh"], level, e["target_period"])
        if base is not None:
            g["b0"][ep] = grade_episode(target, base, level, start_ch)
    cls = w9.classify(run, g["v2"], man, rec)
    od = opening_detail(run, man, rec)
    sm = {k: summarise(list(v.values())) for k, v in g.items()}
    r, p = l1_pair(g["v2"], g["b0"])
    summ = json.loads((OUT / "run_summary.json").read_text(encoding="utf-8")) if (OUT / "run_summary.json").exists() else {}
    res = {"grades": g, "classes": cls, "opening_detail": od, "named_not_kept": named_not_kept(run),
           "securitisation": securitisation(run, g["v2"]), "paired_recall": r, "paired_precision": p,
           "run": {k: summ.get(k) for k in ("completed", "episodes", "wall_seconds")} | {"crashes": len(summ.get("crashes", []))}}
    W11.mkdir(parents=True, exist_ok=True)
    (W11 / "gen_dev_grades.json").write_text(json.dumps(res, default=str), encoding="utf-8")
    write(eps, run, res, sm)
    print(json.dumps({k: {kk: v.get("l1", {}).get(kk) for kk in ("recall", "precision", "episodes")} for k, v in sm.items()},
                     indent=1, default=str))
    return 0


def write(eps, run, res, sm) -> None:
    import week8_report as w8
    g = res["grades"]
    L = ["# The non-AI practice set: v2 measured, failures sorted (week 11)", "",
         "Generated by `python scripts/run_week11.py grade` from the run's saved records and the answer key; nothing here "
         "was typed by hand. The dev split holds only the AI-25, so this practice set for the 75 generalisation companies "
         f"is built from the same dev window ({DEV[0]} - {DEV[1]} quarters, `manifests/gen_dev.csv`). No test quarter is "
         "used. v2 ran exactly as frozen.", "",
         "## What was run", "",
         f"{len(eps)} episodes from {len({e['cik'] for e in eps})} companies; v2 completed {res['run']['completed']} with "
         f"{res['run']['crashes']} crashes in {(res['run']['wall_seconds'] or 0) / 60:.1f} minutes "
         f"(`$AI_DEBT_DATA/week11/gen_dev_v2/`). Graded: {len(g['v2'])}; levels "
         f"{dict(Counter(e['graded_level'] for e in eps if e['episode_id'] in g['v2']))}.", "",
         "## Result", "", w8.HEAD]
    for k, name in (("v2", "**v2** (frozen)"), ("b0", "B0 carry forward")):
        if g[k]:
            L.append(w8._row(name, sm[k], g[k]))
    L += ["", f"Paired, same episodes: v2 − B0 recall {pts(res['paired_recall'])}, precision {pts(res['paired_precision'])}.", "",
          "## Every failure, by cause (week 9's classes, §9.6)", ""]
    L += w9.classify_md(res["classes"], "v2 on the non-AI practice set")[6:]
    od = res["opening_detail"]
    L += ["## The opening misses, broken down", "",
          f"Bonds in the start report that never reach the opening ledger: **{od['total']}**. What the opening reading did "
          "with each (code only; first match wins):", "",
          "| What the opening reading did | Bonds missed |", "|---|---|"]
    L += [f"| {k} | {v} |" for k, v in od["classes"].items()]
    L += ["", "Companies with the most opening misses: "
          + ", ".join(f"{k} {v}" for k, v in od["companies"].items()) + ".", ""]
    nk = res["named_not_kept"]
    L += ["## Rows that name a bond but were not kept as one", "",
          f"Opening-ledger rows whose label names a coupon or notes and a due year (for example '5.25% due September 15, "
          f"2024'), kept as something other than a bond: **{nk['rows']}** rows in {nk['episodes']} episodes. Kept as: "
          + ", ".join(f"{k} {v}" for k, v in nk["kinds"].items()) + ". Most such rows: "
          + ", ".join(f"{k} {v}" for k, v in nk["companies"].items())
          + ". This counts labels by pattern only; a row here is a candidate, not a confirmed miss.", ""]
    sec = res["securitisation"]
    L += ["## P75: securitisation series held as bonds", "",
          f"Episodes whose ledger holds securitisation or asset-backed series as bonds: {len(sec)}"
          + (" (" + ", ".join(sorted({v['company'] for v in sec.values()})) + ")" if sec else "") + ".", ""]
    if sec:
        L += ["| Episode | Rows | Amount | Opening switched by P73 | Graded level |", "|---|---|---|---|---|"]
        L += [f"| {k} | {v['rows']} | ${v['usd'] / 1e9:.2f} bn | {'yes' if v['p73_switch'] else 'no'} | {v['level']} |"
              for k, v in sec.items()]
        L += ["", "The answer key has no bond-by-bond record for these quarters, so the effect on recall and precision "
              "cannot be graded here; the count shows the fix must cover every opening reading, not only P73's switch.", ""]
    L += ["## What this is for", "",
          "Version 3's fixes are chosen from these classes and measured on this set and on the AI-25 dev split only; the "
          "test split and the Q3 2026 replay are used once, after the freeze (DESIGN.md §11.1).", ""]
    (ROOT / "docs" / "gen_dev.md").write_text("\n".join(L), encoding="utf-8", newline="\n")


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "episodes":
        return episodes()
    if cmd == "check":
        print(json.dumps(live.v2_state(), indent=1, default=str))
        return 0
    if cmd == "run":
        return run(int(argv[2]) if len(argv) > 2 else 4)
    if cmd == "grade":
        return grade()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
