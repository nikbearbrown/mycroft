"""Purpose: Measure what the page the Generate HTML Dashboard node returns actually contains, for every frozen summary,
including the ones the pipeline stopped (a set that step 3 or step 4 rejected is rendered here only to see what the
original would have done; nothing here promotes it).
Input: every set in data/raw/portfolio-dashboard/sample/manifest.json, the Python port in
       scripts/tools/portfolio-dashboard-run-approved-tools.py (shown identical to the original by the parity check), and
       `node` on the PATH to run the page's own script.
Method: render the page; read it with Python's HTML parser; and for each set render a CONTROL, the same document with every
       ticker replaced by plain letters, so that what differs is what the ticker did. Measured per set:
       - whether the original returns a page at all (a missing summary makes it throw);
       - table rows in the body against holdings, and the elements that appear in the page but not in the control;
       - the page's script blocks, and whether the chart script parses (run in Node with a stub for Chart; the Chart.js
         library itself is never loaded);
       - the labels and values the chart script hands to Chart, against the holdings;
       - cells and chart values that read NaN;
       - the numbers on the summary cards against the sums of the holdings.
Output: data/verified/portfolio-dashboard/render-check.json and render-check.md (a table, one row per set, and what was measured).
Side effects: runs `node` on temporary copies of each page's script. No network, no browser, no Chart.js.
Idempotent: Yes.
Errors: exit 2 if node is missing. Exit 0 otherwise: this is a measurement, not a gate.
What it does not measure: how a browser draws the page; whether Chart.js draws the pie; security (it counts structure, it does not
        run or craft any payload: the odd tickers are plain text such as an apostrophe, a bold tag or a closing script tag).
Recipe: recipes/portfolio-dashboard.md
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

SLUG = "portfolio-dashboard"
REPO = Path(__file__).resolve().parents[2]
HARNESS = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
let captured = null;
global.document = { getElementById: () => ({ getContext: () => ({}) }) };
global.Chart = function (ctx, cfg) { captured = cfg; };
const out = { parses: true, error: null, labels: null, values: null };
let fn = null;
try { fn = new Function(src); } catch (e) { out.parses = false; out.error = e.name + ': ' + e.message; }
if (fn) {
  try { fn(); if (captured) { out.labels = captured.data.labels.map(String); out.values = captured.data.datasets[0].data.map(String); } }
  catch (e) { out.error = e.name + ': ' + e.message; }
}
process.stdout.write(JSON.stringify(out));
"""


class PageReader(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: Counter = Counter()
        self.scripts: list[dict[str, Any]] = []
        self._in_script = False
        self._in_tbody = False
        self.tbody_rows = 0
        self.cells: list[str] = []
        self._cell: list[str] | None = None
        self.text_after_scripts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        self.tags[tag] += 1
        if tag == "script":
            d = dict(attrs)
            self.scripts.append({"src": d.get("src"), "text": ""})
            self._in_script = True
        elif tag == "tbody":
            self._in_tbody = True
        elif tag == "tr" and self._in_tbody:
            self.tbody_rows += 1
        elif tag == "td" and self._in_tbody:
            self._cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._in_script = False
        elif tag == "tbody":
            self._in_tbody = False
        elif tag == "td" and self._cell is not None:
            self.cells.append("".join(self._cell))
            self._cell = None

    def handle_data(self, data: str) -> None:
        if self._in_script:
            self.scripts[-1]["text"] += data
        else:
            if self._cell is not None:
                self._cell.append(data)
            if self.scripts and data.strip():
                self.text_after_scripts.append(data.strip())


def read_page(html: str) -> PageReader:
    r = PageReader()
    r.feed(html)
    r.close()
    return r


def load_port() -> Any:
    p = REPO / "scripts" / "tools" / f"{SLUG}-run-approved-tools.py"
    spec = importlib.util.spec_from_file_location("dashboard_port", p)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def control_of(doc: dict[str, Any]) -> dict[str, Any]:
    c = copy.deepcopy(doc)
    for i, s in enumerate(c.get("stocks") or []):
        if isinstance(s, dict):
            s["ticker"] = "TKR" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[i % 26]
    return c


def run_script(node: str, text: str, harness: Path, td: Path) -> dict[str, Any]:
    f = td / "page-script.js"
    f.write_text(text, encoding="utf-8")
    r = subprocess.run([node, str(harness), str(f)], capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout else {"parses": False, "error": f"node exited {r.returncode}", "labels": None, "values": None}


def measure(name: str, doc: Any, port: Any, node: str, harness: Path, td: Path) -> dict[str, Any]:
    row: dict[str, Any] = {"set": name}
    stocks = doc.get("stocks") if isinstance(doc, dict) else None
    holdings = len(stocks) if isinstance(stocks, list) else 0
    row["holdings"] = holdings
    try:
        html = port.render_dashboard(doc)
    except port.JsThrow as e:
        row.update({"page": "none: the original throws", "throws": str(e)})
        return row
    page = read_page(html)
    ctrl = read_page(port.render_dashboard(control_of(doc)))
    extra = page.tags - ctrl.tags
    missing = ctrl.tags - page.tags
    inline = [s for s in page.scripts if not s["src"]]
    chart = next((s for s in inline if "new Chart" in s["text"]), None)
    res = run_script(node, chart["text"], harness, td) if chart else {"parses": None, "error": "no inline script holds the chart code", "labels": None, "values": None}
    nan_cells = sum(1 for c in page.cells if "NaN" in c)
    ctrl_chart = next((s for s in ctrl.scripts if not s["src"] and "new Chart" in s["text"]), None)
    row.update({
        "page": f"{len(html)} characters", "no_data_page": bool(holdings == 0),
        "table_rows": page.tbody_rows, "table_rows_vs_holdings": "equal" if page.tbody_rows == holdings else f"{page.tbody_rows} rows for {holdings} holdings",
        "elements_not_in_control": dict(sorted(extra.items())), "elements_missing_vs_control": dict(sorted(missing.items())),
        "script_blocks": [("src " + s["src"]) if s["src"] else f"inline {len(s['text'])} characters" for s in page.scripts],
        "chart_script_characters": len(chart["text"]) if chart else None, "control_chart_script_characters": len(ctrl_chart["text"]) if ctrl_chart else None,
        "chart_script_parses": res["parses"], "chart_script_error": res["error"],
        "chart_labels": res["labels"], "chart_values": res["values"],
        "chart_labels_vs_holdings": None if res["labels"] is None else ("equal" if len(res["labels"]) == holdings else f"{len(res['labels'])} labels for {holdings} holdings"),
        "nan_cells": nan_cells, "nan_chart_values": None if res["values"] is None else sum(1 for v in res["values"] if v == "NaN"),
        "ticker_cells_vs_input": [c for c, s in zip(page.cells[0::7], stocks or []) if isinstance(s, dict) and c != s.get("ticker")],
    })
    if isinstance(doc, dict) and isinstance(doc.get("summary"), dict) and holdings:
        pf = port.parse_float
        shown = pf(doc["summary"].get("totalCurrentValue"))
        total = sum(pf(s.get("currentValue")) for s in stocks if isinstance(s, dict))
        cards = {"value_shown": port.to_locale(shown), "sum_of_holdings": port.to_locale(total)}
        cards["agree"] = (total == total) and abs(shown - total) <= 0.01
        row["card_value_vs_holdings"] = cards
    return row


def md(rows: list[dict[str, Any]], node_version: str) -> str:
    L = ["# Render check: what the Generate HTML Dashboard page contains", "",
         "Every frozen summary rendered by the port (identical to the original in the parity check), read with an HTML parser, and the chart script run in Node with a stub for Chart. "
         "Each set is compared with a control: the same document with plain-letter tickers. This is a measurement of structure, not of how a browser draws the page, and Chart.js is never loaded. "
         f"Node {node_version}.", "",
         "| Set | Page | Table rows vs holdings | Elements the ticker added | Chart script parses | Chart labels vs holdings | NaN cells / chart values | Card value vs holdings |",
         "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if "throws" in r:
            L.append(f"| {r['set']} | none: the original throws ({r['throws']}) | - | - | - | - | - | - |")
            continue
        cv = r.get("card_value_vs_holdings")
        L.append(f"| {r['set']} | {r['page']}{' (No Data page)' if r['no_data_page'] else ''} | {r['table_rows_vs_holdings']} | "
                 f"{json.dumps(r['elements_not_in_control']) if r['elements_not_in_control'] else 'none'} | "
                 f"{'yes' if r['chart_script_parses'] else ('n/a' if r['chart_script_parses'] is None else 'NO: ' + str(r['chart_script_error']))} | "
                 f"{r['chart_labels_vs_holdings'] or 'n/a'} | {r['nan_cells']} / {r['nan_chart_values'] if r['nan_chart_values'] is not None else 'n/a'} | "
                 f"{('same ' + cv['value_shown']) if cv and cv['agree'] else ('shows ' + cv['value_shown'] + ', holdings sum to ' + cv['sum_of_holdings']) if cv else 'n/a'} |")
    L += ["", "## Detail where a set differs from its control", ""]
    for r in rows:
        if "throws" in r:
            L.append(f"- `{r['set']}`: no page is returned; the node stops with: {r['throws']}.")
        elif r["elements_not_in_control"] or r["chart_script_parses"] is False or r["nan_cells"] or r["ticker_cells_vs_input"] or r["table_rows_vs_holdings"] != "equal":
            L.append(f"- `{r['set']}`: chart script {r['chart_script_characters']} characters (control {r['control_chart_script_characters']}); "
                     f"ticker cells that differ from the input {r['ticker_cells_vs_input']}; chart labels {r['chart_labels']}; NaN cells {r['nan_cells']}.")
    L.append("")
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sample-dir", default=str(REPO / "data" / "raw" / SLUG / "sample"))
    ap.add_argument("--out-dir", default=str(REPO / "data" / "verified" / SLUG))
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    node = shutil.which("node")
    if not node:
        print("render check stop: node is not on the PATH")
        return 2
    port = load_port()
    sets = sorted({v["set"] for v in json.loads((Path(a.sample_dir) / "manifest.json").read_text(encoding="utf-8"))["files"].values()})
    rows = []
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        (tdp / "harness.js").write_text(HARNESS, encoding="utf-8")
        for s in sets:
            doc = json.loads((Path(a.sample_dir) / s / "portfolio-summary.json").read_text(encoding="utf-8"))
            rows.append(measure(s, doc, port, node, tdp / "harness.js", tdp))
    nv = subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip()
    doc_out = {"recipe": SLUG, "node_version": nv, "note": "structure only; no browser; Chart.js not loaded", "sets": rows}
    if not a.no_write:
        d = Path(a.out_dir)
        d.mkdir(parents=True, exist_ok=True)
        (d / "render-check.json").write_text(json.dumps(doc_out, indent=1) + "\n", encoding="utf-8")
        (d / "render-check.md").write_text(md(rows, nv), encoding="utf-8")
    print(md(rows, nv))
    return 0


if __name__ == "__main__":
    sys.exit(main())
