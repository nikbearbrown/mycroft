"""Purpose: Step 4 of recipes/portfolio-dashboard.md: check what the Generate HTML Dashboard node would do with a summary that
step 3 accepted, and say so, without changing the summary.
Input: data/verified/portfolio-dashboard/<set>/validated.json (step 3's promoted document) and the run envelope (as_of).
       The node's behaviour is read from the port that step 5 runs (scripts/tools/portfolio-dashboard-run-approved-tools.py),
       so a flag names something the page really does.
Output: under data/verified/portfolio-dashboard/<set>/:
        quality-checked.json   the recipe's step-4 fields (verified_records, record_count, duplicates, rejects, flags,
                               quality_notes) plus the parameters, which are ours and judgments;
        quality-audit.md       the same, for a person to read.
        A set step 3 rejected has no quality-checked.json (nothing is checked that was not accepted).
What it rejects (a holding whose ticker the page would carry into the HTML and into the chart's script unescaped):
        a ticker containing any of < > & " ' ` \\ $ or a control character. The node concatenates the ticker into a table
        cell and into a quoted string in the page's script; any of those characters changes the page's structure or
        stops its script from parsing. Step 5 stops on a set with a reject.
What it flags (it says what it found, never "pass"): an empty list (the node's No Data page); totals that are not the sum of
        the holdings; a holding whose gain, percent or value does not follow from its own fields; a count that is not the
        list's length; a duplicate ticker (two rows, two slices); a value of zero or below (the pie cannot show it); more
        holdings than the page's eight colours; a percent below minus one hundred; a gain of exactly zero (drawn green and
        up); a percent the page prints differently from the fetcher (-15.00 shows as -15); the page's own "Real-time" and
        "Yahoo Finance" text against data that is neither; and the age of the data against the run's date.
Side effects: writes those files unless --no-write. No network, no model call.
Idempotent: Yes; byte-identical files for the same inputs.
Errors: exit 1 if validated.json is missing, or any set has a reject (the files are still written); exit 2 is argparse.
Recipe: recipes/portfolio-dashboard.md
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SLUG = "portfolio-dashboard"
REPO = Path(__file__).resolve().parents[2]
PARAMS = {"MONEY_TOLERANCE": 0.01, "PERCENT_TOLERANCE": 0.01, "PALETTE_COLOURS": 8, "STALE_DAYS": 1, "PERCENT_FLOOR": -100.0,
          "note": "ours, a judgment"}
UNSAFE = re.compile(r"[<>&\"'`\\$\x00-\x1f]")
PAGE_CLAIMS = ["Real-time tracking of your AI stock investments", "Data from Yahoo Finance"]


def load_port() -> Any:
    p = REPO / "scripts" / "tools" / f"{SLUG}-run-approved-tools.py"
    spec = importlib.util.spec_from_file_location("dashboard_port", p)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def flag(code: str, where: str, said: Any, found: Any, note: str) -> dict[str, Any]:
    return {"code": code, "where": where, "said": said, "found": found, "note": note}


def check(doc: dict[str, Any], as_of: str, port: Any) -> dict[str, Any]:
    P = PARAMS
    pf, ns = port.parse_float, port.num_to_str
    stocks, summary = doc["stocks"], doc["summary"]
    flags: list[dict[str, Any]] = []
    rejects: list[dict[str, Any]] = []
    notes: list[str] = []
    if not stocks:
        flags.append(flag("empty-list", "stocks", "no holdings", "0", "the node answers with its own No Data page and nothing else"))
    seen: dict[str, int] = {}
    for i, s in enumerate(stocks):
        t = s["ticker"]
        seen[t] = seen.get(t, 0) + 1
        bad = sorted(set(UNSAFE.findall(t)))
        if bad:
            rejects.append({"where": f"stocks[{i}].ticker", "ticker": t, "characters": bad,
                            "reason": "the node puts the ticker into the page and into a quoted string in the page's script with no escaping"})
        elif not re.fullmatch(r"[A-Z0-9][A-Z0-9.\-=^]{0,9}", t):
            flags.append(flag("unusual-ticker", f"stocks[{i}].ticker", "usual form (capitals, digits, . - = ^)", t, "safe to place in the page, but not a usual ticker"))
        cv, gl, gp = pf(s["currentValue"]), pf(s["gainLoss"]), pf(s["gainLossPct"])
        if cv <= 0:
            flags.append(flag("non-positive-value", f"stocks[{i}].currentValue", "a positive value for a pie slice", s["currentValue"], "the pie cannot show a zero or negative slice"))
        if gl == 0:
            flags.append(flag("zero-gain-drawn-up", f"stocks[{i}].gainLoss", "no colour for zero", s["gainLoss"], "the page draws a gain of exactly zero green with an up arrow (it tests >= 0)"))
        if gp < P["PERCENT_FLOOR"]:
            flags.append(flag("percent-below-floor", f"stocks[{i}].gainLossPct", f"at least {P['PERCENT_FLOOR']}", s["gainLossPct"], "a long position cannot lose more than all of its cost"))
        shown = ns(gp)
        if isinstance(s["gainLossPct"], str) and shown != s["gainLossPct"].lstrip("+"):
            flags.append(flag("percent-printed-differently", f"stocks[{i}].gainLossPct", s["gainLossPct"], shown,
                              "the page prints the percent as a JavaScript number, so trailing zeros are dropped"))
        if "costBasis" in s:
            cb = pf(s["costBasis"])
            if abs((cv - cb) - gl) > P["MONEY_TOLERANCE"]:
                flags.append(flag("gain-not-value-minus-cost", f"stocks[{i}].gainLoss", f"{ns(cv - cb)} (value minus cost)", s["gainLoss"], "the row's own fields disagree"))
            if cb and abs(gl / cb * 100 - gp) > P["PERCENT_TOLERANCE"]:
                flags.append(flag("percent-not-gain-over-cost", f"stocks[{i}].gainLossPct", f"{round(gl / cb * 100, 2)} (gain over cost)", s["gainLossPct"], "the row's own fields disagree"))
        sh, cp = pf(s["shares"]), pf(s["currentPrice"])
        if sh == sh and cp == cp and abs(sh * cp - cv) > P["MONEY_TOLERANCE"]:
            flags.append(flag("value-not-shares-times-price", f"stocks[{i}].currentValue", f"{ns(sh * cp)} (shares times price)", s["currentValue"], "the row's own fields disagree"))
    for t, n in sorted(seen.items()):
        if n > 1:
            flags.append(flag("duplicate-ticker", "stocks", "each ticker once", f"{t} appears {n} times", "two table rows and two pie slices for one holding"))
    if len(stocks) > P["PALETTE_COLOURS"]:
        flags.append(flag("more-holdings-than-colours", "stocks", f"at most {P['PALETTE_COLOURS']}", str(len(stocks)), "the page lists eight slice colours"))
    sums = {"totalCurrentValue": sum(pf(s["currentValue"]) for s in stocks), "totalGainLoss": sum(pf(s["gainLoss"]) for s in stocks)}
    if all("costBasis" in s for s in stocks):
        sums["totalCostBasis"] = sum(pf(s["costBasis"]) for s in stocks)
    for k, v in sums.items():
        said = pf(summary.get(k))
        if stocks and abs(said - v) > P["MONEY_TOLERANCE"]:
            flags.append(flag("total-not-sum", f"summary.{k}", f"{round(v, 2):.2f} (sum of the holdings)", summary.get(k), "the page shows the summary's number, and the pie and table show the holdings"))
    tc, tg, tr = pf(summary.get("totalCostBasis")), pf(summary.get("totalGainLoss")), pf(summary.get("totalReturn"))
    if tc and abs(tg / tc * 100 - tr) > P["PERCENT_TOLERANCE"]:
        flags.append(flag("return-not-gain-over-cost", "summary.totalReturn", f"{round(tg / tc * 100, 2)} (the summary's gain over its cost)", summary.get("totalReturn"), "the summary's own fields disagree"))
    if "totalStocks" in summary and summary["totalStocks"] != len(stocks):
        flags.append(flag("count-not-length", "summary.totalStocks", str(len(stocks)), str(summary["totalStocks"]), "the page shows the list's length; the summary's count is never read"))
    flags.append(flag("page-claim", "the page's own text", " and ".join(f'"{c}"' for c in PAGE_CLAIMS), "sample data",
                      "the node writes this text on every page; in sample mode the numbers are neither live nor from Yahoo Finance"))
    lu = summary.get("lastUpdated")
    try:
        age = (datetime.fromisoformat(as_of.replace("Z", "+00:00")) - datetime.fromisoformat(str(lu).replace("Z", "+00:00"))).total_seconds() / 86400
        if age > P["STALE_DAYS"]:
            flags.append(flag("data-age", "summary.lastUpdated", f"within {P['STALE_DAYS']} day(s) of the run ({as_of})", f"{lu} ({age:.0f} days earlier)", "the page says real-time and shows this date at the bottom"))
    except (ValueError, TypeError):
        notes.append("summary.lastUpdated is not a date, so the data's age was not checked")
    rejected_idx = {int(re.search(r"\[(\d+)\]", r["where"]).group(1)) for r in rejects}  # type: ignore[union-attr]
    return {
        "recipe": SLUG, "parameters": P, "record_count": len(stocks), "verified_count": len(stocks) - len(rejected_idx),
        "verified_records": [{"index": i, "ticker": s["ticker"]} for i, s in enumerate(stocks) if i not in rejected_idx],
        "duplicates": [{"ticker": t, "count": n} for t, n in sorted(seen.items()) if n > 1], "rejects": rejects, "flags": flags,
        "quality_notes": notes + ["Flags are what this step found. None of them is a verdict; a person decides what a flag means for the run."],
    }


def audit_md(q: dict[str, Any], set_name: str) -> str:
    L = [f"# Step 4 quality audit: {SLUG}, set `{set_name}`", "",
         f"Holdings: {q['record_count']}. Without a reject: {q['verified_count']}. Rejects: {len(q['rejects'])}. Flags: {len(q['flags'])}.", "",
         "## Rejects (step 5 stops on these)", ""]
    L += [f"- `{r['where']}` = {json.dumps(r['ticker'])}: contains {' '.join(r['characters'])}. {r['reason']}." for r in q["rejects"]] or ["None."]
    L += ["", "## Flags", "", "| Code | Where | Expected | Found | Note |", "|---|---|---|---|---|"]
    L += [f"| {f['code']} | {f['where']} | {f['said']} | {f['found']} | {f['note']} |" for f in q["flags"]] or ["| none | | | | |"]
    L += ["", "## Notes", ""] + [f"- {n}" for n in q["quality_notes"]]
    L += ["", f"Parameters (ours, judgments): {json.dumps({k: v for k, v in q['parameters'].items() if k != 'note'})}.", ""]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", dest="sets", default="all")
    ap.add_argument("--verified-dir", default=str(REPO / "data" / "verified" / SLUG))
    ap.add_argument("--envelope", default=str(REPO / "data" / "raw" / SLUG / "run-envelope.json"))
    ap.add_argument("--sample", action="store_true", help="accepted so the recipe's command line works; this step reads only verified files")
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    vd = Path(a.verified_dir)
    env = json.loads(Path(a.envelope).read_text(encoding="utf-8"))
    names = sorted(d.name for d in vd.iterdir() if d.is_dir()) if vd.exists() else []
    wanted = names if a.sets == "all" else [a.sets]
    port = load_port()
    bad = 0
    for s in wanted:
        p = vd / s / "validated.json"
        if not p.exists():
            print(f"set {s}: {p} not found; run step 3 first")
            bad += 1
            continue
        v = json.loads(p.read_text(encoding="utf-8"))
        if v["rejects"]:
            print(f"set {s}: step 3 rejected it; nothing to check")
            continue
        q = check(v["document"], env["as_of"], port)
        if not a.no_write:
            (vd / s / "quality-checked.json").write_text(json.dumps(q, indent=1) + "\n", encoding="utf-8")
            (vd / s / "quality-audit.md").write_text(audit_md(q, s), encoding="utf-8")
        print(f"set {s}: {q['verified_count']} of {q['record_count']} without a reject, {len(q['rejects'])} reject(s), {len(q['flags'])} flag(s)")
        bad += 1 if q["rejects"] else 0
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
