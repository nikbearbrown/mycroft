"""Purpose: Self-test for the run audit, the Python port of Generate HTML Dashboard and the render check of
recipes/portfolio-dashboard.md. Three groups:
        1. the audit: in a scratch copy of the committed run, change one thing in one step's output and state exactly which
           comparisons must then differ (and that every other comparison still agrees);
        2. the port: 400 generated summaries full of the numbers and text JavaScript treats oddly (huge and tiny numbers, exponents,
           numeric text, empty text, null, true, lists, objects, missing fields) run through the original JavaScript in Node and
           through the port, page for page or throw for throw;
        3. the render check: the readings it must give for the committed sets (a ticker with an apostrophe stops the chart script
           parsing; a closing script tag cuts it short; a tag adds an element; text where a price belongs reads NaN; a missing
           summary throws).
Input: the committed run, the port, the original workflow, and `node`.
Output: logs/portfolio-dashboard/run-audit-self-test-results.json and .md unless --no-write.
Side effects: writes only to a temporary directory and, unless --no-write, the two result files. No network.
Idempotent: Yes (the random generator is seeded; results carry no clock).
Errors: exit 1 if any case fails; exit 2 if node is missing.
Did not test: a live run; a browser; Chart.js; documents with more than a few dozen holdings; strings with non-BMP characters in a ticker.
Recipe: recipes/portfolio-dashboard.md
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SLUG = "portfolio-dashboard"
REPO = Path(__file__).resolve().parents[2]
S = REPO / "scripts"
AUDIT, RENDER = S / "gigo" / f"{SLUG}-run-audit.py", S / "gigo" / f"{SLUG}-render-check.py"
PORT = S / "tools" / f"{SLUG}-run-approved-tools.py"
RESULTS: list[dict[str, Any]] = []
BATCH = r"""
const fs = require('fs');
const code = fs.readFileSync(process.argv[2], 'utf8');
const docs = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const fn = new Function('$input', code);
const out = docs.map(d => { try { const r = fn({ all: () => [{ json: d }] }); return { ok: true, html: r[0].json.html }; } catch (e) { return { ok: false }; } });
process.stdout.write(JSON.stringify(out));
"""


def case(name: str, kind: str, ok: bool, expected: str, saw: str) -> None:
    RESULTS.append({"case": name, "kind": kind, "expected": expected, "saw": saw, "result": "ok" if ok else "FAILED"})


def load(path: Path, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def run_audit(raw: Path, ver: Path, logs: Path) -> dict[str, dict[str, str]]:
    subprocess.run([sys.executable, str(AUDIT), "--set", "clean", "--raw-dir", str(raw), "--verified-dir", str(ver), "--log-dir", str(logs)], capture_output=True, text=True)
    rows = json.loads((ver / "clean" / "run-audit.json").read_text(encoding="utf-8"))["rows"]
    return {r["id"]: r["result"] for r in rows}


def scratch_run() -> tuple[Path, Path, Path, Path]:
    td = Path(tempfile.mkdtemp(prefix="dash-audit-"))
    raw, ver, logs = td / "raw", td / "ver", td / "logs"
    shutil.copytree(REPO / "data" / "raw" / SLUG, raw)
    shutil.copytree(REPO / "data" / "verified" / SLUG, ver)
    logs.mkdir()
    for f in (REPO / "logs").glob(f"{SLUG}-*"):
        shutil.copy(f, logs)
    return td, raw, ver, logs


NUMS = [1.0005, 2.0005, 1234.5675, 0.0004999, 99.9995, 1e15 + 0.5, 0, 1, -1, 0.5, 12.13, -15.0, 25228.125, 65098.125, 1e21, 1e-7, 123456789.123456789, 2.675, 1.005, 0.0005, 0.0015, 1e300, -0.0, 9007199254740993, 0.1 + 0.2, 100, 1234567.891, 5e-324]
TEXTS = ["12.3", "-15.00", "1e3", "abc", "", " 5", ".5", "5.", "0x10", "Infinity", "-Infinity", "12abc", "N/A", "+7", "1,234.5", " 7"]
ODD = [None, True, False, [], [1, 2], {}, {"a": 1}, "NVDA"]
FIELDS = ["ticker", "shares", "buyPrice", "currentPrice", "currentValue", "costBasis", "gainLoss", "gainLossPct"]


def gen_doc(rng: random.Random) -> Any:
    def val(kind: str) -> Any:
        r = rng.random()
        if kind == "ticker":
            return rng.choice(["NVDA", "AMD", "A.B", "X", "AM'D", "<i>Q</i>", "", "a b", "T" * 12]) if r < 0.9 else rng.choice(ODD)
        return rng.choice(NUMS) if r < 0.55 else (rng.choice(TEXTS) if r < 0.85 else rng.choice(ODD))
    stocks = []
    for _ in range(rng.choice([1, 1, 2, 3, 5])):
        s = {f: val("ticker" if f == "ticker" else "n") for f in FIELDS}
        for f in FIELDS:
            if rng.random() < 0.04:
                del s[f]
        stocks.append(s)
    summary = {k: val("n") for k in ["totalStocks", "totalCurrentValue", "totalCostBasis", "totalGainLoss", "totalReturn", "lastUpdated", "lastUpdatedFormatted"]}
    for k in list(summary):
        if rng.random() < 0.06:
            del summary[k]
    doc: dict[str, Any] = {"stocks": stocks, "summary": summary}
    r = rng.random()
    if r < 0.03:
        del doc["summary"]
    elif r < 0.05:
        doc["stocks"] = rng.choice([[], None, "NVDA", {}, 0, [None], [1]])
    elif r < 0.06:
        doc = rng.choice([[], None, "x", 3])  # type: ignore[assignment]
    return doc


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    node = shutil.which("node")
    if not node:
        print("self-test stop: node is not on the PATH")
        return 2

    # 1. the audit
    td, raw, ver, logs = scratch_run()
    base = run_audit(raw, ver, logs)
    case("audit baseline: every comparison on the clean set agrees", "run", set(base.values()) == {"agrees"} and len(base) == 21, "21 agree", f"{len(base)} rows, {sorted(set(base.values()))}")
    shutil.rmtree(td)

    def mutate(label: str, fn: Any, expect_differ: set[str], expect_na: set[str] | None = None) -> None:
        td_, raw_, ver_, logs_ = scratch_run()
        fn(raw_, ver_, logs_)
        got = run_audit(raw_, ver_, logs_)
        differ = {k for k, v in got.items() if v == "differs"}
        na = {k for k, v in got.items() if v == "not available"}
        ok = differ == expect_differ and (expect_na is None or na == expect_na)
        case(f"BREAK: {label}", "break", ok, f"differ exactly {sorted(expect_differ)}" + (f", not available exactly {sorted(expect_na)}" if expect_na is not None else ""),
             f"differ {sorted(differ)}, not available {sorted(na)}")
        shutil.rmtree(td_)

    def page_edit(old: str, new: str) -> Any:
        def f(raw_: Path, ver_: Path, logs_: Path) -> None:
            p = ver_ / "clean" / "dashboard.html"; t = p.read_text(encoding="utf-8"); assert old in t; p.write_text(t.replace(old, new, 1), encoding="utf-8")
        return f

    mutate("one value cell in the page is changed (25,228.125 to 25,228.126)", page_edit("$25,228.125", "$25,228.126"), {"P03", "C08"})
    mutate("the headline badge says DOWN where the portfolio is up", page_edit("Portfolio is UP", "Portfolio is DOWN"), {"P10", "C08", "C09"})
    mutate("a gain arrow is flipped", page_edit("↑ $2,728.125", "↓ $2,728.125"), {"P04", "C08"})
    mutate("the footer date is changed", page_edit("10/10/2026, 12:00:00 AM", "10/11/2026, 12:00:00 AM"), {"P12", "C08"})
    mutate("the chart's first value is changed", page_edit("data: [25228.125", "data: [25229.125"), {"P11", "C08"})
    mutate("the holdings card says 6", page_edit('<div class="card-value">5</div>', '<div class="card-value">6</div>'), {"P09", "C08"})

    def drop_row(raw_: Path, ver_: Path, logs_: Path) -> None:
        p = ver_ / "clean" / "dashboard.html"; t = p.read_text(encoding="utf-8"); p.write_text(re.sub(r"<tr><td><strong>AMD</strong>.*?</tr>", "", t, count=1), encoding="utf-8")
    mutate("a table row is deleted from the page", drop_row, {"P01", "P02", "P03", "P04", "P05", "C08", "C09"})

    def sha(raw_: Path, ver_: Path, logs_: Path) -> None:
        p = raw_ / "ingest" / "clean" / "ingested.json"; d = json.loads(p.read_text(encoding="utf-8")); d["records"][0]["sha256"] = "0" * 64; p.write_text(json.dumps(d), encoding="utf-8")
    mutate("step 2 records a different SHA-256", sha, {"C02"})

    def count3(raw_: Path, ver_: Path, logs_: Path) -> None:
        p = ver_ / "clean" / "validated.json"; d = json.loads(p.read_text(encoding="utf-8")); d["record_count"] = 4; p.write_text(json.dumps(d), encoding="utf-8")
    mutate("step 3's holding count is changed", count3, {"C04", "C05"})

    def q6(raw_: Path, ver_: Path, logs_: Path) -> None:
        p = ver_ / "clean" / "quality-checked.json"; d = json.loads(p.read_text(encoding="utf-8")); d["verified_count"] = 3; p.write_text(json.dumps(d), encoding="utf-8")
    mutate("step 4's verified count is changed", q6, {"C06"})

    def page_gone(raw_: Path, ver_: Path, logs_: Path) -> None:
        (ver_ / "clean" / "dashboard.html").unlink()
    mutate("the page is deleted: comparisons become not available, none differs", page_gone, set(), {"C08", "C09"} | {f"P{i:02d}" for i in range(1, 13)})

    def step3_edit(raw_: Path, ver_: Path, logs_: Path) -> None:
        p = ver_ / "clean" / "validated.json"; d = json.loads(p.read_text(encoding="utf-8")); d["document"]["summary"]["totalReturn"] = "1.00"; p.write_text(json.dumps(d), encoding="utf-8")
    mutate("step 3's document is edited after step 2", step3_edit, {"C03", "C08"})

    # an audit on a stopped set: step 4's reject is confirmed against the page the original would return
    td, raw, ver, logs = scratch_run()
    subprocess.run([sys.executable, str(AUDIT), "--set", "odd-ticker-quote", "--raw-dir", str(raw), "--verified-dir", str(ver), "--log-dir", str(logs)], capture_output=True, text=True)
    rows = json.loads((ver / "odd-ticker-quote" / "run-audit.json").read_text(encoding="utf-8"))["rows"]
    q1 = next((r for r in rows if r["id"] == "Q01"), None)
    case("a stopped set: step 4's reject is confirmed against the page the original would return", "run", bool(q1) and q1["result"] == "agrees" and not [r for r in rows if r["result"] == "differs"],
         "Q01 agrees, nothing differs", f"{q1['result'] if q1 else None}")
    shutil.rmtree(td)

    # 2. the port against the original, in Node
    port = load(PORT, "dashboard_port")
    rng = random.Random(35)
    docs = [gen_doc(rng) for _ in range(400)]
    wf_rel = re.search(r"^\| Original workflow JSON \| JSON \| `([^`]+)` \|", (REPO / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8"), re.M).group(1)  # type: ignore[union-attr]
    code = next(n["parameters"]["jsCode"] for n in json.loads((REPO / wf_rel).read_text(encoding="utf-8"))["nodes"] if n["name"] == "Generate HTML Dashboard")
    with tempfile.TemporaryDirectory() as t:
        tp = Path(t); (tp / "gen.js").write_text(code, encoding="utf-8"); (tp / "b.js").write_text(BATCH, encoding="utf-8"); (tp / "docs.json").write_text(json.dumps(docs), encoding="utf-8")
        r = subprocess.run([node, str(tp / "b.js"), str(tp / "gen.js"), str(tp / "docs.json")], capture_output=True, text=True, timeout=300)
    orig = json.loads(r.stdout)
    same = both_throw = diff = 0
    first_diff = None
    for i, (d, o) in enumerate(zip(docs, orig)):
        try:
            mine = {"ok": True, "html": port.render_dashboard(d)}
        except port.JsThrow:
            mine = {"ok": False}
        if o["ok"] and mine["ok"] and o["html"] == mine["html"]:
            same += 1
        elif (not o["ok"]) and (not mine["ok"]):
            both_throw += 1
        else:
            diff += 1
            first_diff = first_diff or (i, json.dumps(d)[:200])
    case("the port against the original JavaScript on 400 generated summaries", "run", diff == 0 and same > 250 and both_throw > 0, "0 differences; mostly pages, some throws",
         f"{same} identical pages, {both_throw} both throw, {diff} different" + (f"; first {first_diff}" if first_diff else ""))
    # 3. the render check
    with tempfile.TemporaryDirectory() as t:
        subprocess.run([sys.executable, str(RENDER), "--out-dir", t], capture_output=True, text=True)
        rc = {r["set"]: r for r in json.loads((Path(t) / "render-check.json").read_text(encoding="utf-8"))["sets"]}
    case("render check: a clean summary gives a parsing chart script and no extra elements", "run", rc["clean"]["chart_script_parses"] is True and not rc["clean"]["elements_not_in_control"] and rc["clean"]["nan_cells"] == 0, "parses, none extra, no NaN", json.dumps({k: rc["clean"][k] for k in ("chart_script_parses", "nan_cells")}))
    case("render check: an apostrophe in a ticker stops the chart script parsing", "break", rc["odd-ticker-quote"]["chart_script_parses"] is False and "SyntaxError" in str(rc["odd-ticker-quote"]["chart_script_error"]), "parses false, SyntaxError", str(rc["odd-ticker-quote"]["chart_script_error"]))
    case("render check: a closing script tag in a ticker cuts the chart script short", "break", rc["odd-ticker-script-close"]["chart_script_characters"] < rc["odd-ticker-script-close"]["control_chart_script_characters"] / 2 and rc["odd-ticker-script-close"]["chart_script_parses"] is False,
         "less than half the control's script, and it does not parse", f"{rc['odd-ticker-script-close']['chart_script_characters']} of {rc['odd-ticker-script-close']['control_chart_script_characters']} characters")
    case("render check: a tag in a ticker adds an element the control does not have", "break", rc["odd-ticker-tag"]["elements_not_in_control"] == {"b": 1}, "{'b': 1}", json.dumps(rc["odd-ticker-tag"]["elements_not_in_control"]))
    case("render check: text where a price belongs reads NaN in three cells and one chart value", "break", rc["odd-price-text"]["nan_cells"] == 3 and rc["odd-price-text"]["nan_chart_values"] == 1, "3 NaN cells, 1 NaN chart value", f"{rc['odd-price-text']['nan_cells']}, {rc['odd-price-text']['nan_chart_values']}")
    case("render check: a missing summary returns no page", "break", "throws" in rc["odd-no-summary"], "throws", "throws" if "throws" in rc["odd-no-summary"] else "page")
    case("render check: an empty list is the No Data page", "run", rc["odd-empty"]["no_data_page"] is True, "No Data page", str(rc["odd-empty"]["no_data_page"]))
    case("render check: a summary total that is not the sum shows the summary's number", "run", rc["odd-total-mismatch"]["card_value_vs_holdings"]["agree"] is False, "card disagrees with the holdings", json.dumps(rc["odd-total-mismatch"]["card_value_vs_holdings"]))

    failed = [x for x in RESULTS if x["result"] != "ok"]
    doc = {"recipe": SLUG, "script_under_test": "run audit, the page port and the render check", "cases": len(RESULTS), "breaks": sum(x["kind"] == "break" for x in RESULTS),
           "passed": len(RESULTS) - len(failed), "failed": len(failed), "results": RESULTS,
           "did_not_test": ["a live run", "a browser", "Chart.js", "documents with more than a few dozen holdings", "tickers with non-BMP characters"]}
    if not a.no_write:
        d_ = REPO / "logs" / SLUG
        d_.mkdir(parents=True, exist_ok=True)
        (d_ / "run-audit-self-test-results.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
        L = ["# Self-test results: run audit, page port and render check of portfolio-dashboard", "",
             f"{doc['passed']} of {doc['cases']} cases passed; {doc['breaks']} are deliberate attempts to break the scripts.", "",
             "| Case | Kind | Expected | Saw | Result |", "|---|---|---|---|---|"]
        L += [f"| {x['case']} | {x['kind']} | {x['expected']} | {x['saw']} | {x['result']} |" for x in RESULTS]
        L += ["", "## Did not test", ""] + [f"- {x}" for x in doc["did_not_test"]] + [""]
        (d_ / "run-audit-self-test-results.md").write_text("\n".join(L), encoding="utf-8")
    for x in failed:
        print("FAILED:", x)
    print(f"{doc['passed']} of {doc['cases']} cases passed ({doc['breaks']} deliberate breaks)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
