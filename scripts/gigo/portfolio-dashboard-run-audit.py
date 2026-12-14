"""Purpose: Run audit across steps 1 to 6 of recipes/portfolio-dashboard.md: compare what each step left behind with what the
steps before it handed over, and compare the page step 5 wrote with the Portfolio Price Fetcher's own numbers. Every comparison
names both sides and shows both values, and is agrees, differs or not available. The audit never says pass.
Input: for each set, data/raw/portfolio-dashboard/sample/<set>/portfolio-summary.json and the manifest; step 2's
       ingest/<set>/ingested.json; data/verified/portfolio-dashboard/<set>/ (validated.json, quality-checked.json,
       dashboard.html); the step-5 log in logs/; render-check.json; and the Python port (only to render the raw document where
       step 5 stopped, to confirm a step-4 reject is real).
       The page is read with an HTML parser written here, independent of the port: table cells, card values, the headline badge,
       the chart script's numbers and the footer date are read from the page's text and compared with the fetcher's numbers.
Output: data/verified/portfolio-dashboard/<set>/run-audit.json and run-audit.md, and run-audit-summary.md across sets.
Side effects: writes those files unless --no-write. No network, no model call, no node.
Idempotent: Yes; byte-identical files for the same inputs.
Errors: exit 1 only if a set's files are missing or unreadable in a way that stops the comparison from being made at all (conformance);
        a difference is reported, never an exit code. Exit 2 is argparse.
What it does not do: judge a difference. A person reads each row. A comparison is `not available` where the file it needs was never
        made for that set (step 5 did not run; step 4 did not run); that is stated, not hidden.
Recipe: recipes/portfolio-dashboard.md
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

SLUG = "portfolio-dashboard"
REPO = Path(__file__).resolve().parents[2]
TOL = 0.0006


class Page(HTMLParser):
    """Reads only what the audit compares: body table cells, card values, the badge, the inline scripts, the footer date."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.cells: list[str] = []
        self.cards: list[str] = []
        self.badge = ""
        self.scripts: list[str] = []
        self.footer: list[str] = []
        self._stack: list[list[Any]] = []  # [tag, class, text so far]; text goes to every open element
        self._tbody = False
        self._script = False

    def handle_starttag(self, tag: str, attrs: list) -> None:
        d = dict(attrs)
        self._stack.append([tag, d.get("class") or "", []])
        if tag == "tbody":
            self._tbody = True
        if tag == "script" and not d.get("src"):
            self._script = True
            self.scripts.append("")

    def handle_endtag(self, tag: str) -> None:
        if not self._stack:
            return
        top = self._stack.pop()
        text = "".join(top[2]).strip()
        if tag == "td" and self._tbody:
            self.cells.append(text)
        elif tag == "div" and "card-value" in top[1]:
            self.cards.append(text)
        elif tag == "div" and "status-badge" in top[1]:
            self.badge = text
        elif tag == "p" and text.startswith("Last updated:"):
            self.footer.append(text)
        if tag == "tbody":
            self._tbody = False
        if tag == "script":
            self._script = False

    def handle_data(self, data: str) -> None:
        if self._script and self.scripts:
            self.scripts[-1] += data
        for e in self._stack:
            e[2].append(data)


def num(s: str) -> float:
    m = re.search(r"-?[\d,]*\.?\d+", s.replace("$", ""))
    return float(m.group(0).replace(",", "")) if m else float("nan")


def load_port() -> Any:
    p = REPO / "scripts" / "tools" / f"{SLUG}-run-approved-tools.py"
    spec = importlib.util.spec_from_file_location("dashboard_port", p)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def rd(p: Path) -> Any:
    return json.loads(p.read_text(encoding="utf-8"))


def row(rows: list[dict[str, Any]], cid: str, what: str, lname: str, lval: Any, rname: str, rval: Any, same: bool | None, why: str = "") -> None:
    res = "not available" if same is None else ("agrees" if same else "differs")
    rows.append({"id": cid, "comparison": what, "left_name": lname, "left": lval, "right_name": rname, "right": rval, "result": res, "note": why})


def audit_set(s: str, raw: Path, ver: Path, logs: Path, port: Any, manifest: dict[str, Any], render: dict[str, Any]) -> list[dict[str, Any]]:
    R: list[dict[str, Any]] = []
    src = raw / "sample" / s / "portfolio-summary.json"
    doc = rd(src)
    ing = rd(raw / "ingest" / s / "ingested.json")
    v3 = rd(ver / s / "validated.json")
    q = rd(ver / s / "quality-checked.json") if (ver / s / "quality-checked.json").exists() else None
    pg_path = ver / s / "dashboard.html"
    page = pg_path.read_text(encoding="utf-8") if pg_path.exists() else None
    stocks = doc.get("stocks") if isinstance(doc.get("stocks"), list) else []
    na = "the step that makes it did not run for this set"

    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    row(R, "C01", "the file's SHA-256 against the manifest", "file on disk", digest[:12], "manifest.json", manifest["files"][f"{s}/portfolio-summary.json"]["sha256"][:12],
        digest == manifest["files"][f"{s}/portfolio-summary.json"]["sha256"])
    row(R, "C02", "step 2's recorded SHA-256 against the file", "step 2 ingested.json", ing["records"][0]["sha256"][:12] if ing["records"] else None, "file on disk", digest[:12],
        (ing["records"][0]["sha256"] == digest) if ing["records"] else None, "" if ing["records"] else "step 2 ingested nothing")
    row(R, "C03", "step 3's promoted document against step 2's", "step 3 document", "present" if v3["document"] is not None else "none (rejected)", "step 2 body",
        "present" if ing["records"] else "none",
        (v3["document"] == ing["records"][0]["body"]) if (v3["document"] is not None and ing["records"]) else None, "" if v3["document"] is not None else "step 3 rejected the set")
    row(R, "C04", "step 3's holding count against the document", "step 3 record_count", v3["record_count"], "the document's stocks list", len(stocks), v3["record_count"] == len(stocks))
    row(R, "C05", "step 4's holding count against step 3's", "step 4 record_count", q["record_count"] if q else None, "step 3 record_count", v3["record_count"],
        (q["record_count"] == v3["record_count"]) if q else None, "" if q else na)
    if q:
        idx = {int(re.search(r"\[(\d+)\]", r["where"]).group(1)) for r in q["rejects"]}  # type: ignore[union-attr]
        row(R, "C06", "step 4's verified plus rejected holdings against the count", "verified_count + rejected holdings", q["verified_count"] + len(idx), "record_count", q["record_count"],
            q["verified_count"] + len(idx) == q["record_count"])
    else:
        row(R, "C06", "step 4's verified plus rejected holdings against the count", "verified_count + rejected holdings", None, "record_count", None, None, na)
    tl = next(iter(sorted(logs.glob(f"{SLUG}-run-approved-tools-*-{s}.json"))[-1:]), None)
    row(R, "C07", "step 5's log names this set and its page", "step 5 log fixture_set", rd(tl)["fixture_set"] if tl else None, "this set", s, (rd(tl)["fixture_set"] == s) if tl else None, "" if tl else na)
    if page is not None and v3["document"] is not None:
        row(R, "C08", "step 5's page against what the port makes from step 3's document", "dashboard.html (characters)", len(page), "port output (characters)",
            len(port.render_dashboard(v3["document"])), page == port.render_dashboard(v3["document"]))
    else:
        row(R, "C08", "step 5's page against what the port makes from step 3's document", "dashboard.html", None, "port output", None, None, na)
    rrow = next((r for r in render.get("sets", []) if r["set"] == s), None)
    if page is not None and rrow and "throws" not in rrow:
        row(R, "C09", "the render check's page length against the page on disk", "render-check.json", rrow["page"], "dashboard.html", f"{len(page)} characters", rrow["page"] == f"{len(page)} characters")
    else:
        row(R, "C09", "the render check's page length against the page on disk", "render-check.json", rrow["page"] if rrow and "page" in rrow else None, "dashboard.html", None, None, na)

    # step 4's statements against the page the original would return (rendered from the raw document, so a stopped set is covered too)
    try:
        probe = port.render_dashboard(doc)
    except port.JsThrow:
        probe = ""
    if q:
        for k, r in enumerate(q["rejects"]):
            row(R, f"Q{k + 1:02d}", "a ticker step 4 rejected really is in the page unchanged", f"step 4 reject {r['where']}", r["ticker"], "the page the original would return", "contains it verbatim" if r["ticker"] in probe else "does not contain it",
                r["ticker"] in probe)

    # the page against the fetcher's numbers
    if page is None or not stocks or not isinstance(doc.get("summary"), dict):
        for cid, what in [("P01", "table rows against holdings"), ("P02", "each ticker cell against the fetcher's ticker"), ("P03", "each value cell against currentValue"),
                          ("P04", "each gain cell and arrow against gainLoss"), ("P05", "each percent cell against gainLossPct"), ("P06", "card: portfolio value against totalCurrentValue"),
                          ("P07", "card: total cost against totalCostBasis"), ("P08", "card: gain against totalGainLoss"), ("P09", "card: holdings against the list's length"),
                          ("P10", "the UP or DOWN badge against totalGainLoss"), ("P11", "the chart's values against currentValue"), ("P12", "the footer date against lastUpdatedFormatted")]:
            row(R, cid, what, "the page", None, "the fetcher's summary", None, None, na if page is None else "the document has no holdings or no summary, so the node's own page has none of these")
        return R
    P = Page()
    P.feed(page)
    P.close()
    rows_ = [P.cells[i:i + 7] for i in range(0, len(P.cells), 7)]
    row(R, "P01", "table rows against holdings", "rows in the page", len(rows_), "holdings in the fetcher's summary", len(stocks), len(rows_) == len(stocks))
    pairs = list(zip(rows_, stocks))
    row(R, "P02", "each ticker cell against the fetcher's ticker", "ticker cells", [r[0] for r in rows_], "fetcher tickers", [t["ticker"] for t in stocks], [r[0] for r in rows_] == [t["ticker"] for t in stocks])
    row(R, "P03", "each value cell against currentValue", "value cells", [r[4] for r in rows_], "fetcher currentValue", [t["currentValue"] for t in stocks],
        len(rows_) == len(stocks) and all(abs(num(r[4]) - float(t["currentValue"])) < TOL for r, t in pairs))
    row(R, "P04", "each gain cell and arrow against gainLoss", "gain cells", [r[5] for r in rows_], "fetcher gainLoss", [t["gainLoss"] for t in stocks],
        len(rows_) == len(stocks) and all(abs(num(r[5]) - abs(float(t["gainLoss"]))) < TOL and (r[5].startswith("↑") == (float(t["gainLoss"]) >= 0)) for r, t in pairs))
    row(R, "P05", "each percent cell against gainLossPct", "percent cells", [r[6] for r in rows_], "fetcher gainLossPct", [t["gainLossPct"] for t in stocks],
        len(rows_) == len(stocks) and all(abs(num(r[6]) - float(t["gainLossPct"])) < 0.0001 for r, t in pairs), "the page drops trailing zeros (-15.00 shows as -15%); the numbers are compared, not the text")
    sm = doc["summary"]
    for cid, what, i, key in [("P06", "card: portfolio value against totalCurrentValue", 0, "totalCurrentValue"), ("P07", "card: total cost against totalCostBasis", 1, "totalCostBasis")]:
        row(R, cid, what, "card text", P.cards[i] if len(P.cards) > i else None, f"fetcher {key}", sm[key], (len(P.cards) > i) and abs(num(P.cards[i]) - float(sm[key])) < TOL)
    g = P.cards[2] if len(P.cards) > 2 else ""
    row(R, "P08", "card: gain against totalGainLoss", "card text", g, "fetcher totalGainLoss", sm["totalGainLoss"],
        bool(g) and abs(num(g) - abs(float(sm["totalGainLoss"]))) < TOL and (g.startswith("+") == (float(sm["totalGainLoss"]) >= 0)))
    row(R, "P09", "card: holdings against the list's length", "card text", P.cards[3] if len(P.cards) > 3 else None, "holdings in the fetcher's summary", len(stocks),
        len(P.cards) > 3 and P.cards[3] == str(len(stocks)))
    up = float(sm["totalGainLoss"]) >= 0
    row(R, "P10", "the UP or DOWN badge against totalGainLoss", "badge text", P.badge[:40], "fetcher totalGainLoss", sm["totalGainLoss"], ("UP" if up else "DOWN") in P.badge)
    chart = next((t for t in P.scripts if "new Chart" in t), "")
    m = re.search(r"data:\s*\[([^\]]*)\]", chart)
    vals = [x for x in (m.group(1).split(",") if m else [])]
    row(R, "P11", "the chart's values against currentValue", "chart data", vals, "fetcher currentValue", [t["currentValue"] for t in stocks],
        len(vals) == len(stocks) and all(abs(num(v) - float(t["currentValue"])) < TOL for v, t in zip(vals, stocks)) if m else False,
        "" if m else "no inline script holds the chart data")
    row(R, "P12", "the footer date against lastUpdatedFormatted", "footer", P.footer[0] if P.footer else None, "fetcher lastUpdatedFormatted", sm["lastUpdatedFormatted"],
        bool(P.footer) and P.footer[0] == "Last updated: " + str(sm["lastUpdatedFormatted"]))

    if q:
        for k, f in enumerate(x for x in q["flags"] if x["code"] == "total-not-sum"):
            card = P.cards[0] if P.cards else ""
            row(R, f"T{k + 1:02d}", "a total step 4 said is not the sum: the page shows the summary's number", f"step 4 flag {f['where']}", f["found"], "the page's card", card,
                abs(num(card) - float(f["found"])) < TOL)
    return R


def md(s: str, rows: list[dict[str, Any]]) -> str:
    c = {k: sum(r["result"] == k for r in rows) for k in ("agrees", "differs", "not available")}
    L = [f"# Run audit: {SLUG}, set `{s}`", "",
         f"{len(rows)} comparisons: {c['agrees']} agree, {c['differs']} differ, {c['not available']} not available. This audit does not say pass; a person reads each row.", "",
         "| # | Comparison | Left | Right | Result |", "|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['id']} | {r['comparison']} | {r['left_name']}: {json.dumps(r['left'], ensure_ascii=False)} | {r['right_name']}: {json.dumps(r['right'], ensure_ascii=False)} | **{r['result']}**{(' (' + r['note'] + ')') if r['note'] else ''} |")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--set", dest="sets", default="all")
    ap.add_argument("--raw-dir", default=str(REPO / "data" / "raw" / SLUG))
    ap.add_argument("--verified-dir", default=str(REPO / "data" / "verified" / SLUG))
    ap.add_argument("--log-dir", default=str(REPO / "logs"))
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    raw, ver, logs = Path(a.raw_dir), Path(a.verified_dir), Path(a.log_dir)
    port = load_port()
    manifest = rd(raw / "sample" / "manifest.json")
    render = rd(ver / "render-check.json") if (ver / "render-check.json").exists() else {}
    names = sorted({v["set"] for v in manifest["files"].values()})
    wanted = names if a.sets == "all" else [a.sets]
    summary = ["# Run audit summary: portfolio-dashboard", "", "| Set | Comparisons | Agree | Differ | Not available |", "|---|---|---|---|---|"]
    bad = 0
    for s in wanted:
        try:
            rows = audit_set(s, raw, ver, logs, port, manifest, render)
        except (OSError, ValueError, KeyError) as e:
            print(f"set {s}: cannot compare ({e!r})")
            bad += 1
            continue
        c = {k: sum(r["result"] == k for r in rows) for k in ("agrees", "differs", "not available")}
        summary.append(f"| {s} | {len(rows)} | {c['agrees']} | {c['differs']} | {c['not available']} |")
        print(f"set {s}: {len(rows)} comparisons, {c['agrees']} agree, {c['differs']} differ, {c['not available']} not available")
        if not a.no_write:
            (ver / s / "run-audit.json").write_text(json.dumps({"recipe": SLUG, "set": s, "counts": c, "rows": rows}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            (ver / s / "run-audit.md").write_text(md(s, rows), encoding="utf-8")
    if not a.no_write and a.sets == "all":
        (ver / "run-audit-summary.md").write_text("\n".join(summary) + "\n\nEach set's rows are in `<set>/run-audit.md`. A difference is a thing to read, not a verdict.\n", encoding="utf-8")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
