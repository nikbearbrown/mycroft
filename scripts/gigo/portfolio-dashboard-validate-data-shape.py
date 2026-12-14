"""Purpose: Step 3 of recipes/portfolio-dashboard.md: validate the shape of each ingested summary against what the
Generate HTML Dashboard node actually reads, and promote it to the verified layer only if it has that shape.
Input: data/raw/portfolio-dashboard/ingest/<set>/ingested.json (step 2). The fields checked are read from the node's own
       code, not assumed: the stocks list and, for each holding, ticker, shares, buyPrice, currentPrice, currentValue,
       gainLoss and gainLossPct; the summary object and totalCurrentValue, totalCostBasis, totalGainLoss, totalReturn and
       lastUpdatedFormatted. The seven the node passes through parseFloat must read as a number (a number, or text that
       starts with one, as JavaScript's parseFloat reads it). Fields the node never reads (costBasis, totalStocks,
       lastUpdated) are not required.
Output: under data/verified/portfolio-dashboard/<set>/:
        validated.json      record_count, promoted_count, rejected_count, required_fields_present, required_fields,
                            missing_fields, parse_errors, schema_version (the recipe's step-3 fields), the promoted document
                            (null when rejected) and the rejects;
        validate-audit.md   the same, for a person to read.
Side effects: writes those files unless --no-write. No network, no model call.
Idempotent: Yes; byte-identical files for the same inputs.
Errors: exit 1 if any set is rejected (the files are still written) or ingest/<set>/ingested.json is missing or unreadable;
        exit 2 is argparse.
What this step does not do: it does not judge whether the numbers are right, whether the totals add up, whether a ticker is
        safe to place in a page, or whether the list is empty. An empty stocks list has the shape the node handles (it
        returns its own No Data page) and is promoted with a note. That judging is step 4's.
Recipe: recipes/portfolio-dashboard.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SLUG = "portfolio-dashboard"
REPO = Path(__file__).resolve().parents[2]
SCHEMA_VERSION = "1"
STOCK_FIELDS = ["ticker", "shares", "buyPrice", "currentPrice", "currentValue", "gainLoss", "gainLossPct"]
STOCK_PARSED = ["currentValue", "gainLoss", "gainLossPct"]
SUMMARY_FIELDS = ["totalCurrentValue", "totalCostBasis", "totalGainLoss", "totalReturn", "lastUpdatedFormatted"]
SUMMARY_PARSED = ["totalCurrentValue", "totalCostBasis", "totalGainLoss", "totalReturn"]
_NUM = re.compile(r"^[\s ﻿]*[+-]?(Infinity|\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)")


def reads_as_number(v: Any) -> bool:
    """True where JavaScript's parseFloat(v) is not NaN (booleans, null and objects are NaN)."""
    if isinstance(v, bool) or v is None:
        return False
    if isinstance(v, (int, float)):
        return v == v
    return isinstance(v, str) and bool(_NUM.match(v))


def validate(doc: Any) -> tuple[list[str], list[str], list[str]]:
    """(missing_fields, parse_errors, structure_problems)"""
    missing: list[str] = []
    parse_errors: list[str] = []
    structure: list[str] = []
    if not isinstance(doc, dict):
        return missing, parse_errors, [f"the document is a {type(doc).__name__}, not an object"]
    stocks = doc.get("stocks")
    if "stocks" not in doc:
        missing.append("stocks")
    elif not isinstance(stocks, list):
        structure.append(f"stocks is a {type(stocks).__name__}, not a list")
    else:
        for i, s in enumerate(stocks):
            if not isinstance(s, dict):
                structure.append(f"stocks[{i}] is a {type(s).__name__}, not an object")
                continue
            for f in STOCK_FIELDS:
                if f not in s:
                    missing.append(f"stocks[{i}].{f}")
            for f in STOCK_PARSED:
                if f in s and not reads_as_number(s[f]):
                    parse_errors.append(f"stocks[{i}].{f} = {json.dumps(s[f])} does not read as a number")
            if "ticker" in s and not (isinstance(s["ticker"], str) and s["ticker"] != ""):
                structure.append(f"stocks[{i}].ticker is {json.dumps(s['ticker'])}, not a non-empty text")
    summary = doc.get("summary")
    if "summary" not in doc:
        missing.append("summary")
    elif not isinstance(summary, dict):
        structure.append(f"summary is a {type(summary).__name__}, not an object")
    else:
        for f in SUMMARY_FIELDS:
            if f not in summary:
                missing.append(f"summary.{f}")
        for f in SUMMARY_PARSED:
            if f in summary and not reads_as_number(summary[f]):
                parse_errors.append(f"summary.{f} = {json.dumps(summary[f])} does not read as a number")
    return missing, parse_errors, structure


def validate_set(ingested: dict[str, Any], set_name: str) -> dict[str, Any]:
    rejects: list[dict[str, str]] = [dict(r) for r in ingested.get("rejects", [])]
    doc = ingested["records"][0]["body"] if ingested.get("records") else None
    missing, parse_errors, structure = validate(doc) if ingested.get("records") else ([], [], ["step 2 ingested no document for this set"])
    for m in missing:
        rejects.append({"field": m, "reason": "a field the node reads is not there"})
    for p in parse_errors:
        rejects.append({"field": p.split(" =")[0], "reason": p})
    for s in structure:
        rejects.append({"field": "structure", "reason": s})
    n_stocks = len(doc["stocks"]) if isinstance(doc, dict) and isinstance(doc.get("stocks"), list) else 0
    notes = []
    if not rejects and n_stocks == 0:
        notes.append("the stocks list is empty: the node answers with its own No Data page; step 4 reports it")
    required = [f"stocks[].{f}" for f in STOCK_FIELDS] + [f"summary.{f}" for f in SUMMARY_FIELDS]
    return {
        "recipe": SLUG, "fixture_set": set_name, "schema_version": SCHEMA_VERSION,
        "record_count": n_stocks, "promoted_count": 0 if rejects else n_stocks, "rejected_count": len(rejects),
        "required_fields_present": not missing and not structure, "required_fields": required,
        "missing_fields": missing, "parse_errors": parse_errors, "notes": notes,
        "document": None if rejects else doc, "rejects": rejects,
    }


def audit_md(v: dict[str, Any]) -> str:
    L = [f"# Step 3 validate audit: {SLUG}, set `{v['fixture_set']}`", "",
         f"Holdings in the document: {v['record_count']}. Promoted: {v['promoted_count']}. Rejects: {v['rejected_count']}.",
         f"Required fields present: {str(v['required_fields_present']).lower()}.", "",
         "This step checks what the node reads, and nothing else. It does not say the numbers are right.", "", "## Rejects", ""]
    L += [f"- `{r.get('field', r.get('file', ''))}`: {r['reason']}" for r in v["rejects"]] or ["None."]
    L += ["", "## Notes", ""] + ([f"- {n}" for n in v["notes"]] or ["None."])
    L += ["", f"Fields read from the node: {', '.join(v['required_fields'])}.", ""]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", dest="sets", default="all")
    ap.add_argument("--raw-dir", default=str(REPO / "data" / "raw" / SLUG))
    ap.add_argument("--out-dir", default=str(REPO / "data" / "verified" / SLUG))
    ap.add_argument("--sample", action="store_true", help="accepted so the recipe's command line works; this step reads only ingested files")
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    ing = Path(a.raw_dir) / "ingest"
    names = sorted(d.name for d in ing.iterdir() if d.is_dir()) if ing.exists() else []
    wanted = names if a.sets == "all" else [a.sets]
    bad = 0
    for s in wanted:
        p = ing / s / "ingested.json"
        if not p.exists():
            print(f"set {s}: {p} not found; run step 2 first")
            bad += 1
            continue
        try:
            v = validate_set(json.loads(p.read_text(encoding="utf-8")), s)
        except (OSError, ValueError) as e:
            print(f"set {s}: ingested.json is not readable ({e})")
            bad += 1
            continue
        if not a.no_write:
            d = Path(a.out_dir) / s
            d.mkdir(parents=True, exist_ok=True)
            (d / "validated.json").write_text(json.dumps(v, indent=1) + "\n", encoding="utf-8")
            (d / "validate-audit.md").write_text(audit_md(v), encoding="utf-8")
        print(f"set {s}: {v['record_count']} holdings, {'promoted' if not v['rejects'] else 'REJECTED (' + str(v['rejected_count']) + ')'}")
        bad += 1 if v["rejects"] else 0
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
