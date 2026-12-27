"""Purpose: Build the invented sample sets this recipe runs on in sample mode, and freeze their SHA-256.
Input: none (every value is written here; invented tickers, prices and notes, not market data).
Output: data/raw/<recipe>/sample/<set>/inputs.json and sample/manifest.json.
Side effects: writes those files. No network.
Idempotent: Yes; byte-identical on every run.
Recipe: recipes/portfolio-intelligence-agent-complete-with-rag.md
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

SLUG = "portfolio-intelligence-agent-complete-with-rag"
OUT = Path(__file__).resolve().parents[2] / f"data/raw/{SLUG}/sample"
LABEL = "INVENTED SAMPLE DATA. Not market data, not a real portfolio, not advice."

HOLDINGS = [("QNTA", 10, "Chips"), ("BRVL", 15, "Cloud"), ("HLDX", 8, "Tooling"), ("ORBN", 12, "Chips"), ("MSHP", 6, "Models")]
PRICES = {"QNTA": 188.4, "BRVL": 402.15, "HLDX": 331.0, "ORBN": 229.75, "MSHP": 618.2}
SHR = {t: q for t, q, _ in HOLDINGS}
SECTOR = {t: s for t, _, s in HOLDINGS}
NOTES = [
    ("pattern", "Invented note: QNTA has moved more than the other four names", "high"),
    ("risk_tolerance", "Invented note: the reader reviews any fall larger than 10 percent", "high"),
    ("concentration_risk", "Invented note: a single position above 35 percent is reviewed for concentration", "high"),
    ("user_preference", "Invented note: the reader prefers short notes about risk", "high"),
    ("observation", "Invented note: BRVL weight has drifted upward", "medium"),
    ("recovery_pattern", "Invented note: recovery from a drawdown is watched for five days", "medium"),
    ("sector_insight", "Invented note: two of five names are in one sector", "medium"),
    ("correlation", "Invented note: the five names tend to move together", "low"),
]
REPLY = "Invented recorded reply: without portfolio details, only general points can be offered."


def total(prices: dict) -> float:
    return round(sum(SHR[t] * p for t, p in prices.items()), 2)


def summaries(moves: list[float]) -> str:
    """Seven earlier days whose last total is today's total divided by (1 + last move)."""
    end = total(PRICES) / (1 + moves[-1])
    values = [end]
    for m in reversed(moves[:-1]):
        values.insert(0, values[0] / (1 + m))
    rows = ["date,total_value,daily_return,top_holding,top_holding_weight,ai_summary"]
    prev = None
    for i, v in enumerate(values):
        ret = 0.0 if prev is None else (v - prev) / prev
        rows.append(f'2026-12-{19 + i:02d},{v:.2f},{ret:.4f},BRVL,0.3800,"Invented summary."')
        prev = v
    return "\n".join(rows) + "\n"


def history() -> str:
    rows = ["date,ticker,quantity,price,value,weight,sector"]
    for i, k in enumerate((0.95, 0.96, 0.97, 0.975, 0.98, 0.99, 0.995)):
        px = {t: round(p * k, 2) for t, p in PRICES.items()}
        tv = total(px)
        for t, q, s in HOLDINGS:
            rows.append(f"2026-12-{19 + i:02d},{t},{q},{px[t]:.2f},{q * px[t]:.2f},{q * px[t] / tv:.4f},{s}")
    return "\n".join(rows) + "\n"


def knowledge(notes=NOTES) -> str:
    rows = ["id,date,category,content,relevance_score"]
    rows += [f'{i},2026-12-20,{c},"{text}",{rel}' for i, (c, text, rel) in enumerate(notes, 1)]
    return "\n".join(rows) + "\n"


def quote(p):
    return {"chart": {"result": [{"meta": {"regularMarketPrice": p}}]}}


def base() -> dict:
    return {"label": LABEL,
            "holdings": [{"ticker": t, "quantity": q, "sector": s} for t, q, s in HOLDINGS],
            "quotes": {t: quote(p) for t, p in PRICES.items()},
            "portfolio_history_csv": history(),
            "daily_summaries_csv": summaries([0.004, 0.006, -0.002, 0.005, 0.003, 0.004, 0.008]),
            "knowledge_base_csv": knowledge(),
            "model_reply": REPLY}


def make_sets() -> dict[str, tuple[str, dict]]:
    sets: dict[str, tuple[str, dict]] = {}

    def add(name: str, what: str, change=lambda d: None) -> None:
        d = base()
        change(d)
        sets[name] = (what, d)

    header_only = lambda d: d.update(daily_summaries_csv=summaries([0.0]).split("\n")[0] + "\n", portfolio_history_csv=history().split("\n")[0] + "\n")
    add("clean-first-run", "no earlier days", header_only)
    add("clean-week", "seven earlier days, a small rise today")
    add("clean-rise-day", "seven earlier days, a 4 percent rise today", lambda d: d.update(daily_summaries_csv=summaries([0.004, 0.006, -0.002, 0.005, 0.003, 0.004, 0.04])))
    add("clean-fall-day", "seven earlier days, a 5 percent fall today", lambda d: d.update(daily_summaries_csv=summaries([-0.004, -0.006, 0.002, -0.005, -0.003, -0.004, -0.05])))
    add("quality-price-fetch-fails", "one of five price fetches fails", lambda d: d["quotes"].update(BRVL={"error": "429 Too Many Requests"}))
    add("quality-price-text", "one price arrives as text", lambda d: d["quotes"].update(MSHP=quote("618.20")))
    add("quality-appended-text", "a multi-line model reply appended under the summaries file",
        lambda d: d.update(daily_summaries_csv=d["daily_summaries_csv"] + 'date,total_value,daily_return,daily_return_pct,top_holding\n2026-12-26,1.00,0.0000,0.00,BRVL,"Invented reply line one.\n\n* point two, with a comma, and more\n* point three, 40, 2"\n'))
    add("quality-concentrated", "one position above 35 percent", lambda d: d["holdings"][1].update(quantity=60))
    add("quality-empty-knowledge", "knowledge file has a header only", lambda d: d.update(knowledge_base_csv=knowledge([])))
    add("odd-all-prices-fail", "every price fetch fails", lambda d: d.update(quotes={t: {"error": "timeout"} for t in PRICES}))
    add("odd-duplicate-ticker", "the same ticker listed twice", lambda d: d["holdings"].append(copy.deepcopy(d["holdings"][0])))
    add("odd-zero-quantity", "every quantity is zero", lambda d: [h.update(quantity=0) for h in d["holdings"]])
    add("odd-holdings-not-a-list", "the holdings file is an object, not a list", lambda d: d.update(holdings={"QNTA": 10}))
    return sets


def main() -> int:
    files = {}
    for name, (what, doc) in make_sets().items():
        data = (json.dumps(doc, indent=1) + "\n").encode()
        (OUT / name).mkdir(parents=True, exist_ok=True)
        (OUT / name / "inputs.json").write_bytes(data)
        files[f"{name}/inputs.json"] = {"set": name, "kind": name.split("-")[0], "what": what, "sha256": hashlib.sha256(data).hexdigest()}
    (OUT / "manifest.json").write_text(json.dumps({"label": LABEL, "files": files}, indent=1) + "\n")
    print(f"{len(files)} sample sets written")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
