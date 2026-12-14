"""Purpose: Make the frozen sample inputs for recipes/portfolio-dashboard.md: what the Generate HTML Dashboard node is
handed by the workflow it calls (Portfolio Price Fetcher), as {stocks, summary} documents, without a live call.
Input: the Portfolio Price Fetcher's own verified records (data/verified/portfolio-price-fetcher/<set>/validated.json) and its
       step-5 port (scripts/tools/portfolio-price-fetcher-run-approved-tools.py), used as that recipe's step 5 uses them;
       the fetcher's run envelope (as_of).
Output: under data/raw/portfolio-dashboard/:
        run-envelope.json               sample mode, as_of fixed so reruns are byte-identical;
        sample/<set>/portfolio-summary.json   one document per set;
        sample/manifest.json            the SHA-256 of every file, what each set is, and what it exercises.
        Five sets are DERIVED: the fetcher's clean set and its four quality-* sets, run through the fetcher's own
        Calculate Metrics and Aggregate Summary port. Seven sets are INVENTED odd hands (a ticker with an apostrophe, a
        tag, a script-closing tag; a price that is text; an empty list; no summary; totals that disagree with the
        holdings). Every company, ticker and number is invented; each odd file says so.
Side effects: writes those files unless --check. No network, no model call, no credential read.
Idempotent: Yes; byte-identical files on every run.
Errors: exit 1 if a fetcher set the derivation needs is missing or was rejected, or (--check) if a file differs from its
        frozen SHA-256.
Recipe: recipes/portfolio-dashboard.md
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

SLUG = "portfolio-dashboard"
FETCHER = "portfolio-price-fetcher"
REPO = Path(__file__).resolve().parents[2]
DERIVED = ["clean", "quality-duplicate", "quality-far", "quality-missing", "quality-move"]
AS_OF = "2026-12-13T00:00:00Z"
NOTE = "Invented sample for a Mycroft run. Not market data, not a real portfolio."


def load_fetcher_port() -> Any:
    p = REPO / "scripts" / "tools" / f"{FETCHER}-run-approved-tools.py"
    spec = importlib.util.spec_from_file_location("fetcher_step5", p)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def derived_summary(port: Any, set_name: str, fetcher_as_of: str) -> dict[str, Any]:
    """The fetcher's step 5 for one set, exactly as that script builds its output, but returned instead of written."""
    validated = json.loads((REPO / "data" / "verified" / FETCHER / set_name / "validated.json").read_text(encoding="utf-8"))
    if validated["rejects"]:
        raise SystemExit(f"fetcher set {set_name} has rejects; the dashboard is only handed what the fetcher computed")
    order = port.workflow_portfolio(port.declared_workflow())
    holdings = {t: (s, b) for t, s, b in order}
    by_ticker = {r["ticker"]: r for r in validated["records"]}
    stocks = [port.calculate_metrics(by_ticker[t], holdings) for t, _, _ in order if t in by_ticker]
    return port.aggregate_summary(stocks, fetcher_as_of)


def odd_sets(clean: dict[str, Any]) -> dict[str, tuple[dict[str, Any], str]]:
    def base() -> dict[str, Any]:
        d = copy.deepcopy(clean)
        d["_fixture_note"] = NOTE
        return d

    sets: dict[str, tuple[dict[str, Any], str]] = {}
    d = base(); d["stocks"][4]["ticker"] = "AM'D"
    sets["odd-ticker-quote"] = (d, "a ticker containing an apostrophe, which the workflow wraps in single quotes inside the chart's script")
    d = base(); d["stocks"][1]["ticker"] = "<b>MSFT</b>"
    sets["odd-ticker-tag"] = (d, "a ticker containing an HTML tag, which the workflow concatenates into the table unescaped")
    d = base(); d["stocks"][0]["ticker"] = "NV</script>DA"
    sets["odd-ticker-script-close"] = (d, "a ticker containing a closing script tag (no payload), which the workflow concatenates into the page and into the script")
    d = base()
    for k in ("currentPrice", "currentValue", "gainLoss", "gainLossPct"):
        d["stocks"][4][k] = "N/A"
    sets["odd-price-text"] = (d, "one holding whose price, value and gain are the text N/A while the summary is untouched")
    d = base(); d["stocks"] = []
    sets["odd-empty"] = (d, "an empty stocks list: the workflow's own No Data page")
    d = base(); del d["summary"]
    sets["odd-no-summary"] = (d, "no summary object: the workflow reads summary.totalCurrentValue and throws")
    d = base(); d["summary"]["totalCurrentValue"] = "70000.00"
    sets["odd-total-mismatch"] = (d, "a summary total that is not the sum of the holdings (65098.13 in the holdings, 70000.00 in the summary)")
    return sets


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def render_json(doc: Any) -> str:
    return json.dumps(doc, indent=1) + "\n"


def build(out_root: Path) -> dict[str, str]:
    """All the files this script owns, as {relative path: text}."""
    port = load_fetcher_port()
    env_src = json.loads((REPO / "data" / "raw" / FETCHER / "run-envelope.json").read_text(encoding="utf-8"))
    files: dict[str, str] = {}
    sets_meta: dict[str, dict[str, Any]] = {}
    derived: dict[str, dict[str, Any]] = {}
    for s in DERIVED:
        derived[s] = derived_summary(port, s, env_src["as_of"])
        files[f"sample/{s}/portfolio-summary.json"] = render_json(derived[s])
        sets_meta[s] = {"kind": "derived", "from": f"data/verified/{FETCHER}/{s}/validated.json through the fetcher's step-5 port",
                        "exercises": f"what the fetcher hands the dashboard for its set {s}"}
    for name, (doc, why) in odd_sets(derived["clean"]).items():
        files[f"sample/{name}/portfolio-summary.json"] = render_json(doc)
        sets_meta[name] = {"kind": "invented", "from": "the derived clean set, changed in one way", "exercises": why}
    manifest = {"recipe": SLUG, "note": NOTE, "files": {}}
    for rel_path, text in sorted(files.items()):
        set_name = rel_path.split("/")[1]
        manifest["files"][rel_path[len("sample/"):]] = {"sha256": sha256(text.encode("utf-8")), "set": set_name, **sets_meta[set_name]}
    files["sample/manifest.json"] = render_json(manifest)
    files["run-envelope.json"] = render_json({
        "recipe": SLUG, "mode": "sample", "live_calls_approved": False, "as_of": AS_OF,
        "note": "Sample mode: the dashboard is handed frozen summaries, never a live Portfolio Price Fetcher call. as_of fixes the run's date so reruns are byte-identical.",
    })
    return files


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(REPO / "data" / "raw" / SLUG))
    ap.add_argument("--check", action="store_true", help="write nothing; compare every file with what this script makes")
    a = ap.parse_args()
    out = Path(a.out)
    files = build(out)
    if a.check:
        bad = [p for p, t in files.items() if not (out / p).exists() or (out / p).read_text(encoding="utf-8") != t]
        print(f"check: {len(files) - len(bad)} of {len(files)} files match" + (f"; differ or missing: {bad}" if bad else ""))
        return 1 if bad else 0
    for p, t in files.items():
        (out / p).parent.mkdir(parents=True, exist_ok=True)
        (out / p).write_text(t, encoding="utf-8")
    print(f"wrote {len(files)} files under {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
