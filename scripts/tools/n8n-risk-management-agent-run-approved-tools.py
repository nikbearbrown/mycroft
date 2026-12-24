"""Purpose: Step 5 of recipes/n8n-risk-management-agent.md: run the workflow's three code nodes, Calculate Advanced Risk, Prepare
for LLM and Format Report, as a faithful Python port over the accepted sample sets, and record the five nodes that touch the
outside world (the sheet read, the quote fetch, the model call, the sheet append and the manual trigger) as declined handoffs.
Input: data/verified/n8n-risk-management-agent/<set>/quality-checked.json (step 4, which names the validated inputs it checked),
       that set's validated.json (step 3's promoted document) and the run envelope.
Output: data/verified/n8n-risk-management-agent/<set>/risk-output.json: per quote, what the three nodes return (the risk record,
        the model-ready summary, the report row), or, if the original would stop, the node, the item and its message; and
        logs/n8n-risk-management-agent-run-approved-tools-<date>.json with tool_name, input_path, output_path, action_taken,
        approval_id, no_write_mode (the recipe's step-5 fields) plus the declined handoffs. None of those is executed.
Faithful to the original where JavaScript and Python differ (scripts/tools/n8n-risk-management-agent-parity-check.py runs the
        original code in Node on every set and on generated positions and compares):
        - parseFloat reads a leading number from text and gives NaN otherwise ("N/A" is NaN, "12abc" is 12, a missing field is NaN);
        - division by zero gives Infinity or NaN, not an error, and every comparison with NaN is false;
        - toFixed(2) rounds the exact binary value half up and writes NaN and Infinity as text;
        - the row join is strict equality on Ticker, so a quote with no symbol matches a row with no Ticker;
        - an exception in the node stops the whole node, so one bad quote means no output for any of that set's quotes.
        The model call is declined, so the Format Report node takes its own fallback and writes ai_analysis "Analysis pending".
Side effects: writes those files unless --no-write. No network, no model call, no credential read, no sheet access.
Idempotent: Yes; byte-identical output for the same inputs and envelope (timestamps are the envelope's as_of).
Errors: exit 1 if quality-checked.json or validated.json is missing, if step 3 rejected the set, if step 4 rejected anything in
        it (the original would stop on it), or if the original stops on it at run time; nothing is written for a set it stops on
        except its stop record. Exit 2 is argparse.
Recipe: recipes/n8n-risk-management-agent.md
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

SLUG = "n8n-risk-management-agent"
REPO = Path(__file__).resolve().parents[2]
DECLINED = (
    ("Manual Trigger", "trigger", "starts a run by hand; the run envelope stands in for the click"),
    ("Get Portfolio from Sheets", "googleSheets read", "a read of a Google Sheet (placeholder id YOUR_GOOGLE_SHEET_ID); sample mode reads the frozen portfolio rows instead"),
    ("Fetch Live Prices", "httpRequest", "a live call to Alpha Vantage (placeholder key YOUR_ALPHA_VANTAGE_KEY); sample mode reads frozen quote responses instead"),
    ("Call Groq API", "httpRequest", "a model call to api.groq.com (placeholder key YOUR_GROQ_API_KEY); declined, so Format Report uses its own fallback"),
    ("Log to Sheets", "googleSheets append", "an external write to a Google Sheet; declined (no_write)"),
)


class Undefined:
    """JavaScript's undefined, distinct from null (None)."""
    def __repr__(self) -> str:
        return "undefined"


UNDEF = Undefined()


class NodeError(Exception):
    """what the original node throws; the message is the original's"""


def prop(obj: Any, key: str) -> Any:
    return obj.get(key, UNDEF) if isinstance(obj, dict) else UNDEF


def truthy(v: Any) -> bool:
    if v is UNDEF or v is None or v is False:
        return False
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return not (v == 0 or v != v)
    if isinstance(v, str):
        return v != ""
    return True


def num_to_str(x: float) -> str:
    """JavaScript Number.prototype.toString for a double."""
    if x != x:
        return "NaN"
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    if x == 0:
        return "0"
    sign = "-" if x < 0 else ""
    d = Decimal(repr(abs(float(x)))).normalize()
    t = d.as_tuple()
    s = "".join(map(str, t.digits)).rstrip("0") or "0"
    n = len(t.digits) + t.exponent                       # value = 0.s x 10^n
    k = len(s)
    if k <= n <= 21:
        body = s + "0" * (n - k)
    elif 0 < n <= 21:
        body = s[:n] + "." + s[n:]
    elif -6 < n <= 0:
        body = "0." + "0" * (-n) + s
    else:
        e = n - 1
        body = (s[0] + ("." + s[1:] if k > 1 else "")) + "e" + ("+" if e >= 0 else "-") + str(abs(e))
    return sign + body


def js_str(v: Any) -> str:
    if v is UNDEF:
        return "undefined"
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, (int, float)):
        return num_to_str(float(v))
    if isinstance(v, str):
        return v
    return json.dumps(v)                                  # arrays and objects are not used by the three nodes


_NUM = re.compile(r"^[+-]?(Infinity|(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?)")


def parse_float(v: Any) -> float:
    m = _NUM.match(js_str(v).lstrip(" \t\n\r\v\f\u00a0\ufeff\u2028\u2029"))
    if not m:
        return float("nan")
    t = m.group(0)
    return float(t.replace("Infinity", "inf"))


def div(a: float, b: float) -> float:
    if b == 0:
        if a == 0 or a != a:
            return float("nan")
        neg = (a < 0) != (math.copysign(1.0, b) < 0)
        return float("-inf") if neg else float("inf")
    try:
        return a / b
    except OverflowError:
        return float("inf") if (a < 0) == (b < 0) else float("-inf")


def to_fixed(x: float, digits: int = 2) -> str:
    if x != x:
        return "NaN"
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    if abs(x) >= 1e21:
        return num_to_str(x)
    if x == 0:
        return "0." + "0" * digits if digits else "0"
    q = Decimal(1).scaleb(-digits)
    return str(Decimal(x).quantize(q, rounding=ROUND_HALF_UP))


def strict_eq(a: Any, b: Any) -> bool:
    if a is UNDEF or b is UNDEF:
        return a is b
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b
    return type(a) is type(b) and a == b


def calculate_advanced_risk(resp: Any, portfolio_items: list[dict[str, Any]], now_iso: str) -> dict[str, Any]:
    """the node 'Calculate Advanced Risk', line for line"""
    gq = prop(resp, "Global Quote")
    ticker = UNDEF if (gq is UNDEF or gq is None) else prop(gq, "01. symbol")
    item = next((it for it in portfolio_items if strict_eq(prop(it, "Ticker"), ticker)), None)
    if item is None:
        raise NodeError(f"No portfolio match for {js_str(ticker)}")
    shares = parse_float(prop(item, "Shares"))
    avg_cost = parse_float(prop(item, "Avg_Cost"))
    portfolio_value = parse_float(prop(item, "Portfolio_Value"))
    price_data = gq if truthy(gq) else {}
    current_price = parse_float(prop(price_data, "05. price"))

    position_value = shares * current_price
    position_percent = div(position_value, portfolio_value) * 100
    unrealized_pl = (current_price - avg_cost) * shares
    unrealized_pl_percent = div(current_price - avg_cost, avg_cost) * 100
    ch = prop(price_data, "09. change")
    daily_change = parse_float(ch if truthy(ch) else 0)
    volatility = abs(div(daily_change, current_price)) * math.sqrt(252) * 100

    max_position_percent = 5
    base_stop_loss = 8
    vol_adj_stop = base_stop_loss * (1 + volatility / 100)
    stop_loss_price = avg_cost * (1 - vol_adj_stop / 100)
    trailing_stop_price = current_price * 0.92

    risk_score = 0
    factors: list[str] = []
    if position_percent > max_position_percent * 1.5:
        risk_score += 40
        factors.append("Position severely oversized")
    elif position_percent > max_position_percent:
        risk_score += 20
        factors.append("Position oversized")
    if current_price < stop_loss_price:
        risk_score += 50
        factors.append("Below stop loss")
    elif current_price < stop_loss_price * 1.05:
        risk_score += 25
        factors.append("Near stop loss")
    if unrealized_pl_percent < -15:
        risk_score += 30
        factors.append("Significant loss")
    elif unrealized_pl_percent < -8:
        risk_score += 15
        factors.append("Moderate loss")
    if unrealized_pl_percent > 100:
        risk_score += 10
        factors.append("Consider profit taking")
    elif unrealized_pl_percent > 50:
        risk_score += 5
        factors.append("Strong gains - monitor closely")
    if volatility > 50:
        risk_score += 20
        factors.append("High volatility")

    action, urgency = "HOLD", "LOW"
    if current_price < stop_loss_price:
        action, urgency = "SELL", "HIGH"
    elif position_percent > max_position_percent * 2:
        action, urgency = "TRIM 50%", "MEDIUM"
    elif position_percent > max_position_percent * 1.5:
        action, urgency = "TRIM 25%", "MEDIUM"
    elif unrealized_pl_percent > 100:
        action, urgency = "TRIM 25% - Take profits", "LOW"
    elif unrealized_pl_percent < -15:
        action, urgency = "EVALUATE - Consider exit", "HIGH"

    return {
        "ticker": ticker, "timestamp": now_iso,
        "metrics": {"shares": shares, "avg_cost": to_fixed(avg_cost), "current_price": to_fixed(current_price), "position_value": to_fixed(position_value),
                    "position_percent": to_fixed(position_percent), "portfolio_value": portfolio_value},
        "performance": {"unrealized_pl": to_fixed(unrealized_pl), "unrealized_pl_percent": to_fixed(unrealized_pl_percent), "daily_change": daily_change, "volatility": to_fixed(volatility)},
        "risk": {"risk_score": risk_score, "risk_factors": factors, "stop_loss_price": to_fixed(stop_loss_price), "trailing_stop_price": to_fixed(trailing_stop_price), "max_position_percent": max_position_percent},
        "recommendation": {"action": action, "urgency": urgency, "rationale": "; ".join(factors)},
    }


def prepare_for_llm(risk: dict[str, Any]) -> dict[str, Any]:
    """the node 'Prepare for LLM'"""
    return {"original_data": risk, "risk_summary": {
        "ticker": risk["ticker"], "risk_score": risk["risk"]["risk_score"], "current_price": risk["metrics"]["current_price"],
        "unrealized_pl_percent": risk["performance"]["unrealized_pl_percent"], "volatility": risk["performance"]["volatility"],
        "risk_factors": ", ".join(risk["risk"]["risk_factors"]), "recommended_action": risk["recommendation"]["action"], "urgency": risk["recommendation"]["urgency"]}}


def format_report(llm_response: Any, prep: dict[str, Any], now_iso: str) -> dict[str, Any]:
    """the node 'Format Report'; llm_response is the model's reply object, or None when the model call was declined"""
    choices = prop(llm_response, "choices")
    first = choices[0] if isinstance(choices, list) and choices else UNDEF
    content = prop(prop(first, "message"), "content")
    analysis = content if truthy(content) else "Analysis pending"
    if not prep or "original_data" not in prep:
        raise NodeError("Cannot find original risk data from previous nodes")
    o = prep["original_data"]
    score = o["risk"]["risk_score"]
    level = "CRITICAL" if score >= 70 else "WARNING" if score >= 40 else "MONITOR" if score >= 20 else "INFO"
    return {"timestamp": now_iso, "ticker": o["ticker"], "risk_score": score, "alert_level": level, "current_price": o["metrics"]["current_price"],
            "position_value": o["metrics"]["position_value"], "unrealized_pl": o["performance"]["unrealized_pl"], "risk_factors": ", ".join(o["risk"]["risk_factors"]) or "None",
            "action": o["recommendation"]["action"], "urgency": o["recommendation"]["urgency"], "position_percent": o["metrics"]["position_percent"],
            "stop_loss_price": o["risk"]["stop_loss_price"], "volatility": o["performance"]["volatility"], "ai_analysis": analysis}


def run_set(doc: dict[str, Any], now_iso: str, reply: Any = None) -> dict[str, Any]:
    """one run of the three nodes over a set's rows and quotes, as n8n runs them: each node over all items, the first throw stops the run"""
    rows, quotes = doc["portfolio_rows"], doc["quotes"]
    risks: list[dict[str, Any]] = []
    for i, q in enumerate(quotes):
        try:
            risks.append(calculate_advanced_risk(q, rows, now_iso))
        except NodeError as e:
            return {"stopped": True, "node": "Calculate Advanced Risk", "item_index": i, "message": str(e), "items": []}
    preps = [prepare_for_llm(r) for r in risks]
    out = []
    for r, p in zip(risks, preps):
        out.append({"risk": r, "llm_input": p, "report": format_report(reply, p, now_iso)})
    return {"stopped": False, "items": out}


def finite_json(v: Any) -> Any:
    """JSON has no NaN or Infinity; JavaScript's JSON.stringify writes them as null, and so does this."""
    if v is UNDEF:
        return None
    if isinstance(v, float) and (v != v or math.isinf(v)):
        return None
    if isinstance(v, dict):                                # JSON.stringify omits a key whose value is undefined
        return {k: finite_json(x) for k, x in v.items() if x is not UNDEF}
    if isinstance(v, list):
        return [finite_json(x) for x in v]
    return v


def rel(p: Path) -> str:
    try:
        return str(p.relative_to(REPO))
    except ValueError:
        return str(p)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", action="append", help="a sample set (default: every set with a quality-checked.json)")
    ap.add_argument("--verified-dir", default=str(REPO / f"data/verified/{SLUG}"))
    ap.add_argument("--envelope", default=str(REPO / f"data/raw/{SLUG}/run-envelope.json"))
    ap.add_argument("--log-dir", default=str(REPO / "logs"))
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--sample", action="store_true", help="accepted because the recipe's command line names it; sample mode is the only mode this script runs")
    args = ap.parse_args()
    vdir, log_dir = Path(args.verified_dir), Path(args.log_dir)
    try:
        env = json.loads(Path(args.envelope).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"the run envelope is not readable ({e})", file=sys.stderr)
        return 1
    if env.get("mode") != "sample" or env.get("live_calls_approved") is not False:
        print("this step implements sample mode only; the envelope must declare sample and no live calls", file=sys.stderr)
        return 1
    now_iso = env["as_of"].replace("Z", ".000Z") if env["as_of"].endswith("Z") and "." not in env["as_of"] else env["as_of"]
    sets = args.set or sorted(p.parent.name for p in vdir.glob("*/quality-checked.json"))
    runs, bad = [], 0
    for name in sets:
        d = vdir / name
        try:
            qc = json.loads((d / "quality-checked.json").read_text(encoding="utf-8"))
            val = json.loads((d / "validated.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            print(f"{name}: quality-checked.json or validated.json is missing; run steps 3 and 4 first", file=sys.stderr)
            bad += 1
            continue
        if qc.get("rejects") or val.get("rejects"):
            print(f"{name}: step 3 or 4 rejected something in this set; the original would stop on it, so this step does not run it", file=sys.stderr)
            bad += 1
            continue
        res = run_set(val["document"], now_iso)
        out_path = d / "risk-output.json"
        doc = finite_json({"recipe": SLUG, "set": name, "input_path": rel(d / "validated.json"), "model_call": "declined: Format Report used its own fallback",
                           "stopped": res["stopped"], "stop": {k: res[k] for k in ("node", "item_index", "message") if k in res} or None, "item_count": len(res["items"]),
                           "items": res["items"]})
        if res["stopped"]:
            bad += 1
            print(f"{name}: the original stops at item {res['item_index']}: {res['message']}", file=sys.stderr)
        if not args.no_write:
            out_path.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        runs.append({"tool_name": "n8n-risk-management-agent-run-approved-tools (Python port of Calculate Advanced Risk, Prepare for LLM, Format Report)",
                     "input_path": rel(d / "validated.json"), "output_path": rel(out_path), "set": name, "action_taken": "ran three local code nodes as a port; stopped" if res["stopped"] else "ran three local code nodes as a port",
                     "approval_id": None, "no_write_mode": True, "items": len(res["items"])})
    date = env["as_of"][:10]
    log = {"recipe": SLUG, "step": "run-approved-tools", "mode": "sample", "date": date, "runs": runs,
           "declined_handoffs": [{"node": n, "type": t, "reason": r, "executed": False, "live_call_performed": False, "approved_for_live_action": False} for n, t, r in DECLINED]}
    if not args.no_write:
        log_dir.mkdir(parents=True, exist_ok=True)
        (log_dir / f"{SLUG}-run-approved-tools-{date}.json").write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(runs)} set(s) processed, {bad} stopped or refused")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
