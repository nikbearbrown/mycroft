"""Week 9: one improvement round on dev, then v2 (DESIGN.md §11 week 9, §9.5).

The fixes are P69 (a due year in its own column), P70 (a chosen total under half of the bonds read), P72 (header dates
in figures) and P73 (bonds taken from the annual report when the quarterly report does not list them) in the
opening-ledger reader, and P68 (loan repayments capped at the loans held; a total below zero withheld
and flagged) in the engine. They were found and measured **on dev only**; the test split is not opened by this script
until v2 is frozen and the run is approved by a named human.

  dev-openings          re-read every opening report the v1 dev run read (`$AI_DEBT_DATA/week7/v1/opening/`) with this
                        code into `week9/dev_v2/opening/`. The model's v1 answer is reused when code offers it the same
                        candidate tables, so a difference is the code's, not the model's run-to-run variance (as Week 7's
                        `opening_w7.py` did); a report whose tables changed is asked again and counted.
  dev [workers]         v2 over the 95 AI-25 dev episodes, agent start, investigators on, through the batch scheduler.
                        v1's triage decisions and readings are copied in (the triage and reader code did not change, so
                        they are what v2 would decide); the opening readings are this week's; investigators run live.
  freeze                write `manifests/v2_freeze.json` (the same file set as v1's freeze, plus this script and the test
                        manifest): what "v2" is. Run only when the dev results have been reviewed.
  check                 is the tree v2? (the files in `manifests/v2_freeze.json`, and the model digest)
  test [workers]        v2 once on the test split (§9.5). Refuses unless the tree and model are v2 as frozen and
                        `manifests/v2_freeze.json` names the human who approved the run. v1's saved test triage and
                        readings are reused (unchanged code); opening readings reuse v1's model answers where the tables
                        are the same, as on dev; investigators run live.
  score-dev             grade v2 against v1 and B0 on dev; writes docs/v2_dev.md (`week9_report.py`)

Usage:  python scripts/run_week9.py dev-openings | dev [w] | freeze | check | test [w] | score-dev
"""

from __future__ import annotations

import hashlib
import json
import sys
import time
import urllib.request
from collections import Counter
from pathlib import Path

from ai_debt_tracker import config
from ai_debt_tracker.documents.store import DocumentStore
from ai_debt_tracker.graph import scheduler
from ai_debt_tracker.graph import supervisor as sv
from ai_debt_tracker.graph.nodes import investigator as inv
from ai_debt_tracker.graph.nodes import opening as op
from ai_debt_tracker.mcp_servers.edgar_pit_core import PointInTimeEdgar
from ai_debt_tracker.sec import SecClient
from ai_debt_tracker.signals import compute as sig
from ai_debt_tracker.signals import contract

import opening_eval as oe
import run_episodes as w5
import run_week7 as r7
import run_week8 as r8

ROOT = Path(__file__).resolve().parents[1]
D = config.data_dir()
W9 = D / "week9"
DEV_V1, DEV_V2 = D / "week7" / "v1", W9 / "dev_v2"
TEST_V1, TEST_V2 = D / "week8" / "test_v1", W9 / "test_v2"
LOG = D / "logs" / "edgar_pit_week9.jsonl"
FROZEN = r7.FROZEN + ["scripts/run_week9.py", "scripts/run_week8.py", "manifests/test.csv"]
FREEZE = ROOT / "manifests" / "v2_freeze.json"


def _copy_cache(src: Path, dst: Path, subs=("triage", "readings")) -> int:
    """Copy (never move) saved decisions of unchanged code from one run's cache into another's."""
    n = 0
    for sub in subs:
        (dst / sub).mkdir(parents=True, exist_ok=True)
        for p in (src / sub).glob("*.json"):
            q = dst / sub / p.name
            if not q.exists():
                q.write_bytes(p.read_bytes())
                n += 1
    return n


# ------------------------------------------------------------------------------------ opening readings
def reread_openings(src: Path, dst: Path, episodes: list[dict], model: str = r7.MODEL) -> dict:
    """Re-read every opening report `src` holds with this code; the model's saved answer is reused when the candidate
    tables are the same. Returns counts."""
    by_adsh = {}
    for p in (src / "episodes").glob("*.json"):
        r = json.loads(p.read_text(encoding="utf-8"))
        a = (r.get("opening") or {}).get("adsh")
        if a:
            by_adsh.setdefault(a, r)
    man = {e["episode_id"]: e for e in episodes}
    (dst / "opening").mkdir(parents=True, exist_ok=True)
    stats = Counter()
    for path in sorted((src / "opening").glob("*.json")):
        out = dst / "opening" / path.name
        if out.exists():
            stats["already"] += 1
            continue
        old = json.loads(path.read_text(encoding="utf-8"))
        ep = by_adsh.get(old["adsh"])
        if ep is None or not old.get("document"):
            out.write_bytes(path.read_bytes())
            stats["copied (no document)"] += 1
            continue
        cik = int(ep["cik"])
        pit = PointInTimeEdgar.for_episode(cik, man[ep["episode"]]["target_adsh"], log_path=LOG)
        # through the episode that read it: its point-in-time cut-off is the one that let v1 see this report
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
            new = op.read_opening(doc, old["form"], old["period"], model=model, ask=ask)
        new |= {k: old[k] for k in ("adsh", "form", "period", "document")}
        new["reused_model_answer"] = not state["asked"]
        out.write_text(json.dumps(new, indent=0), encoding="utf-8")
        stats["model asked again" if state["asked"] else "model answer reused"] += 1
    return dict(stats)


# ------------------------------------------------------------------------------------ P73
def choose_annual(pit, cik: int, e: dict, before: str):
    """The last annual report (10-K) the cut-off allows with a period before `before`: (adsh, period, main document)."""
    refs = sorted((r for r in pit.index(cik).values() if r.form == "10-K" and r.accession != e["target_adsh"]
                   and pit.visible(r) and r.report_date and r.report_date < before),
                  key=lambda r: r.accepted, reverse=True)
    for r in refs:
        try:
            ex = pit.exhibits(cik, r.accession)
        except Exception:  # noqa: BLE001 — a report the cut-off refuses is passed over
            continue
        main = next((d for d in ex if d["type"] == "10-K"), None)
        if main:
            return r.accession, r.report_date, main["document"]
    return None


def with_annual(tools, pit, e: dict, stats: Counter):
    """P73: wrap the opening tool. When the latest report is quarterly, read the last annual report too (cached like
    any opening reading) and let `op.prefer_itemised` take the bonds from it if the quarterly lists under half."""
    base = tools.opening

    def opening(state):
        hit = base(state)
        if not hit.get("adsh") or hit.get("form") not in ("10-Q", "10-Q/A"):
            return hit
        cik = int(state["cik"])
        ann = choose_annual(pit, cik, e, hit.get("period") or w5.iso(e["target_period"]))
        if ann is None:
            return hit
        adsh, period, doc_name = ann
        path = r7.OUT / "opening" / f"{adsh}.json"
        rec = r7._load(path)
        if rec is None:
            doc = DocumentStore(pit).open(f"{cik}/{adsh}/{doc_name}")
            with r7.GPU:
                rec = op.read_opening(doc, "10-K", period, model=r7.MODEL)
            rec |= {"adsh": adsh, "form": "10-K", "period": period, "document": doc_name}
            r7._save(path, rec)
            stats["annual report read live (P73)"] += 1
        else:
            stats["annual report reused (P73)"] += 1
        out = op.prefer_itemised(hit, rec, w5.iso(e["target_period"]))
        if out is not hit:
            stats["bonds taken from the annual report (P73)"] += 1
        return out

    tools.opening = opening
    return tools


# ------------------------------------------------------------------------------------ the run
def run(split: str, workers: int = 4) -> int:
    from langgraph.checkpoint.sqlite import SqliteSaver
    if split == "dev":
        eps, out, version = w5.dev_episodes(), DEV_V2, "v2-dev"
    else:
        state = frozen_state()
        if state["changed"] or not state["model_same"] or not state.get("approved_by"):
            print("not the v2 tree or model, or the test run is not approved in manifests/v2_freeze.json — refusing:",
                  json.dumps(state, indent=1))
            return 2
        eps, out, version = r8.test_episodes(), TEST_V2, "v2"
    r7.OUT = out                                   # make_tools keeps triage, readings and openings here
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
        tools = with_annual(r7.make_tools(pit, client, e, stats), pit, e, stats)          # P73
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
                res, resumed = graph.invoke({"episode": e["episode_id"], "cik": cik,
                                             "quarter_end": w5.iso(e["target_period"]), "window_open": e["window_open"],
                                             "cutoff_date": pit.cutoff_date, "rounds": 0}, cfg), False
        orr = res.get("opening_reading") or {}
        ot = res.get("opening_totals")
        rec = {"episode": e["episode_id"], "cik": cik, "company": e["company"], "group": e["group"],
               "universe": e.get("universe"), "split": split, "version": version, "start": "agent",
               "investigators": True, "quarter_end": w5.iso(e["target_period"]), "target_adsh": e["target_adsh"],
               "graded_level": e["graded_level"], "cutoff": pit.as_of,
               "opening": {"adsh": orr.get("adsh"), "form": orr.get("form"), "period": orr.get("period"),
                           "error": orr.get("error")},
               "opening_bonds_from": orr.get("bonds_from"),
               "opening_reading": orr, "opening_ledger": res.get("opening"),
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
        r7._save(out / "signals" / f"{e['episode_id']}.json", s)
        rec["signal_contract"] = {"valid": not problems, "problems": problems}
        r7._save(path, rec)
        return {"resumed": resumed, "valid": not problems}

    started = time.time()
    res = scheduler.run_batch(eps, run_one, workers=workers, on_event=on_event)
    summary = {"version": version, "split": split,
               "started": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(started)),
               "finished": time.strftime("%Y-%m-%dT%H:%M:%S"), "episodes": len(eps),
               "completed": len(list((out / "episodes").glob("*.json"))), "crashes": res["crashes"],
               "wall_seconds": res["wall_seconds"], "workers": res["workers"]}
    prev = r7._load(out / "run_summary.json") or {}
    summary["sessions"] = prev.get("sessions", []) + [
        {k: summary[k] for k in ("started", "finished", "completed", "wall_seconds")}
        | {"crashes": len(res["crashes"]), "ran": sum(not v.get("skipped") for v in res["episodes"].values())}]
    r7._save(out / "run_summary.json", summary)
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((out / "signals").glob("*.json"))]
    sect = sig.sector(recs)
    bad = {s["quarter_end"]: contract.validate(s, "sector_quarter") for s in sect}
    r7._save(out / "sector_index.json", {"records": sect, "validation": bad})
    print(f"\n{version}: {summary['completed']} of {len(eps)} episodes; {len(res['crashes'])} crashes; "
          f"{res['wall_seconds'] / 60:.1f} min; sector quarters {len(sect)}, invalid {sum(bool(v) for v in bad.values())}")
    return 0 if not res["crashes"] else 1


# ------------------------------------------------------------------------------------ v2
def _digest() -> str | None:
    try:
        with urllib.request.urlopen(f"{config.OLLAMA_HOST}/api/tags", timeout=10) as r:
            return next((m["digest"] for m in json.loads(r.read())["models"] if m["name"] == r7.MODEL), None)
    except Exception:  # noqa: BLE001
        return None


def _hash(p: Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def freeze(date: str) -> int:
    files = sorted({p for g in FROZEN for p in ROOT.glob(g) if p.is_file() and "__pycache__" not in p.parts})
    h, rows = hashlib.sha256(), []
    for p in files:
        d = _hash(p)
        h.update(f"{p.relative_to(ROOT).as_posix()} {d}\n".encode())
        rows.append({"path": p.relative_to(ROOT).as_posix(), "sha256": d})
    v1 = json.loads((ROOT / "manifests" / "v1_freeze.json").read_text(encoding="utf-8"))
    was = {r["path"]: r["sha256"] for r in v1["files"]}
    man = {"version": "v2", "date": date,
           "what": "The AI Debt Tracker after Week 9's dev-only improvement round (P68, P69, P70, P72, P73), frozen before "
                   "the test split is run once more (DESIGN.md §9.5). Any change to a listed file after this is not v2.",
           "tree_sha256": h.hexdigest(), "files": rows,
           "changed_since_v1": sorted(r["path"] for r in rows if was.get(r["path"]) not in (None, r["sha256"])),
           "new_since_v1": sorted(r["path"] for r in rows if r["path"] not in was),
           "model": {"name": r7.MODEL, "ollama_digest": _digest(), "use": v1["model"]["use"]},
           "settings": v1["settings"],
           "test_run_approved_by": None,
           "git_tag": "not made by the agent: the repository owner tags v2 when committing (git is theirs)"}
    FREEZE.write_text(json.dumps(man, indent=1) + "\n", encoding="utf-8")
    print(f"v2: {len(rows)} files ({len(man['changed_since_v1'])} changed and {len(man['new_since_v1'])} new since "
          f"v1), tree {man['tree_sha256'][:16]}…, model digest {str(man['model']['ollama_digest'])[:16]}")
    return 0


def frozen_state() -> dict:
    if not FREEZE.exists():
        return {"changed": ["manifests/v2_freeze.json missing"], "model_same": False, "approved_by": None}
    man = json.loads(FREEZE.read_text(encoding="utf-8"))
    changed = [r["path"] for r in man["files"] if not (ROOT / r["path"]).exists()
               or _hash(ROOT / r["path"]) != r["sha256"]]
    digest = _digest()
    return {"tree_sha256": man["tree_sha256"], "files": len(man["files"]), "changed": changed,
            "model_digest_now": digest, "model_same": digest == man["model"]["ollama_digest"],
            "approved_by": man.get("test_run_approved_by")}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "dev-openings":
        n = _copy_cache(DEV_V1, DEV_V2)
        print(json.dumps({"copied triage and readings": n} | reread_openings(DEV_V1, DEV_V2, w5.dev_episodes()),
                         indent=1))
    elif cmd == "dev":
        sys.exit(run("dev", int(sys.argv[2]) if len(sys.argv) > 2 else 4))
    elif cmd == "freeze":
        sys.exit(freeze(time.strftime("%Y-%m-%d")))
    elif cmd == "check":
        print(json.dumps(frozen_state(), indent=1))
    elif cmd == "test":
        st = frozen_state()
        if not st["changed"] and st["model_same"] and st.get("approved_by"):
            n = _copy_cache(TEST_V1, TEST_V2)
            print(json.dumps({"copied triage and readings": n}
                             | reread_openings(TEST_V1, TEST_V2, r8.test_episodes()), indent=1))
        sys.exit(run("test", int(sys.argv[2]) if len(sys.argv) > 2 else 4))
    elif cmd == "score-dev":
        from week9_report import score_dev
        sys.exit(score_dev())
