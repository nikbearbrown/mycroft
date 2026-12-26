"""Purpose: Step 5 of the recipe: run the workflow's ten code nodes as a Python port, following the export's own connections, and
record for every loaded input whether it reaches the email or the model request.
Input: data/raw/<recipe>/ingest/<set>/ingested.json; the workflow JSON (model request body and email badge).
Output: data/verified/<recipe>/<set>/run-output.json; logs/<recipe>-run-approved-tools-<date>.json.
Side effects: writes those files unless --no-write. No network, no model call, no email, no file append. Nothing is approved.
Idempotent: Yes (today's date and Date.now() are pinned to the envelope's as_of).
Errors: a node that throws in the original stops that set, and the message is recorded. Exit 1 if nothing was ingested.
Assumption about n8n (not run here): a file-read node keeps the incoming JSON and adds the file; a code node passes on only what
it returns. parity-check.py compares each port with the original JavaScript; it does not test this assumption.
Recipe: recipes/portfolio-intelligence-agent-complete-with-rag.md
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import re
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

SLUG = "portfolio-intelligence-agent-complete-with-rag"
REPO = Path(__file__).resolve().parents[2]
NAN = float("nan")
JS_SPACE = " \t\n\r\x0b\x0c\u00a0\ufeff\u2028\u2029"


class NodeError(Exception):
    pass


def trim(s: str) -> str:
    return s.strip(JS_SPACE)


def parse_float(v) -> float:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    m = re.match(r"[+-]?(Infinity|(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?)", trim(str(v)))
    return float(m.group(0).replace("Infinity", "inf")) if m else NAN


def fixed(x: float, n: int) -> str:
    """Number.prototype.toFixed: rounds the exact binary value, ties away from zero."""
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    if x == 0:
        x = 0.0
    return format(Decimal(x).quantize(Decimal(1).scaleb(-n), rounding=ROUND_HALF_UP), "f")


def num(x) -> float:
    """Number(value) for the values these files can hold."""
    if x is None:
        return NAN
    if isinstance(x, (int, float)):
        return float(x)
    try:
        return float(trim(str(x)) or 0)
    except ValueError:
        return NAN


def lines_of(text: str) -> list[str]:
    return [ln for ln in trim(text).split("\n") if trim(ln)]


# ---- the ten code nodes, one function each -------------------------------------------------------------------------

def parse_json_holdings(holdings):
    if isinstance(holdings, list) and holdings and isinstance(holdings[0], list):
        holdings = holdings[0]
    if not isinstance(holdings, list):
        raise NodeError("Holdings must be an array")
    return holdings


def fetch_prices(holdings, quotes, today):
    if not holdings:
        raise NodeError("No holdings found")
    out = []
    for h in holdings:
        try:
            price = quotes[h["ticker"]]["chart"]["result"][0]["meta"]["regularMarketPrice"]
        except (KeyError, IndexError, TypeError):
            continue
        if not isinstance(price, (int, float)) or isinstance(price, bool):  # price.toFixed is not a function: caught, dropped
            continue
        value = num(h.get("quantity")) * price
        out.append({"date": today, "ticker": h["ticker"], "quantity": h.get("quantity"), "sector": h.get("sector"),
                    "price": float(fixed(price, 2)), "value": float(fixed(value, 2))})
    return out


def calculate_metrics(holdings):
    if not holdings:
        raise NodeError("No holdings data")  # in n8n a node with no input items does not run at all
    total = 0.0
    for h in holdings:
        total += parse_float(h["value"])
    enriched = [{**h, "weight": float(fixed(h["value"] / total, 4)) if total else NAN} for h in holdings]
    top = sorted(enriched, key=lambda h: -h["value"])[0]
    sectors: dict = {}
    for h in enriched:
        key = str(h["sector"])
        if not sectors.get(key) or math.isnan(sectors[key]):
            sectors[key] = 0
        sectors[key] += h["weight"]
    return {"date": holdings[0]["date"], "total_value": float(fixed(total, 2)), "holdings": enriched, "top_holding": top["ticker"],
            "top_holding_weight": top["weight"], "sector_weights": sectors}


def parse_history(text):
    lines = lines_of(text or "")
    if len(lines) <= 1:
        return {"history": []}
    header = lines[0].split(",")
    rows = []
    for ln in lines[1:]:
        values = ln.split(",")
        rows.append({k: values[j] for j, k in enumerate(header) if j < len(values)})
    return {"history": rows}


def build_analysis(today_data, binary_text):
    value = parse_float(today_data["total_value"])
    history = []
    if binary_text is not None:
        lines = lines_of(binary_text)
        if len(lines) > 1:
            header = lines[0].split(",")
            history = [dict(zip(header, ln.split(","))) for ln in lines[1:]]
    a = {"days_tracked": 0, "first_value": None, "total_return_pct": "0.00", "avg_daily_value": 0, "max_value": value, "min_value": value,
         "volatility": "0.00", "holdings_comparison": []}
    if history:
        a["days_tracked"] = len({h.get("date") for h in history})
        totals: dict = {}
        for h in history:
            v = parse_float(h.get("value"))
            totals[h.get("date")] = totals.get(h.get("date"), 0) + (0 if math.isnan(v) else v)
        values = [v for v in totals.values() if v > 0]
        if values:
            a["first_value"] = values[0]
            a["avg_daily_value"] = sum(values) / len(values)
            a["max_value"] = max(values + [value])
            a["min_value"] = min(values + [value])
            a["total_return_pct"] = fixed((value - values[0]) / values[0] * 100, 2)
            mean = a["avg_daily_value"]
            a["volatility"] = fixed(math.sqrt(sum((v - mean) ** 2 for v in values) / len(values)), 2)
        for h in today_data.get("holdings") or []:
            prices = [p for p in (parse_float(r.get("price")) for r in history if r.get("ticker") == h["ticker"]) if not math.isnan(p)]
            if prices:
                avg = sum(prices) / len(prices)
                a["holdings_comparison"].append({"ticker": h["ticker"], "current_price": h["price"], "avg_historical_price": fixed(avg, 2),
                                                 "price_change_pct": fixed((h["price"] - avg) / avg * 100, 2)})
    return {**today_data, "historical_analysis": a}


def summaries_of(text):
    """The reading both return nodes share: every line after the first with three or more comma parts is a day."""
    rows, patterns, yesterday = [], [], None
    if text is None:
        return rows, patterns, yesterday
    lines = lines_of(text)
    if len(lines) > 1:
        for ln in lines[1:]:
            p = ln.split(",")
            if len(p) >= 3:
                rows.append({"date": p[0], "total_value": parse_float(p[1]), "daily_return": parse_float(p[2])})
        if rows:
            yesterday = rows[-1]["total_value"]
        gains = losses = 0
        for r in reversed(rows[-7:]):
            if r["daily_return"] > 0:
                gains += 1
                if losses > 0:
                    break
            elif r["daily_return"] < 0:
                losses += 1
                if gains > 0:
                    break
        if gains >= 3:
            patterns.append(f"Portfolio gained for {gains} consecutive days")
        if losses >= 3:
            patterns.append(f"Portfolio declined for {losses} consecutive days")
    return rows, patterns, yesterday


def daily_return(today_value, yesterday):
    if yesterday is not None and yesterday > 0:  # NaN > 0 is False, as in the original
        r = (today_value - yesterday) / yesterday
        return r, r * 100
    return 0.0, 0.0


def kb_csv(learnings, today, now_ms):
    if not learnings:
        return ""
    rows = []
    for i, (category, content, relevance) in enumerate(learnings):
        clean = content.replace('"', '""')
        rows.append(f'{now_ms + i},{today},{category},"{clean}",{relevance}')
    return "\n".join(rows) + "\n"


def concentration_note(data, suffix=""):
    w = parse_float(data["top_holding_weight"])
    return [("observation", f"{data['top_holding']} concentration at {fixed(w * 100, 1)}%{suffix}", "high")] if w > 0.35 else []


def parse_summaries(today_data, binary_text, now_ms):
    value = parse_float(today_data["total_value"])
    rows, patterns, yesterday = summaries_of(binary_text)
    r, pct = daily_return(value, yesterday)
    learn = []
    ha = today_data.get("historical_analysis")
    if ha and ha["days_tracked"] > 0:
        learn.append(("historical_performance", f"Portfolio tracked {ha['days_tracked']} days with {ha['total_return_pct']}% return", "high"))
    learn += [("pattern", p, "medium") for p in patterns]
    if abs(pct) > 2:
        learn.append(("observation", f"Significant {'gain' if pct > 0 else 'decline'} of {fixed(abs(pct), 2)}% observed", "medium"))
    learn += concentration_note(today_data)
    return {**today_data, "daily_return": fixed(r, 4), "daily_return_pct": fixed(pct, 2), "yesterday_value": yesterday, "summary_count": len(rows),
            "recent_patterns": patterns, "kb_update_csv": kb_csv(learn, today_data["date"], now_ms), "kb_updates_count": len(learn)}


def calculate_daily_return(metrics, binary_text, now_ms):
    value = parse_float(metrics["total_value"])
    rows, patterns, yesterday = summaries_of(binary_text)
    r, pct = daily_return(value, yesterday)
    learn = [("pattern", p, "medium") for p in patterns]
    if abs(pct) > 2:
        learn.append(("observation", f"Significant {'gain' if pct > 0 else 'decline'} of {fixed(abs(pct), 2)}% observed on {metrics['date']}", "medium"))
    learn += concentration_note(metrics, ", approaching rebalancing threshold")
    return {"date": metrics["date"], "total_value": fixed(value, 2), "daily_return": fixed(r, 4), "daily_return_pct": fixed(pct, 2),
            "top_holding": metrics["top_holding"], "top_holding_weight": metrics["top_holding_weight"], "sector_weights": metrics["sector_weights"],
            "holdings": metrics["holdings"], "yesterday_value": yesterday, "summary_count": len(rows), "recent_patterns": patterns,
            "kb_update_csv": kb_csv(learn, metrics["date"], now_ms), "kb_updates_count": len(learn)}


def parse_knowledge(text):
    lines = lines_of(text or "")
    if len(lines) <= 1:
        return {"knowledge": []}
    header = lines[0].split(",")
    data = []
    for ln in lines[1:]:
        values, current, quoted = [], "", False
        for ch in ln:
            if ch == '"':
                quoted = not quoted
            elif ch == "," and not quoted:
                values.append(re.sub(r'^"|"$', "", current))
                current = ""
            else:
                current += ch
        values.append(re.sub(r'^"|"$', "", current))
        data.append({k: values[j] for j, k in enumerate(header) if j < len(values)})
    return {"knowledge": data}


def retrieve_context(knowledge, portfolio):
    if not knowledge:
        return {**portfolio, "rag_context": "", "context_count": 0, "context_categories": "", "context_used": False}
    current = parse_float(portfolio["daily_return"])
    weight = parse_float(portfolio["top_holding_weight"])
    top = str(portfolio["top_holding"]).lower()
    scored = []
    for k in knowledge:
        score = {"high": 3, "medium": 2}.get(k.get("relevance_score"), 1)
        content = (k.get("content") or "").lower()
        score += 5 if abs(current) > 0.02 and "pattern" in content else 0
        score += 5 if weight > 0.35 and "concentration" in content else 0
        score += 3 if top in content else 0
        score += 4 if current < 0 and ("recovery" in content or "drawdown" in content) else 0
        score += 2 if k.get("category") == "user_preference" else 0
        scored.append({**k, "rag_score": score})
    best = sorted(scored, key=lambda k: -k["rag_score"])[:7]
    cats = list(dict.fromkeys(str(k.get("category", "")) for k in best))
    return {**portfolio, "rag_context": "\n".join(f"{i}. [{k.get('category', 'undefined')}] {k.get('content', 'undefined')}" for i, k in enumerate(best, 1)),
            "context_count": len(best), "context_categories": ",".join(cats), "context_used": len(best) > 0}


def extract_summary(reply, portfolio):
    keep = ("date", "total_value", "daily_return", "daily_return_pct", "top_holding", "top_holding_weight", "holdings", "sector_weights")
    return {**{k: portfolio[k] for k in keep}, "ai_summary": trim(reply.replace("\n", " ").replace('"', '""')), "ai_summary_raw": reply,
            "rag_context_count": portfolio.get("context_count") or 0, "rag_used": portfolio.get("context_used") or False}


# ---- the wiring ----------------------------------------------------------------------------------------------------

EMAIL_FIELDS = ("date", "total_value", "daily_return", "daily_return_pct", "top_holding", "top_holding_weight", "rag_used", "rag_context_count", "ai_summary_raw")


def now_ms_of(as_of: str) -> int:
    return int(datetime.fromisoformat(as_of.replace("Z", "+00:00")).timestamp() * 1000)


def request_body(wf: dict) -> str:
    return next(n for n in wf["nodes"] if n["type"].endswith("httpRequest"))["parameters"]["jsonBody"]


def run(doc: dict, as_of: str, body: str) -> dict:
    """Run one input document. `trace` keeps what each node returned."""
    today, now_ms, trace = as_of[:10], now_ms_of(as_of), {}
    try:
        holdings = trace["Parse JSON Holdings"] = parse_json_holdings(doc.get("holdings"))
        prices = trace["Fetch & Extract Stock Prices"] = fetch_prices(holdings, doc.get("quotes") or {}, today)
        metrics = trace["Calculate Portfolio Metrics"] = calculate_metrics(prices)
        trace["Parse Portfolio History Data"] = parse_history(doc.get("portfolio_history_csv"))
        # Wire: Parse Portfolio History Data -> Build Portfolio Analysis. A code node hands on JSON only, so there is no file here.
        analysis = trace["Build Portfolio Analysis"] = build_analysis(metrics, None)
        # Wire: Build Portfolio Analysis -> Read Previous Summaries (keeps the JSON, adds the file) -> Parse Summaries CSV.
        trace["Parse Summaries CSV"] = parse_summaries(analysis, doc.get("daily_summaries_csv"), now_ms)
        # Wire: Parse Summaries CSV -> Calculate Daily Return. JSON only again: no file, and the node recomputes from Metrics.
        day = trace["Calculate Daily Return"] = calculate_daily_return(metrics, None, now_ms)
        trace["Parse Knowledge Base CSV"] = parse_knowledge(doc.get("knowledge_base_csv"))
        rag = trace["RAG-Retrieve Context"] = retrieve_context(trace["Parse Knowledge Base CSV"]["knowledge"], day)
        # Wire: RAG-Retrieve Context -> Generate AI Summary (request body from the export) -> Extract AI Summary.
        final = trace["Extract AI Summary"] = extract_summary(doc.get("model_reply", ""), day)
    except (NodeError, KeyError, TypeError) as e:
        return {"stopped": str(e), "trace": trace}
    return {"stopped": None, "trace": trace, "model_request": body, "email": {k: final[k] for k in EMAIL_FIELDS}, "context_retrieved": rag["context_count"]}


def scale_column(text: str, col: int) -> str:
    out = []
    for i, ln in enumerate(str(text).split("\n")):
        p = ln.split(",")
        if i and len(p) > col and not math.isnan(parse_float(p[col])):
            p[col] = f"{parse_float(p[col]) * 1.25:.2f}"
        out.append(",".join(p))
    return "\n".join(out)


def reach(doc: dict, as_of: str, body: str) -> list[dict]:
    """Change one input at a time and see whether the email or the model request changes."""
    base = run(doc, as_of, body)

    def quotes(d):
        for q in d["quotes"].values():
            try:
                q["chart"]["result"][0]["meta"]["regularMarketPrice"] *= 1.25
            except (KeyError, TypeError):
                pass

    changes = {
        "quotes": quotes,
        "portfolio_history_csv": lambda d: d.update(portfolio_history_csv=scale_column(d["portfolio_history_csv"], 4)),
        "daily_summaries_csv": lambda d: d.update(daily_summaries_csv=scale_column(d["daily_summaries_csv"], 1)),
        "knowledge_base_csv": lambda d: d.update(knowledge_base_csv=d["knowledge_base_csv"].rstrip("\n").split("\n")[0] + "\n"),
    }
    rows = []
    for name, change in changes.items():
        d = copy.deepcopy(doc)
        change(d)
        other = run(d, as_of, body)
        loaded = d != doc
        rows.append({"input": name, "changed_for_this_test": loaded,
                     "email_changes": (base.get("email") != other.get("email")) if loaded else None,
                     "model_request_changes": (base.get("model_request") != other.get("model_request")) if loaded else None})
    return rows


def clean(x):
    """NaN and Infinity become null, as JSON.stringify does."""
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, list):
        return [clean(v) for v in x]
    return x


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--sample", action="store_true")
    a = ap.parse_args()
    repo = Path(a.repo)
    raw = repo / f"data/raw/{SLUG}"
    as_of = json.loads((raw / "run-envelope.json").read_text())["as_of"]
    text = (repo / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8")
    wf = json.loads((repo / re.search(r"`(data/mycroft-main/[^`]+\.json)`", text).group(1)).read_text(encoding="utf-8"))
    body = request_body(wf)
    files = sorted((raw / "ingest").glob("*/ingested.json"))
    done = []
    for f in files:
        ing = json.loads(f.read_text())
        doc = ing["document"]
        res = run(doc, as_of, body)
        trace = res.pop("trace")
        computed = trace.get("Parse Summaries CSV", {})
        out = {"recipe": SLUG, "set": ing["set"], **res,
               "computed_then_not_used": {k: computed.get(k) for k in ("daily_return_pct", "yesterday_value", "summary_count", "kb_updates_count")},
               "history_rows_loaded": len(trace.get("Parse Portfolio History Data", {}).get("history", [])),
               "history_days_in_analysis": trace.get("Build Portfolio Analysis", {}).get("historical_analysis", {}).get("days_tracked"),
               "input_reach": reach(doc, as_of, body) if not res["stopped"] else []}
        done.append(ing["set"])
        if not a.no_write:
            d = repo / f"data/verified/{SLUG}/{ing['set']}"
            d.mkdir(parents=True, exist_ok=True)
            (d / "run-output.json").write_text(json.dumps(clean(out), indent=1) + "\n")
    log = {"tool_name": "python port of the workflow's code nodes", "input_path": f"data/raw/{SLUG}/ingest/", "output_path": f"data/verified/{SLUG}/",
           "action_taken": f"calculated {len(done)} sample sets", "approval_id": None, "no_write_mode": True,
           "declined_handoffs": [{"node": n, "executed": False, "live_call_performed": False} for n in
                                 ("Fetch & Extract Stock Prices (live quote call)", "Generate AI Summary (Groq)", "Send a message", "Append Portfolio History1", "Append Daily Summary")]}
    if not a.no_write:
        (repo / "logs" / f"{SLUG}-run-approved-tools-{as_of[:10]}.json").write_text(json.dumps(log, indent=1) + "\n")
    print(f"{len(done)} set(s) run")
    return 0 if done else 1


if __name__ == "__main__":
    raise SystemExit(main())
