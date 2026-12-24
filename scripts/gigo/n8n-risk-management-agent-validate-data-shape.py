"""Purpose: Step 3 of recipes/n8n-risk-management-agent.md: check that each ingested sample set has the shape the workflow's code
reads, and promote the sets that do. A set is accepted or rejected whole, because the workflow's code node stops the whole run on
one bad item.
Input: data/raw/n8n-risk-management-agent/ingest/<set>/ingested.json (step 2) and the run envelope.
Output: under data/verified/n8n-risk-management-agent/<set>/:
        validated.json     the recipe's step-3 fields (record_count, required_fields_present, missing_fields, parse_errors,
                           schema_version) plus promoted_count, rejected_count, rejects (one per failing row or quote, with its
                           reason) and, for an accepted set, the document unchanged;
        validate-audit.md  the same, for a person to read.
Shape checked (what the code reads, not whether the values are sensible): the document has a portfolio_rows list and a quotes list
        of equal length (the workflow makes one quote call per sheet row); every row has Ticker, Shares, Avg_Cost and Portfolio_Value
        as a string or a number; every quote is an object whose "Global Quote" is an object with "01. symbol" and "05. price" present
        as strings or numbers ("09. change" is optional: the code defaults it to 0).
Side effects: writes those files unless --no-write. No network, no model call.
Idempotent: Yes; byte-identical files for the same inputs.
Errors: exit 1 if any set is rejected or an ingested.json is missing or has a step-2 reject (the files are still written, so the
        reason is kept); exit 2 is argparse.
What it does not do: it does not judge values. A price of "N/A", a portfolio value of zero or a ticker that is not in the sheet has
        the right shape and is accepted here; step 4 reports what the code would do with it.
Recipe: recipes/n8n-risk-management-agent.md
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SLUG = "n8n-risk-management-agent"
REPO = Path(__file__).resolve().parents[2]
SCHEMA = "n8n-risk-management-agent.inputs.v1"
ROW_FIELDS = ("Ticker", "Shares", "Avg_Cost", "Portfolio_Value")
QUOTE_FIELDS = ("01. symbol", "05. price")


def scalar(v: Any) -> bool:
    return isinstance(v, (str, int, float)) and not isinstance(v, bool)


def check(doc: Any) -> tuple[list[dict[str, Any]], list[str], int]:
    rejects: list[dict[str, Any]] = []
    missing: list[str] = []
    if not isinstance(doc, dict) or not isinstance(doc.get("portfolio_rows"), list) or not isinstance(doc.get("quotes"), list):
        return [{"where": "document", "reason": "needs a portfolio_rows list and a quotes list"}], ["portfolio_rows/quotes"], 0
    rows, quotes = doc["portfolio_rows"], doc["quotes"]
    if len(rows) != len(quotes):
        rejects.append({"where": "document", "reason": f"{len(rows)} portfolio rows but {len(quotes)} quotes; the workflow makes one quote call per row"})
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            rejects.append({"where": f"portfolio_rows[{i}]", "reason": "not an object"})
            continue
        for f in ROW_FIELDS:
            if f not in r:
                missing.append(f"portfolio_rows[{i}].{f}")
                rejects.append({"where": f"portfolio_rows[{i}]", "reason": f"field {f} is absent"})
            elif not scalar(r[f]):
                rejects.append({"where": f"portfolio_rows[{i}]", "reason": f"field {f} is {type(r[f]).__name__}, not a string or number"})
    for i, q in enumerate(quotes):
        gq = q.get("Global Quote") if isinstance(q, dict) else None
        if not isinstance(q, dict):
            rejects.append({"where": f"quotes[{i}]", "reason": "not an object"})
        elif not isinstance(gq, dict):
            rejects.append({"where": f"quotes[{i}]", "reason": "no Global Quote object (the shape of a rate-limit or error reply)"})
            missing.append(f"quotes[{i}].Global Quote")
        else:
            for f in QUOTE_FIELDS:
                if f not in gq:
                    rejects.append({"where": f"quotes[{i}]", "reason": f"Global Quote has no {f!r} (an empty object is what the API returns for an unknown symbol)"})
                    missing.append(f"quotes[{i}].{f}")
                elif not scalar(gq[f]):
                    rejects.append({"where": f"quotes[{i}]", "reason": f"{f!r} is {type(gq[f]).__name__}, not a string or number"})
            if "09. change" in gq and not scalar(gq["09. change"]) and gq["09. change"] is not None:
                rejects.append({"where": f"quotes[{i}]", "reason": "'09. change' is neither text, a number nor null"})
    return rejects, missing, len(rows)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--set", action="append")
    ap.add_argument("--raw-dir")
    ap.add_argument("--out-dir")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--sample", action="store_true", help="accepted because the recipe's command line names it; sample mode is the only mode this script runs")
    a = ap.parse_args()
    repo = Path(a.repo)
    raw = Path(a.raw_dir) if a.raw_dir else repo / f"data/raw/{SLUG}"
    out = Path(a.out_dir) if a.out_dir else repo / f"data/verified/{SLUG}"
    names = a.set or sorted(p.parent.name for p in (raw / "ingest").glob("*/ingested.json"))
    bad = 0
    for name in names:
        p = raw / "ingest" / name / "ingested.json"
        if not p.exists():
            print(f"{name}: ingested.json is missing; run step 2 first", file=sys.stderr)
            bad += 1
            continue
        ing = json.loads(p.read_text(encoding="utf-8"))
        rejects, missing, n = check(ing.get("document")) if not ing.get("rejects") else ([{"where": "step 2", "reason": r["reason"]} for r in ing["rejects"]], [], 0)
        accepted = not rejects
        rec = {"recipe": SLUG, "set": name, "record_count": n, "required_fields_present": not missing, "missing_fields": missing, "parse_errors": [r["reason"] for r in rejects if r["where"] == "step 2"],
               "schema_version": SCHEMA, "promoted_count": n if accepted else 0, "rejected_count": 0 if accepted else max(1, len({r["where"] for r in rejects})), "rejects": rejects,
               "document": ing.get("document") if accepted else None}
        bad += 0 if accepted else 1
        if not a.no_write:
            (out / name).mkdir(parents=True, exist_ok=True)
            (out / name / "validated.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            lines = [f"# Validate audit: {SLUG}, set {name}", "", f"- verdict: {'accepted' if accepted else 'REJECTED, the set is not promoted'}", f"- rows: {n}; required fields present: {rec['required_fields_present']}",
                     f"- rejects: {len(rejects)}" + "".join(f"\n  - {r['where']}: {r['reason']}" for r in rejects), "",
                     "This step checks shape only. A set that passes may still contain values the code handles badly; step 4 reports those.", ""]
            (out / name / "validate-audit.md").write_text("\n".join(lines), encoding="utf-8")
        print(f"{name:22} {'accepted' if accepted else 'REJECTED'} ({len(rejects)} reject{'s' if len(rejects) != 1 else ''})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
