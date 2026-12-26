"""Purpose: Self-tests for this recipe's scripts, including deliberate breaks that must be caught.
Input: the repository; breaks are made in a temporary copy only.
Output: logs/<recipe>/self-test-results.json.
Side effects: writes that file unless --no-write; temporary folders are removed.
Idempotent: Yes.
Errors: exit 1 if any test fails.
Recipe: recipes/portfolio-intelligence-agent-complete-with-rag.md
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SLUG = "portfolio-intelligence-agent-complete-with-rag"
REPO = Path(__file__).resolve().parents[2]


def module(layer: str, step: str):
    p = REPO / f"scripts/{layer}/{SLUG}-{step}.py"
    spec = importlib.util.spec_from_file_location(step.replace("-", "_"), p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def tree() -> Path:
    d = Path(tempfile.mkdtemp(prefix="pi-test-"))
    wf = module("tools", "verify-provenance").workflow_path(REPO)
    for p in [wf, REPO / f"recipes/{SLUG}.md", *REPO.glob(f"scripts/*/{SLUG}-*.py"), *(REPO / f"data/raw/{SLUG}").rglob("*.json"),
              *(REPO / f"data/verified/{SLUG}").rglob("*.json"), *REPO.glob(f"logs/{SLUG}-*.json"), *REPO.glob(f"reports/generated/{SLUG}-*.md")]:
        t = d / p.relative_to(REPO)
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, t)
    return d


def run(root: Path, layer: str, step: str, *args: str) -> int:
    return subprocess.run([sys.executable, str(root / f"scripts/{layer}/{SLUG}-{step}.py"), "--repo", str(root), *args], capture_output=True, text=True).returncode


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    results: list[dict] = []

    def test(name: str, ok: bool) -> None:
        results.append({"test": name, "passed": bool(ok)})

    port = module("tools", "run-approved-tools")
    as_of = json.loads((REPO / f"data/raw/{SLUG}/run-envelope.json").read_text())["as_of"]
    docs = {f.parent.name: json.loads(f.read_text()) for f in (REPO / f"data/raw/{SLUG}/sample").glob("*/inputs.json")}
    body = "fixed"
    week = port.run(docs["clean-week"], as_of, body)
    test("toFixed rounds 0.125 up, as JavaScript does", port.fixed(0.125, 2) == "0.13")
    test("parseFloat reads a leading number and gives NaN for text", port.parse_float("40 things") == 40 and port.parse_float("x") != port.parse_float("x"))
    test("clean-week: a return is computed", week["trace"]["Parse Summaries CSV"]["daily_return_pct"] == "0.80")
    test("clean-week: the email still shows 0.00", week["email"]["daily_return_pct"] == "0.00")
    test("clean-week: history loaded but none analysed", week["trace"]["Build Portfolio Analysis"]["historical_analysis"]["days_tracked"] == 0
         and len(week["trace"]["Parse Portfolio History Data"]["history"]) == 35)
    test("clean-week: notes retrieved, rag_used false", week["context_retrieved"] == 7 and week["email"]["rag_used"] is False)
    test("a failed fetch lowers the total", float(port.run(docs["quality-price-fetch-fails"], as_of, body)["email"]["total_value"]) < float(week["email"]["total_value"]))
    test("no prices at all stops the run", port.run(docs["odd-all-prices-fail"], as_of, body)["stopped"] == "No holdings data")

    # The reach test itself must be able to say yes: give it a request that does carry the data.
    original = port.run

    def wired(doc, when, text):
        out = original(doc, when, text)
        if not out["stopped"]:
            out["model_request"] = json.dumps([out["email"]["total_value"], out["trace"]["RAG-Retrieve Context"]["rag_context"]])
        return out

    port.run = wired
    rows = {r["input"]: r for r in port.reach(docs["clean-week"], as_of, body)}
    port.run = original
    test("reach test reports a change when the request does carry prices and notes", rows["quotes"]["model_request_changes"] and rows["knowledge_base_csv"]["model_request_changes"])

    test("all six gates pass on the repository", run(REPO, "tools", "gate-check", "--all") == 0)
    empty = Path(tempfile.mkdtemp(prefix="pi-empty-"))
    gates = module("tools", "gate-check")
    test("every gate fails on an empty tree", not any((c := gates.gate(n, empty)) and all(ok for _, ok in c) for n in gates.NAMES))
    shutil.rmtree(empty)

    def broken(name: str, breaker, layer: str, step: str, *args: str) -> None:
        d = tree()
        breaker(d)
        test(name, run(d, layer, step, *args) != 0)
        shutil.rmtree(d)

    def edit(rel: str, old: str, new: str):
        def f(d: Path) -> None:
            p = d / rel
            text = p.read_text()
            assert old in text, (rel, old)
            p.write_text(text.replace(old, new, 1))
        return f

    base = f"data/raw/{SLUG}"
    broken("break: a changed sample file is rejected", edit(f"{base}/sample/clean-week/inputs.json", "188.4", "188.5"), "ingest", "ingest-inputs")
    broken("break: a live-mode envelope is refused", edit(f"{base}/run-envelope.json", '"sample"', '"live"'), "ingest", "ingest-inputs")
    broken("break: a node missing from the recipe table fails provenance", edit(f"recipes/{SLUG}.md", "| Split Out |", "| Split In |"), "tools", "verify-provenance")
    broken("break: a changed rule in the port is caught by parity", edit(f"scripts/tools/{SLUG}-run-approved-tools.py", "if w > 0.35 else", "if w > 0.25 else"), "tools", "parity-check", "--generated", "100")
    broken("break: a live call in the step 5 log fails gate 5", edit(f"logs/{SLUG}-run-approved-tools-{as_of[:10]}.json", '"executed": false', '"executed": true'), "tools", "gate-check", "--gate", "5")
    broken("break: a missing report fails gate 6", lambda d: (d / f"reports/generated/{SLUG}-{as_of[:10]}-clean-week.md").unlink(), "tools", "gate-check", "--gate", "6")

    passed = sum(r["passed"] for r in results)
    if not a.no_write:
        d = REPO / f"logs/{SLUG}"
        d.mkdir(parents=True, exist_ok=True)
        (d / "self-test-results.json").write_text(json.dumps({"passed": passed, "total": len(results), "results": results}, indent=1) + "\n")
    for r in results:
        print("ok  " if r["passed"] else "FAIL", r["test"])
    print(f"{passed}/{len(results)} passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
