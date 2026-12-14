"""Purpose: Step 5 of recipes/portfolio-dashboard.md: run the workflow's one calculation node, Generate HTML Dashboard,
as a faithful Python port over the Portfolio Price Fetcher's summary, and write the page it would return.
Input: data/verified/portfolio-dashboard/<set>/quality-checked.json (step 4, which names the validated summary it checked),
       that set's validated.json (step 3's promoted document), and the run envelope.
Output: data/verified/portfolio-dashboard/<set>/dashboard.html, the page the original node returns in `html`; and
        logs/portfolio-dashboard-run-approved-tools-<date>.json with tool_name, input_path, output_path, action_taken,
        approval_id, no_write_mode (the recipe's step-5 fields) plus the approval-required handoffs: the Webhook that
        would serve the page, the Call Portfolio Price Fetcher node, and the Chart.js script the page loads from a CDN
        when a person opens it. None is executed.
Faithful to the original where JavaScript and Python differ (the parity check runs the original code in Node on every
        set and compares the page byte for byte):
        - parseFloat reads a leading number from text and gives NaN otherwise ("N/A" is NaN, "12.13" is 12.13);
        - a number joined into text prints as JavaScript prints it (parseFloat("-15.00") is -15, so the table shows -15%);
        - toLocaleString('en-US', {minimumFractionDigits: 2}) shows up to three decimals, groups thousands, and writes
          NaN as NaN;
        - a missing field joined into text prints as undefined, and a missing summary makes the original throw.
        The ticker is concatenated into the page and into the chart's script exactly as the original does it: no
        escaping. This port does not repair that; step 4 reports it and this step stops on a set step 4 rejected.
Side effects: writes those two files unless --no-write. No network, no model call, no credential read.
Idempotent: Yes; byte-identical output for the same input and envelope.
Errors: exit 1 if quality-checked.json or validated.json is missing, if step 3 rejected the set, if step 4 rejected anything
        in it, or if the original would throw on it; nothing is written in that case. Exit 2 is argparse.
Recipe: recipes/portfolio-dashboard.md
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from decimal import Decimal, ROUND_HALF_UP, localcontext
from pathlib import Path
from typing import Any

SLUG = "portfolio-dashboard"
REPO = Path(__file__).resolve().parents[2]
UNDEF = object()  # JavaScript's undefined: a key the object does not have


class JsThrow(Exception):
    """The original code would throw here (an n8n Code node error)."""


# ── JavaScript semantics ──────────────────────────────────────────────────────────────────────────────────────────
def num_to_str(x: float) -> str:
    """Number.prototype.toString for a double."""
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "Infinity" if x > 0 else "-Infinity"
    if x == 0:
        return "0"
    sign = "-" if x < 0 else ""
    t = Decimal(repr(abs(x))).normalize().as_tuple()
    digits = "".join(str(d) for d in t.digits)
    k, n = len(digits), t.exponent + len(digits)
    if k <= n <= 21:
        body = digits + "0" * (n - k)
    elif 0 < n <= 21:
        body = digits[:n] + "." + digits[n:]
    elif -6 < n <= 0:
        body = "0." + "0" * (-n) + digits
    else:
        e = n - 1
        body = digits[0] + ("." + digits[1:] if k > 1 else "") + "e" + ("+" if e >= 0 else "-") + str(abs(e))
    return sign + body


def js_str(v: Any) -> str:
    """String(v), as string concatenation does it."""
    if v is UNDEF:
        return "undefined"
    if v is None:
        return "null"
    if v is True:
        return "true"
    if v is False:
        return "false"
    if isinstance(v, str):
        return v
    if isinstance(v, (int, float)):
        return num_to_str(float(v))
    if isinstance(v, list):
        return ",".join("" if e is None else js_str(e) for e in v)
    return "[object Object]"


_FLOAT = re.compile(r"^[+-]?(Infinity|\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)")


def parse_float(v: Any) -> float:
    m = _FLOAT.match(js_str(v).lstrip(" \t\n\r\f\v\u00a0\ufeff"))
    if not m:
        return float("nan")
    return float(m.group(0).replace("Infinity", "inf"))


def to_locale(x: float) -> str:
    """x.toLocaleString('en-US', {minimumFractionDigits: 2}): two to three decimals, half away from zero, grouped."""
    if math.isnan(x):
        return "NaN"
    if math.isinf(x):
        return "\u221e" if x > 0 else "-\u221e"
    neg = x < 0 or (x == 0 and math.copysign(1, x) < 0)
    with localcontext() as ctx:
        ctx.prec = 400
        q = Decimal(repr(abs(x))).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
        whole, _, frac = f"{q:f}".partition(".")
    frac = frac.rstrip("0").ljust(2, "0")
    return ("-" if neg else "") + f"{int(whole):,}" + "." + frac


def js_ge0(x: float) -> bool:
    return (not math.isnan(x)) and x >= 0


# ── the node ──────────────────────────────────────────────────────────────────────────────────────────────────────
NO_DATA = '<!DOCTYPE html><html><head><title>Error</title></head><body style="font-family:Arial;padding:40px;text-align:center;"><h1>No Data</h1><p>Run Portfolio Price Fetcher workflow first.</p></body></html>'

TEMPLATE = r"""<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1.0">
  <title>AI Portfolio Tracker</title>
  <style>
    *{margin:0;padding:0;box-sizing:border-box}
    body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);min-height:100vh;padding:20px}
    .container{max-width:1400px;margin:0 auto;background:white;border-radius:20px;padding:40px;box-shadow:0 20px 60px rgba(0,0,0,0.3)}
    h1{color:#1f2937;margin-bottom:10px;font-size:2.5em}
    .subtitle{color:#6b7280;margin-bottom:30px;font-size:1.1em}
    .summary{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:20px;margin-bottom:40px}
    .card{background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);padding:30px;border-radius:15px;color:white;box-shadow:0 4px 15px rgba(102,126,234,0.4)}
    .card-label{font-size:0.9em;opacity:0.95;margin-bottom:10px;font-weight:500}
    .card-value{font-size:2.2em;font-weight:bold;margin-bottom:5px}
    .card-change{font-size:1.1em;opacity:0.95}
    .status-badge{display:inline-block;padding:10px 20px;border-radius:25px;font-weight:600;font-size:1em;margin-bottom:30px}
    .status-positive{background:#d1fae5;color:#065f46}
    .status-negative{background:#fee2e2;color:#991b1b}
    .content-grid{display:grid;grid-template-columns:1fr 1fr;gap:30px;margin-bottom:30px}
    @media(max-width:968px){.content-grid{grid-template-columns:1fr}}
    .section{background:#f9fafb;padding:30px;border-radius:15px;box-shadow:0 2px 10px rgba(0,0,0,0.05)}
    h2{color:#1f2937;margin-bottom:20px;font-size:1.5em}
    table{width:100%;border-collapse:collapse;background:white;border-radius:10px;overflow:hidden;box-shadow:0 2px 10px rgba(0,0,0,0.08)}
    th{background:#1f2937;color:white;padding:15px 12px;text-align:left;font-weight:600;font-size:0.9em}
    td{padding:12px;border-bottom:1px solid #e5e7eb}
    tr:last-child td{border-bottom:none}
    tr:hover{background:#f3f4f6}
    #pieChart{max-width:100%;max-height:400px}
    .footer{margin-top:30px;text-align:center;color:#6b7280;padding:20px}
    .refresh-btn{display:inline-block;padding:14px 28px;background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:white;text-decoration:none;border-radius:10px;margin:20px 0;font-weight:600;box-shadow:0 4px 15px rgba(102,126,234,0.4);transition:all 0.3s}
    .refresh-btn:hover{transform:translateY(-2px);box-shadow:0 6px 20px rgba(102,126,234,0.5)}
  </style>
</head>
<body>
  <div class="container">
    <h1>🤖 AI Investment Portfolio</h1>
    <p class="subtitle">Real-time tracking of your AI stock investments • Powered by n8n</p>
    
    <div class="summary">
      <div class="card">
        <div class="card-label">Portfolio Value</div>
        <div class="card-value">$@@0@@</div>
      </div>
      <div class="card">
        <div class="card-label">Total Cost</div>
        <div class="card-value">$@@1@@</div>
      </div>
      <div class="card">
        <div class="card-label">Total Gain/Loss</div>
        <div class="card-value">@@2@@$@@3@@</div>
        <div class="card-change">@@4@@@@5@@%</div>
      </div>
      <div class="card">
        <div class="card-label">Holdings</div>
        <div class="card-value">@@6@@</div>
        <div class="card-change">AI Stocks</div>
      </div>
    </div>
    
    <div class="@@7@@">
      @@8@@ Portfolio is @@9@@ $@@10@@ (@@11@@@@12@@%)
    </div>
    
    <div class="content-grid">
      <div class="section">
        <h2>🥧 Portfolio Allocation</h2>
        <canvas id="pieChart"></canvas>
      </div>
      <div class="section">
        <h2>📊 Holdings Details</h2>
        <table>
          <thead>
            <tr>
              <th>Ticker</th>
              <th>Shares</th>
              <th>Buy Price</th>
              <th>Current</th>
              <th>Value</th>
              <th>Gain/Loss</th>
              <th>Return</th>
            </tr>
          </thead>
          <tbody>
            @@13@@
          </tbody>
        </table>
      </div>
    </div>
    
    <div class="footer">
      <a href="?" class="refresh-btn">🔄 Refresh Portfolio</a>
      <p>Last updated: @@14@@</p>
      <p style="margin-top:10px;font-size:0.9em;">Data from Yahoo Finance • Built with n8n</p>
    </div>
  </div>

  <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
  <script>
    const ctx = document.getElementById('pieChart').getContext('2d');
    new Chart(ctx, {
      type: 'pie',
      data: {
        labels: [@@15@@],
        datasets: [{
          data: [@@16@@],
          backgroundColor: ['#667eea','#764ba2','#f093fb','#4facfe','#43e97b','#fa709a','#fee140','#30cfd0'],
          borderWidth: 3,
          borderColor: 'white'
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: true,
        plugins: {
          legend: {
            position: 'bottom',
            labels: {
              padding: 20,
              font: {size: 14, weight: '500'},
              usePointStyle: true
            }
          },
          tooltip: {
            callbacks: {
              label: function(context) {
                const label = context.label || '';
                const value = context.parsed || 0;
                const total = context.dataset.data.reduce((a,b) => a+b, 0);
                const percentage = ((value/total)*100).toFixed(1);
                return label + ': $' + value.toLocaleString('en-US', {minimumFractionDigits:2}) + ' (' + percentage + '%)';
              }
            }
          }
        }
      }
    });
  </script>
</body>
</html>"""


def render_dashboard(data: Any) -> str:
    """Generate HTML Dashboard, once, over the one item it is handed (the fetcher's {stocks, summary})."""
    portfolio = data if isinstance(data, dict) else None
    stocks = portfolio.get("stocks", UNDEF) if portfolio is not None else UNDEF
    if portfolio is None or stocks is UNDEF or stocks is None or stocks == [] or stocks == "" or stocks is False or stocks == 0:
        return NO_DATA
    summary = portfolio.get("summary", UNDEF)
    if summary is UNDEF or summary is None:
        raise JsThrow("Cannot read properties of undefined (reading 'totalCurrentValue')")
    get = (lambda o, k: o.get(k, UNDEF)) if isinstance(summary, dict) else (lambda o, k: UNDEF)
    total_value = parse_float(get(summary, "totalCurrentValue"))
    total_cost = parse_float(get(summary, "totalCostBasis"))
    total_gain = parse_float(get(summary, "totalGainLoss"))
    total_return = parse_float(get(summary, "totalReturn"))
    if not isinstance(stocks, list):
        raise JsThrow("stocks.forEach is not a function")
    rows = ""
    for s in stocks:
        if not isinstance(s, dict):
            if s is None or s is UNDEF:
                raise JsThrow("Cannot read properties of null (reading 'gainLoss')")
            s = {}
        gain, pct = parse_float(s.get("gainLoss", UNDEF)), parse_float(s.get("gainLossPct", UNDEF))
        color = "#10b981" if js_ge0(gain) else "#ef4444"
        arrow = "\u2191" if js_ge0(gain) else "\u2193"
        rows += ("<tr><td><strong>" + js_str(s.get("ticker", UNDEF)) + "</strong></td><td>" + js_str(s.get("shares", UNDEF))
                 + "</td><td>$" + js_str(s.get("buyPrice", UNDEF)) + "</td><td>$" + js_str(s.get("currentPrice", UNDEF))
                 + "</td><td><strong>$" + to_locale(parse_float(s.get("currentValue", UNDEF))) + "</strong></td><td style=\"color:"
                 + color + ";font-weight:bold;\">" + arrow + " $" + to_locale(abs(gain))
                 + "</td><td style=\"color:" + color + ";font-weight:bold;font-size:15px;\">" + ("+" if js_ge0(pct) else "")
                 + num_to_str(pct) + "%</td></tr>")
    labels = ",".join("'" + js_str(s.get("ticker", UNDEF) if isinstance(s, dict) else UNDEF) + "'" for s in stocks)
    values = ",".join(num_to_str(parse_float(s.get("currentValue", UNDEF) if isinstance(s, dict) else UNDEF)) for s in stocks)
    up = js_ge0(total_gain)
    ret_sign = "+" if js_ge0(total_return) else ""
    parts = [
        to_locale(total_value), to_locale(total_cost), "+" if up else "", to_locale(abs(total_gain)), ret_sign,
        num_to_str(total_return), str(len(stocks)),
        "status-badge status-positive" if up else "status-badge status-negative", "\U0001F4C8" if up else "\U0001F4C9",
        "UP" if up else "DOWN", to_locale(abs(total_gain)), ret_sign, num_to_str(total_return), rows,
        js_str(get(summary, "lastUpdatedFormatted")), labels, values,
    ]
    return re.sub(r"@@(\d+)@@", lambda m: parts[int(m.group(1))], TEMPLATE)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fixture-set", default="clean")
    ap.add_argument("--verified-dir", default=str(REPO / "data" / "verified" / SLUG))
    ap.add_argument("--envelope", default=str(REPO / "data" / "raw" / SLUG / "run-envelope.json"))
    ap.add_argument("--workflow", default=None, help="override the declared workflow (tests only)")
    ap.add_argument("--log-dir", default=str(REPO / "logs"))
    ap.add_argument("--sample", action="store_true", help="accepted so the recipe's command line works; this step only ever reads frozen sample files")
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    vdir = Path(a.verified_dir) / a.fixture_set
    for need in ("validated.json", "quality-checked.json"):
        if not (vdir / need).exists():
            print(f"step 5 stop: {vdir / need} not found; run steps 3 and 4 first")
            return 1
    validated = json.loads((vdir / "validated.json").read_text(encoding="utf-8"))
    quality = json.loads((vdir / "quality-checked.json").read_text(encoding="utf-8"))
    if validated["rejects"]:
        print(f"step 5 stop: step 3 rejected the set ({len(validated['rejects'])} reason(s)); tools read verified data only")
        return 1
    if quality["rejects"]:
        print(f"step 5 stop: step 4 rejected {len(quality['rejects'])} item(s); the page would carry them unescaped")
        return 1
    envelope = json.loads(Path(a.envelope).read_text(encoding="utf-8"))
    try:
        html = render_dashboard(validated["document"])
    except JsThrow as e:
        print(f"step 5 stop: the original would throw: {e}")
        return 1
    wf_rel = re.search(r"^\| Original workflow JSON \| JSON \| `([^`]+)` \|", (REPO / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8"), re.M).group(1)
    wf = json.loads((Path(a.workflow) if a.workflow else REPO / wf_rel).read_text(encoding="utf-8"))
    by_name = {n["name"]: n for n in wf["nodes"]}
    out = vdir / "dashboard.html"
    rec = {
        "tool_name": "Generate HTML Dashboard (Python port)",
        "input_path": str((vdir / "validated.json").relative_to(REPO)) if (vdir / "validated.json").is_relative_to(REPO) else str(vdir / "validated.json"),
        "output_path": str(out.relative_to(REPO)) if out.is_relative_to(REPO) else str(out),
        "action_taken": f"rendered the dashboard page for {len(validated['document'].get('stocks') or [])} holdings from a frozen sample summary",
        "approval_id": None,
        "no_write_mode": bool(a.no_write),
        "mode": envelope.get("mode"),
        "fixture_set": a.fixture_set,
        "live_handoffs": [
            {"node": "Webhook", "type": by_name["Webhook"]["type"], "approved_for_live_action": False,
             "note": "would serve this page to whoever calls it; sample mode serves nothing"},
            {"node": "Call Portfolio Price Fetcher", "type": by_name["Call Portfolio Price Fetcher"]["type"], "approved_for_live_action": False,
             "note": "would run the fetcher live (Yahoo Finance); sample mode reads a frozen summary instead"},
            {"node": "Generate HTML Dashboard (page script)", "type": "script tag in the page",
             "url": "https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js", "approved_for_live_action": False,
             "note": "the page loads Chart.js from a CDN when a person opens it; this step never opens it, so the pie chart is not drawn here"},
        ],
    }
    if not a.no_write:
        out.write_text(html, encoding="utf-8")
        log = Path(a.log_dir) / f"{SLUG}-run-approved-tools-{envelope['as_of'][:10]}-{a.fixture_set}.json"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    print(f"step 5 pass: {a.fixture_set}: page of {len(html)} characters" + (" (not written)" if a.no_write else f" → {out}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
