"""Run the frozen extraction pipeline on gold-set documents in an isolated workspace.

    python -m ecis.eval.run_eval --split test            # 38 test documents
    python -m ecis.eval.run_eval --split dev             # 22 dev documents
    python -m ecis.eval.run_eval --estimate --split test # time / cost estimate, no LLM calls

Isolation: signals, checkpoints and the vector store live under data/eval/<tag>/<split>/ (fresh
databases, one per split), so prior-quarter linking and few-shot / temporal context only see what this
run produced — never earlier development runs. Fiscal calendars and SEC file metadata
are copied from the main database (they come from the dataset build, not from extraction).

Documents are processed one at a time, earliest quarter first per company, so each
document's LLM calls can be attributed to it by time window (calls, tokens, cost,
latency per filing).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
TAG = os.environ.get("ECIS_EVAL_TAG", "v1-frozen")
EVAL_DIR = REPO / "data" / "eval" / TAG
# One fresh workspace per split, so test and dev never share retrieval or prior-quarter
# context. Must be set before ecis.config.settings is imported anywhere.
_SPLIT = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--split=")), None) or \
    (sys.argv[sys.argv.index("--split") + 1] if "--split" in sys.argv[:-1] else "test")
os.environ["DB_DIR"] = str(EVAL_DIR / _SPLIT / "db")
os.environ["CHROMA_PERSIST_DIR"] = str(EVAL_DIR / _SPLIT / "chroma")

import argparse  # noqa: E402
import json  # noqa: E402
import sqlite3  # noqa: E402
import subprocess  # noqa: E402
import time  # noqa: E402
from datetime import datetime, timezone  # noqa: E402

MAIN_AGENTS_DB = REPO / "src" / "ecis" / "data" / "db" / "agents.db"
RUNS_PATH = EVAL_DIR / "runs.jsonl"
SYSTEM_ITEMS_PATH = EVAL_DIR / f"system_items_{_SPLIT}.jsonl"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


def select_docs(split: str) -> list[dict]:
    from ecis.eval.labels import load_manifest

    docs = [m for m in load_manifest() if split == "all" or m["split"] == split]
    return sorted(docs, key=lambda m: (m["ticker"], m["filing_date"], m["exhibit_type"]))


def estimate(docs: list[dict]) -> dict:
    """From the last dev run (6 NVDA/CRM exhibits, items-v3): ~2 min of LLM wall time and
    ~$0.0008 per document, plus ~15 s FinBERT / preprocessing per document."""
    per_doc_s, per_doc_usd = 120 + 15, 0.0009
    n = len(docs)
    return {"documents": n, "est_minutes": round(n * per_doc_s / 60), "est_minutes_range": [round(n * 90 / 60), round(n * 240 / 60)],
            "est_usd": round(n * per_doc_usd, 3), "est_usd_range": [round(n * 0.0006, 3), round(n * 0.003, 3)]}


def prepare_workspace(docs: list[dict]) -> None:
    from ecis.config.settings import settings
    from ecis.db.init_db import get_connection, init_all, insert_default_weights
    from ecis.db.ticker_registry import upsert_ticker
    from ecis.embedding.exemplar_store import seed_default_exemplars

    assert str(settings.db_dir).startswith(str(EVAL_DIR)), "eval must run in its isolated DB"
    settings.db_dir.mkdir(parents=True, exist_ok=True)
    init_all()
    insert_default_weights()
    seed_default_exemplars()
    src = sqlite3.connect(MAIN_AGENTS_DB)
    src.row_factory = sqlite3.Row
    paths = {str(REPO / d["raw_path"]) for d in docs}
    conn = get_connection("agents")
    for r in src.execute("SELECT * FROM file_metadata"):
        if r["file_path"] in paths:
            conn.execute(
                """INSERT OR REPLACE INTO file_metadata (ticker, filing_date, source, file_path, period_of_report,
                       source_url, form_type, items, exhibit_type, accession_number)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (r["ticker"], r["filing_date"], r["source"], r["file_path"], r["period_of_report"], r["source_url"],
                 r["form_type"], r["items"], r["exhibit_type"], r["accession_number"]))
    conn.commit()
    conn.close()
    for t in sorted({d["ticker"] for d in docs}):
        row = src.execute("SELECT company_name, fiscal_calendar FROM tickers WHERE ticker = ?", (t,)).fetchone()
        upsert_ticker(t, company_name=row["company_name"] if row else None,
                      fiscal_calendar=row["fiscal_calendar"] if row else None)
    src.close()


def preprocess(tickers: list[str]) -> None:
    from ecis.main import cmd_preprocess

    cmd_preprocess(tickers)


def run_docs(docs: list[dict], model: str) -> list[dict]:
    from ecis.graphs.pipeline_graph import run_pipeline

    RUNS_PATH.parent.mkdir(parents=True, exist_ok=True)
    out = []
    for i, d in enumerate(docs, 1):
        start = _now()
        t0 = time.perf_counter()
        error = None
        n = 0
        try:
            n = len(run_pipeline(d["ticker"], str(REPO / d["raw_path"]), llm_model=model, force=True))
        except Exception as exc:  # keep going; record the failure
            error = str(exc)[:300]
        rec = {"doc_id": d["doc_id"], "ticker": d["ticker"], "split": d["split"], "start": start, "end": _now(),
               "seconds": round(time.perf_counter() - t0, 1), "signals": n, "error": error, "model": model}
        with RUNS_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        out.append(rec)
        print(f"[{i}/{len(docs)}] {d['doc_id']:<52} {rec['seconds']:>6.0f}s  signals={n}" + (f"  ERROR {error}" if error else ""), flush=True)
    return out


def export_system_items() -> int:
    """One row per (signal, source document): the system's items as seen in each document.
    A merged signal (same item in press release and CFO commentary) counts in each document
    that states it."""
    from ecis.config.settings import settings
    from ecis.eval.labels import load_manifest

    by_path = {str(REPO / m["raw_path"]): m["doc_id"] for m in load_manifest()}
    conn = sqlite3.connect(settings.db_dir / "signals.db")
    conn.row_factory = sqlite3.Row
    rows = []
    sigs = {r["signal_id"]: dict(r) for r in conn.execute("SELECT * FROM signals WHERE extraction_version IS NOT NULL")}
    seen = set()
    for src in conn.execute("SELECT * FROM signal_sources ORDER BY source_id"):
        s = sigs.get(src["signal_id"])
        doc_id = by_path.get(src["source_file"])
        if not s or not doc_id or (src["signal_id"], doc_id) in seen:
            continue
        seen.add((src["signal_id"], doc_id))
        rows.append({"doc_id": doc_id, "signal_id": s["signal_id"], "metric": s["guidance_metric"], "basis": s["guidance_basis"],
                     "period": s["guidance_period"], "low": s["value_low"], "high": s["value_high"], "unit": s["value_unit"],
                     "direction": s["direction"], "stated_direction": s["stated_direction"], "confidence": s["confidence_raw"],
                     "quote": src["supporting_quote"], "release_region": s["release_region"],
                     "extraction_version": s["extraction_version"], "llm_model": s["llm_model"]})
    conn.close()
    SYSTEM_ITEMS_PATH.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return len(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", choices=["test", "dev"], default="test")
    ap.add_argument("--estimate", action="store_true")
    ap.add_argument("--export-only", action="store_true", help="only re-export system items from the eval DB")
    args = ap.parse_args()
    from ecis.config.settings import settings

    docs = select_docs(args.split)
    if args.estimate:
        print(json.dumps({**estimate(docs), "split": args.split, "model": settings.llm_llama_model}, indent=1))
        return
    if not args.export_only:
        meta = {"tag": TAG, "git_head": _git("rev-parse", "HEAD"), "git_describe": _git("describe", "--tags"),
                "extraction_diff_vs_v1_frozen": _git("diff", "--stat", "v1-frozen", "--", "src/ecis/extraction",
                                                     "src/ecis/graphs", "src/ecis/readers", "src/ecis/preprocessing",
                                                     "src/ecis/llm") or "none",
                "split": args.split, "model": settings.llm_llama_model, "started": _now()}
        EVAL_DIR.mkdir(parents=True, exist_ok=True)
        (EVAL_DIR / f"run_meta_{args.split}.json").write_text(json.dumps(meta, indent=1))
        prepare_workspace(docs)
        preprocess(sorted({d["ticker"] for d in docs}))
        run_docs(docs, settings.llm_llama_model)
    print(f"exported {export_system_items()} system items → {SYSTEM_ITEMS_PATH}")


if __name__ == "__main__":
    sys.exit(main())
