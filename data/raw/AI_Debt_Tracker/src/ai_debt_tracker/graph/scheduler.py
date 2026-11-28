"""The batch scheduler (DESIGN.md §7.5, week 7): several companies at once, each company's quarters in order.

* **Companies in parallel.** A pool of `workers` threads; each takes one company and runs its episodes oldest quarter
  first. Fetching and parsing filings is CPU and network work and overlaps freely across companies (the SEC rate
  limit is one limiter for the whole process, `sec.py`).
* **Quarters in order.** A company's signals for a quarter compare it with the quarter before (net new borrowing),
  and in live mode each quarter's closing ledger is the next one's opening; so a company's quarters never run at the
  same time.
* **One GPU semaphore.** Every model call in every thread holds the same semaphore, sized to Ollama's parallel slots
  (`Tools.gpu`). On this laptop that is one slot, so model calls queue; what runs alongside them is everything else.
* **A crash stays in its episode.** An exception in one episode is recorded with its traceback and the company moves
  on to its next quarter; the run never stops for one episode. A crashed episode has no closing ledger and is counted
  as a crash, not dropped.

The scheduler knows nothing about ledgers: `run_one(episode)` does the work and returns a small summary.
"""

from __future__ import annotations

import threading
import time
import traceback
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from typing import Callable


def by_company(episodes: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for e in episodes:
        out[str(e["cik"])].append(e)
    return {c: sorted(es, key=lambda e: e["quarter_end"]) for c, es in out.items()}


def run_batch(episodes: list[dict], run_one: Callable[[dict], dict], workers: int = 4,
              on_event: Callable[[dict], None] | None = None) -> dict:
    """Run every episode; returns {"episodes": {id: summary}, "crashes": [...], "wall_seconds", "workers",
    "max_concurrent_companies"}. `on_event` receives a start/finish/crash record for each episode, as it happens."""
    groups = by_company(episodes)
    results: dict[str, dict] = {}
    crashes: list[dict] = []
    lock = threading.Lock()
    active = {"now": 0, "max": 0}

    def emit(rec: dict):
        if on_event:
            with lock:
                on_event(rec)

    def company(cik: str):
        with lock:
            active["now"] += 1
            active["max"] = max(active["max"], active["now"])
        try:
            for e in groups[cik]:
                t0 = time.time()
                emit({"event": "start", "episode": e["episode_id"], "thread": threading.current_thread().name,
                      "t": time.time()})
                try:
                    s = run_one(e)
                    with lock:
                        results[e["episode_id"]] = s | {"seconds": round(time.time() - t0, 1)}
                    emit({"event": "done", "episode": e["episode_id"], "seconds": round(time.time() - t0, 1),
                          "t": time.time()} | {k: v for k, v in s.items() if k in ("skipped", "resumed")})
                except Exception as ex:  # noqa: BLE001 — recorded, and the company continues
                    rec = {"episode": e["episode_id"], "error": f"{type(ex).__name__}: {ex!s:.300}",
                           "traceback": traceback.format_exc()[-2000:]}
                    with lock:
                        crashes.append(rec)
                    emit({"event": "crash", "t": time.time()} | rec)
        finally:
            with lock:
                active["now"] -= 1

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="company") as pool:
        list(pool.map(company, sorted(groups, key=lambda c: -len(groups[c]))))
    return {"episodes": results, "crashes": crashes, "wall_seconds": round(time.time() - t0, 1), "workers": workers,
            "companies": len(groups), "max_concurrent_companies": active["max"]}
