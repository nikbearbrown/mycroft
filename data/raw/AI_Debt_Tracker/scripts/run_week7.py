"""Week 7: freeze v1 and run the whole dev window unattended (DESIGN.md §11 week 7).

  freeze           write `manifests/v1_freeze.json`: the SHA-256 of every source file, the contract and the run
                   scripts, the model's digest and the settings — what "v1" is. (The git tag is the owner's to make.)
  run [workers]    the unattended run: every AI-25 dev episode, agent start, investigators on, through the batch
                   scheduler (`graph/scheduler.py`: companies in parallel, quarters in order, one GPU semaphore).
                   **Nothing is reused from earlier weeks**: triage, readings, opening ledgers and investigations are all
                   done live and saved under `$AI_DEBT_DATA/week7/v1/` (a filing read once is reused by the next episode
                   that holds it, as in Week 5). Writes each episode, its signal record (validated against the
                   contract) and a run log; resumes where it stopped.
  score            grade the run against the answer key and B0, and Week 6's agent-start run on the same episodes;
                   writes docs/v1_run.md (`week7_report.py`)

The opening report is the company's latest periodic report the episode's cut-off allows (the agent's own choice, as in
live mode), not B0's walk back by the answer key's itemisation, which Week 6 used.
"""

from __future__ import annotations

import hashlib
import json
import sys
import threading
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
from ai_debt_tracker.graph.nodes import reader as rd
from ai_debt_tracker.graph.nodes import timeline as tl
from ai_debt_tracker.graph.nodes import triage as tr
from ai_debt_tracker.mcp_servers.edgar_pit_core import PointInTimeEdgar, Refused
from ai_debt_tracker.sec import SecClient
from ai_debt_tracker.signals import compute as sig
from ai_debt_tracker.signals import contract

import run_episodes as w5

ROOT = Path(__file__).resolve().parents[1]
OUT = config.data_dir() / "week7" / "v1"
LOG = config.data_dir() / "logs" / "edgar_pit_week7.jsonl"
GPU = threading.Semaphore(1)                 # one Ollama slot on this laptop (memory, Weeks 5–6)
MODEL = "qwen3:4b"
PERIODIC = ["10-Q", "10-K", "10-Q/A", "10-K/A"]
OLDER_YEARS = 12
OLDER_FORMS = ["424B2", "424B3", "424B5", "FWP", "8-K"]
_cache_lock = threading.Lock()


def _save(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, default=str), encoding="utf-8")
    tmp.replace(path)


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


# ------------------------------------------------------------------------------------ freeze
FROZEN = ["src/ai_debt_tracker/**/*.py", "scripts/run_week7.py", "scripts/run_episodes.py", "scripts/triage_eval.py",
          "contracts/*.json", "universe_v1.json", "manifests/dev.csv", "pyproject.toml", "uv.lock"]


def freeze() -> int:
    files = sorted({p for g in FROZEN for p in ROOT.glob(g) if p.is_file() and "__pycache__" not in p.parts})
    digest = None
    try:
        with urllib.request.urlopen(f"{config.OLLAMA_HOST}/api/tags", timeout=10) as r:
            tags = json.loads(r.read())
        digest = next((m["digest"] for m in tags["models"] if m["name"] == MODEL), None)
    except Exception as ex:  # noqa: BLE001
        print("model digest not read:", ex)
    h = hashlib.sha256()
    rows = []
    for p in files:
        # line endings are normalised so the same text hashes the same on any checkout
        data = p.read_bytes().replace(b"\r\n", b"\n")
        d = hashlib.sha256(data).hexdigest()
        h.update(f"{p.relative_to(ROOT).as_posix()} {d}\n".encode())
        rows.append({"path": p.relative_to(ROOT).as_posix(), "sha256": d})
    man = {"version": "v1", "date": "2026-11-27",
           "what": "The AI Debt Tracker as frozen for the Week 7 unattended dev run (DESIGN.md §11 week 7). Any change to "
                   "a listed file after this is v1.x or v2, not v1.",
           "tree_sha256": h.hexdigest(), "files": rows,
           "model": {"name": MODEL, "ollama_digest": digest, "use": "triage (doubtful filings), event reader, "
                     "opening-ledger reader, investigators"},
           "settings": {"ollama_parallel_slots": 1, "gpu_semaphore": 1, "scheduler_workers": 4,
                        "investigation_rounds_max": sv.Tools.__dataclass_fields__["max_rounds"].default,
                        "older_filings_years": OLDER_YEARS, "older_filings_per_question": inv.MAX_OLDER},
           "git_tag": "not made by the agent: the repository owner tags v1 when committing (git is theirs)"}
    (ROOT / "manifests" / "v1_freeze.json").write_text(json.dumps(man, indent=1) + "\n", encoding="utf-8")
    print(f"v1: {len(rows)} files, tree {man['tree_sha256'][:16]}…, model digest {str(digest)[:16]}")
    return 0


def check_frozen() -> list[str]:
    """Files changed since the freeze (a run on a changed tree is not a v1 run)."""
    man = json.loads((ROOT / "manifests" / "v1_freeze.json").read_text(encoding="utf-8"))
    bad = []
    for r in man["files"]:
        p = ROOT / r["path"]
        if not p.exists() or hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != r["sha256"]:
            bad.append(r["path"])
    return bad


# ------------------------------------------------------------------------------------ the tools, all live
def make_tools(pit, client, e: dict, stats: Counter) -> sv.Tools:
    import triage_eval as te
    store = DocumentStore(pit)
    rows: dict = {}

    def timeline(cik, start, end):
        return tl.to_json(tl.timeline(pit, cik, start, end, tl.issuing_subsidiaries(cik)))

    def triage(row, texts):
        path = OUT / "triage" / f"{row['accession']}.json"
        hit = _load(path)
        if hit is not None:
            stats["triage reused (same filing, earlier episode)"] += 1
            return hit
        rec = tr.to_json(tr.triage(row["form"], row["items"], texts, row["accession"]))
        _save(path, rec)
        stats["triage live"] += 1
        return rec

    def gpu_triage(row, texts):
        # triage calls the model only for the doubtful; the rules need no GPU, so hold it around the whole call
        with GPU:
            return triage(row, texts)

    def docs_of(row: dict) -> list:
        return [store.open(f"{row['cik']}/{row['accession']}/{d['document']}") for d in w5.reading_docs(row)]

    def read(row):
        rows[row["accession"]] = row
        path = OUT / "readings" / f"{row['accession']}.json"
        hit = _load(path)
        if hit is not None:
            stats["readings reused (same filing, earlier episode)"] += 1
            return hit | {"cached": True}
        docs = docs_of(row)
        with GPU:
            r = rd.read_filing(docs, row["accession"], row["form"])
        evs = [rd.asdict(x) for x in r.events]
        rd.mark_options(evs, docs)                                    # P58
        out = {"events": evs, "set_aside": [rd.asdict(x) for x in r.set_aside], "passages": r.passages,
               "seconds": r.seconds, "error": r.error}
        _save(path, out)
        stats["readings live"] += 1
        return out

    def opening(state):
        adsh, form, period, doc_name, why = choose_opening(pit, int(state["cik"]), e)
        if adsh is None:
            stats["no opening report"] += 1
            return {"instruments": [], "totals": {}, "error": why}
        path = OUT / "opening" / f"{adsh}.json"
        hit = _load(path)
        if hit is None:
            doc = store.open(f"{state['cik']}/{adsh}/{doc_name}")
            with GPU:
                hit = op.read_opening(doc, form, period, model=MODEL)
            hit |= {"adsh": adsh, "form": form, "period": period, "document": doc_name}
            _save(path, hit)
            stats["opening live"] += 1
        else:
            stats["opening reused"] += 1
        return hit

    def older():
        start = f"{int(e['window_open'][:4]) - OLDER_YEARS}{e['window_open'][4:]}"
        found = []
        for c in [int(e["cik"])] + [s for s in tl.issuing_subsidiaries(int(e["cik"])) if s != int(e["cik"])]:
            try:
                # prospectuses and term sheets, and 8-Ks reporting a new obligation (item 2.03): a private (144A) deal
                # is announced in an 8-K and later registered by an exchange-offer prospectus (424B3)
                found += [r | {"cik": c} for r in pit.timeline(c, start, e["window_open"], OLDER_FORMS)
                          if r["filing_date"] < e["window_open"]
                          and (r["form"] != "8-K" or "2.03" in (r.get("items") or ""))]
            except Exception:  # noqa: BLE001 — a subsidiary with no index is skipped
                continue
        for r in sorted(found, key=lambda r: r["accepted"], reverse=True):
            if not r.get("primary_document"):
                continue
            stats["older filings opened"] += 1
            try:
                yield ({"accession": r["accession"], "form": r["form"], "accepted": r["accepted"]},
                       store.open(f"{r['cik']}/{r['accession']}/{r['primary_document']}"))
            except Exception:  # noqa: BLE001 — an unreadable older filing is passed over
                stats["older filing unreadable"] += 1
                continue

    def investigate(q, instruments):
        stats["investigations"] += 1
        return inv.investigate(q, instruments, lambda acc: docs_of(rows[acc]), gpu=GPU, older=older)

    return sv.Tools(timeline=timeline, texts=lambda row: te.texts_for(pit, row), triage=gpu_triage, read=read,
                    gpu=GPU, opening=opening, investigate=investigate)


def choose_opening(pit, cik: int, e: dict):
    """The latest periodic report the cut-off allows, other than the target: (adsh, form, period, main document,
    why-not). The period is read from the filing index (the report date)."""
    refs = sorted((r for r in pit.index(cik).values() if r.form in PERIODIC and r.accession != e["target_adsh"]
                   and pit.visible(r)), key=lambda r: r.accepted, reverse=True)
    for r in refs:
        period = r.report_date
        if not period or period >= w5.iso(e["target_period"]):
            continue
        try:
            ex = pit.exhibits(cik, r.accession)
        except Refused:
            continue
        main = next((d for d in ex if d["type"] in PERIODIC), None)
        if main:
            return r.accession, r.form, period, main["document"], None
    return None, None, None, None, "no periodic report visible before the cut-off"


# ------------------------------------------------------------------------------------ the run
def run(workers: int = 4) -> int:
    from langgraph.checkpoint.sqlite import SqliteSaver
    changed = check_frozen()
    if changed:
        print("the tree differs from manifests/v1_freeze.json — not a v1 run:", changed[:10])
        return 2
    eps = w5.dev_episodes()
    client = SecClient()
    (OUT / "episodes").mkdir(parents=True, exist_ok=True)
    log_path = OUT / "run_log.jsonl"

    def on_event(rec):
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, default=str) + "\n")
        if rec["event"] != "start":
            print(json.dumps({k: v for k, v in rec.items() if k != "traceback"}, default=str)[:300], flush=True)

    def run_one(e: dict) -> dict:
        path = OUT / "episodes" / f"{e['episode_id']}.json"
        if path.exists():
            return {"skipped": True}
        cik = int(e["cik"])
        pit = PointInTimeEdgar.for_episode(cik, e["target_adsh"], client=client, log_path=LOG)
        stats = Counter()
        with SqliteSaver.from_conn_string(str(OUT / "checkpoints" / f"{cik}.sqlite")) as saver:
            graph = sv.build(make_tools(pit, client, e, stats), saver)
            cfg = {"configurable": {"thread_id": e["episode_id"]}, "max_concurrency": 4, "recursion_limit": 60}
            t0 = time.time()
            snap = graph.get_state(cfg)
            if snap.next:
                out, resumed = graph.invoke(None, cfg), True
            elif snap.values.get("checks"):
                out, resumed = snap.values, True
            else:
                out, resumed = graph.invoke({"episode": e["episode_id"], "cik": cik,
                                             "quarter_end": w5.iso(e["target_period"]),
                                             "window_open": e["window_open"], "cutoff_date": pit.cutoff_date,
                                             "rounds": 0}, cfg), False
        orr = out.get("opening_reading") or {}
        rec = {"episode": e["episode_id"], "cik": cik, "company": e["company"], "group": e["group"], "start": "agent",
               "version": "v1", "investigators": True, "quarter_end": w5.iso(e["target_period"]),
               "target_adsh": e["target_adsh"], "graded_level": e["graded_level"], "cutoff": pit.as_of,
               "opening": {"adsh": orr.get("adsh"), "form": orr.get("form"), "period": orr.get("period"),
                           "error": orr.get("error")},
               "opening_reading": orr, "opening_ledger": out.get("opening"),
               "opening_totals": out.get("opening_totals") | {"cash": (orr.get("cash") or {}).get("usd")}
               if out.get("opening_totals") is not None else {"cash": (orr.get("cash") or {}).get("usd")},
               "candidates": len(out["candidates"]),
               "relevant": [{"accession": r["accession"], "form": r["form"], "accepted": r["accepted"],
                             "decided_by": r["triage"]["decided_by"], "event_type": r["triage"]["event_type"]}
                            for r in out["relevant"]],
               "readings": out.get("readings", []), "ledger": out["ledger"], "checks": out["checks"],
               "findings": out.get("findings", []), "rounds": out.get("rounds", 0),
               "timings": out.get("timings", []), "wall_seconds": round(time.time() - t0, 1), "cache": dict(stats),
               "resumed": resumed}
        s = sig.company_quarter(rec)
        problems = contract.validate(s)
        _save(OUT / "signals" / f"{e['episode_id']}.json", s)
        rec["signal_contract"] = {"valid": not problems, "problems": problems}
        _save(path, rec)
        return {"resumed": resumed, "valid": not problems}

    (OUT / "checkpoints").mkdir(parents=True, exist_ok=True)
    started = time.time()
    res = scheduler.run_batch(eps, run_one, workers=workers, on_event=on_event)
    summary = {"started": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(started)),
               "finished": time.strftime("%Y-%m-%dT%H:%M:%S"), "episodes": len(eps),
               "completed": len(res["episodes"]), "crashes": res["crashes"], "wall_seconds": res["wall_seconds"],
               "workers": res["workers"], "companies": res["companies"],
               "max_concurrent_companies": res["max_concurrent_companies"]}
    prev = _load(OUT / "run_summary.json") or {}
    summary["sessions"] = prev.get("sessions", []) + [{k: summary[k] for k in ("started", "finished", "completed",
                                                                                "wall_seconds")}
                                                      | {"crashes": len(res["crashes"])}]
    _save(OUT / "run_summary.json", summary)
    # the sector index, from every episode's signal record
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((OUT / "signals").glob("*.json"))]
    sect = sig.sector(recs)
    bad = {s["quarter_end"]: contract.validate(s, "sector_quarter") for s in sect}
    _save(OUT / "sector_index.json", {"records": sect, "validation": bad})
    print(f"\n{summary['completed']} of {len(eps)} episodes; {len(res['crashes'])} crashes; "
          f"{res['wall_seconds'] / 60:.1f} min; sector quarters {len(sect)}, invalid {sum(bool(v) for v in bad.values())}")
    return 0 if not res["crashes"] else 1


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "score"
    if cmd == "freeze":
        sys.exit(freeze())
    if cmd == "run":
        sys.exit(run(int(sys.argv[2]) if len(sys.argv) > 2 else 4))
    if cmd == "changed":
        print(check_frozen())
        sys.exit(0)
    from week7_report import score
    sys.exit(score())
