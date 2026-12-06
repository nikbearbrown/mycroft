"""Week 8: the full evaluation on the test split (DESIGN.md §11 week 8, §9.3–§9.5).

The test split (`manifests/test.csv`, frozen in week 1: 400 episodes, the AI-25 and the 75-company generalisation set,
quarters ending 2025-09-30 to 2026-06-30) is opened for the first time here. v1 runs on it **once** (§9.5).

  check                 is the tree v1? Every file in `manifests/v1_freeze.json` must hash as frozen, or as a logged
                        amendment (the Week 7 grader narrowing). Prints the state; `run` refuses on any other change.
  run <variant> [w]     one run through the batch scheduler (`graph/scheduler.py`), resumable:
                          v1     the frozen tracker, agent start, investigators on — every decision live; the
                                 triage, readings and opening readings it saves are the cache the ablations reuse
                          a1     ablation A1: no investigators (the self-checks still run and are recorded), from
                                 v1's saved triage, readings and opening readings — no model call is new
                          a4     ablation A4: oracle start (B0's opening ledger from the answer key) with v1's
                                 saved triage and readings; investigators on (their calls are new)
                          a2     ablation A2: main documents only, no exhibits — every relevant filing read again
                                 from its main document alone; v1's triage and opening readings reused; AI-25 only
                          a3seq  ablation A3 (timing): 4 AI-25 companies (seed 20261204), all 16 quarters, one
                          a3par  company at a time vs four, each from an empty model cache
  baselines             B0 (carry forward), B1 (regex) and B2 (one model call per document) as episode ledgers:
                        the opening ledger B0 carries forward, then every filing v1's triage kept, read by B1's
                        patterns or by one `qwen3:4b` call per document, applied naively (below). B2: AI-25 only.
  score                 grade every run and write docs/test_results.md (`week8_report.py`)

B1 and B2 at episode level (they were document-level baselines in weeks 4–5): a new note with a coupon, a maturity year
and a principal is added unless a held bond has the same currency, coupon and year; an exit with a coupon and year
removes the held bond with that key; anything else (loans, facilities, values missing) is ignored; filings accepted
after the quarter end are not applied (as P55 does for the tracker). No merging, no checks, no investigators, no
opening reader. They are given v1's triage decisions, so the documents they read are the tracker's.

Ablation A5 (`qwen3:4b` everywhere) is not run: v1 already uses `qwen3:4b` for every model call (the week 1 pick), so
A5 is the v1 row by construction; the 4b/8b comparison exists at document level only (the week 1 bake-off).
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

from ai_debt_tracker import config
from ai_debt_tracker.documents.store import DocumentStore
from ai_debt_tracker.eval.baselines import regex_reader, single_call
from ai_debt_tracker.eval.baselines.carry_forward import carry_forward
from ai_debt_tracker.graph import scheduler
from ai_debt_tracker.graph import supervisor as sv
from ai_debt_tracker.graph.nodes import reader as rd
from ai_debt_tracker.graph.nodes import timeline as tl
from ai_debt_tracker.ledger.parsers import rates_match
from ai_debt_tracker.mcp_servers.edgar_pit_core import PointInTimeEdgar
from ai_debt_tracker.sec import SecClient
from ai_debt_tracker.signals import compute as sig
from ai_debt_tracker.signals import contract

import run_episodes as w5
import run_week7 as r7

ROOT = Path(__file__).resolve().parents[1]
W8 = config.data_dir() / "week8"
V1 = W8 / "test_v1"
LOG = config.data_dir() / "logs" / "edgar_pit_week8.jsonl"
A3_SEED = 20261204
VARIANTS = {
    "v1": {"start": "agent", "inv": True, "cache": V1, "universe": None},
    "a1": {"start": "agent", "inv": False, "cache": V1, "universe": None},
    "a4": {"start": "oracle", "inv": True, "cache": V1, "universe": None},
    "a2": {"start": "agent", "inv": True, "cache": W8 / "a2", "universe": "ai25", "main_only": True},
    "a3seq": {"start": "agent", "inv": True, "cache": W8 / "a3seq", "universe": "a3", "workers": 1},
    "a3par": {"start": "agent", "inv": True, "cache": W8 / "a3par", "universe": "a3", "workers": 4},
}


def _save(path: Path, obj) -> None:
    r7._save(path, obj)


def _load(path: Path):
    return r7._load(path)


def test_episodes(universe: str | None = None) -> list[dict]:
    with open(ROOT / "manifests" / "test.csv", encoding="utf-8") as f:
        eps = list(csv.DictReader(line for line in f if not line.startswith("#")))
    if universe == "a3":
        ciks = sorted({e["cik"] for e in eps if e["universe"] == "ai25"}, key=int)
        pick = set(random.Random(A3_SEED).sample(ciks, 4))
        return [e for e in eps if e["cik"] in pick]
    return [e for e in eps if universe is None or e["universe"] == universe]


def out_dir(variant: str) -> Path:
    return V1 if variant == "v1" else W8 / variant


# ------------------------------------------------------------------------------------ is this v1?
def frozen_state() -> dict:
    man = json.loads((ROOT / "manifests" / "v1_freeze.json").read_text(encoding="utf-8"))
    amended_to = {a["path"]: a["sha256_now"] for a in man.get("amendments", [])}
    changed, amended = [], []
    for r in man["files"]:
        p = ROOT / r["path"]
        h = hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() if p.exists() else None
        if h == r["sha256"]:
            continue
        (amended if h is not None and amended_to.get(r["path"]) == h else changed).append(r["path"])
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              timeout=20).stdout.strip() or None
        tags = subprocess.run(["git", "tag", "--points-at", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              timeout=20).stdout.split()
    except Exception:  # noqa: BLE001
        head, tags = None, []
    digest = None
    try:
        with urllib.request.urlopen(f"{config.OLLAMA_HOST}/api/tags", timeout=10) as r:
            digest = next((m["digest"] for m in json.loads(r.read())["models"] if m["name"] == r7.MODEL), None)
    except Exception:  # noqa: BLE001
        pass
    return {"tree_sha256": man["tree_sha256"], "files": len(man["files"]), "changed": changed, "amended": amended,
            "git_head": head, "git_tags_at_head": tags, "model": r7.MODEL, "model_digest_now": digest,
            "model_digest_frozen": man["model"]["ollama_digest"],
            "model_same": digest == man["model"]["ollama_digest"]}


# ------------------------------------------------------------------------------------ the runs
def run(variant: str, workers: int | None = None) -> int:
    from langgraph.checkpoint.sqlite import SqliteSaver
    var = VARIANTS[variant]
    state = frozen_state()
    if state["changed"] or not state["model_same"]:
        print("not the v1 tree or model — refusing:", state)
        return 2
    workers = workers or var.get("workers", 4)
    eps = test_episodes(var["universe"])
    out = out_dir(variant)
    r7.OUT = var["cache"]                          # where make_tools keeps triage, readings and opening readings
    if variant == "a2":
        _seed_cache(var["cache"])
        orig = w5.reading_docs
        w5.reading_docs = lambda row: [d for d in orig(row) if not d["type"].upper().startswith("EX-")]
    opens = w5.openings(eps)[0] if var["start"] == "oracle" else {}
    client = SecClient()
    for d in ("episodes", "signals", "checkpoints"):
        (out / d).mkdir(parents=True, exist_ok=True)
    log_path = out / "run_log.jsonl"

    def on_event(rec):
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, default=str) + "\n")
        if rec["event"] != "start":
            print(json.dumps({k: v for k, v in rec.items() if k != "traceback"}, default=str)[:300], flush=True)

    def run_one(e: dict) -> dict:
        path = out / "episodes" / f"{e['episode_id']}.json"
        if path.exists():
            return {"skipped": True}
        cik = int(e["cik"])
        pit = PointInTimeEdgar.for_episode(cik, e["target_adsh"], client=client, log_path=LOG)
        stats = Counter()
        tools = r7.make_tools(pit, client, e, stats)
        if not var["inv"]:
            tools.investigate = None
        if var["start"] == "oracle":
            tools.opening = None
        with SqliteSaver.from_conn_string(str(out / "checkpoints" / f"{cik}.sqlite")) as saver:
            graph = sv.build(tools, saver)
            cfg = {"configurable": {"thread_id": e["episode_id"]}, "max_concurrency": 4, "recursion_limit": 60}
            t0 = time.time()
            snap = graph.get_state(cfg)
            if snap.next:
                res, resumed = graph.invoke(None, cfg), True
            elif snap.values.get("checks"):
                res, resumed = snap.values, True
            else:
                inp = {"episode": e["episode_id"], "cik": cik, "quarter_end": w5.iso(e["target_period"]),
                       "window_open": e["window_open"], "cutoff_date": pit.cutoff_date, "rounds": 0}
                if var["start"] == "oracle":
                    o = opens[e["episode_id"]]
                    inp |= {"opening": o["instruments"], "opening_totals": o["totals"]}
                res, resumed = graph.invoke(inp, cfg), False
        orr = res.get("opening_reading") or {}
        if var["start"] == "oracle":
            o = opens[e["episode_id"]]
            opening = {"adsh": o["opening_adsh"], "note": o["note"], "source": "answer key (B0's choice)"}
        else:
            opening = {"adsh": orr.get("adsh"), "form": orr.get("form"), "period": orr.get("period"),
                       "error": orr.get("error")}
        ot = res.get("opening_totals")
        rec = {"episode": e["episode_id"], "cik": cik, "company": e["company"], "group": e["group"],
               "universe": e["universe"], "split": "test", "variant": variant, "version": "v1",
               "start": var["start"], "investigators": var["inv"], "main_documents_only": bool(var.get("main_only")),
               "quarter_end": w5.iso(e["target_period"]), "target_adsh": e["target_adsh"],
               "graded_level": e["graded_level"], "cutoff": pit.as_of, "opening": opening, "opening_reading": orr,
               "opening_ledger": res.get("opening") if var["start"] == "agent" else None,
               "opening_totals": (ot or {}) | {"cash": (orr.get("cash") or {}).get("usd")},
               "candidates": len(res["candidates"]),
               "relevant": [{"accession": r["accession"], "form": r["form"], "accepted": r["accepted"],
                             "decided_by": r["triage"]["decided_by"], "event_type": r["triage"]["event_type"]}
                            for r in res["relevant"]],
               "readings": res.get("readings", []), "ledger": res["ledger"], "checks": res["checks"],
               "findings": res.get("findings", []), "rounds": res.get("rounds", 0),
               "timings": res.get("timings", []), "wall_seconds": round(time.time() - t0, 1), "cache": dict(stats),
               "resumed": resumed}
        s = sig.company_quarter(rec)
        problems = contract.validate(s)
        _save(out / "signals" / f"{e['episode_id']}.json", s)
        rec["signal_contract"] = {"valid": not problems, "problems": problems}
        _save(path, rec)
        return {"resumed": resumed, "valid": not problems}

    started = time.time()
    res = scheduler.run_batch(eps, run_one, workers=workers, on_event=on_event)
    summary = {"variant": variant, "split": "test", "started": time.strftime("%Y-%m-%dT%H:%M:%S",
                                                                             time.localtime(started)),
               "finished": time.strftime("%Y-%m-%dT%H:%M:%S"), "episodes": len(eps),
               "completed": len(list((out / "episodes").glob("*.json"))), "crashes": res["crashes"],
               "wall_seconds": res["wall_seconds"], "workers": res["workers"], "companies": res["companies"],
               "max_concurrent_companies": res["max_concurrent_companies"], "frozen": state}
    prev = _load(out / "run_summary.json") or {}
    summary["sessions"] = prev.get("sessions", []) + [
        {k: summary[k] for k in ("started", "finished", "completed", "wall_seconds")}
        | {"crashes": len(res["crashes"]), "ran": sum(not v.get("skipped") for v in res["episodes"].values())}]
    _save(out / "run_summary.json", summary)
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((out / "signals").glob("*.json"))]
    sect = sig.sector(recs)
    bad = {s["quarter_end"]: contract.validate(s, "sector_quarter") for s in sect}
    _save(out / "sector_index.json", {"records": sect, "validation": bad})
    print(f"\n{variant}: {summary['completed']} of {len(eps)} episodes; {len(res['crashes'])} crashes; "
          f"{res['wall_seconds'] / 60:.1f} min; sector quarters {len(sect)}, invalid {sum(bool(v) for v in bad.values())}")
    return 0 if not res["crashes"] else 1


def _seed_cache(cache: Path) -> None:
    """A2 starts from v1's triage decisions and opening readings (copied, never moved); readings are its own."""
    for sub in ("triage", "opening"):
        (cache / sub).mkdir(parents=True, exist_ok=True)
        for p in (V1 / sub).glob("*.json"):
            q = cache / sub / p.name
            if not q.exists():
                q.write_bytes(p.read_bytes())


# ------------------------------------------------------------------------------------ B0, B1, B2 as episode ledgers
def _key(i: dict):
    return (i.get("currency") or "USD", i.get("coupon_pct"), i.get("maturity_year"))


def _same(a: dict, b: dict) -> bool:
    return ((a.get("currency") or "USD") == (b.get("currency") or "USD") and a.get("maturity_year") == b.get(
        "maturity_year") and a.get("coupon_pct") is not None and b.get("coupon_pct") is not None
            and rates_match(a["coupon_pct"], b["coupon_pct"]))


def naive_apply(base: dict, filings: list[dict], quarter_end: str, tag: str) -> dict:
    """B1/B2: apply what each filing names, in order, with no merging and no checks."""
    held = [dict(i) for i in base["instruments"]]
    totals = dict(base["totals"])
    log, n = [], 0
    for f in sorted(filings, key=lambda f: f["accepted"]):
        if f["accepted"][:10] > quarter_end:
            log.append({"accession": f["accession"], "change": "after the quarter end, not applied"})
            continue
        for x in f["instruments"]:
            if x.get("kind") not in ("notes", "convertible_notes") or x.get("coupon_pct") is None \
                    or not x.get("maturity_year"):
                continue
            usd = x.get("principal") if (x.get("currency") or "USD") == "USD" else None
            if x.get("action_class") == "new" and x.get("principal"):
                if any(i.get("kind") == "bond" and _same(i, x) for i in held):
                    continue
                n += 1
                held.append({"kind": "bond", "currency": x.get("currency") or "USD", "principal": x["principal"],
                             "coupon_pct": x["coupon_pct"], "maturity_year": x["maturity_year"],
                             "amount_usd": usd, "id": f"new-{tag}-{n}", "source": {"accession": f["accession"]}})
                if usd and "total_debt" in totals:
                    totals["total_debt"] += usd
                log.append({"accession": f["accession"], "change": "added", "key": list(_key(x))})
            elif x.get("action_class") == "exit":
                hit = next((i for i in held if i.get("kind") == "bond" and _same(i, x)), None)
                if hit is not None:
                    held.remove(hit)
                    if hit.get("amount_usd") and "total_debt" in totals:
                        totals["total_debt"] -= hit["amount_usd"]
                    log.append({"accession": f["accession"], "change": "removed", "key": list(_key(x))})
    return {"instruments": held, "totals": totals, "meta": {"baseline": tag, "log": log}}


def baselines(which: list[str]) -> int:
    v1 = {r["episode"]: r for r in (json.loads(p.read_text(encoding="utf-8"))
                                     for p in (V1 / "episodes").glob("*.json"))}
    eps = test_episodes()
    opens, records = w5.openings(eps)
    client = SecClient()
    for tag in which:
        d = W8 / tag
        d.mkdir(parents=True, exist_ok=True)
        todo = [e for e in eps if tag != "b2" or e["universe"] == "ai25"]
        t_all, done = time.time(), 0
        for e in todo:
            path = d / f"{e['episode_id']}.json"
            if path.exists():
                continue
            o = opens[e["episode_id"]]
            base = carry_forward(records[o["opening_adsh"]], e["target_period"])
            rec = {"episode": e["episode_id"], "cik": int(e["cik"]), "company": e["company"], "group": e["group"],
                   "universe": e["universe"], "variant": tag, "graded_level": e["graded_level"],
                   "target_adsh": e["target_adsh"], "opening": {"adsh": o["opening_adsh"], "note": o["note"]}}
            if tag == "b0":
                rec["ledger"] = base
            else:
                if e["episode_id"] not in v1:
                    print("v1 has not run", e["episode_id"], "- skipped")
                    continue
                keep = {r["accession"] for r in v1[e["episode_id"]]["relevant"]}
                cik = int(e["cik"])
                pit = PointInTimeEdgar.for_episode(cik, e["target_adsh"], client=client, log_path=LOG)
                rows = [r for r in tl.to_json(tl.timeline(pit, cik, e["window_open"], pit.cutoff_date,
                                                          tl.issuing_subsidiaries(cik))) if r["accession"] in keep]
                filings, secs, unparsed = [], 0.0, 0
                for row in rows:
                    docs = w5.reading_docs(row)
                    if tag == "b1":
                        store = DocumentStore(pit)
                        texts = []
                        for dd in docs:
                            doc = store.open(f"{row['cik']}/{row['accession']}/{dd['document']}")
                            texts += [s["text"] for s in doc.sentences] + [" | ".join(r) for t in doc.tables
                                                                         for r in t.rows]
                        ins = regex_reader.extract(texts)
                    else:
                        texts = [pit.fetch(row["cik"], row["accession"], dd["document"], 0,
                                           single_call.VISIBLE_CHARS)["text"] for dd in docs]
                        ins, s_, bad = single_call.extract(
                            texts, lambda p, sc, m, npred, nctx: rd.call_model(p, sc, m, num_predict=npred,
                                                                                num_ctx=nctx)[0])
                        secs += s_
                        unparsed += bad
                    filings.append({"accession": row["accession"], "accepted": row["accepted"],
                                    "documents": len(docs), "instruments": ins})
                rec["ledger"] = naive_apply(base, filings, w5.iso(e["target_period"]), tag)
                rec["filings"] = filings
                rec["model_seconds"] = round(secs, 1)
                rec["unparsed_answers"] = unparsed
            _save(path, rec)
            done += 1
            if done % 20 == 0:
                print(tag, done, f"{(time.time() - t_all) / 60:.1f} min", flush=True)
        print(tag, "done:", done, "new;", len(list(d.glob('*.json'))), "of", len(todo),
              f"{(time.time() - t_all) / 60:.1f} min", flush=True)
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "score"
    if cmd == "check":
        print(json.dumps(frozen_state(), indent=1))
        sys.exit(0)
    if cmd == "run":
        sys.exit(run(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else None))
    if cmd == "baselines":
        sys.exit(baselines(sys.argv[2:] or ["b0", "b1", "b2"]))
    from week8_report import score
    sys.exit(score())
