"""Purpose: Self-test for steps 4, 5 and 6 of recipes/portfolio-dashboard.md (quality check, the page port, the human report and log).
Each case works in a scratch copy, changes one thing, and states what the script must then do. Deliberate attempts to break the
scripts are marked BREAK.
Input: the committed sample inputs and steps 2 to 6.
Output: logs/portfolio-dashboard/quality-report-self-test-results.json and .md unless --no-write.
Side effects: writes only to a temporary directory and, unless --no-write, the two result files. No network.
Idempotent: Yes (results carry no clock).
Errors: exit 1 if any case fails.
Did not test: a live run; real portfolio data; a browser; Chart.js; a portfolio of more than a dozen holdings beyond the eight-colour flag.
Recipe: recipes/portfolio-dashboard.md
"""

from __future__ import annotations

import argparse
import copy
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SLUG = "portfolio-dashboard"
REPO = Path(__file__).resolve().parents[2]
S = REPO / "scripts"
INGEST, VALIDATE = S / "ingest" / f"{SLUG}-ingest-inputs.py", S / "gigo" / f"{SLUG}-validate-data-shape.py"
QUALITY, TOOLS, REPORT = S / "gigo" / f"{SLUG}-transform-quality-check.py", S / "tools" / f"{SLUG}-run-approved-tools.py", S / "tools" / f"{SLUG}-produce-human-report.py"
RESULTS: list[dict[str, Any]] = []
SECTIONS = ["Run summary", "Purpose", "Source inventory", "Inputs used", "Phase-gate results", "Steps completed", "Records seen", "Rejects",
            "Duplicates", "Flags", "Typed TODOs", "Human approvals", "Verified findings", "Inferred findings", "Decision recommendation"]
LOG_FIELDS = ["workflow", "run_id", "mode", "steps_completed", "records_seen", "rejects", "duplicates", "flags", "stop_conditions", "todo_items",
              "source_files", "gate_decisions", "generated_at", "raw_output_paths", "verified_output_paths", "report_path"]


def run(script: Path, *args: str) -> tuple[int, str]:
    r = subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def case(name: str, kind: str, ok: bool, expected: str, saw: str) -> None:
    RESULTS.append({"case": name, "kind": kind, "expected": expected, "saw": saw, "result": "ok" if ok else "FAILED"})


class Work:
    """A scratch tree holding one document as the set `t`, taken through steps 2 to 4 (and 5, 6 on request)."""

    def __init__(self, doc: Any) -> None:
        self.td = Path(tempfile.mkdtemp(prefix="dash-qr-"))
        self.raw, self.ver, self.logs, self.rep = self.td / "raw", self.td / "verified", self.td / "logs", self.td / "reports"
        shutil.copytree(REPO / "data" / "raw" / SLUG / "sample", self.raw / "sample")
        shutil.copy(REPO / "data" / "raw" / SLUG / "run-envelope.json", self.raw / "run-envelope.json")
        shutil.copytree(self.raw / "sample" / "clean", self.raw / "sample" / "t")
        (self.raw / "sample" / "t" / "portfolio-summary.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
        import hashlib
        m = json.loads((self.raw / "sample" / "manifest.json").read_text(encoding="utf-8"))
        m["files"]["t/portfolio-summary.json"] = {"sha256": hashlib.sha256((self.raw / "sample" / "t" / "portfolio-summary.json").read_bytes()).hexdigest(), "set": "t", "kind": "invented", "from": "self-test", "exercises": "self-test"}
        (self.raw / "sample" / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
        self.logs.mkdir()
        shutil.copy(REPO / "logs" / f"{SLUG}-provenance-2026-10-10.json", self.logs)
        run(INGEST, "--sample", "--set", "t", "--raw-dir", str(self.raw), "--now", "2026-12-13T00:00:00Z")
        # source-check.json is written by every ingest run; rerun for all is not needed
        run(VALIDATE, "--set", "t", "--raw-dir", str(self.raw), "--out-dir", str(self.ver))
        self.env = str(self.raw / "run-envelope.json")

    def quality(self) -> tuple[int, dict[str, Any] | None]:
        c, _ = run(QUALITY, "--set", "t", "--verified-dir", str(self.ver), "--envelope", self.env)
        p = self.ver / "t" / "quality-checked.json"
        return c, (json.loads(p.read_text(encoding="utf-8")) if p.exists() else None)

    def tools(self) -> tuple[int, str]:
        return run(TOOLS, "--fixture-set", "t", "--verified-dir", str(self.ver), "--envelope", self.env, "--log-dir", str(self.logs))

    def report(self, *extra: str) -> tuple[int, str]:
        return run(REPORT, "--fixture-set", "t", "--raw-dir", str(self.raw), "--verified-dir", str(self.ver), "--log-dir", str(self.logs), "--report-dir", str(self.rep),
                   "--now", "2026-12-13T12:00:00+00:00", *extra)

    def done(self) -> None:
        shutil.rmtree(self.td)


def codes(q: dict[str, Any]) -> list[str]:
    return [f["code"] for f in q["flags"]]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    base = json.loads((REPO / "data" / "raw" / SLUG / "sample" / "clean" / "portfolio-summary.json").read_text(encoding="utf-8"))

    w = Work(base)
    c, q = w.quality()
    case("step 4 on the clean summary: no reject; only the page claim, the data's age and the printed percent", "run",
         c == 0 and q is not None and not q["rejects"] and sorted(set(codes(q))) == ["data-age", "page-claim", "percent-printed-differently"], "exit 0, three kinds of flag", f"exit {c}, {sorted(set(codes(q))) if q else None}")
    c1, o1 = w.tools()
    page1 = (w.ver / "t" / "dashboard.html").read_bytes()
    w.tools()
    case("step 5 writes the page, twice byte-identical", "run", c1 == 0 and page1 == (w.ver / "t" / "dashboard.html").read_bytes() and len(page1) > 5000, "exit 0, same bytes", f"exit {c1}, {len(page1)} bytes")
    tl = json.loads(next(w.logs.glob(f"{SLUG}-run-approved-tools-*-t.json")).read_text(encoding="utf-8"))
    case("step 5's log names three approval-required handoffs, none approved", "run", len(tl["live_handoffs"]) == 3 and all(not h["approved_for_live_action"] for h in tl["live_handoffs"])
         and tl["approval_id"] is None, "3 handoffs, approved false", json.dumps([h["node"] for h in tl["live_handoffs"]]))
    c2, o2 = w.report()
    rep = next(w.rep.glob("*.md")).read_text(encoding="utf-8")
    log = json.loads(next(w.logs.glob(f"{SLUG}-20*-t.json")).read_text(encoding="utf-8"))
    heads = [l[3:] for l in rep.splitlines() if l.startswith("## ")]
    case("step 6: fifteen sections in order and sixteen log fields in order", "run", c2 == 0 and heads == SECTIONS and list(log) == LOG_FIELDS, "15 sections, 16 fields", f"exit {c2}, {len(heads)} sections, {len(log)} fields")
    case("step 6: no gate is cleared, and the stop condition about unsupported claims is shown triggered by the page's own text", "run",
         log["gate_decisions"] == [] and "Not cleared" in rep and any(s["triggered"] and "unsupported" in s["condition"] for s in log["stop_conditions"]), "no gate decisions; claim condition triggered", f"gate_decisions {log['gate_decisions']}")
    # step 6 rerun identical
    before = (next(w.rep.glob("*.md")).read_bytes(), next(w.logs.glob(f"{SLUG}-20*-t.json")).read_bytes())
    w.report()
    case("step 6 is byte-identical on a rerun with the clock pinned", "run", before == (next(w.rep.glob("*.md")).read_bytes(), next(w.logs.glob(f"{SLUG}-20*-t.json")).read_bytes()), "same bytes", "same")
    # BREAK: tamper the page
    pg = w.ver / "t" / "dashboard.html"; txt = pg.read_text(encoding="utf-8"); pg.write_text(txt.replace("AI Investment Portfolio", "AI Investment Portfolios"), encoding="utf-8")
    c3, o3 = w.report("--no-write")
    case("BREAK: the page is edited after step 5", "break", c3 == 2 and "port makes" in o3, "step 6 refuses, exit 2", f"exit {c3}")
    pg.write_text(txt, encoding="utf-8")
    v = json.loads((w.ver / "t" / "validated.json").read_text(encoding="utf-8")); v["document"]["summary"]["totalReturn"] = "99.99"
    (w.ver / "t" / "validated.json").write_text(json.dumps(v), encoding="utf-8")
    c4, o4 = w.report("--no-write")
    case("BREAK: step 3's document is edited after step 2", "break", c4 == 2 and "not step 2's" in o4, "step 6 refuses, exit 2", f"exit {c4}")
    w.done()

    w = Work(base)
    w.quality()
    env = json.loads(Path(w.env).read_text(encoding="utf-8")); env["live_calls_approved"] = True; Path(w.env).write_text(json.dumps(env), encoding="utf-8")
    c, o = w.report("--no-write")
    case("BREAK: the envelope approves live calls", "break", c == 2, "step 6 refuses, exit 2", f"exit {c}")
    env["live_calls_approved"] = False; Path(w.env).write_text(json.dumps(env), encoding="utf-8")
    (w.td / "gate").mkdir()
    w.done()

    # step 4 cases
    def with_change(fn: Any) -> tuple[int, dict[str, Any] | None, Work]:
        d = copy.deepcopy(base); fn(d); ww = Work(d); c_, q_ = ww.quality(); return c_, q_, ww

    for ch in ["<", ">", "&", '"', "'", "`", "\\", "$", "\n"]:
        c, q, ww = with_change(lambda d, ch=ch: d["stocks"][0].__setitem__("ticker", "AB" + ch + "C"))
        case(f"BREAK: a ticker containing {ch!r} is rejected", "break", c == 1 and q is not None and len(q["rejects"]) == 1 and q["verified_count"] == 4, "exit 1, one reject", f"exit {c}, {len(q['rejects']) if q else None} rejects")
        ww.done()
    c, q, ww = with_change(lambda d: d["stocks"][0].__setitem__("ticker", "brk.b"))
    case("an unusual but safe ticker is flagged, not rejected", "run", c == 0 and "unusual-ticker" in codes(q) and not q["rejects"], "exit 0, unusual-ticker", f"exit {c}, {codes(q)}")
    ww.done()
    c, q, ww = with_change(lambda d: d["summary"].__setitem__("totalCurrentValue", "70000.00"))
    case("BREAK: a total that is not the sum is flagged with both numbers", "break", "total-not-sum" in codes(q) and any(f["found"] == "70000.00" and "65098.12" in f["said"] for f in q["flags"] if f["code"] == "total-not-sum"), "total-not-sum naming 70000.00 and the sum", f"{codes(q)}")
    ww.done()
    c, q, ww = with_change(lambda d: d["stocks"][1].__setitem__("gainLoss", 1))
    case("BREAK: a gain that is not value minus cost is flagged", "break", "gain-not-value-minus-cost" in codes(q), "gain-not-value-minus-cost", f"{codes(q)}")
    ww.done()
    c, q, ww = with_change(lambda d: d["stocks"][1].__setitem__("gainLossPct", "50.00"))
    case("BREAK: a percent that is not gain over cost is flagged", "break", "percent-not-gain-over-cost" in codes(q), "percent-not-gain-over-cost", f"{codes(q)}")
    ww.done()
    c, q, ww = with_change(lambda d: d["stocks"][1].__setitem__("currentValue", 100))
    case("BREAK: a value that is not shares times price is flagged", "break", "value-not-shares-times-price" in codes(q), "value-not-shares-times-price", f"{codes(q)}")
    ww.done()
    c, q, ww = with_change(lambda d: d["stocks"].append(copy.deepcopy(d["stocks"][0])))
    case("BREAK: a ticker twice is a duplicate, flagged", "break", "duplicate-ticker" in codes(q) and q["duplicates"] == [{"ticker": "NVDA", "count": 2}], "duplicate-ticker", f"{codes(q)}")
    ww.done()
    c, q, ww = with_change(lambda d: [d["stocks"].append(dict(copy.deepcopy(d["stocks"][0]), ticker=f"T{i}")) for i in range(4)])
    case("BREAK: nine holdings against eight colours is flagged", "break", "more-holdings-than-colours" in codes(q), "more-holdings-than-colours", f"{codes(q)}")
    ww.done()
    c, q, ww = with_change(lambda d: d["stocks"][0].update(currentValue=0, gainLoss=0, gainLossPct="0.00"))
    case("BREAK: a zero value and zero gain are flagged", "break", {"non-positive-value", "zero-gain-drawn-up"} <= set(codes(q)), "non-positive-value and zero-gain-drawn-up", f"{codes(q)}")
    ww.done()
    c, q, ww = with_change(lambda d: d["stocks"][0].update(gainLossPct="-120.00"))
    case("BREAK: a percent below minus one hundred is flagged", "break", "percent-below-floor" in codes(q), "percent-below-floor", f"{codes(q)}")
    ww.done()
    c, q, ww = with_change(lambda d: d["summary"].update(totalStocks=7))
    case("BREAK: a count that is not the list's length is flagged", "break", "count-not-length" in codes(q), "count-not-length", f"{codes(q)}")
    ww.done()
    c, q, ww = with_change(lambda d: d["summary"].update(lastUpdated="2026-12-13T00:00:00.000Z"))
    case("data of today's date is not flagged as old", "run", "data-age" not in codes(q), "no data-age flag", f"{codes(q)}")
    ww.done()
    c, q, ww = with_change(lambda d: d.update(stocks=[]))
    case("an empty list is flagged as the No Data page", "run", "empty-list" in codes(q), "empty-list", f"{codes(q)}")
    c5, o5 = ww.tools()
    case("step 5 renders the No Data page for an empty list", "run", c5 == 0 and (ww.ver / "t" / "dashboard.html").stat().st_size < 400, "exit 0, a short page", f"exit {c5}")
    ww.done()
    # step 5 refusals
    c, q, ww = with_change(lambda d: d["stocks"][0].__setitem__("ticker", "A'B"))
    c5, o5 = ww.tools()
    case("BREAK: step 5 stops on a set step 4 rejected, and writes no page", "break", c5 == 1 and "step 4 rejected" in o5 and not (ww.ver / "t" / "dashboard.html").exists(), "exit 1, no page", f"exit {c5}")
    ww.done()
    c, q, ww = with_change(lambda d: d.pop("summary"))
    c5, o5 = ww.tools()
    case("BREAK: step 5 stops on a set step 3 rejected, and writes no page", "break", c5 == 1 and not (ww.ver / "t" / "dashboard.html").exists(), "exit 1, no page", f"exit {c5}")
    ww.done()
    w = Work(base)
    c5, o5 = w.tools()
    case("BREAK: step 5 stops when step 4 has not run", "break", c5 == 1 and "run steps 3 and 4" in o5, "exit 1", f"exit {c5}")
    w.done()

    failed = [r for r in RESULTS if r["result"] != "ok"]
    doc = {"recipe": SLUG, "script_under_test": "steps 4, 5 and 6", "cases": len(RESULTS), "breaks": sum(r["kind"] == "break" for r in RESULTS),
           "passed": len(RESULTS) - len(failed), "failed": len(failed), "results": RESULTS,
           "did_not_test": ["a live run", "real portfolio data", "a browser", "Chart.js", "whether the eight-colour flag matches how Chart.js picks colours for a ninth slice"]}
    if not a.no_write:
        d_ = REPO / "logs" / SLUG
        d_.mkdir(parents=True, exist_ok=True)
        (d_ / "quality-report-self-test-results.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
        L = ["# Self-test results: steps 4, 5 and 6 of portfolio-dashboard", "",
             f"{doc['passed']} of {doc['cases']} cases passed; {doc['breaks']} are deliberate attempts to break the scripts.", "",
             "| Case | Kind | Expected | Saw | Result |", "|---|---|---|---|---|"]
        L += [f"| {r['case']} | {r['kind']} | {r['expected']} | {r['saw']} | {r['result']} |" for r in RESULTS]
        L += ["", "## Did not test", ""] + [f"- {x}" for x in doc["did_not_test"]] + [""]
        (d_ / "quality-report-self-test-results.md").write_text("\n".join(L), encoding="utf-8")
    for r in failed:
        print("FAILED:", r)
    print(f"{doc['passed']} of {doc['cases']} cases passed ({doc['breaks']} deliberate breaks)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
