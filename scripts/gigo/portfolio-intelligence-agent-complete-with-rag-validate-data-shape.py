"""Purpose: Step 3 of the recipe: check the shape of each ingested set before any calculation reads it.
Input: data/raw/<recipe>/ingest/<set>/ingested.json.
Output: data/verified/<recipe>/<set>/validated.json (record_count, required_fields_present, missing_fields, parse_errors, schema_version).
Side effects: writes those files unless --no-write. No network.
Idempotent: Yes.
Errors: exit 1 if nothing was ingested. A set with a shape problem is recorded, not dropped.
Recipe: recipes/portfolio-intelligence-agent-complete-with-rag.md
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SLUG = "portfolio-intelligence-agent-complete-with-rag"
REPO = Path(__file__).resolve().parents[2]
HOLDING = ("ticker", "quantity", "sector")
HEADERS = {"portfolio_history_csv": "date,ticker,quantity,price,value,weight,sector",
           "daily_summaries_csv": "date,total_value,daily_return,top_holding,top_holding_weight,ai_summary",
           "knowledge_base_csv": "id,date,category,content,relevance_score"}


def number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate(doc: dict) -> dict:
    missing, errors = [], []
    holdings = doc.get("holdings")
    if not isinstance(holdings, list):
        errors.append("holdings is not a list")
        holdings = []
    for i, h in enumerate(holdings):
        missing += [f"holdings[{i}].{k}" for k in HOLDING if not isinstance(h, dict) or h.get(k) in (None, "")]
        if isinstance(h, dict) and not number(h.get("quantity")):
            errors.append(f"holdings[{i}].quantity is not a number")
        q = (doc.get("quotes") or {}).get(h.get("ticker") if isinstance(h, dict) else None)
        try:
            price = q["chart"]["result"][0]["meta"]["regularMarketPrice"]
            if not number(price):
                errors.append(f"quote for {h['ticker']}: price is not a number")
        except (KeyError, IndexError, TypeError):
            errors.append(f"quote for holdings[{i}]: no price in the response")
    for key, header in HEADERS.items():
        text = doc.get(key)
        if not isinstance(text, str) or not text.strip():
            missing.append(key)
        elif text.lstrip("\ufeff").splitlines()[0].strip() != header:
            errors.append(f"{key}: header differs from {header!r}")
    if not isinstance(doc.get("model_reply"), str):
        missing.append("model_reply")
    return {"record_count": len(holdings), "required_fields_present": not missing, "missing_fields": missing, "parse_errors": errors, "schema_version": "1"}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--sample", action="store_true")
    a = ap.parse_args()
    repo = Path(a.repo)
    files = sorted((repo / f"data/raw/{SLUG}/ingest").glob("*/ingested.json"))
    flagged = 0
    for f in files:
        ing = json.loads(f.read_text())
        rec = {"recipe": SLUG, "set": ing["set"], **validate(ing.get("document") or {})}
        flagged += bool(rec["missing_fields"] or rec["parse_errors"])
        if not a.no_write:
            d = repo / f"data/verified/{SLUG}/{ing['set']}"
            d.mkdir(parents=True, exist_ok=True)
            (d / "validated.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(f"{len(files)} set(s) validated, {flagged} with a shape problem")
    return 0 if files else 1


if __name__ == "__main__":
    raise SystemExit(main())
