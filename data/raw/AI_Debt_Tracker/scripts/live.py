"""Week 10: live mode (DESIGN.md §7.6, §11 week 10, §9.5) — v2 as frozen, on the newest quarter, graded automatically.

Live mode runs the frozen v2 (`manifests/v2_freeze.json`) on filings nobody used while building it, and grades each
ledger by code as soon as the company's next report and its answer key exist. Nothing in v2 changes: this script is
glue around the frozen code, like `run_week9.py`'s run, and refuses to run if the v2 tree or model has changed.

Two kinds of live run:

  replay        The Q3 2026 quarter (reports filed Oct – Dec 2026). Every report was filed after the test split was
                built and none was read while v2 was developed, so this is the only test nobody has seen (§9.5). It is a
                replay, not a daily job that ran in October: each company is run with the point-in-time cut-off at the
                moment its Q3 report was accepted, exactly as a test episode is, and graded against that report. The
                episodes come from EDGAR's filing index (`manifests/live_q3.csv`), so a report the SEC's notes data does
                not hold yet is run now and graded later, without changing anything.
  now           The daily job. For every company in the frozen universe (the AI-25), as of now: the opening ledger is
                the latest report EDGAR shows, the quarter is the one after it, and every filing since is read. Each day
                writes `week10/live/<date>/`; a company whose filings have not changed since its last run is carried
                over, not run again. When the quarter's report appears, `grade` grades the ledger automatically —
                this is the truly live test, and its first grades arrive with the Q4 2026 annual reports (Feb – Mar 2027).

The signals are published under the frozen signal contract 1.0 (`contracts/signals_1.0.schema.json`): v2 computes each
record under 1.0-draft (unchanged code); this script stamps it 1.0 and validates it against the 1.0 schema, whose rules
are the draft's rules (a test checks that). A record the contract refuses is kept but never served as a number.

Commands:
  episodes          build manifests/live_q3.csv from EDGAR's filing index (the Q3 2026 replay episodes)
  check             is the tree v2 and the model v2's? (no test approval needed: live mode never opens the test split)
  replay [w]        run v2 on the replay episodes into $AI_DEBT_DATA/week10/live_q3/
  now [w]           the daily run, as of now, into $AI_DEBT_DATA/week10/live/<date>/
  notes             download and extract any newer month of the SEC's notes data (the answer key's source)
  grade             grade every live ledger whose report and answer key exist (v2, B0, B1); writes docs/live.md
  daily [w]         notes, then now, then grade — the job to schedule once a day

Usage:  python scripts/live.py episodes | check | replay [w] | now [w] | notes | grade | daily [w]
"""

from __future__ import annotations

import csv
import json
import sys
import time
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

import jsonschema

from ai_debt_tracker import config
from ai_debt_tracker.documents.store import DocumentStore
from ai_debt_tracker.edgar import load_filings
from ai_debt_tracker.graph import scheduler
from ai_debt_tracker.graph import supervisor as sv
from ai_debt_tracker.graph.nodes import timeline as tl
from ai_debt_tracker.mcp_servers.edgar_pit_core import PointInTimeEdgar
from ai_debt_tracker.sec import SecClient
from ai_debt_tracker.signals import compute as sig
from ai_debt_tracker.signals import contract

import run_episodes as w5
import run_week7 as r7
import run_week9 as r9

ROOT = Path(__file__).resolve().parents[1]
D = config.data_dir()
W10 = D / "week10"
REPLAY, LIVE = W10 / "live_q3", W10 / "live"
LIVE_Q = "2026-09-30"
MANIFEST = ROOT / "manifests" / "live_q3.csv"
CONTRACT_1 = ROOT / "contracts" / "signals_1.0.schema.json"
LOG = D / "logs" / "edgar_pit_week10.jsonl"
PERIODIC = ("10-Q", "10-K")
COLS = ["episode_id", "split", "universe", "company", "cik", "group", "quarter_end", "start_adsh", "start_form",
        "start_period", "target_adsh", "target_form", "target_period", "window_open", "cutoff"]


# ------------------------------------------------------------------------------------ helpers
def companies(universe: str | None = None) -> list[dict]:
    u = json.loads((ROOT / "universe_v1.json").read_text(encoding="utf-8"))
    out = [{"cik": int(c["cik"]), "name": c["name"], "group": c["group"], "universe": "ai25"} for c in u["companies"]]
    with open(ROOT / "manifests" / "generalisation.csv", encoding="utf-8") as f:
        out += [{"cik": int(g["cik"]), "name": g["name"], "group": g["division"], "universe": "gen"}
                for g in csv.DictReader(line for line in f if not line.startswith("#"))]
    return [c for c in out if universe is None or c["universe"] == universe]


def quarter_of(report_date: str) -> str:
    """'2026-10-25' (Nvidia's fiscal quarter) -> '2026-09-30': the nearest calendar quarter end (as build_splits)."""
    from review_universe import nearest_quarter_end
    return nearest_quarter_end(report_date.replace("-", ""))


def next_quarter(q: str) -> str:
    y, m = int(q[:4]), int(q[5:7])
    return {3: f"{y}-06-30", 6: f"{y}-09-30", 9: f"{y}-12-31", 12: f"{y + 1}-03-31"}[m]


def compact(d: str) -> str:
    return d.replace("-", "")


def window_open(period: str) -> str:
    p = compact(period)
    return (date(int(p[:4]), int(p[4:6]), int(p[6:])) - timedelta(days=30)).isoformat()


def load_manifest() -> list[dict]:
    with open(MANIFEST, encoding="utf-8") as f:
        return list(csv.DictReader(line for line in f if not line.startswith("#")))


def v2_state() -> dict:
    """The v2 freeze check without the test approval: live mode never opens the test split."""
    s = r9.frozen_state()
    s["ok"] = not s["changed"] and s["model_same"]
    return s


def publish(s: dict) -> tuple[dict, list[str]]:
    """Stamp a v2 signal record (computed under 1.0-draft) as contract 1.0 and validate it against the 1.0 schema."""
    schema = json.loads(CONTRACT_1.read_text(encoding="utf-8"))
    kind = "company_quarter" if "company_cik" in s else "sector_quarter"
    out = s | {"schema_version": "1.0"}
    sub = {"$schema": schema["$schema"], "$defs": schema["$defs"]} | schema["$defs"][kind]
    v = jsonschema.Draft202012Validator(sub)
    return out, [f"{'/'.join(map(str, e.path)) or '(record)'}: {e.message}" for e in v.iter_errors(out)]


# ------------------------------------------------------------------------------------ the replay episodes
def build_episodes() -> int:
    """The Q3 2026 episode of every company in the universe and the generalisation set, from EDGAR's filing index:
    the target is the 10-Q/10-K whose period is nearest 30 September 2026, the start the report before it. Built the
    way `build_splits.py` builds dev and test; companies with no such report yet are counted, never dropped silently."""
    client = SecClient()
    rows, missing = [], Counter()
    for co in companies():
        refs = sorted((r for r in load_filings(client, co["cik"]).values() if r.form in PERIODIC and r.report_date),
                      key=lambda r: r.accepted)
        tgt = next((r for r in refs if quarter_of(r.report_date) == LIVE_Q), None)
        if tgt is None:
            missing["no Q3 2026 report filed yet"] += 1
            print(f"{co['universe']:4s} {co['name'][:30]:30s} no Q3 2026 report yet", flush=True)
            continue
        before = [r for r in refs if r.accepted < tgt.accepted and quarter_of(r.report_date) < LIVE_Q]
        if not before:
            missing["no earlier report"] += 1
            continue
        st = before[-1]
        rows.append({"episode_id": f"{co['cik']}-{LIVE_Q}", "split": "live", "universe": co["universe"],
                     "company": co["name"], "cik": co["cik"], "group": co["group"], "quarter_end": LIVE_Q,
                     "start_adsh": st.accession, "start_form": st.form, "start_period": compact(st.report_date),
                     "target_adsh": tgt.accession, "target_form": tgt.form, "target_period": compact(tgt.report_date),
                     "window_open": window_open(st.report_date), "cutoff": tgt.accepted})
        print(f"{co['universe']:4s} {co['name'][:30]:30s} {st.form} {st.report_date} -> {tgt.form} {tgt.report_date} "
              f"(filed {tgt.filing_date})", flush=True)
    with open(MANIFEST, "w", encoding="utf-8", newline="") as f:
        f.write(f"# live Q3 2026 replay episodes, built by scripts/live.py episodes on {time.strftime('%Y-%m-%d')} from "
                f"EDGAR's filing index; not built: {dict(missing) or 'none'}\n")
        w = csv.DictWriter(f, fieldnames=COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["universe"], r["company"])))
    print(f"\n{len(rows)} episodes ({sum(r['universe'] == 'ai25' for r in rows)} AI-25); not built: {dict(missing)}")
    return 0


# ------------------------------------------------------------------------------------ one episode, v2 as frozen
def episode_runner(out: Path, version: str, client: SecClient, pit_for):
    """run_one for the batch scheduler: the same graph, tools and record as `run_week9.run`, with the cut-off from
    `pit_for(e)` and the signal published under contract 1.0."""
    from langgraph.checkpoint.sqlite import SqliteSaver

    def run_one(e: dict) -> dict:
        path = out / "episodes" / f"{e['episode_id']}.json"
        if path.exists():
            return {"skipped": True}
        cik = int(e["cik"])
        pit = pit_for(e)
        stats = Counter()
        tools = r9.with_annual(r7.make_tools(pit, client, e, stats), pit, e, stats)          # P73, as in v2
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
               "universe": e.get("universe"), "split": "live", "version": version, "start": "agent",
               "investigators": True, "quarter_end": w5.iso(e["target_period"]), "target_adsh": e.get("target_adsh") or None,
               "cutoff": pit.as_of,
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
               "resumed": resumed, "fingerprint": e.get("fingerprint")}
        draft = sig.company_quarter(rec)
        draft_problems = contract.validate(draft)
        s, problems = publish(draft)
        r7._save(out / "signals" / f"{e['episode_id']}.json", s)
        rec["signal_contract"] = {"valid": not problems, "problems": problems, "contract": "1.0",
                                  "draft_valid": not draft_problems}
        r7._save(path, rec)
        return {"resumed": resumed, "valid": not problems}

    return run_one


def run_batch(eps: list[dict], out: Path, version: str, pit_for, client: SecClient, workers: int,
              cache: Path | None = None) -> dict:
    r7.OUT = cache or out                          # make_tools keeps triage, readings and openings here
    for d in ("episodes", "signals", "checkpoints"):
        (out / d).mkdir(parents=True, exist_ok=True)
    log_path = out / "run_log.jsonl"

    def on_event(rec):
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, default=str) + "\n")
        if rec["event"] != "start":
            print(json.dumps({k: v for k, v in rec.items() if k != "traceback"}, default=str)[:300], flush=True)

    started = time.time()
    res = scheduler.run_batch(eps, episode_runner(out, version, client, pit_for), workers=workers, on_event=on_event)
    summary = {"version": version, "started": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(started)),
               "finished": time.strftime("%Y-%m-%dT%H:%M:%S"), "episodes": len(eps),
               "completed": len(list((out / "episodes").glob("*.json"))), "crashes": res["crashes"],
               "wall_seconds": res["wall_seconds"], "workers": res["workers"],
               "ran": sum(not v.get("skipped") for v in res["episodes"].values())}
    prev = r7._load(out / "run_summary.json") or {}
    summary["sessions"] = prev.get("sessions", []) + [
        {k: summary[k] for k in ("started", "finished", "completed", "wall_seconds", "ran")}
        | {"crashes": len(res["crashes"])}]
    r7._save(out / "run_summary.json", summary)
    write_sector(out)
    print(f"\n{version}: {summary['completed']} of {len(eps)} episodes; {len(res['crashes'])} crashes; "
          f"{res['wall_seconds'] / 60:.1f} min")
    return summary


def write_sector(out: Path) -> None:
    recs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((out / "signals").glob("*.json"))]
    valid = {json.loads(p.read_text(encoding="utf-8"))["episode"] for p in (out / "episodes").glob("*.json")
             if json.loads(p.read_text(encoding="utf-8")).get("signal_contract", {}).get("valid")}
    sect = [publish(s)[0] for s in sig.sector([r for r in recs if r["episode"] in valid])]
    r7._save(out / "sector_index.json", {"records": sect, "contract": "1.0",
                                         "validation": {s["quarter_end"]: publish(s)[1] for s in sect}})


def _seed(out: Path) -> int:
    """Copy (never move) v2's saved decisions for filings it has already read: the triage and reader code is v1's and
    v2's alike, and the opening readings are v2's (week 9's test run)."""
    return r9._copy_cache(r9.TEST_V2, out, ("triage", "readings", "opening"))


def replay(workers: int = 4) -> int:
    st = v2_state()
    if not st["ok"]:
        print("not the v2 tree or model — refusing:", json.dumps(st, indent=1))
        return 2
    eps = load_manifest()
    client = SecClient()
    print("copied from v2's test run:", _seed(REPLAY))

    def pit_for(e):
        return PointInTimeEdgar.for_episode(int(e["cik"]), e["target_adsh"], client=client, log_path=LOG)

    s = run_batch(eps, REPLAY, "v2-live-replay", pit_for, client, workers)
    return 0 if not s["crashes"] else 1


# ------------------------------------------------------------------------------------ the daily run
def plan_today(client: SecClient, as_of: str, universe: str = "ai25") -> list[dict]:
    """For each company: the latest report EDGAR shows as of now (the opening), the quarter after it, and a fingerprint
    of what the agent would read (the opening and every filing in the window), so an unchanged company is not re-run."""
    eps = []
    for co in companies(universe):
        pit = PointInTimeEdgar(as_of, client=client, log_path=LOG)
        refs = sorted((r for r in pit.index(co["cik"]).values() if r.form in PERIODIC and r.report_date
                       and pit.visible(r)), key=lambda r: r.accepted)
        if not refs:
            continue
        op = refs[-1]
        q = next_quarter(quarter_of(op.report_date))
        wo = window_open(op.report_date)
        rows = tl.timeline(pit, co["cik"], wo, pit.cutoff_date, tl.issuing_subsidiaries(co["cik"]))
        fp = op.accession + ":" + ",".join(sorted(r["accession"] for r in tl.to_json(rows)))
        eps.append({"episode_id": f"{co['cik']}-{q}", "universe": co["universe"], "company": co["name"],
                    "cik": co["cik"], "group": co["group"], "quarter_end": q, "start_adsh": op.accession,
                    "target_adsh": "", "target_period": compact(q), "window_open": wo, "fingerprint": fp})
    return eps


def now(workers: int = 4, as_of: str | None = None) -> int:
    st = v2_state()
    if not st["ok"]:
        print("not the v2 tree or model — refusing:", json.dumps(st, indent=1))
        return 2
    as_of = as_of or datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    day = LIVE / as_of[:10]
    client = SecClient()
    eps = plan_today(client, as_of)
    latest = r7._load(LIVE / "latest.json") or {"companies": {}}
    todo, carried = [], []
    for e in eps:
        last = latest["companies"].get(e["episode_id"])
        if last and last["fingerprint"] == e["fingerprint"]:
            carried.append(e["episode_id"])
            continue
        todo.append(e)
    # each day's directory holds the episodes run that day; the cache of decisions is shared across days
    cache = LIVE / "cache"
    print("copied from v2's test run:", _seed(cache), "| from the Q3 replay:",
          r9._copy_cache(REPLAY, cache, ("triage", "readings", "opening")))
    print(f"as of {as_of}: {len(eps)} companies; {len(todo)} to run, {len(carried)} unchanged since their last run")

    def pit_for(e):
        return PointInTimeEdgar(as_of, client=client, log_path=LOG)

    s = run_batch(todo, day, "v2-live", pit_for, client, workers, cache) if todo else {"crashes": []}
    for e in todo:
        if (day / "episodes" / f"{e['episode_id']}.json").exists():
            latest["companies"][e["episode_id"]] = {"day": as_of[:10], "fingerprint": e["fingerprint"],
                                                    "company": e["company"], "cik": e["cik"],
                                                    "quarter_end": e["quarter_end"]}
    days = latest.get("days", [])
    days.append({"as_of": as_of, "companies": len(eps), "ran": len(todo), "carried_over": len(carried),
                 "crashes": len(s["crashes"])})
    latest["days"] = days
    r7._save(LIVE / "latest.json", latest)
    return 0 if not s["crashes"] else 1


# ------------------------------------------------------------------------------------ the answer key's source
def notes() -> int:
    """Download and extract every month of the SEC's notes data newer than the last one extracted."""
    from ai_debt_tracker.eval import fsn
    from review_universe import extracted_periods
    have = {p for p in extracted_periods() if "_" in p}
    client = SecClient()
    new = sorted(p for p in fsn.available_periods(client) if "_" in p and p > max(have) and p not in have)
    for m in new:
        out = fsn.extract_month(m, client)
        print(m, (out / "_complete").read_text().strip(), flush=True)
    print("notes data up to date:", max(have | set(new)))
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    w = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    if cmd == "episodes":
        sys.exit(build_episodes())
    elif cmd == "check":
        print(json.dumps(v2_state(), indent=1))
    elif cmd == "replay":
        sys.exit(replay(w))
    elif cmd == "now":
        sys.exit(now(w))
    elif cmd == "notes":
        sys.exit(notes())
    elif cmd == "grade":
        from live_report import grade
        sys.exit(grade())
    elif cmd == "daily":
        rc = notes() or now(w)
        from live_report import grade
        sys.exit(rc or grade())
    else:
        print(__doc__)
        sys.exit(2)
