"""Build the evaluation dataset: verify candidate companies, fetch 2 quarters, split by company.

    python -m ecis.eval.build_dataset            # fetch, verify, write data/gold/manifest.jsonl

Selection (documented in docs/eval/dataset.md):
  1. Candidates are listed per sector below, in a fixed order written down before any
     results were seen.
  2. For each candidate, fetch the two most recent Item 2.02 8-Ks (EX-99.1 + CFO commentary).
  3. Keep a company only if BOTH quarters' EX-99.1 pass an independent text check:
     a line naming "Outlook" or "Guidance", and at least one forward-looking sentence
     (expect / outlook / guidance / forecast) containing a $ or % figure. The check uses
     plain regex on the cleaned text, not the extraction system.
  4. The two filings must be consecutive quarters (report dates 60–120 days apart).
  5. Keep the first PER_SECTOR passing companies per sector, in list order.
  6. Split by company with a fixed seed: NVDA and CRM (already used for development) plus
     DEV_EXTRA others, stratified by sector, form the dev split; the rest are test.
"""

from __future__ import annotations

import hashlib
import json
import logging
import random
import re
import sys
from datetime import date
from pathlib import Path

from ecis.config.settings import settings

logger = logging.getLogger(__name__)

REPO_ROOT = settings.project_root.parent.parent
GOLD_DIR = REPO_ROOT / "data" / "gold"
MANIFEST = GOLD_DIR / "manifest.jsonl"
CANDIDATES_OUT = GOLD_DIR / "candidates.jsonl"

SEED = 20261118
PER_SECTOR = 4
DEV_FIXED = ("NVDA", "CRM")
DEV_EXTRA = 8

# Fixed candidate order per sector (US large caps known to publish guidance in some releases).
CANDIDATES: dict[str, list[str]] = {
    "Information Technology": ["NVDA", "CRM", "CSCO", "AMD", "QCOM", "ADSK", "WDAY", "CDNS", "PANW", "TXN", "INTU", "ADBE"],
    "Health Care": ["ABT", "JNJ", "LLY", "BSX", "SYK", "ZTS", "MDT", "TMO"],
    "Consumer Discretionary": ["HD", "LOW", "LULU", "ROST", "TJX", "CMG", "YUM"],
    "Consumer Staples": ["WMT", "DG", "KO", "CLX", "KMB", "GIS"],
    "Industrials": ["HON", "GE", "ETN", "EMR", "ITW", "LMT", "NOC", "GD"],
    "Financials": ["AXP", "PYPL", "FIS", "FI"],
    "Utilities": ["NEE", "DUK", "SO", "AEP"],
    "Materials": ["LIN", "SHW", "APD", "ECL"],
    "Communication Services": ["META", "NFLX", "TMUS"],
}

_GUIDANCE_LINE = re.compile(r"(?im)^.{0,120}\b(?:outlook|guidance)\b.{0,120}$")
_FORWARD_FIGURE = re.compile(
    r"(?i)[^.\n]*\b(?:expects?|expected|outlook|guidance|forecast|anticipates?)\b[^.\n]*(?:\$\s?\d|\d\s?%)[^.\n]*"
)


def check_release(text: str) -> dict:
    """Independent check that a release contains guidance (plain regex, not the extractor)."""
    heading = _GUIDANCE_LINE.search(text)
    sentence = _FORWARD_FIGURE.search(text)
    return {
        "passes": bool(heading and sentence),
        "guidance_line": heading.group(0).strip()[:160] if heading else None,
        "forward_sentence": sentence.group(0).strip()[:220] if sentence else None,
    }


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _records_for(ticker: str) -> list[dict]:
    from ecis.db.init_db import get_connection

    conn = get_connection("agents")
    rows = conn.execute(
        "SELECT * FROM file_metadata WHERE ticker = ? AND source = 'edgar' ORDER BY filing_date DESC, exhibit_type",
        (ticker,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def verify_company(ticker: str) -> dict:
    from ecis.ingestion.edgar_fetcher import fetch_transcripts
    from ecis.preprocessing.cleaner import clean_file

    fetch_transcripts([ticker], max_quarters=2)
    recs = _records_for(ticker)
    dates = sorted({r["filing_date"] for r in recs}, reverse=True)[:2]
    recs = [r for r in recs if r["filing_date"] in dates and Path(r["file_path"]).exists()]
    releases = [r for r in recs if r["exhibit_type"] in ("EX-99.1", "EX-99.01", "EX-99")]
    out = {"ticker": ticker, "filing_dates": dates, "documents": [], "passes": False, "reason": None}
    if len(dates) < 2:
        out["reason"] = "fewer than 2 earnings 8-Ks"
        return out
    reports = sorted({r.get("period_of_report") or r["filing_date"] for r in releases}, reverse=True)[:2]
    if len(reports) == 2:
        gap = (date.fromisoformat(reports[0]) - date.fromisoformat(reports[1])).days
        if not 60 <= gap <= 120:
            out["reason"] = f"not consecutive quarters ({gap} days apart)"
    checks = {}
    for r in recs:
        text = clean_file(Path(r["file_path"]))
        doc = {
            "doc_id": f"{ticker}_{r['filing_date']}_{Path(r['file_path']).stem.split('_', 1)[-1]}",
            "ticker": ticker, "filing_date": r["filing_date"], "period_of_report": r.get("period_of_report"),
            "accession_number": r.get("accession_number"), "exhibit_type": r.get("exhibit_type"),
            "source_url": r.get("source_url"), "raw_path": str(Path(r["file_path"]).relative_to(REPO_ROOT)),
            "text_sha256": _sha(text), "n_chars": len(text),
        }
        if r in releases:
            checks[r["filing_date"]] = check_release(text)
            doc["guidance_check"] = checks[r["filing_date"]]
        out["documents"].append(doc)
    if out["reason"] is None:
        if len(checks) < 2:
            out["reason"] = "missing EX-99.1 for one quarter"
        elif not all(c["passes"] for c in checks.values()):
            out["reason"] = "no Outlook/Guidance section with a forward figure in both quarters"
        else:
            out["passes"] = True
    return out


def build(per_sector: int = PER_SECTOR) -> list[dict]:
    from ecis.db.init_db import init_all

    init_all()
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    chosen: list[tuple[str, dict]] = []
    candidate_log = []
    for sector, tickers in CANDIDATES.items():
        kept = 0
        for t in tickers:
            if kept >= per_sector and t not in DEV_FIXED:
                candidate_log.append({"ticker": t, "sector": sector, "status": "not_needed"})
                continue
            try:
                res = verify_company(t)
            except Exception as exc:  # network / parsing issue: record and move on
                res = {"ticker": t, "passes": False, "reason": f"error: {exc}", "documents": []}
            candidate_log.append({"ticker": t, "sector": sector, "status": "selected" if res["passes"] else "rejected",
                                  "reason": res.get("reason"),
                                  "evidence": [d.get("guidance_check") for d in res.get("documents", []) if d.get("guidance_check")]})
            if res["passes"]:
                chosen.append((sector, res))
                kept += 1
            print(f"{sector:<24} {t:<5} {'PASS' if res['passes'] else 'fail'} {res.get('reason') or ''}", flush=True)

    rng = random.Random(SEED)
    by_sector: dict[str, list[str]] = {}
    for sector, res in chosen:
        if res["ticker"] not in DEV_FIXED:
            by_sector.setdefault(sector, []).append(res["ticker"])
    dev = set(DEV_FIXED)
    sectors = sorted(by_sector)
    rng.shuffle(sectors)
    pools = {s: rng.sample(v, len(v)) for s, v in by_sector.items()}
    while len(dev) < len(DEV_FIXED) + DEV_EXTRA and any(pools.values()):
        for s in sectors:
            if pools[s] and len(dev) < len(DEV_FIXED) + DEV_EXTRA:
                dev.add(pools[s].pop())

    manifest = []
    for sector, res in chosen:
        split = "dev" if res["ticker"] in dev else "test"
        for doc in res["documents"]:
            manifest.append({**doc, "sector": sector, "split": split})
    MANIFEST.write_text("".join(json.dumps(m) + "\n" for m in manifest), encoding="utf-8")
    CANDIDATES_OUT.write_text("".join(json.dumps(c) + "\n" for c in candidate_log), encoding="utf-8")
    return manifest


def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    manifest = build()
    companies = {(m["ticker"], m["sector"], m["split"]) for m in manifest}
    print(f"\n{len(companies)} companies, {len(manifest)} documents → {MANIFEST}")
    for split in ("dev", "test"):
        cs = sorted(c for c in companies if c[2] == split)
        print(f"  {split}: {len(cs)} companies, {sum(1 for m in manifest if m['split'] == split)} documents: "
              + ", ".join(f"{t} ({s})" for t, s, _ in cs))


if __name__ == "__main__":
    sys.exit(main())
