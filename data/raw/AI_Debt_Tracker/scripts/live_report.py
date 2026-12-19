"""Week 10: grade live mode automatically (DESIGN.md §7.6, §9.5) and write docs/live.md.

Grading side, like `week8_report.py` and `week9_report.py`: it reads saved ledgers and the answer key and never runs
the agent. A ledger is graded the moment the company's next report is in the SEC's notes data; until then it is
listed as waiting, not dropped (§9.5). Two kinds of ledger:

* the Q3 2026 replay (`$AI_DEBT_DATA/week10/live_q3/`), graded beside B0 (carry forward) and B1 (regex on the same
  filings v2 kept, applied naively), as on the test split; B1's ledgers are saved in `week10/live_q3_b1/`;
* the daily runs (`week10/live/<date>/`), graded against the report for the quarter each one predicts, once it
  exists (the first are the Q4 2026 annual reports, due Feb – Mar 2027).

Writes `$AI_DEBT_DATA/week10/live_grades.json` (for code) and `docs/live.md` (for people).

Usage:  python scripts/live.py grade
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from ai_debt_tracker.documents.store import DocumentStore
from ai_debt_tracker.eval.answer_key import grading_level
from ai_debt_tracker.eval.baselines import regex_reader
from ai_debt_tracker.eval.baselines.carry_forward import carry_forward, opening_report
from ai_debt_tracker.eval.grader import grade_episode, summarise
from ai_debt_tracker.graph.nodes import timeline as tl
from ai_debt_tracker.mcp_servers.edgar_pit_core import PointInTimeEdgar
from ai_debt_tracker.sec import SecClient
from episodes_report import pct
from week6_report import Records, _selfcatch, l1_pair, pts

import live
import run_episodes as w5
import run_week8 as r8
import week8_report as w8

ROOT = live.ROOT
B1_DIR = live.W10 / "live_q3_b1"
NAMES = {"v2": "**v2** (frozen, live replay)", "b0": "B0 carry forward", "b1": "B1 regex, applied naively"}


def members(g: dict) -> int:
    return sum(v for k, v in g["counts"].items() if k != "bond_keyed")


def load(d: Path) -> dict:
    return {r["episode"]: r for r in (json.loads(p.read_text(encoding="utf-8"))
                                      for p in sorted(d.glob("*.json")))} if d.exists() else {}


def target_status(rec, cik: int, adsh: str | None, quarter_end: str, after: str | None = None):
    """The answer-key record of the report an episode is graded against, or None while the notes data lacks it."""
    reps = rec.ak.reports(cik)
    if adsh:
        return rec(adsh) if any(r["adsh"] == adsh for r in reps) else None
    hit = [r for r in reps if live.quarter_of(r["period"]) == quarter_end and (after is None or r["accepted"] > after)]
    return rec(hit[0]["adsh"]) if hit else None


def level_of(target: dict, start: dict | None) -> tuple[str, bool]:
    """The graded level: the target's level, downgraded to L3 by the P19 rule as in build_splits."""
    g_t = grading_level(target)
    if start is None:
        return g_t["level"], False
    g_s = grading_level(start)
    p19 = members(g_s) >= 4 and members(g_t) < members(g_s) / 2
    return ("L3" if p19 else g_t["level"]), p19


def b0_ledger(rec, cik: int, start_adsh: str, level: str, target_period: str) -> dict | None:
    reps = rec.ak.reports(cik)
    if not any(r["adsh"] == start_adsh for r in reps):
        return None
    records = {r["adsh"]: rec(r["adsh"]) for r in reps}
    base, _ = opening_report(reps, start_adsh, level, records)
    return carry_forward(base, target_period)


def b1_ledger(e: dict, v2: dict, base: dict, client: SecClient) -> dict:
    """B1 as in Week 8: the regex reader on the filings v2 kept, applied naively to B0's ledger. Saved once."""
    path = B1_DIR / f"{e['episode_id']}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))["ledger"]
    keep = {r["accession"] for r in v2["relevant"]}
    cik = int(e["cik"])
    pit = PointInTimeEdgar.for_episode(cik, e["target_adsh"], client=client, log_path=live.LOG)
    rows = [r for r in tl.to_json(tl.timeline(pit, cik, e["window_open"], pit.cutoff_date,
                                              tl.issuing_subsidiaries(cik))) if r["accession"] in keep]
    store, filings = DocumentStore(pit), []
    for row in rows:
        texts = []
        for dd in w5.reading_docs(row):
            doc = store.open(f"{row['cik']}/{row['accession']}/{dd['document']}")
            texts += [s["text"] for s in doc.sentences] + [" | ".join(r) for t in doc.tables for r in t.rows]
        filings.append({"accession": row["accession"], "accepted": row["accepted"],
                        "instruments": regex_reader.extract(texts)})
    ledger = r8.naive_apply(base, filings, w5.iso(e["target_period"]), "b1")
    r8._save(path, {"episode": e["episode_id"], "ledger": ledger, "filings": filings})
    return ledger


# ------------------------------------------------------------------------------------ grading
def grade_replay(rec, client: SecClient) -> dict:
    man = {e["episode_id"]: e for e in live.load_manifest()}
    v2 = load(live.REPLAY / "episodes")
    out = {"grades": {"v2": {}, "b0": {}, "b1": {}}, "waiting": [], "not_run": [], "levels": {}, "p19": []}
    for ep, e in sorted(man.items()):
        if ep not in v2:
            out["not_run"].append(ep)
            continue
        cik = int(e["cik"])
        target = target_status(rec, cik, e["target_adsh"], live.LIVE_Q)
        if target is None:
            out["waiting"].append({"episode": ep, "company": e["company"], "target": e["target_form"],
                                   "period": w5.iso(e["target_period"]), "filed": e["cutoff"][:10]})
            continue
        start = target_status(rec, cik, e["start_adsh"], "")
        level, p19 = level_of(target, start)
        out["levels"][ep] = level
        if p19:
            out["p19"].append(ep)
        start_ch = start if start is not None and grading_level(start)["level"] == "L1" else None
        out["grades"]["v2"][ep] = grade_episode(target, v2[ep]["ledger"], level, start_ch)
        base = b0_ledger(rec, cik, e["start_adsh"], level, e["target_period"])
        if base is not None:
            out["grades"]["b0"][ep] = grade_episode(target, base, level, start_ch)
            out["grades"]["b1"][ep] = grade_episode(target, b1_ledger(e, v2[ep], base, client), level, start_ch)
    return out


def grade_daily(rec) -> dict:
    latest = json.loads((live.LIVE / "latest.json").read_text(encoding="utf-8")) if (live.LIVE / "latest.json").exists() \
        else {"companies": {}, "days": []}
    out = {"days": latest.get("days", []), "graded": {}, "waiting": []}
    for ep, c in sorted(latest["companies"].items()):
        r = json.loads((live.LIVE / c["day"] / "episodes" / f"{ep}.json").read_text(encoding="utf-8"))
        target = target_status(rec, int(c["cik"]), None, c["quarter_end"], after=r["cutoff"])
        if target is None:
            out["waiting"].append({"episode": ep, "company": c["company"], "quarter_end": c["quarter_end"],
                                   "as_of": r["cutoff"], "bonds": sum(i.get("kind") == "bond"
                                                                      for i in r["ledger"]["instruments"]),
                                   "contract_valid": r["signal_contract"]["valid"]})
            continue
        start = target_status(rec, int(c["cik"]), r["opening"]["adsh"], "") if r["opening"]["adsh"] else None
        level, _ = level_of(target, start)
        start_ch = start if start is not None and grading_level(start)["level"] == "L1" else None
        out["graded"][ep] = grade_episode(target, r["ledger"], level, start_ch)
    return out


def grade() -> int:
    man = live.load_manifest()
    rec = Records({int(e["cik"]) for e in man} | {c["cik"] for c in live.companies()})
    client = SecClient()
    rp = grade_replay(rec, client)
    dl = grade_daily(rec)
    (live.W10 / "live_grades.json").write_text(json.dumps({"replay": rp, "daily": dl}, default=str), encoding="utf-8")
    write(man, rp, dl)
    print(json.dumps({k: {kk: vv for kk, vv in summarise(list(g.values())).get("l1", {}).items()
                          if kk in ("recall", "precision", "episodes")} for k, g in rp["grades"].items() if g},
                     indent=1, default=str))
    print(f"waiting for the answer key: {len(rp['waiting'])} replay episodes, {len(dl['waiting'])} daily ledgers")
    return 0


# ------------------------------------------------------------------------------------ docs/live.md
def _table(grades: dict, eps) -> list[str]:
    L = [w8.HEAD]
    for k in ("v2", "b0", "b1"):
        g = {ep: x for ep, x in grades[k].items() if ep in eps}
        if g:
            L.append(w8._row(NAMES[k], summarise(list(g.values())), g))
    return L


def _paired(grades: dict, a: str, b: str, eps) -> str:
    ga = {ep: x for ep, x in grades[a].items() if ep in eps}
    gb = {ep: x for ep, x in grades[b].items() if ep in eps}
    common = [ep for ep in ga if ep in gb and "l1" in ga[ep] and "l1" in gb[ep]]
    if len(common) < 2:
        return "too few L1 episodes"
    r, p = l1_pair(ga, gb)
    return f"recall {pts(r)}, precision {pts(p)} — {len(common)} L1 episodes"


def write(man: list[dict], rp: dict, dl: dict) -> None:
    by = {e["episode_id"]: e for e in man}
    v2run = load(live.REPLAY / "episodes")
    summ = json.loads((live.REPLAY / "run_summary.json").read_text(encoding="utf-8")) \
        if (live.REPLAY / "run_summary.json").exists() else {}
    g = rp["grades"]
    graded = set(g["v2"])
    ai = {ep for ep in graded if by[ep]["universe"] == "ai25"}
    gen = graded - ai
    valid = sum(bool(r.get("signal_contract", {}).get("valid")) for r in v2run.values())
    caught = _selfcatch({ep: v2run[ep] for ep in graded}, g["v2"]) if graded else {}
    filed = Counter(by[ep]["cutoff"][:7] for ep in by)
    L = ["# Live mode — v2 on reports nobody had seen",
         "",
         "Generated by `python scripts/live.py grade` (`scripts/live_report.py`) from the saved live ledgers and the SEC's "
         "notes data. Every grade is code against the answer key; nothing here was typed by hand. The agent is v2 exactly "
         "as frozen in `manifests/v2_freeze.json` (`live.py` refuses to run otherwise).",
         "",
         "## What was run",
         "",
         f"**The Q3 2026 replay.** {len(man)} companies have a report for the quarter ending near 30 September 2026 in "
         f"EDGAR's filing index (`manifests/live_q3.csv`; filed {', '.join(f'{k}: {v}' for k, v in sorted(filed.items()))}). "
         "None of these reports was used to build or test v2: the test split ends with June 2026 quarters, and v2 was "
         "frozen on 10 December 2026 without anyone reading them. Each company was run with the point-in-time cut-off "
         "at the moment its Q3 report was accepted, as a test episode is. **It is a replay, not a job that ran in "
         "October**: the honest claim is \"unseen\", not \"run before the report existed\". That claim belongs to the "
         "daily runs below.",
         "",
         "Reports filed in September 2026 were already in the notes data extracted for the answer key in week 1 "
         f"({', '.join(sorted(by[ep]['company'] for ep in by if by[ep]['cutoff'][:7] == '2026-09')) or 'none'}), "
         "but no dev or test episode, and no grade, used them.",
         "",
         f"Run: {summ.get('completed', len(v2run))} of {len(man)} episodes, {len(summ.get('crashes', []))} crashes, "
         f"{(summ.get('wall_seconds') or 0) / 60:.1f} minutes over {len(summ.get('sessions', []))} session(s) "
         f"(`$AI_DEBT_DATA/week10/live_q3/`).",
         "",
         f"Graded: **{len(graded)}** episodes whose report is in the notes data (through November 2026); "
         f"{len(rp['waiting'])} wait for a later month and are graded automatically when `live.py notes` brings it in; "
         f"{len(rp['not_run'])} not run. P19 downgrades to L3: {len(rp['p19'])}. "
         f"Levels: {dict(Counter(rp['levels'].values()))}. B0 and B1 start from the start report's answer-key record; "
         f"{len(graded - set(g['b0']))} episode(s) have none "
         f"({', '.join(sorted(by[ep]['company'] for ep in graded - set(g['b0']))) or '—'}), so they are graded for v2 "
         "only and left out of the paired comparisons.",
         "",
         "## Results — Q3 2026 replay",
         "",
         "### All graded episodes",
         "",
         *_table(g, graded),
         "",
         f"Paired, same episodes: v2 − B0 {_paired(g, 'v2', 'b0', graded)}; v2 − B1 {_paired(g, 'v2', 'b1', graded)}.",
         "",
         f"### AI-25 ({len(ai)} episodes)",
         "",
         *_table(g, ai),
         "",
         f"Paired: v2 − B0 {_paired(g, 'v2', 'b0', ai)}; v2 − B1 {_paired(g, 'v2', 'b1', ai)}.",
         "",
         f"### Generalisation set ({len(gen)} episodes)",
         "",
         *_table(g, gen),
         "",
         f"Paired: v2 − B0 {_paired(g, 'v2', 'b0', gen)}; v2 − B1 {_paired(g, 'v2', 'b1', gen)}.",
         "",
         "### Checks",
         "",
         f"- Signal contract 1.0: {valid} of {len(v2run)} records valid; refused records are kept and never served as "
         "numbers.",
         (f"- Self-catch: of {caught['wrong']} wrong graded episodes, {caught['caught']} carried a flag or open question; "
          f"{caught['alarms']} of {caught['right']} right ones did." if caught else "- Self-catch: nothing graded yet."),
         "",
         "### Waiting for the answer key",
         "",
         ("None." if not rp["waiting"] else "| Episode | Company | Report | Period | Filed |\n|---|---|---|---|---|\n"
          + "\n".join(f"| {w['episode']} | {w['company']} | {w['target']} | {w['period']} | {w['filed']} |"
                      for w in rp["waiting"])),
         "",
         "## The daily runs (truly live)",
         "",
         "`python scripts/live.py daily` brings in any new month of notes data, runs v2 on every AI-25 company as of now "
         "(a company whose filings have not changed is carried over), and grades every ledger whose report has "
         "appeared. Each ledger predicts the quarter after the company's latest report; it is graded only against a "
         "report accepted after the run.",
         "",
         ("No daily run yet." if not dl["days"] else "| As of | Companies | Run | Carried over | Crashes |\n|---|---|---|---|---|\n"
          + "\n".join(f"| {d['as_of']} | {d['companies']} | {d['ran']} | {d['carried_over']} | {d['crashes']} |"
                      for d in dl["days"])),
         "",
         f"Graded so far: **{len(dl['graded'])}**. Waiting for their report: {len(dl['waiting'])} "
         f"({', '.join(sorted(Counter(w['quarter_end'] for w in dl['waiting'])))})."]
    if dl["graded"]:
        s = summarise(list(dl["graded"].values()))
        L += ["", w8.HEAD, w8._row("**v2** (daily, live)", s, dl["graded"])]
    if dl["waiting"]:
        L += ["", "| Company | Quarter | As of | Bonds held | Contract 1.0 |", "|---|---|---|---|---|"]
        L += [f"| {w['company']} | {w['quarter_end']} | {w['as_of']} | {w['bonds']} | "
              f"{'valid' if w['contract_valid'] else 'refused'} |" for w in dl["waiting"]]
    L += ["", "## Limits", "",
          "- The replay is point-in-time, not real-time; only the daily runs are graded on reports that did not exist "
          "when the ledger was made.",
          "- One quarter: the intervals are wide, and the Q3 2026 reports from companies whose quarter ends in October or "
          "November wait for the December notes data.",
          "- B1 reads the filings v2 kept (as on the test split), so it shares v2's triage.",
          "- Hertz-type securitisation notes are still taken from annual reports (P75, open for v3)."]
    (ROOT / "docs" / "live.md").write_text("\n".join(L) + "\n", encoding="utf-8")
