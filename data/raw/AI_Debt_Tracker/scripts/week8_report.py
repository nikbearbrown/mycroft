"""Week 8 report: the full evaluation on the test split -> docs/test_results.md (`run_week8.py score`).

Every run is graded here with the same grader, against the same answer key, at each episode's frozen level. Intervals
are 95% bootstrap over episodes; differences are paired on the episodes both runs hold (§9.5).
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from ai_debt_tracker import config
from ai_debt_tracker.eval.answer_key import grading_level
from ai_debt_tracker.eval.grader import grade_episode, summarise
from episodes_report import pct
from week6_report import Records, _selfcatch, _total_ok, l1_pair, pts

ROOT = Path(__file__).resolve().parents[1]
D = config.data_dir()
W8 = D / "week8"
V1 = W8 / "test_v1"
DIRS = {"b0": W8 / "b0", "b1": W8 / "b1", "b2": W8 / "b2", "v1": V1 / "episodes", "a1": W8 / "a1" / "episodes",
        "a4": W8 / "a4" / "episodes", "a2": W8 / "a2" / "episodes"}
NAMES = {"b0": "B0 carry forward", "b1": "B1 regex, applied naively", "b2": "B2 one call per document, applied naively",
         "v1": "**v1 (Full)**", "a1": "A1 no investigators", "a4": "A4 oracle start", "a2": "A2 main documents only"}
SUMMARIES = {"v1": V1, "a1": W8 / "a1", "a4": W8 / "a4", "a2": W8 / "a2", "a3seq": W8 / "a3seq", "a3par": W8 / "a3par"}


def manifest() -> dict:
    with open(ROOT / "manifests" / "test.csv", encoding="utf-8") as f:
        return {e["episode_id"]: e for e in csv.DictReader(line for line in f if not line.startswith("#"))}


def load(d: Path) -> dict:
    out = {}
    for p in sorted(d.glob("*.json")) if d.exists() else []:
        r = json.loads(p.read_text(encoding="utf-8"))
        out[r["episode"]] = r
    return out


def grade(runs: dict, man: dict, rec) -> dict:
    out = {k: {} for k in runs}
    for k, rr in runs.items():
        for ep, r in rr.items():
            e = man[ep]
            target, start = rec(e["target_adsh"]), rec(e["start_adsh"])
            start_ch = start if grading_level(start)["level"] == "L1" else None
            out[k][ep] = grade_episode(target, r["ledger"], e["graded_level"], start_ch)
    return out


def _sub(g: dict, eps) -> dict:
    return {ep: x for ep, x in g.items() if ep in eps}


def _row(name: str, s: dict, g: dict) -> str:
    l1, l2 = s.get("l1", {}), s.get("l2", {})
    ch = l1.get("changes", {})
    new = f"{round(ch['added_recall'][0] * ch['added'])} of {ch['added']}" if ch and ch["added"] else "—"
    gone = f"{round(ch['removed_recall'][0] * ch['removed'])} of {ch['removed']}" if ch and ch["removed"] else "—"
    ok, n = _total_ok(g)
    return (f"| {name} | {s['episodes']} | {pct(l1['recall']) if l1 else '—'} | {pct(l1['precision']) if l1 else '—'} | "
            f"{pct(l1['principal_accuracy']) if l1 else '—'} | {new} | {gone} | "
            f"{pct(l2['recall']) if l2 else '—'} | {ok} of {n} |")


HEAD = ("| Run | Episodes | L1 recall | L1 precision | Principal right | New bonds caught | Removed caught | "
        "L2 offering recall | Total debt within 2% |\n|---|---|---|---|---|---|---|---|---|")


def table(keys, grades, eps) -> list[str]:
    L = [HEAD]
    for k in keys:
        if k in grades and grades[k]:
            g = _sub(grades[k], eps)
            if g:
                L.append(_row(NAMES[k], summarise(list(g.values())), g))
    return L


def paired(a: str, b: str, grades: dict, eps=None) -> str | None:
    if a not in grades or b not in grades:
        return None
    ga, gb = grades[a], grades[b]
    if eps is not None:
        ga, gb = _sub(ga, eps), _sub(gb, eps)
    common = [ep for ep in ga if ep in gb and "l1" in ga[ep] and "l1" in gb[ep]]
    if len(common) < 2:
        return None
    rec_, pre_ = l1_pair(ga, gb)
    return f"recall {pts(rec_)}, precision {pts(pre_)} — {len(common)} L1 episodes"


def cost(run: dict, cache: Path | None, summary: dict | None) -> dict:
    live = Counter()
    for r in run.values():
        live.update(r.get("cache", {}))
    inv = [f for r in run.values() for f in r.get("findings", [])]
    out = {"episodes": len(run), "triage_live": live["triage live"], "readings_live": live["readings live"],
           "opening_live": live["opening live"], "investigations": len(inv),
           "inv_min": sum(f.get("seconds") or 0 for f in inv) / 60, "older_opened": live["older filings opened"],
           "wall_min": (summary or {}).get("wall_seconds", 0) / 60 if summary else None,
           "sessions": len((summary or {}).get("sessions", []))}
    if cache is not None:
        tri = [json.loads(p.read_text(encoding="utf-8")) for p in (cache / "triage").glob("*.json")]
        rds = [json.loads(p.read_text(encoding="utf-8")) for p in (cache / "readings").glob("*.json")]
        ops = [json.loads(p.read_text(encoding="utf-8")) for p in (cache / "opening").glob("*.json")]
        out |= {"filings_triaged": len(tri), "triage_model": sum(t.get("decided_by") == "model" for t in tri),
                "triage_min": sum(t.get("seconds") or 0 for t in tri) / 60, "filings_read": len(rds),
                "read_min": sum(r.get("seconds") or 0 for r in rds) / 60, "openings": len(ops),
                "opening_min": sum(o.get("seconds") or 0 for o in ops) / 60}
    return out


def log_sessions(d: Path, gap: float = 600.0) -> list[float]:
    """Wall minutes of each session, read from run_log.jsonl (a silence over `gap` seconds starts a new session).
    run_summary.json is written only when a session ends normally, so a killed session is missing from it."""
    p = d / "run_log.jsonl"
    if not p.exists():
        return []
    ts = sorted(json.loads(line)["t"] for line in p.read_text(encoding="utf-8").splitlines() if line.strip())
    out, start, prev = [], ts[0], ts[0]
    for t in ts[1:]:
        if t - prev > gap:
            out.append((prev - start) / 60)
            start = t
        prev = t
    return out + [(prev - start) / 60]


def diagnose(v1: dict, b0: dict, grades: dict) -> dict:
    """Where v1's L1 misses come from: each L1 episode's misses beyond A4's (the same run with B0's opening ledger),
    put in one class by what v1's opening step did. Code classes, no judgment; first matching class wins."""
    import ast
    out = {"classes": {}, "bonds": 0, "yearless": 0, "companies": defaultdict(int)}
    for ep, r in v1.items():
        bonds = [i for i in r.get("opening_ledger") or [] if i.get("kind") != "loan"]
        out["bonds"] += len(bonds)
        out["yearless"] += sum(i.get("maturity_year") is None for i in bonds)
        gv, ga = grades["v1"].get(ep, {}), grades.get("a4", {}).get(ep, {})
        if "l1" not in gv or "l1" not in ga:
            continue
        extra = len(gv["l1"]["missed"]) - len(ga["l1"]["missed"])
        bo = b0[ep]["opening"]
        bo = ast.literal_eval(bo) if isinstance(bo, str) else bo
        op = r.get("opening") or {}
        if op.get("error"):
            c = "no opening ledger: the step found no debt table"
        elif op.get("adsh") != bo.get("adsh"):
            c = "a different opening report from B0's"
        elif not bonds:
            c = "same report, no bonds read"
        elif sum(i.get("maturity_year") is None for i in bonds) >= 0.5 * len(bonds):
            c = "same report, half or more of the bonds read without a maturity year"
        else:
            c = "same report, bonds read with their years"
        k = out["classes"].setdefault(c, {"episodes": 0, "extra_missed": 0})
        k["episodes"] += 1
        k["extra_missed"] += extra
        out["companies"][r["company"]] += extra
    return out


def dev_numbers() -> dict:
    """v1's and B0's dev numbers, read from the Week 7 report (so nothing is typed by hand)."""
    t = (ROOT / "docs" / "v1_run.md").read_text(encoding="utf-8")
    out = {}
    for k, name in (("v1", r"\*\*v1\*\* \(agent start, unattended\)"), ("b0", r"B0 \(carry forward\)")):
        m = re.search(r"\| " + name + r" \| ([\d.]+)% \([^)]*\) \| ([\d.]+)% ", t)
        out[k] = (float(m.group(1)), float(m.group(2))) if m else None
    return out


def score() -> int:
    man = manifest()
    runs = {k: load(d) for k, d in DIRS.items()}
    runs = {k: v for k, v in runs.items() if v}
    rec = Records({int(e["cik"]) for e in man.values()})
    grades = grade(runs, man, rec)
    summaries = {k: json.loads((d / "run_summary.json").read_text(encoding="utf-8"))
                 for k, d in SUMMARIES.items() if (d / "run_summary.json").exists()}
    (W8 / "grades.json").write_text(json.dumps(grades, default=str), encoding="utf-8")
    write(runs, grades, man, rec, summaries)
    print(json.dumps({k: {kk: vv for kk, vv in summarise(list(g.values())).get("l1", {}).items()
                          if kk in ("recall", "precision", "episodes")} for k, g in grades.items()}, indent=1,
                     default=str))
    return 0


def write(runs, grades, man, rec, summaries):
    ai25 = {ep for ep, e in man.items() if e["universe"] == "ai25"}
    gen = {ep for ep, e in man.items() if e["universe"] == "gen"}
    v1s = summaries.get("v1", {})
    fz = v1s.get("frozen", {})
    v1 = runs.get("v1", {})
    crashes = v1s.get("crashes", [])
    sess = log_sessions(V1)
    L = ["# The test split — week 8\n",
         "> Generated by `scripts/run_week8.py score` (`scripts/week8_report.py`). Runs: `$AI_DEBT_DATA/week8/`. "
         "The test split (`manifests/test.csv`, frozen in week 1) is opened for the first time this week: 400 episodes, "
         "the AI-25 (100) and the 75-company generalisation set (300), quarters ending 30 September 2025 to 30 June 2026. "
         "Intervals are 95% bootstrap over episodes; differences are paired on the same episodes.\n",
         "## What ran\n",
         f"- **v1, once** (§9.5): the tree of `manifests/v1_freeze.json` ({fz.get('files', '?')} files; changed: "
         f"{len(fz.get('changed', []))}; logged amendment: {', '.join(fz.get('amended', [])) or 'none'}, a grading-side "
         f"file the run does not import), model `{fz.get('model', '?')}` with the frozen digest "
         f"({'same' if fz.get('model_same') else 'DIFFERENT'}), at commit `{(fz.get('git_head') or '?')[:7]}` "
         f"(git tag at that commit: {', '.join(fz.get('git_tags_at_head') or []) or 'none — the owner has not tagged v1'})."
         f" **{len(v1)} of {len(man)} episodes, {len(crashes)} crashes**, "
         f"{sum(sess):.0f} minutes of wall time over {len(sess)} session(s) "
         f"({' + '.join(f'{m:.0f}' for m in sess)} min, read from `run_log.jsonl`). "
         + (f"The first {len(sess) - 1} ended when the system ran short of memory and stopped the run; each resume "
            "skipped finished episodes and continued unfinished ones from their checkpoints, so every episode ran "
            "once to completion — one test pass, not several." if len(sess) > 1 else ""),
         "- **Baselines.** B0 carries the last itemised report forward (no reading). B1 and B2 were document-level "
         "baselines in weeks 4–5; here each becomes an episode ledger: B0's opening ledger, then every filing v1's "
         "triage kept, read by B1's patterns or by one `qwen3:4b` call per document, and applied naively (a new note "
         "is added unless a held bond has its currency, coupon and year; an exit with a coupon and year removes it; "
         "loans and anything missing a value are ignored; nothing filed after the quarter end). **B2 ran on the AI-25 "
         "only** (100 episodes): one call per document over the generalisation set's filings would have taken most of "
         "a day on this laptop (§11 buffer rule).",
         "- **Ablations.** A1: no investigators. A4: oracle start (B0's opening ledger from the answer key). Both reuse "
         "v1's saved triage, readings and opening readings, so they differ from v1 only in what they name. A2: main "
         "documents only, every relevant filing read again without exhibits, **AI-25 only**. A3: timing only, on 4 "
         "AI-25 companies (16 episodes), one company at a time against four, each from an empty model cache. **A5 "
         "(`qwen3:4b` everywhere) is not run**: v1 already uses `qwen3:4b` for every call, so A5 is the v1 row; the "
         "4b/8b comparison exists only at document level (week 1's bake-off).\n"]
    if crashes:
        L.append("Crashed episodes (not graded; counted here, §9.5):\n")
        L += [f"- `{c['episode']}`: {c['error']}" for c in crashes]
        L.append("")
    for k in ("a1", "a4", "a2", "a3seq", "a3par"):
        p = SUMMARIES[k] / "run_log.jsonl"
        if not p.exists():
            continue
        ev = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
        crashed = {e["episode"] for e in ev if e["event"] == "crash"}
        if crashed:
            later = {e["episode"] for e in ev if e["event"] == "done" and not e.get("skipped")} & crashed
            errs = Counter(e["error"].split(":")[0] for e in ev if e["event"] == "crash")
            ts = [e["t"] for e in ev if e["event"] == "crash"]
            L.append(f"**{k.upper()} crashes:** {len(crashed)} episodes crashed ({', '.join(f'{n} {x}' for x, n in errs.items())}"
                     + (f", all within {max(ts) - min(ts):.0f} seconds: SEC's submissions index answered with an empty "
                        "body, and every company still queued failed on it" if set(errs) == {"JSONDecodeError"} else "")
                     + "); "
                     f"{len(later)} of them completed when the run was resumed. Every crash is in "
                     f"`week8/{k}/run_log.jsonl` with its traceback.\n")
    missing = sorted(set(man) - set(v1))
    if missing:
        L.append(f"Episodes v1 did not complete: {len(missing)} — " + ", ".join(f"`{m}`" for m in missing[:20]) + "\n")

    L += ["## The results table (the week 8 check)\n",
          "### All test episodes (AI-25 and the generalisation set)\n", *table(["b0", "b1", "v1", "a1", "a4"], grades,
                                                                               set(man)), "",
          "### AI-25 only (every run, including the two run on the AI-25 alone)\n",
          *table(["b0", "b1", "b2", "v1", "a1", "a4", "a2"], grades, ai25), "",
          "### The generalisation set only (75 companies outside AI, never seen in development)\n",
          *table(["b0", "b1", "v1", "a1", "a4"], grades, gen), "",
          "Principal right is of matched bonds. New and removed bonds are counted in L1 episodes whose opening report is "
          "itemised (the change episodes). Total debt within 2% is graded on every episode whose report states it.\n",
          "## Paired differences (L1)\n"]
    for a, b, eps, what in (("v1", "b0", None, "v1 against B0 (the floor)"), ("v1", "b1", None, "v1 against B1"),
                            ("v1", "b2", ai25, "v1 against B2 (AI-25)"),
                            ("v1", "a1", None, "v1 against A1: what the investigators add"),
                            ("a4", "v1", None, "A4 against v1: what reading the opening ledger costs (oracle minus agent)"),
                            ("v1", "a2", ai25, "v1 against A2: what the exhibits add (AI-25)"),
                            ("v1", "b0", ai25, "v1 against B0, AI-25"), ("v1", "b0", gen, "v1 against B0, generalisation set")):
        p = paired(a, b, grades, eps)
        if p:
            L.append(f"- {what}: {p}.")
    dev = dev_numbers()
    if dev.get("v1") and "v1" in grades:
        s = summarise(list(grades["v1"].values())).get("l1", {})
        sb = summarise(list(grades["b0"].values())).get("l1", {}) if "b0" in grades else {}
        L += ["", "## Dev against test\n",
              "| | Dev recall | Dev precision | Test recall | Test precision |", "|---|---|---|---|---|",
              f"| v1 | {dev['v1'][0]:.1f}% | {dev['v1'][1]:.1f}% | {s['recall'][0] * 100:.1f}% | {s['precision'][0] * 100:.1f}% |"]
        if dev.get("b0") and sb:
            L.append(f"| B0 | {dev['b0'][0]:.1f}% | {dev['b0'][1]:.1f}% | {sb['recall'][0] * 100:.1f}% | "
                     f"{sb['precision'][0] * 100:.1f}% |")
        L.append("\nDev: AI-25, 45 L1 episodes ([`v1_run.md`](v1_run.md)). Test: AI-25 and the generalisation set; the "
                 "two are different companies and quarters, so this is a comparison of settings, not a paired one.\n")

    if "v1" in grades:
        L += ["## By company group (v1 against B0)\n",
              "| Group | Episodes | v1 recall | B0 recall | v1 precision | B0 precision | v1 total within 2% | B0 total within 2% |",
              "|---|---|---|---|---|---|---|---|"]
        groups = defaultdict(set)
        for ep, e in man.items():
            groups[e["group"] if e["universe"] == "ai25" else "generalisation set"].add(ep)
        for gname, eps in sorted(groups.items()):
            gv, gb = _sub(grades["v1"], eps), _sub(grades.get("b0", {}), eps)
            sv_, sb_ = summarise(list(gv.values())).get("l1"), summarise(list(gb.values())).get("l1") if gb else None
            f = lambda s, k: f"{s[k][0] * 100:.1f}%" if s else "—"  # noqa: E731
            ov, nv = _total_ok(gv)
            ob, nb = _total_ok(gb) if gb else (0, 0)
            L.append(f"| {gname} | {len(gv)} | {f(sv_, 'recall')} | {f(sb_, 'recall')} | {f(sv_, 'precision')} | "
                     f"{f(sb_, 'precision')} | {ov} of {nv} | {ob} of {nb} |")
        L.append("")

    if "v1" in grades and "a4" in grades and "b0" in runs:
        dg = diagnose(v1, runs["b0"], grades)
        tot = sum(k["extra_missed"] for k in dg["classes"].values())
        L += ["## Where v1 loses recall\n",
              f"On the L1 episodes, v1 misses **{tot}** more bonds than A4, the same run started from B0's opening "
              "ledger. Each episode is put in one class by what v1's opening step did (code, `diagnose()`):\n",
              "| What the opening step did | Episodes | Bonds missed beyond A4 |", "|---|---|---|"]
        for c, k in sorted(dg["classes"].items(), key=lambda x: -x[1]["extra_missed"]):
            L.append(f"| {c} | {k['episodes']} | {k['extra_missed']} |")
        top = sorted(dg["companies"].items(), key=lambda x: -x[1])[:6]
        L += ["", f"Across all 400 opening ledgers, **{dg['yearless']} of {dg['bonds']}** bonds "
              f"({dg['yearless'] / max(dg['bonds'], 1):.1%}) were read without a maturity year. The grader pairs bonds "
              "only on a due year, so a yearless bond in the ledger is neither a match nor an extra: the report's "
              "bond counts as missed and precision does not move. That is why v1's recall falls while its precision "
              "holds. Largest losses: " + ", ".join(f"{c} {n}" for c, n in top) + ".\n"]

    L.append("## Self-catch rate\n")
    for k in ("v1", "a1", "a4", "a2"):
        if k in grades:
            sc = _selfcatch(runs[k], grades[k])
            L.append(f"- {NAMES[k]}: of the {sc['wrong']} episodes that ended wrong, the checks flagged **{sc['caught']}**"
                     f" ({sc['caught'] / max(sc['wrong'], 1):.0%}); they flagged {sc['alarms']} of the {sc['right']} "
                     "that ended right.")
    L.append("")

    if v1:
        valid = sum(r.get("signal_contract", {}).get("valid", False) for r in v1.values())
        sect = json.loads((V1 / "sector_index.json").read_text(encoding="utf-8")) if (V1 / "sector_index.json").exists() \
            else {"records": [], "validation": {}}
        sbad = sum(bool(v) for v in sect["validation"].values())
        L += ["## The signal contract on test\n",
              f"**{valid} of {len(v1)}** company-quarter records and **{len(sect['records']) - sbad} of "
              f"{len(sect['records'])}** sector-quarter records validate against `contracts/signals_v1.schema.json`."]
        refused = {k: r["signal_contract"]["problems"] for k, r in sorted(v1.items())
                   if not r.get("signal_contract", {}).get("valid", False)}
        L += [f"- `{k}` ({v1[k]['company']}): {'; '.join(p)}" for k, p in refused.items()]
        L.append("")

    L += ["## Cost\n",
          "| Run | Episodes | Wall time | Filings triaged (model) | Filings read | Opening reports read | Investigations | "
          "Model minutes: triage / reading / opening / investigators |", "|---|---|---|---|---|---|---|---|"]
    for k, cache in (("v1", V1), ("a1", None), ("a4", None), ("a2", W8 / "a2")):
        if k not in runs:
            continue
        c = cost(runs[k], cache, summaries.get(k))
        if log_sessions(SUMMARIES[k]):
            c["wall_min"] = sum(log_sessions(SUMMARIES[k]))
        if cache is None:
            c |= {"filings_triaged": c["triage_live"], "triage_model": "—", "triage_min": 0.0,
                  "filings_read": c["readings_live"], "read_min": 0.0, "openings": c["opening_live"], "opening_min": 0.0}
        wall = f"{c['wall_min']:.0f} min" if c["wall_min"] is not None else "—"
        if k == "a2":  # its triage and opening caches are seeded copies of v1's: only the readings are its own
            L.append(f"| {NAMES[k]} | {c['episodes']} | {wall} | (v1's) | {c['filings_read']} | (v1's) | "
                     f"{c['investigations']} | — / {c['read_min']:.0f} / — / {c['inv_min']:.0f} |")
            continue
        L.append(f"| {NAMES[k]} | {c['episodes']} | {wall} | {c['filings_triaged']} ({c['triage_model']}) | "
                 f"{c['filings_read']} | {c['openings']} | {c['investigations']} | {c['triage_min']:.0f} / "
                 f"{c['read_min']:.0f} / {c['opening_min']:.0f} / {c['inv_min']:.0f} |")
    if "b2" in runs:
        secs = sum(r.get("model_seconds", 0) for r in runs["b2"].values())
        docs = sum(f["documents"] for r in runs["b2"].values() for f in r.get("filings", []))
        unp = sum(r.get("unparsed_answers", 0) for r in runs["b2"].values())
        L.append(f"| {NAMES['b2']} | {len(runs['b2'])} | — | (v1's) | {docs} documents | — | — | — / {secs / 60:.0f} / — / — |")
        L.append(f"\nB2 answers that were not valid JSON: {unp}.")
    L.append("\nA1 and A4 reuse v1's saved triage, readings and opening readings: their filings columns count only what "
             "each had to do afresh. B0 and B1 call no model.\n")
    if "a3seq" in summaries and "a3par" in summaries:
        a, b = summaries["a3seq"], summaries["a3par"]
        L += ["### A3 — what parallelism buys on one GPU\n",
              f"The same 16 episodes (4 AI-25 companies, seed 20261204), each from an empty model cache: **one company at a "
              f"time {a['wall_seconds'] / 60:.1f} minutes; four at a time {b['wall_seconds'] / 60:.1f} minutes** "
              f"({a['wall_seconds'] / max(b['wall_seconds'], 1):.2f}× faster). The model has one slot either way, so "
              "parallelism overlaps only the filing fetches, parsing and code with the model's work.\n"]

    L += ["## What was not done, and why\n",
          "- **A5** not run: v1 is `qwen3:4b` everywhere already (see *What ran*).",
          "- **B2 and A2** on the AI-25 only: the model time for the generalisation set's filings (§11's buffer rule "
          "allows dropping the generalisation set to ~40 companies and A2/A5 when behind).",
          "- **A3** on 16 episodes: it measures time, not accuracy.",
          "- **Unannounced share** (§9.2) not measured on test: it needs Week 2's change search, built for dev only.",
          "- **v2** is week 9: the fixes for P66–P68 and for the failures seen here are made on dev, then the test "
          "split is run once more.\n",
          "## Who decided what\n",
          "Which filings are about debt, what each announces, which table rows are instruments and which passage states a "
          "missing value are `qwen3:4b`'s judgments (P8), flagged in every record; so is every value B2 reports. Every "
          "number in v1's ledgers was parsed by code from a cited passage, table cell or ledger row. The grades are code "
          "against the answer key. This report was generated on 2026-12-04, before any review; Om Mali reviewed it "
          "and cleared the week 8 gate on 2026-12-05 (logs/RUN_LOG.md)."]
    (ROOT / "docs" / "test_results.md").write_text("\n".join(L) + "\n", encoding="utf-8")
