"""Week 12 (extension, DESIGN.md §11.1): v3 — the fixes Om Mali chose on 2026-12-25, measured on practice data only.

The fixes are in the opening-ledger reader (`src/ai_debt_tracker/graph/nodes/opening.py`, marked v3): (1) rows whose
label names a coupon or notes and a due year are kept as bonds (an effective rate or a bracketed note no longer turns
a bond into an offering; a due date with a day is read; the label's note-with-coupon-and-year outweighs the model's
loan kind); (2) P75: securitisation and asset-backed series are kept as "other" wherever an opening is read. The label
parser itself is shared with the answer key and is not changed, so the grading is v2's.

Measured on the two practice sets only — the non-AI practice set (`manifests/gen_dev.csv`, week 11) and the AI-25 dev
split (`manifests/dev.csv`). The test split and the Q3 2026 replay are not opened (they are run once, in week 13).
The daily job runs v2 from its frozen copy (`scripts/v2_copy.py`), so these changes do not reach it.

As in week 9, a difference should be the code's, not the model's run-to-run variance:
  openings <set>    re-read every opening report v2's run read (and every annual report P73 read), with this code, into
                    `week12/<set>_v3/opening/`; the model's saved answer is reused when code offers it the same tables.
  run <set> [w]     v3 over the set, v2's triage decisions and readings copied in (that code did not change), this
                    week's opening readings; investigators run live.
  grade             v3 beside v2 and B0 on both sets, paired, with week 11's failure classes -> docs/v3_dev.md
  freeze <date>     write manifests/v3_freeze.json (v2's file set, plus this script), when the results are reviewed
  check             is the tree v3 as frozen?

<set> is gen_dev or dev.  Usage:  python scripts/run_week12.py openings <set> | run <set> [w] | grade | freeze <date> | check
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path

from ai_debt_tracker.documents.store import DocumentStore
from ai_debt_tracker.eval.answer_key import grading_level
from ai_debt_tracker.eval.grader import grade_episode, summarise
from ai_debt_tracker.graph.nodes import opening as op
from ai_debt_tracker.mcp_servers.edgar_pit_core import PointInTimeEdgar
from ai_debt_tracker.sec import SecClient
from week6_report import Records, l1_pair, pts

import live
import live_report as lr
import run_episodes as w5
import run_week7 as r7
import run_week9 as r9
import run_week11 as w11
import week9_report as w9

ROOT = live.ROOT
D = live.D
W12 = D / "week12"
LOG = D / "logs" / "edgar_pit_week12.jsonl"
FREEZE = ROOT / "manifests" / "v3_freeze.json"
FROZEN = [f["path"] for f in json.loads((ROOT / "manifests" / "v2_freeze.json").read_text(encoding="utf-8"))["files"]] \
    + ["scripts/run_week12.py", "scripts/run_week11.py", "manifests/gen_dev.csv"]
SETS = {"gen_dev": (D / "week11" / "gen_dev_v2", w11.load_manifest),
        "dev": (D / "week9" / "dev_v2", w5.dev_episodes)}


def out_dir(name: str) -> Path:
    return W12 / f"{name}_v3"


# ------------------------------------------------------------------------------------ opening readings
def openings(name: str) -> int:
    """Week 9's re-read, with annual reports too: an annual report read by P73 is matched to the episode that read it."""
    src, load = SETS[name]
    dst = out_dir(name)
    man = {e["episode_id"]: e for e in load()}
    by_adsh, by_cik = {}, {}
    for p in (src / "episodes").glob("*.json"):
        r = json.loads(p.read_text(encoding="utf-8"))
        by_cik.setdefault(int(r["cik"]), []).append(r)
        for a in ((r.get("opening") or {}).get("adsh"), (r.get("opening_bonds_from") or {}).get("adsh")):
            if a:
                by_adsh.setdefault(a, r)
    (dst / "opening").mkdir(parents=True, exist_ok=True)
    stats, client = Counter(), SecClient()
    for path in sorted((src / "opening").glob("*.json")):
        out = dst / "opening" / path.name
        if out.exists():
            stats["already"] += 1
            continue
        old = json.loads(path.read_text(encoding="utf-8"))
        ep = by_adsh.get(old["adsh"])
        if ep is None:
            # an annual report P73 read but did not switch to is not named in any record; a company that files its
            # own reports puts its CIK first in the accession number, so the company's latest episode can open it
            own = [r for r in by_cik.get(int(old["adsh"][:10]), []) if r["episode"] in man]
            ep = max(own, key=lambda r: r["quarter_end"]) if own else None
        if ep is None or not old.get("document") or ep["episode"] not in man:
            stats["not read by any episode of this set (left out)"] += 1
            continue
        cik = int(ep["cik"])
        pit = PointInTimeEdgar.for_episode(cik, man[ep["episode"]]["target_adsh"], client=client, log_path=LOG)
        doc = DocumentStore(pit).open(f"{cik}/{old['adsh']}/{old['document']}")
        state = {"asked": False}

        def ask(tables, form, period, mdl, host, old=old, state=state):
            if [t.id for t in tables] == old.get("tables") and old.get("raw"):
                try:
                    json.loads(old["raw"])
                    return old["raw"]
                except json.JSONDecodeError:
                    pass
            state["asked"] = True
            return op.ask_model(tables, form, period, mdl, host)

        with r7.GPU:
            new = op.read_opening(doc, old["form"], old["period"], model=r7.MODEL, ask=ask)
        new |= {k: old[k] for k in ("adsh", "form", "period", "document")}
        new["reused_model_answer"] = not state["asked"]
        out.write_text(json.dumps(new, indent=0), encoding="utf-8")
        stats["model asked again" if state["asked"] else "model answer reused"] += 1
    print(json.dumps(dict(stats), indent=1))
    done = [json.loads(p.read_text(encoding="utf-8")) for p in (dst / "opening").glob("*.json")]
    r7._save(dst / "openings_summary.json", {
        "model answer reused": sum(bool(r.get("reused_model_answer")) for r in done),
        "model asked again": sum(not r.get("reused_model_answer") for r in done),
        "not read by any episode of this set (left out)": stats["not read by any episode of this set (left out)"]})
    return 0


# ------------------------------------------------------------------------------------ the run
def run(name: str, workers: int = 4) -> int:
    src, load = SETS[name]
    dst = out_dir(name)
    if not (dst / "opening").is_dir():
        print("re-read the openings first: run_week12.py openings", name)
        return 2
    print("copied v2's triage and readings:", r9._copy_cache(src, dst, ("triage", "readings")))
    client = SecClient()

    def pit_for(e):
        return PointInTimeEdgar.for_episode(int(e["cik"]), e["target_adsh"], client=client, log_path=LOG)

    s = live.run_batch(load(), dst, f"v3-{name}", pit_for, client, workers)
    return 0 if not s["crashes"] else 1


# ------------------------------------------------------------------------------------ grading
def grade_set(name: str) -> dict:
    src, load = SETS[name]
    eps = load()
    man = {e["episode_id"]: e for e in eps}
    rec = Records({int(e["cik"]) for e in eps})
    runs = {"v2": lr.load(src / "episodes"), "v3": lr.load(out_dir(name) / "episodes")}
    g = {"v2": {}, "v3": {}, "b0": {}}
    for ep, e in sorted(man.items()):
        if ep not in runs["v3"] or ep not in runs["v2"]:
            continue
        cik = int(e["cik"])
        target, start = rec(e["target_adsh"]), rec(e["start_adsh"])
        level = e["graded_level"]
        start_ch = start if grading_level(start)["level"] == "L1" else None
        for k in ("v2", "v3"):
            g[k][ep] = grade_episode(target, runs[k][ep]["ledger"], level, start_ch)
        base = lr.b0_ledger(rec, cik, e["start_adsh"], level, e["target_period"])
        if base is not None:
            g["b0"][ep] = grade_episode(target, base, level, start_ch)
    sm = {k: summarise(list(v.values())) for k, v in g.items()}
    pair = {"v3-v2": l1_pair(g["v3"], g["v2"]), "v3-b0": l1_pair(g["v3"], g["b0"]), "v2-b0": l1_pair(g["v2"], g["b0"])}
    cls = {k: w9.classify(runs[k], g[k], man, rec) for k in ("v2", "v3")}
    od = {k: w11.opening_detail(runs[k], man, rec) for k in ("v2", "v3")}
    sec = {k: w11.securitisation(runs[k], g[k]) for k in ("v2", "v3")}
    nk = {k: w11.named_not_kept(runs[k]) for k in ("v2", "v3")}
    # per company: bonds matched, v3 against v2 (where the change landed)
    moved = Counter()
    for ep in g["v3"]:
        a, b = g["v3"][ep].get("l1") or {}, g["v2"][ep].get("l1") or {}
        if a and b:
            moved[runs["v3"][ep]["company"]] += (a["matched"] - a["extra"]) - (b["matched"] - b["extra"])
    summ = json.loads((out_dir(name) / "run_summary.json").read_text(encoding="utf-8"))
    op_sum = json.loads((out_dir(name) / "openings_summary.json").read_text(encoding="utf-8"))
    return {"grades": g, "summary": sm, "pairs": pair, "classes": cls, "opening_detail": od, "securitisation": sec,
            "named_not_kept": nk, "moved": dict(moved.most_common()), "openings": op_sum,
            "run": {k: summ.get(k) for k in ("completed", "episodes", "wall_seconds")} | {"crashes": len(summ.get("crashes", []))}}


def grade() -> int:
    res = {name: grade_set(name) for name in SETS}
    W12.mkdir(parents=True, exist_ok=True)
    (W12 / "v3_grades.json").write_text(json.dumps(res, default=str), encoding="utf-8")
    write(res)
    for name, r in res.items():
        print(name, json.dumps({k: {kk: v.get("l1", {}).get(kk) for kk in ("recall", "precision", "episodes")}
                                for k, v in r["summary"].items()}, default=str))
        print("  v3 - v2 recall", pts(r["pairs"]["v3-v2"][0]), "precision", pts(r["pairs"]["v3-v2"][1]))
    return 0


def write(res: dict) -> None:
    import week8_report as w8
    L = ["# v3 on the practice sets (week 12)", "",
         "Generated by `python scripts/run_week12.py grade` from the runs' saved records and the answer key; nothing here "
         "was typed by hand. v3 is v2 with the fixes Om Mali chose on 2026-12-25, all in the opening-ledger reader "
         "(`src/ai_debt_tracker/graph/nodes/opening.py`, marked v3). The answer key and the grader are unchanged. Measured "
         "on practice data only: the non-AI practice set (`manifests/gen_dev.csv`) and the AI-25 dev split "
         "(`manifests/dev.csv`). No test quarter and no Q3 2026 replay report is used.", "",
         "Each opening report v2 read was re-read with v3's code, reusing the model's saved answer when the tables "
         "offered were the same, so a difference is the code's and not the model's run-to-run variance; v2's triage "
         "decisions and readings were copied in (that code did not change); the investigators ran live.", ""]
    names = {"gen_dev": "The non-AI practice set (75 companies)", "dev": "The AI-25 dev split"}
    for name, r in res.items():
        g = r["grades"]
        L += [f"## {names[name]}", "",
              f"Episodes: {r['run']['completed']} of {r['run']['episodes']}, {r['run']['crashes']} crashes, "
              f"{(r['run']['wall_seconds'] or 0) / 60:.1f} minutes. Opening reports re-read: "
              + ", ".join(f"{k} {v}" for k, v in r["openings"].items()) + ".", "", w8.HEAD]
        for k, label in (("v3", "**v3**"), ("v2", "v2 (frozen)"), ("b0", "B0 carry forward")):
            if g[k]:
                L.append(w8._row(label, r["summary"][k], g[k]))
        L += ["", "Paired, same episodes (L1 recall / precision, points, 95% interval):", "",
              "| Pair | Recall | Precision |", "|---|---|---|"]
        for k, lab in (("v3-v2", "v3 − v2"), ("v3-b0", "v3 − B0"), ("v2-b0", "v2 − B0")):
            L.append(f"| {lab} | {pts(r['pairs'][k][0])} | {pts(r['pairs'][k][1])} |")
        od = r["opening_detail"]
        L += ["", f"**Opening misses** (bonds in the start report, not in the opening ledger): v2 {od['v2']['total']}, "
              f"v3 {od['v3']['total']}.", "", "| What the opening reading did | v2 | v3 |", "|---|---|---|"]
        for c in dict.fromkeys(list(od["v2"]["classes"]) + list(od["v3"]["classes"])):
            L.append(f"| {c} | {od['v2']['classes'].get(c, 0)} | {od['v3']['classes'].get(c, 0)} |")
        nk = r["named_not_kept"]
        L += ["", f"**Rows that name a bond, not kept as one** (by pattern): v2 {nk['v2']['rows']}, v3 {nk['v3']['rows']} "
              f"(v3 kept as: " + (", ".join(f"{k} {v}" for k, v in nk["v3"]["kinds"].items()) or "none") + ").", ""]
        sec = r["securitisation"]
        L += [f"**P75, securitisation series held as bonds:** v2 {len(sec['v2'])} episodes "
              f"({sum(v['rows'] for v in sec['v2'].values())} rows), v3 {len(sec['v3'])} episodes "
              f"({sum(v['rows'] for v in sec['v3'].values())} rows).", ""]
        mv = {k: v for k, v in r["moved"].items() if v}
        L += ["**Where it changed** (bonds matched minus extra, v3 − v2, by company): "
              + (", ".join(f"{k} {v:+d}" for k, v in mv.items()) or "no company changed") + ".", ""]
        L += ["Failure classes (week 9's, §9.6), items:", "", "| Class | v2 | v3 |", "|---|---|---|"]
        for c in dict.fromkeys(list(r["classes"]["v2"]) + list(r["classes"]["v3"])):
            L.append(f"| {c} | {r['classes']['v2'].get(c, {}).get('items', 0)} | {r['classes']['v3'].get(c, {}).get('items', 0)} |")
        L.append("")
    L += ["## What this is for", "",
          "DESIGN.md §11.1's week 12 check: v3 beats v2 on the practice set by an interval clear of zero, or the fixes are "
          "recorded as not helping. Whether to freeze v3 is Om Mali's decision; the test split and the Q3 2026 replay "
          "are run once, in week 13, after the freeze.", ""]
    (ROOT / "docs" / "v3_dev.md").write_text("\n".join(L), encoding="utf-8", newline="\n")


# ------------------------------------------------------------------------------------ v3
def _hash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def freeze(date: str) -> int:
    files = sorted(set(FROZEN))
    rows = [{"path": f, "sha256": _hash(ROOT / f)} for f in files if (ROOT / f).is_file()]
    h = hashlib.sha256("".join(r["path"] + r["sha256"] for r in rows).encode()).hexdigest()
    v2 = {f["path"]: f["sha256"] for f in json.loads((ROOT / "manifests" / "v2_freeze.json").read_text(encoding="utf-8"))["files"]}
    man = {"version": "v3", "date": date,
           "what": "v2 plus the week 12 opening-reader fixes chosen by Om Mali on 2026-12-25 (DESIGN.md §11.1); any change "
                   "to a listed file after this is not v3",
           "tree_sha256": h, "files": rows,
           "changed_since_v2": [r["path"] for r in rows if r["path"] in v2 and v2[r["path"]] != r["sha256"]],
           "new_since_v2": [r["path"] for r in rows if r["path"] not in v2],
           "model": {"name": r7.MODEL, "ollama_digest": r9._digest()},
           "approved_by": None,
           "git_tag": "not made by the agent: the repository owner tags v3 when committing (git is theirs)"}
    FREEZE.write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: man[k] for k in ("tree_sha256", "changed_since_v2", "new_since_v2")}, indent=1))
    return 0


def check() -> dict:
    if not FREEZE.exists():
        return {"frozen": False}
    man = json.loads(FREEZE.read_text(encoding="utf-8"))
    changed = [f["path"] for f in man["files"] if not (ROOT / f["path"]).is_file() or _hash(ROOT / f["path"]) != f["sha256"]]
    return {"frozen": True, "changed": changed, "model_same": r9._digest() == man["model"]["ollama_digest"],
            "approved_by": man.get("approved_by")}


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "openings" and len(argv) > 2:
        return openings(argv[2])
    if cmd == "run" and len(argv) > 2:
        return run(argv[2], int(argv[3]) if len(argv) > 3 else 4)
    if cmd == "grade":
        return grade()
    if cmd == "freeze" and len(argv) > 2:
        return freeze(argv[2])
    if cmd == "check":
        print(json.dumps(check(), indent=1))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    t0 = time.time()
    rc = main(sys.argv)
    print(f"({time.time() - t0:.0f} s)")
    sys.exit(rc)
