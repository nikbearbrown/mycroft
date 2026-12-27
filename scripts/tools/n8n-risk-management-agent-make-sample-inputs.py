"""Purpose: build the frozen sample sets that stand in for the three live inputs of recipes/n8n-risk-management-agent.md in sample
mode: the portfolio rows the workflow reads from a Google Sheet, the quote response its Fetch Live Prices node gets for each row, and
a recorded model reply for the Format Report node. Twelve sets: five derived from this repository's own invented data (the
Portfolio Dashboard's frozen summaries for shares and cost, the Portfolio Price Fetcher's frozen quote files for price and previous
close), seven invented odd hands, each the clean set changed in one way, chosen from what the workflow's own code does.
Input: data/raw/portfolio-dashboard/sample/<set>/portfolio-summary.json (shares, buy price, the summary total) and
       data/raw/portfolio-price-fetcher/sample/<set>/<TICKER>.json (price, previous close), both read-only.
Output: data/raw/n8n-risk-management-agent/sample/<set>/inputs.json for each set, and sample/manifest.json with each file's
        SHA-256, its kind (derived or invented), where it came from and what it exercises.
Side effects: writes those files (unless --no-write). No network, no credentials. Every file is labelled invented: not market data,
        not a real portfolio.
Idempotent: Yes; byte-identical output on every run.
Errors: exit 2 if a source file this repository should hold is missing.
Recipe: recipes/n8n-risk-management-agent.md
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

SLUG = "n8n-risk-management-agent"
REPO = Path(__file__).resolve().parents[2]
NOTE = "Invented inputs for a Mycroft sample run. Not market data, not a real portfolio."
REPLY = ("Risk is moderate. The position is sized above the 5% limit and has gained, so the action stays on the trim side. "
         "Watch the next day's change against the stop-loss.")
DERIVED = ("clean", "quality-duplicate", "quality-far", "quality-missing", "quality-move")


def quote(symbol: str, price: float, prev: float) -> dict:
    ch = round(price - prev, 4)
    pct = f"{(ch / prev * 100 if prev else 0):.4f}%"
    return {"Global Quote": {"01. symbol": symbol, "02. open": f"{prev:.4f}", "03. high": f"{max(price, prev):.4f}", "04. low": f"{min(price, prev):.4f}",
                             "05. price": f"{price:.4f}", "06. volume": "1000000", "07. latest trading day": "2026-10-09", "08. previous close": f"{prev:.4f}",
                             "09. change": f"{ch:.4f}", "10. change percent": pct}}


def derived_set(name: str) -> dict:
    dash = json.loads((REPO / f"data/raw/portfolio-dashboard/sample/{name}/portfolio-summary.json").read_text(encoding="utf-8"))
    total = dash["summary"]["totalCurrentValue"]
    rows, quotes = [], []
    for s in dash["stocks"]:
        t = s["ticker"]
        fq = json.loads((REPO / f"data/raw/portfolio-price-fetcher/sample/{name}/{t}.json").read_text(encoding="utf-8"))
        meta = fq["chart"]["result"][0]["meta"]
        price = meta.get("regularMarketPrice") or meta.get("previousClose")
        prev = meta.get("previousClose") or price
        rows.append({"Ticker": t, "Shares": str(s["shares"]), "Avg_Cost": f"{s['buyPrice']:.2f}", "Portfolio_Value": total})
        quotes.append(quote(t, float(price), float(prev)))
    return {"_fixture_note": NOTE, "portfolio_rows": rows, "quotes": quotes, "recorded_model_reply": {"choices": [{"message": {"content": REPLY}}]}}


def odd(base: dict, key: str) -> tuple[dict, str]:
    d = copy.deepcopy(base)
    if key == "odd-rate-limited":
        d["quotes"][1] = {"Note": "Thank you for using Alpha Vantage! Our standard API call frequency is 25 requests per day."}
        return d, "one quote is the API's rate-limit message: no Global Quote key, so the node finds no symbol and throws"
    if key == "odd-empty-quote":
        d["quotes"][2] = {"Global Quote": {}}
        return d, "one quote is an empty Global Quote object (what the API returns for an unknown symbol): the node throws"
    if key == "odd-price-text":
        d["quotes"][0]["Global Quote"]["05. price"] = "N/A"
        return d, "one price is the text N/A: parseFloat gives NaN and every figure for that ticker is NaN"
    if key == "odd-zero-portfolio":
        for r in d["portfolio_rows"]:
            r["Portfolio_Value"] = "0"
        return d, "the sheet's Portfolio_Value is 0: every position is an infinite share of the portfolio"
    if key == "odd-zero-cost":
        d["portfolio_rows"][4]["Avg_Cost"] = "0"
        return d, "one Avg_Cost is 0: the unrealized percent divides by zero and the stop-loss price becomes 0"
    if key == "odd-unknown-ticker":
        d["quotes"][3]["Global Quote"]["01. symbol"] = "ZZZZ"
        return d, "a quote names a symbol that is not in the sheet: the node throws 'No portfolio match'"
    if key == "odd-duplicate-rows":
        d["portfolio_rows"].append({"Ticker": "NVDA", "Shares": "5", "Avg_Cost": "300.00", "Portfolio_Value": d["portfolio_rows"][0]["Portfolio_Value"]})
        d["quotes"].append(copy.deepcopy(d["quotes"][0]))
        return d, "the sheet lists NVDA twice with different shares and cost: both quotes join to the first row"
    raise KeyError(key)


ODD = ("odd-rate-limited", "odd-empty-quote", "odd-price-text", "odd-zero-portfolio", "odd-zero-cost", "odd-unknown-ticker", "odd-duplicate-rows")
EXERCISES = {
    "clean": "what the sheet, the quote API and the model would hand the workflow for the dashboard's clean set",
    "quality-duplicate": "the same ticker twice in the sheet, from the dashboard's quality-duplicate set",
    "quality-far": "a price far from its previous close, from the dashboard's quality-far set",
    "quality-missing": "one holding missing from the sheet, from the dashboard's quality-missing set",
    "quality-move": "a large one-day move, from the dashboard's quality-move set",
}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out-dir", default=str(REPO / f"data/raw/{SLUG}/sample"))
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    out = Path(args.out_dir)
    try:
        sets = {n: (derived_set(n), "derived", "the dashboard's and the fetcher's frozen files for set " + n, EXERCISES[n]) for n in DERIVED}
    except FileNotFoundError as e:
        sys.exit(f"missing source file: {e}")
    clean = sets["clean"][0]
    for k in ODD:
        d, why = odd(clean, k)
        sets[k] = (d, "invented", "the derived clean set, changed in one way", why)
    manifest = {"recipe": SLUG, "note": NOTE, "files": {}}
    for name, (doc, kind, src, why) in sets.items():
        text = json.dumps(doc, indent=1, ensure_ascii=False) + "\n"
        manifest["files"][f"{name}/inputs.json"] = {"sha256": hashlib.sha256(text.encode()).hexdigest(), "set": name, "kind": kind, "from": src, "exercises": why}
        if not args.no_write:
            (out / name).mkdir(parents=True, exist_ok=True)
            (out / name / "inputs.json").write_text(text, encoding="utf-8")
    if not args.no_write:
        (out / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(sets)} sets ({sum(1 for v in sets.values() if v[1] == 'derived')} derived, {sum(1 for v in sets.values() if v[1] == 'invented')} invented)")


if __name__ == "__main__":
    main()
