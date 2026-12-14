"""Purpose: Self-test for steps 2 and 3 of recipes/portfolio-dashboard.md (ingest and validate data shape). Each case works in a
scratch copy, changes one thing, and states what the script must then do. The cases that try to break the scripts are marked BREAK.
Input: the committed sample inputs, the recipe, the workflow it declares, and the two scripts.
Output: logs/portfolio-dashboard/ingest-self-test-results.json and .md unless --no-write.
Side effects: writes only to a temporary directory and, unless --no-write, the two result files. No network.
Idempotent: Yes (results carry no clock).
Errors: exit 1 if any case fails.
Did not test: a live run; real portfolio data; a very large document; files with a byte-order mark; a manifest that lists a file twice.
Recipe: recipes/portfolio-dashboard.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SLUG = "portfolio-dashboard"
REPO = Path(__file__).resolve().parents[2]
INGEST = REPO / "scripts" / "ingest" / f"{SLUG}-ingest-inputs.py"
VALIDATE = REPO / "scripts" / "gigo" / f"{SLUG}-validate-data-shape.py"
RESULTS: list[dict[str, Any]] = []


def run(cmd: list[str]) -> tuple[int, str]:
    r = subprocess.run([sys.executable] + cmd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def case(name: str, kind: str, ok: bool, expected: str, saw: str) -> None:
    RESULTS.append({"case": name, "kind": kind, "expected": expected, "saw": saw, "result": "ok" if ok else "FAILED"})


def scratch() -> tuple[Path, Path]:
    """A scratch repo (recipe, workflow, logs) and a scratch raw dir copied from the committed inputs."""
    td = Path(tempfile.mkdtemp(prefix="dash-selftest-"))
    (td / "recipes").mkdir()
    shutil.copy(REPO / "recipes" / f"{SLUG}.md", td / "recipes")
    wf_rel = re.search(r"^\| Original workflow JSON \| JSON \| `([^`]+)` \|", (REPO / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8"), re.M).group(1)  # type: ignore[union-attr]
    (td / wf_rel).parent.mkdir(parents=True)
    shutil.copy(REPO / wf_rel, td / wf_rel)
    (td / "logs").mkdir()
    raw = td / "data" / "raw" / SLUG
    shutil.copytree(REPO / "data" / "raw" / SLUG / "sample", raw / "sample")
    shutil.copy(REPO / "data" / "raw" / SLUG / "run-envelope.json", raw / "run-envelope.json")
    return td, raw


def reseal(raw: Path, set_name: str) -> None:
    """Make the manifest agree with a file we changed on purpose, so the change reaches the step under test."""
    m = json.loads((raw / "sample" / "manifest.json").read_text(encoding="utf-8"))
    p = raw / "sample" / set_name / "portfolio-summary.json"
    m["files"][f"{set_name}/portfolio-summary.json"]["sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
    (raw / "sample" / "manifest.json").write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8")


def ingest(td: Path, raw: Path, *extra: str) -> tuple[int, str]:
    return run([str(INGEST), "--sample", "--repo", str(td), "--raw-dir", str(raw), "--now", "2026-12-13T00:00:00Z", *extra])


def validate_doc(doc: Any) -> tuple[int, str, dict[str, Any]]:
    """Seal a document into a scratch copy as the set `clean`, ingest it, validate it, return the exit code, output and validated.json."""
    td, raw = scratch()
    (raw / "sample" / "clean" / "portfolio-summary.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    reseal(raw, "clean")
    ingest(td, raw, "--set", "clean")
    out = td / "verified"
    code, text = run([str(VALIDATE), "--set", "clean", "--raw-dir", str(raw), "--out-dir", str(out)])
    v = json.loads((out / "clean" / "validated.json").read_text(encoding="utf-8"))
    shutil.rmtree(td)
    return code, text, v


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    base = json.loads((REPO / "data" / "raw" / SLUG / "sample" / "clean" / "portfolio-summary.json").read_text(encoding="utf-8"))

    td, raw = scratch()
    code, out = ingest(td, raw)
    case("baseline: all 12 sets ingest", "run", code == 0 and "12" not in out.split("rejected")[0] and out.count("1 ingested, 0 rejected") == 12, "exit 0, 12 sets ingested", f"exit {code}, {out.count('1 ingested, 0 rejected')} sets")
    a1 = (raw / "ingest" / "clean" / "ingested.json").read_bytes()
    ingest(td, raw)
    case("rerun is byte-identical", "run", a1 == (raw / "ingest" / "clean" / "ingested.json").read_bytes(), "same bytes", "same" if a1 == (raw / "ingest" / "clean" / "ingested.json").read_bytes() else "different")
    sc = json.loads((raw / "ingest" / "source-check.json").read_text(encoding="utf-8"))
    st = {s["node"]: s["status"] for s in sc["sources"]}
    case("every source is named with a status; none performed", "run", st == {"Webhook": "approval-required", "Call Portfolio Price Fetcher": "approval-required",
         "Generate HTML Dashboard (page script)": "approval-required", "Generate HTML Dashboard": "available", "Respond to Webhook": "skipped"}
         and all(not s["live_call_performed"] for s in sc["sources"]), "five rows, three approval-required, none live", json.dumps(st))
    shutil.rmtree(td)

    # BREAK: tampered file
    td, raw = scratch()
    p = raw / "sample" / "clean" / "portfolio-summary.json"
    p.write_text(p.read_text(encoding="utf-8").replace("504.5625", "504.5626"), encoding="utf-8")
    code, out = ingest(td, raw, "--set", "clean")
    case("BREAK: one digit changed after freezing", "break", code == 1 and "differs from the SHA-256" in (raw / "ingest" / "clean" / "ingest-audit.md").read_text(encoding="utf-8"), "exit 1, reject names the SHA-256", f"exit {code}")
    shutil.rmtree(td)
    td, raw = scratch()
    m = json.loads((raw / "sample" / "manifest.json").read_text(encoding="utf-8")); del m["files"]["clean/portfolio-summary.json"]
    (raw / "sample" / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    code, out = ingest(td, raw, "--set", "clean")
    case("BREAK: file not listed in the manifest", "break", code == 1 and "not listed" in (raw / "ingest" / "clean" / "ingest-audit.md").read_text(encoding="utf-8"), "exit 1, 'not listed'", f"exit {code}")
    shutil.rmtree(td)
    td, raw = scratch()
    (raw / "sample" / "clean" / "portfolio-summary.json").write_text("{not json", encoding="utf-8"); reseal(raw, "clean")
    code, out = ingest(td, raw, "--set", "clean")
    case("BREAK: frozen but not valid JSON", "break", code == 1 and "not valid JSON" in (raw / "ingest" / "clean" / "ingest-audit.md").read_text(encoding="utf-8"), "exit 1, 'not valid JSON'", f"exit {code}")
    shutil.rmtree(td)
    td, raw = scratch()
    (raw / "sample" / "clean" / "portfolio-summary.json").unlink()
    code, out = ingest(td, raw, "--set", "clean")
    case("BREAK: listed file missing", "break", code == 1 and "missing" in (raw / "ingest" / "clean" / "ingest-audit.md").read_text(encoding="utf-8"), "exit 1, 'missing'", f"exit {code}")
    shutil.rmtree(td)
    for label, patch in [("live_calls_approved true", {"live_calls_approved": True}), ("mode live", {"mode": "live"})]:
        td, raw = scratch()
        env = json.loads((raw / "run-envelope.json").read_text(encoding="utf-8")); env.update(patch)
        (raw / "run-envelope.json").write_text(json.dumps(env), encoding="utf-8")
        code, out = ingest(td, raw)
        case(f"BREAK: envelope with {label}", "break", code == 1 and "STOP" in out, "exit 1 and a STOP line", f"exit {code}")
        shutil.rmtree(td)
    td, raw = scratch()
    (raw / "run-envelope.json").unlink()
    code, out = ingest(td, raw)
    case("BREAK: no run envelope", "break", code == 1 and "STOP" in out, "exit 1 and a STOP line", f"exit {code}")
    shutil.rmtree(td)
    td, raw = scratch()
    (raw / "sample" / "manifest.json").unlink()
    code, out = ingest(td, raw)
    case("BREAK: no manifest", "break", code == 1 and "manifest" in out, "exit 1, names the manifest", f"exit {code}")
    shutil.rmtree(td)
    td, raw = scratch()
    wf = next((td / "data").rglob("Portfolio_Dashboard_code.json")); w = json.loads(wf.read_text(encoding="utf-8"))
    w["nodes"] = [n for n in w["nodes"] if n["name"] != "Respond to Webhook"]; wf.write_text(json.dumps(w), encoding="utf-8")
    code, out = ingest(td, raw)
    case("BREAK: workflow without its Respond to Webhook node", "break", code == 1 and "Respond to Webhook" in out, "exit 1, names the node", f"exit {code}")
    shutil.rmtree(td)
    td, raw = scratch()
    code, out = ingest(td, raw, "--set", "nope")
    case("BREAK: a set that has no folder", "break", code == 2, "exit 2", f"exit {code}")
    shutil.rmtree(td)

    # step 3
    import copy
    code, out, v = validate_doc(base)
    case("step 3: the clean summary is promoted", "run", code == 0 and v["document"] == base and v["record_count"] == 5 and not v["rejects"], "promoted, 5 holdings", f"exit {code}, {v['record_count']} holdings, {len(v['rejects'])} rejects")
    d = copy.deepcopy(base); del d["stocks"][2]["gainLoss"]
    code, out, v = validate_doc(d)
    case("BREAK: a holding without gainLoss", "break", code == 1 and v["document"] is None and "stocks[2].gainLoss" in v["missing_fields"], "rejected, names stocks[2].gainLoss", f"exit {code}, missing {v['missing_fields']}")
    d = copy.deepcopy(base); del d["summary"]["lastUpdatedFormatted"]
    code, out, v = validate_doc(d)
    case("BREAK: a summary without lastUpdatedFormatted", "break", code == 1 and "summary.lastUpdatedFormatted" in v["missing_fields"], "rejected, names the field", f"exit {code}, missing {v['missing_fields']}")
    d = copy.deepcopy(base); del d["summary"]
    code, out, v = validate_doc(d)
    case("BREAK: no summary object", "break", code == 1 and "summary" in v["missing_fields"], "rejected, names summary", f"exit {code}")
    for val, label in [("N/A", "text"), (None, "null"), (True, "true"), ("", "empty text"), ([], "an empty list")]:
        d = copy.deepcopy(base); d["stocks"][0]["currentValue"] = val
        code, out, v = validate_doc(d)
        case(f"BREAK: currentValue is {label}", "break", code == 1 and v["parse_errors"], "rejected as not reading as a number", f"exit {code}, parse_errors {len(v['parse_errors'])}")
    for val, label in [("12abc", "text starting with a number"), ("-15.00", "numeric text"), (" 7", "text with a leading space"), (1e21, "a huge number"), ("Infinity", "Infinity")]:
        d = copy.deepcopy(base); d["stocks"][0]["currentValue"] = val
        code, out, v = validate_doc(d)
        case(f"currentValue is {label}: it reads as a number, so it is promoted", "run", code == 0 and v["document"] is not None, "promoted (parseFloat reads it)", f"exit {code}")
    d = copy.deepcopy(base); d["stocks"] = "NVDA"
    code, out, v = validate_doc(d)
    case("BREAK: stocks is text", "break", code == 1 and any("not a list" in r["reason"] for r in v["rejects"]), "rejected, 'not a list'", f"exit {code}")
    d = copy.deepcopy(base); d["stocks"][1] = None
    code, out, v = validate_doc(d)
    case("BREAK: a holding that is null", "break", code == 1 and any("not an object" in r["reason"] for r in v["rejects"]), "rejected, 'not an object'", f"exit {code}")
    d = copy.deepcopy(base); d["stocks"][0]["ticker"] = ""
    code, out, v = validate_doc(d)
    case("BREAK: an empty ticker", "break", code == 1 and any("non-empty" in r["reason"] for r in v["rejects"]), "rejected, 'non-empty text'", f"exit {code}")
    d = copy.deepcopy(base); d["stocks"] = []
    code, out, v = validate_doc(d)
    case("an empty stocks list has a shape the node handles: promoted with a note", "run", code == 0 and v["document"] is not None and v["notes"], "promoted, one note", f"exit {code}, notes {len(v['notes'])}")
    d = copy.deepcopy(base); d["stocks"][0]["somethingNew"] = 1; d["extra"] = 2; del d["stocks"][0]["costBasis"]; del d["summary"]["totalStocks"]
    code, out, v = validate_doc(d)
    case("fields the node never reads are not required (and extras are ignored)", "run", code == 0 and v["document"] is not None, "promoted", f"exit {code}")
    code, out, v = validate_doc([1, 2])
    case("BREAK: the document is a list", "break", code == 1 and any("not an object" in r["reason"] for r in v["rejects"]), "rejected", f"exit {code}")

    failed = [r for r in RESULTS if r["result"] != "ok"]
    doc = {"recipe": SLUG, "script_under_test": "steps 2 and 3", "cases": len(RESULTS), "breaks": sum(r["kind"] == "break" for r in RESULTS),
           "passed": len(RESULTS) - len(failed), "failed": len(failed), "results": RESULTS,
           "did_not_test": ["a live run", "real portfolio data", "a very large document", "files with a byte-order mark", "a manifest that lists a file twice"]}
    if not a.no_write:
        d_ = REPO / "logs" / SLUG
        d_.mkdir(parents=True, exist_ok=True)
        (d_ / "ingest-self-test-results.json").write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
        L = ["# Self-test results: steps 2 and 3 of portfolio-dashboard", "",
             f"{doc['passed']} of {doc['cases']} cases passed; {doc['breaks']} are deliberate attempts to break the scripts.", "",
             "| Case | Kind | Expected | Saw | Result |", "|---|---|---|---|---|"]
        L += [f"| {r['case']} | {r['kind']} | {r['expected']} | {r['saw']} | {r['result']} |" for r in RESULTS]
        L += ["", "## Did not test", ""] + [f"- {x}" for x in doc["did_not_test"]] + [""]
        (d_ / "ingest-self-test-results.md").write_text("\n".join(L), encoding="utf-8")
    for r in failed:
        print("FAILED:", r)
    print(f"{doc['passed']} of {doc['cases']} cases passed ({doc['breaks']} deliberate breaks)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
