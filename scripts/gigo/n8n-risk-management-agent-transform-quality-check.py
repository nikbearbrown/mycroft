"""Purpose: Step 4 of recipes/n8n-risk-management-agent.md: check what the workflow's code nodes would do with a set that step 3
accepted, and say so, without changing the set.
Input: data/verified/n8n-risk-management-agent/<set>/validated.json (step 3's promoted document) and the run envelope (as_of).
       The nodes' behaviour is read by running the port that step 5 uses (scripts/tools/n8n-risk-management-agent-run-approved-tools.py),
       so a flag names something the code really does; the rule constants are read from the workflow's own JavaScript.
Output: under data/verified/n8n-risk-management-agent/<set>/:
        quality-checked.json   the recipe's step-4 fields (verified_records, record_count, duplicates, rejects, flags, quality_notes)
                               plus the parameters, which are ours and judgments;
        quality-audit.md       the same, for a person to read.
        A set step 3 rejected has no quality-checked.json (nothing is checked that was not accepted).
What it rejects (the original would stop on it): a quote whose symbol matches no sheet row, so Calculate Advanced Risk throws
        "No portfolio match" and the whole run stops. Step 5 does not run a set with a reject.
What it flags (it says what it found, never "pass"): a price that is not a number (every figure for that ticker is NaN); a portfolio
        value, cost or share count that is zero, negative or not a number (a share of Infinity, an unrealized percent of Infinity, a
        stop-loss of 0); the same ticker twice in the sheet (both quotes join to the first row); a portfolio value that differs
        between rows; positions that do not add up to the sheet's portfolio value; a position over 100% of the portfolio; a price far
        from its previous close; a reported change that is not price minus previous close; a quote older than the run; and facts about
        the rules themselves (the largest score the rules can reach against the "/100" the model is told, and what the "volatility" is).
Side effects: writes those files unless --no-write. No network, no model call.
Idempotent: Yes; byte-identical files for the same inputs.
Errors: exit 1 if validated.json is missing or any set has a reject (the files are still written); exit 2 is argparse.
Recipe: recipes/n8n-risk-management-agent.md
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any

SLUG = "n8n-risk-management-agent"
REPO = Path(__file__).resolve().parents[2]
PARAMS = {"far_from_previous_close_pct": 20.0, "stale_quote_days": 7, "positions_vs_portfolio_value_pct": 1.0, "change_mismatch_abs": 0.01,
          "note": "These thresholds are ours, a judgment, not the workflow's."}


def load_port(repo: Path):
    spec = importlib.util.spec_from_file_location("port", repo / "scripts/tools/n8n-risk-management-agent-run-approved-tools.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def workflow_facts(repo: Path) -> dict[str, Any]:
    text = (repo / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8")
    m = re.search(r"^\| Original n8n workflow JSON \| JSON \| `([^`]+)` \|", text, re.M)
    wf = json.loads((repo / m.group(1)).read_text(encoding="utf-8"))
    code = next(n["parameters"]["jsCode"] for n in wf["nodes"] if n["name"] == "Calculate Advanced Risk")
    groups: list[list[int]] = []
    for line in code.splitlines():
        if line.startswith("if ("):
            groups.append([])
        inc = re.search(r"riskScore \+= (\d+)", line)
        if inc and groups:
            groups[-1].append(int(inc.group(1)))
    llm = next(n["parameters"].get("jsonBody", "") for n in wf["nodes"] if n["name"] == "Call Groq API")
    return {"max_score": sum(max(g) for g in groups if g), "groups": [max(g) for g in groups if g], "prompt_says_out_of_100": "/100" in llm,
            "volatility_is_one_day": "dailyChange / currentPrice" in code and "Math.sqrt(252)" in code}


def check_set(doc: dict[str, Any], port, facts: dict[str, Any], as_of: str) -> dict[str, Any]:
    rows, quotes = doc["portfolio_rows"], doc["quotes"]
    flags: list[dict[str, Any]] = []
    rejects: list[dict[str, Any]] = []
    P = PARAMS
    pf = port.parse_float
    tickers = [r.get("Ticker") for r in rows]
    dups = sorted({t for t in tickers if tickers.count(t) > 1}, key=str)
    for t in dups:
        flags.append({"flag": "duplicate-ticker", "ticker": t, "evidence": f"{tickers.count(t)} sheet rows; every quote for it joins to the first row, so the later rows' shares and cost are never used"})
    pvs = {str(r.get("Portfolio_Value")) for r in rows}
    if len(pvs) > 1:
        flags.append({"flag": "portfolio-value-differs-between-rows", "evidence": f"{len(pvs)} different values: {sorted(pvs)}; the code reads the value of the matched row only"})
    total = 0.0
    for i, q in enumerate(quotes):
        gq = q["Global Quote"]
        try:
            port.calculate_advanced_risk(q, rows, "2000-01-01T00:00:00.000Z")
        except port.NodeError as e:
            rejects.append({"quote_index": i, "reason": f"the original throws: {e}; the whole run stops"})
            continue
        sym = gq.get("01. symbol")
        row = next(r for r in rows if port.strict_eq(r.get("Ticker"), sym))
        price, prev = pf(gq.get("05. price")), pf(gq.get("08. previous close", ""))
        shares, cost, pv = pf(row.get("Shares")), pf(row.get("Avg_Cost")), pf(row.get("Portfolio_Value"))
        if price != price:
            flags.append({"flag": "price-not-a-number", "ticker": sym, "evidence": f"05. price is {gq.get('05. price')!r}: parseFloat gives NaN, so every figure for this ticker is NaN and no rule fires"})
        if not (pv > 0):
            flags.append({"flag": "portfolio-value-not-positive", "ticker": sym, "evidence": f"Portfolio_Value {row.get('Portfolio_Value')!r}: " + ("the position share is Infinity, so 'Position severely oversized' fires and the action is TRIM 50%" if pv == 0 else "the position share is NaN or negative, so no oversized-position rule can fire")})
        if not (cost > 0):
            flags.append({"flag": "avg-cost-not-positive", "ticker": sym, "evidence": f"Avg_Cost {row.get('Avg_Cost')!r}: the unrealized percent is Infinity or NaN and the stop-loss price is 0 or NaN"})
        if not (shares > 0):
            flags.append({"flag": "shares-not-positive", "ticker": sym, "evidence": f"Shares {row.get('Shares')!r}"})
        if price == price and shares == shares:
            total += shares * price
        if pv == pv and pv > 0 and price == price and shares == shares and shares * price / pv * 100 > 100:
            flags.append({"flag": "position-over-100-percent", "ticker": sym, "evidence": f"{shares * price:.2f} is {shares * price / pv * 100:.1f}% of the sheet's portfolio value {pv:.2f}"})
        if prev == prev and prev > 0 and price == price and abs(price / prev - 1) * 100 > P["far_from_previous_close_pct"]:
            flags.append({"flag": "far-from-previous-close", "ticker": sym, "evidence": f"price {price:.2f} against previous close {prev:.2f} ({(price / prev - 1) * 100:+.1f}%)"})
        ch = pf(gq.get("09. change") or 0)
        if prev == prev and price == price and ch == ch and abs((price - prev) - ch) > P["change_mismatch_abs"]:
            flags.append({"flag": "change-not-price-minus-previous-close", "ticker": sym, "evidence": f"09. change {ch:.4f} but price minus previous close is {price - prev:.4f}"})
        day = gq.get("07. latest trading day")
        if isinstance(day, str) and re.match(r"\d{4}-\d{2}-\d{2}$", day):
            age = (date.fromisoformat(as_of[:10]) - date.fromisoformat(day)).days
            if age > P["stale_quote_days"]:
                flags.append({"flag": "stale-quote", "ticker": sym, "evidence": f"latest trading day {day} is {age} days before the run's date {as_of[:10]}"})
    pvs_num = [pf(r.get("Portfolio_Value")) for r in rows]
    if rows and not rejects and pvs_num and pvs_num[0] == pvs_num[0] and pvs_num[0] > 0 and len(set(map(str, pvs_num))) == 1:
        gap = abs(total - pvs_num[0]) / pvs_num[0] * 100
        if gap > P["positions_vs_portfolio_value_pct"]:
            flags.append({"flag": "positions-do-not-sum-to-portfolio-value", "evidence": f"shares x price over the {len(rows)} rows is {total:.2f}; the sheet's portfolio value is {pvs_num[0]:.2f} ({gap:.1f}% apart)"})
    notes = []
    if facts["prompt_says_out_of_100"] and facts["max_score"] > 100:
        notes.append(f"The rules can add up to {facts['max_score']} points (the largest points of each rule group: {facts['groups']}), but the prompt to the model says the score is out of 100.")
    if facts["volatility_is_one_day"]:
        notes.append("'Volatility' in the code is the size of one day's change divided by the price, times the square root of 252 times 100: a single day's move scaled to a year, not a measured volatility. The stop-loss width and the High volatility rule both move with it.")
    return {"verified_records": [{"index": i, "ticker": r.get("Ticker")} for i, r in enumerate(rows)], "record_count": len(rows), "duplicates": dups, "rejects": rejects, "flags": flags, "quality_notes": notes, "parameters": P}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--set", action="append")
    ap.add_argument("--verified-dir")
    ap.add_argument("--envelope")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--sample", action="store_true", help="accepted because the recipe's command line names it; sample mode is the only mode this script runs")
    a = ap.parse_args()
    repo = Path(a.repo)
    vdir = Path(a.verified_dir) if a.verified_dir else repo / f"data/verified/{SLUG}"
    env = json.loads(Path(a.envelope or repo / f"data/raw/{SLUG}/run-envelope.json").read_text(encoding="utf-8"))
    port, facts = load_port(repo), workflow_facts(repo)
    names = a.set or sorted(p.parent.name for p in vdir.glob("*/validated.json"))
    bad = 0
    for name in names:
        p = vdir / name / "validated.json"
        if not p.exists():
            print(f"{name}: validated.json is missing; run step 3 first", file=sys.stderr)
            bad += 1
            continue
        val = json.loads(p.read_text(encoding="utf-8"))
        if val.get("document") is None:
            print(f"{name:22} not checked (step 3 rejected it)")
            continue
        res = check_set(val["document"], port, facts, env["as_of"])
        rec = {"recipe": SLUG, "set": name, "input_path": f"data/verified/{SLUG}/{name}/validated.json", **res}
        bad += 1 if res["rejects"] else 0
        if not a.no_write:
            (vdir / name / "quality-checked.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            L = [f"# Quality audit: {SLUG}, set {name}", "", f"- rows: {res['record_count']}; duplicates: {res['duplicates'] or 'none'}",
                 f"- rejects: {len(res['rejects'])}" + "".join(f"\n  - quote {r['quote_index']}: {r['reason']}" for r in res["rejects"]),
                 f"- flags: {len(res['flags'])}" + "".join(f"\n  - {f['flag']}{' (' + str(f['ticker']) + ')' if 'ticker' in f else ''}: {f['evidence']}" for f in res["flags"]), "", "Notes:"] + [f"- {n}" for n in res["quality_notes"]]
            L += ["", "This audit says what it found. It never says pass: whether a flag matters is a person's judgment.", ""]
            (vdir / name / "quality-audit.md").write_text("\n".join(L), encoding="utf-8")
        print(f"{name:22} {len(res['flags'])} flag(s), {len(res['rejects'])} reject(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
