"""Purpose: Check that the Python port of Generate HTML Dashboard (scripts/tools/portfolio-dashboard-run-approved-tools.py)
does what the workflow's own JavaScript does, by running that JavaScript in Node on the same inputs and comparing.
Input: the workflow JSON the recipe declares (its Generate HTML Dashboard node's jsCode), every set in
       data/raw/portfolio-dashboard/sample/manifest.json (the document as frozen, whether or not later steps accept it),
       and `node` on the PATH.
Output: one row per set: the original's page and the port's page compared byte for byte, or both throwing, or a
        difference; printed, and written as JSON with --out. The pages are not written anywhere.
Side effects: runs `node` on a temporary copy of the node's code; nothing else. No network.
Idempotent: Yes.
Errors: exit 1 if any set differs (one side throws and the other does not, or the pages differ); exit 2 if node or the
        workflow is missing.
What it does not check: that the page is a good page (that is the render check); that a browser draws the chart (the
        Chart.js script is not loaded); the original's text for an error (only that both throw).
Recipe: recipes/portfolio-dashboard.md
"""

from __future__ import annotations

import argparse
import importlib.util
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
HARNESS = r"""
const fs = require('fs');
const code = fs.readFileSync(process.argv[2], 'utf8');
const input = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
try {
  const fn = new Function('$input', code);
  const out = fn({ all: () => [{ json: input }] });
  process.stdout.write(JSON.stringify({ ok: true, html: out[0].json.html }));
} catch (e) {
  process.stdout.write(JSON.stringify({ ok: false, error: String(e && e.message || e) }));
}
"""


def load_port() -> Any:
    p = REPO / "scripts" / "tools" / f"{SLUG}-run-approved-tools.py"
    spec = importlib.util.spec_from_file_location("dashboard_port", p)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def original_code(workflow: Path) -> str:
    wf = json.loads(workflow.read_text(encoding="utf-8"))
    return next(n["parameters"]["jsCode"] for n in wf["nodes"] if n["name"] == "Generate HTML Dashboard")


def run_original(node: str, code_path: Path, doc_path: Path, harness: Path) -> dict[str, Any]:
    r = subprocess.run([node, str(harness), str(code_path), str(doc_path)], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        return {"ok": False, "error": f"node exited {r.returncode}: {r.stderr.strip()[:200]}"}
    return json.loads(r.stdout)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sample-dir", default=str(REPO / "data" / "raw" / SLUG / "sample"))
    ap.add_argument("--workflow", default=None)
    ap.add_argument("--port", default=None, help="a different port file to test (tests only)")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    node = shutil.which("node")
    if not node:
        print("parity stop: node is not on the PATH")
        return 2
    wf_rel = re.search(r"^\| Original workflow JSON \| JSON \| `([^`]+)` \|", (REPO / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8"), re.M).group(1)
    wf = Path(a.workflow) if a.workflow else REPO / wf_rel
    if not wf.exists():
        print(f"parity stop: {wf} is missing")
        return 2
    if a.port:
        spec = importlib.util.spec_from_file_location("dashboard_port_alt", a.port)
        port = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
        spec.loader.exec_module(port)  # type: ignore[union-attr]
    else:
        port = load_port()
    manifest = json.loads((Path(a.sample_dir) / "manifest.json").read_text(encoding="utf-8"))
    sets = sorted({v["set"] for v in manifest["files"].values()})
    rows = []
    with tempfile.TemporaryDirectory() as td:
        tdp = Path(td)
        (tdp / "gen.js").write_text(original_code(wf), encoding="utf-8")
        (tdp / "harness.js").write_text(HARNESS, encoding="utf-8")
        for s in sets:
            doc_path = Path(a.sample_dir) / s / "portfolio-summary.json"
            doc = json.loads(doc_path.read_text(encoding="utf-8"))
            orig = run_original(node, tdp / "gen.js", doc_path, tdp / "harness.js")
            try:
                mine: dict[str, Any] = {"ok": True, "html": port.render_dashboard(doc)}
            except port.JsThrow as e:
                mine = {"ok": False, "error": str(e)}
            if orig["ok"] and mine["ok"]:
                same = orig["html"] == mine["html"]
                row = {"set": s, "original": "page", "port": "page", "result": "identical" if same else "DIFFERENT",
                       "characters": len(orig["html"])}
                if not same:
                    i = next((k for k, (x, y) in enumerate(zip(orig["html"], mine["html"])) if x != y), min(len(orig["html"]), len(mine["html"])))
                    row["first_difference_at"] = i
                    row["original_there"], row["port_there"] = orig["html"][i:i + 60], mine["html"][i:i + 60]
            elif not orig["ok"] and not mine["ok"]:
                row = {"set": s, "original": "throws", "port": "throws", "result": "both throw",
                       "original_error": orig["error"], "port_error": mine["error"]}
            else:
                row = {"set": s, "original": "page" if orig["ok"] else "throws", "port": "page" if mine["ok"] else "throws", "result": "DIFFERENT",
                       "original_error": orig.get("error"), "port_error": mine.get("error")}
            rows.append(row)
    bad = [r for r in rows if r["result"] == "DIFFERENT"]
    doc_out = {"recipe": SLUG, "node_version": subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip(),
               "sets": len(rows), "identical": sum(r["result"] == "identical" for r in rows),
               "both_throw": sum(r["result"] == "both throw" for r in rows), "different": len(bad), "rows": rows}
    for r in rows:
        print(f"{r['set']:<26} {r['result']}")
    print(f"parity: {doc_out['identical']} identical, {doc_out['both_throw']} both throw, {doc_out['different']} different (of {len(rows)}); node {doc_out['node_version']}")
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(doc_out, indent=1) + "\n", encoding="utf-8")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
