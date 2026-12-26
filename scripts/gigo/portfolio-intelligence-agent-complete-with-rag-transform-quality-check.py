"""Purpose: Step 4 of the recipe: flag what a reader should know about each input set, judged from the data itself.
Input: data/raw/<recipe>/ingest/<set>/ingested.json and data/verified/<recipe>/<set>/validated.json.
Output: data/verified/<recipe>/<set>/quality-checked.json (verified_records, record_count, duplicates, rejects, flags, quality_notes).
Side effects: writes those files unless --no-write. No network.
Idempotent: Yes.
Errors: exit 1 if step 3 has not run.
Recipe: recipes/portfolio-intelligence-agent-complete-with-rag.md
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

SLUG = "portfolio-intelligence-agent-complete-with-rag"
REPO = Path(__file__).resolve().parents[2]
DATE = re.compile(r"^\ufeff?\d{4}-\d{2}-\d{2},")


def price_of(q):
    try:
        p = q["chart"]["result"][0]["meta"]["regularMarketPrice"]
    except (KeyError, IndexError, TypeError):
        return None
    return p if isinstance(p, (int, float)) and not isinstance(p, bool) else None


def check(doc: dict) -> dict:
    flags, rejects = [], []
    holdings = doc.get("holdings") if isinstance(doc.get("holdings"), list) else []
    if not holdings:
        flags.append({"flag": "no_holdings", "detail": "there is no list of holdings to price"})
    counts = Counter(h.get("ticker") for h in holdings)
    duplicates = sorted(t for t, n in counts.items() if n > 1)
    if duplicates:
        flags.append({"flag": "duplicate_ticker", "detail": ", ".join(duplicates)})
    verified = []
    for h in holdings:
        if price_of((doc.get("quotes") or {}).get(h.get("ticker"))) is None:
            rejects.append({"ticker": h.get("ticker"), "reason": "no usable price; the workflow leaves this holding out of the total"})
        else:
            verified.append(h)
    if rejects:
        flags.append({"flag": "holding_left_out_of_total", "detail": ", ".join(str(r["ticker"]) for r in rejects)})
    if holdings and all(h.get("quantity") == 0 for h in holdings):
        flags.append({"flag": "portfolio_value_zero", "detail": "every quantity is zero; weights are undefined"})
    lines = [ln for ln in str(doc.get("daily_summaries_csv", "")).split("\n") if ln.strip()][1:]
    stray = [ln for ln in lines if not DATE.match(ln)]
    if stray:
        flags.append({"flag": "summaries_file_has_non_record_lines", "detail": f"{len(stray)} of {len(lines)} lines are not dated records"})
    if not lines:
        flags.append({"flag": "no_previous_day", "detail": "the summaries file has no earlier day"})
    if len([ln for ln in str(doc.get("knowledge_base_csv", "")).split("\n") if ln.strip()]) <= 1:
        flags.append({"flag": "knowledge_empty", "detail": "no notes to retrieve"})
    return {"verified_records": verified, "record_count": len(verified), "duplicates": duplicates, "rejects": rejects, "flags": flags,
            "quality_notes": "Flags describe the input. They are not a judgement about any security."}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--sample", action="store_true")
    a = ap.parse_args()
    repo = Path(a.repo)
    files = sorted((repo / f"data/raw/{SLUG}/ingest").glob("*/ingested.json"))
    if not files or not all((repo / f"data/verified/{SLUG}/{f.parent.name}/validated.json").is_file() for f in files):
        print("stop: step 3 has not produced validated.json for every set")
        return 1
    for f in files:
        ing = json.loads(f.read_text())
        rec = {"recipe": SLUG, "set": ing["set"], **check(ing.get("document") or {})}
        if not a.no_write:
            (repo / f"data/verified/{SLUG}/{ing['set']}/quality-checked.json").write_text(json.dumps(rec, indent=1) + "\n")
        print(f"{ing['set']:28} {', '.join(x['flag'] for x in rec['flags']) or 'no flags'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
