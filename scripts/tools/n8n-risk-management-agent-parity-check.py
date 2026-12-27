"""Purpose: Check that the Python port of the workflow's three code nodes (scripts/tools/n8n-risk-management-agent-run-approved-tools.py)
does what the workflow's own JavaScript does, by running that JavaScript in Node on the same inputs and comparing.
Input: the workflow JSON the recipe declares (the jsCode of Calculate Advanced Risk, Prepare for LLM and Format Report), every set in
       data/raw/n8n-risk-management-agent/sample/manifest.json (the document as frozen, whether or not later steps accept it), 400
       generated single-position cases (seeded, with text, empty, zero, negative, exponent and missing values in every field), and
       `node` on the PATH. Each case runs twice: the model call declined (Format Report's fallback) and a recorded model reply.
Output: one row per set and a summary for the generated cases: the original's output and the port's compared value for value, or
       both throwing with the same message, or a difference; printed, and written as JSON with --out.
Side effects: runs `node` on the node code; nothing else. No network. The clock inside Node is pinned to the run envelope's as_of.
Idempotent: Yes.
Errors: exit 1 if any case differs (one side throws and the other does not, messages differ, or outputs differ); exit 2 if node or the
        workflow is missing.
What it does not check: that the rules are good rules, or that the sheet, the quote API or the model behave as the sample says.
Recipe: recipes/n8n-risk-management-agent.md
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
from pathlib import Path
from typing import Any

SLUG = "n8n-risk-management-agent"
REPO = Path(__file__).resolve().parents[2]
NODES = {"calc": "Calculate Advanced Risk", "prep": "Prepare for LLM", "fmt": "Format Report"}
HARNESS = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const FIXED = input.now, RD = Date;
globalThis.Date = class extends RD { constructor(...a) { if (a.length === 0) super(FIXED); else super(...a); } static now() { return new RD(FIXED).getTime(); } };
const make = code => new Function('$input', '$', code);
const calc = make(input.code.calc), prep = make(input.code.prep), fmt = make(input.code.fmt);
const out = {};
for (const [name, doc] of Object.entries(input.cases)) {
  const items = doc.portfolio_rows.map(r => ({ json: r })), res = {};
  for (const mode of ['pending', 'reply']) {
    try {
      const sheet = nm => { if (nm === 'Get Portfolio from Sheets') return { all: () => items }; throw new Error('unknown node ' + nm); };
      const risks = doc.quotes.map(q => calc({ item: { json: q } }, sheet));
      const preps = risks.map(r => prep({ item: { json: r } }, sheet));
      const reps = risks.map((r, i) => fmt({ item: { json: mode === 'reply' ? doc.recorded_model_reply : {} } }, nm => { if (nm === 'Prepare for LLM') return { item: { json: preps[i] } }; throw new Error('unknown node ' + nm); }));
      res[mode] = { ok: { risks, preps, reps } };
    } catch (e) { res[mode] = { error: String(e.message) }; }
  }
  out[name] = res;
}
process.stdout.write(JSON.stringify(out));
"""


def load_port():
    spec = importlib.util.spec_from_file_location("port", REPO / "scripts/tools/n8n-risk-management-agent-run-approved-tools.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def recipe_workflow_path() -> Path | None:
    m = re.search(r"^\| Original n8n workflow JSON \| JSON \| `([^`]+)` \|", (REPO / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8"), re.M)
    return REPO / m.group(1) if m else None


def generated_cases(n: int = 400, seed: int = 36) -> dict[str, dict[str, Any]]:
    rnd = random.Random(seed)
    nums = ["10", "0", "-5", "250.5", "1e3", " 12 ", "12abc", "0x10", "", "abc", "N/A", ".5", "Infinity", "1e400", "007"]
    def val(kind: str) -> Any:
        r = rnd.random()
        if r < 0.62:
            return f"{rnd.uniform(0.5, 900) if kind != 'shares' else rnd.randint(1, 500)}"[:9]
        if r < 0.72:
            return round(rnd.uniform(1, 400), 2)
        return rnd.choice(nums + [None])
    cases = {}
    for i in range(n):
        t = rnd.choice(["AAA", "BBB", "CCC"])
        row = {"Ticker": t, "Shares": val("shares"), "Avg_Cost": val("cost"), "Portfolio_Value": val("pv")}
        if rnd.random() < 0.05:
            del row["Avg_Cost"]
        gq = {"01. symbol": t if rnd.random() < 0.93 else rnd.choice(["ZZZ", "", None]), "05. price": val("price"), "09. change": rnd.choice(["", "0", None, 0, "abc", "-3.25", "2.5", "0.0000", -1.5, 4])}
        if rnd.random() < 0.04:
            quote: Any = {"Note": "rate limit"}
        elif rnd.random() < 0.03:
            quote = {"Global Quote": {}}
        elif rnd.random() < 0.02:
            quote = {"Global Quote": None}
        else:
            quote = {"Global Quote": gq}
        cases[f"gen-{i:03d}"] = {"portfolio_rows": [row], "quotes": [quote], "recorded_model_reply": rnd.choice(
            [{"choices": [{"message": {"content": "ok text"}}]}, {"choices": [{"message": {"content": ""}}]}, {"choices": []}, {}, {"choices": [{"message": {}}]}])}
    return cases


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", help="write the result as JSON to this path")
    ap.add_argument("--sample-dir", default=str(REPO / f"data/raw/{SLUG}/sample"))
    ap.add_argument("--envelope", default=str(REPO / f"data/raw/{SLUG}/run-envelope.json"))
    ap.add_argument("--generated", type=int, default=400)
    args = ap.parse_args()
    if shutil.which("node") is None:
        print("node is not on the PATH", file=sys.stderr)
        return 2
    wfp = recipe_workflow_path()
    if wfp is None or not wfp.exists():
        print("the workflow the recipe declares is missing", file=sys.stderr)
        return 2
    wf = json.loads(wfp.read_text(encoding="utf-8"))
    code = {k: next(n["parameters"]["jsCode"] for n in wf["nodes"] if n["name"] == nm) for k, nm in NODES.items()}
    port = load_port()
    env = json.loads(Path(args.envelope).read_text(encoding="utf-8")) if Path(args.envelope).exists() else {"as_of": "2026-12-24T00:00:00Z"}
    now_iso = env["as_of"].replace("Z", ".000Z") if "." not in env["as_of"] else env["as_of"]
    sample = Path(args.sample_dir)
    manifest = json.loads((sample / "manifest.json").read_text(encoding="utf-8"))["files"]
    cases = {m["set"]: json.loads((sample / k).read_text(encoding="utf-8")) for k, m in manifest.items()}
    gen = generated_cases(args.generated)
    allc = {**cases, **gen}
    r = subprocess.run(["node", "-e", HARNESS], input=json.dumps({"now": now_iso, "code": code, "cases": allc}), capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr, file=sys.stderr)
        return 2
    node_out = json.loads(r.stdout)

    def norm(v: Any) -> Any:
        return json.loads(json.dumps(port.finite_json(v)))

    def python_side(doc: dict[str, Any], mode: str) -> dict[str, Any]:
        rows, quotes = doc["portfolio_rows"], doc["quotes"]
        reply = doc["recorded_model_reply"] if mode == "reply" else {}
        try:
            risks = [port.calculate_advanced_risk(q, rows, now_iso) for q in quotes]
            preps = [port.prepare_for_llm(x) for x in risks]
            reps = [port.format_report(reply, p, now_iso) for p in preps]
            return {"ok": norm({"risks": risks, "preps": preps, "reps": reps})}
        except port.NodeError as e:
            return {"error": str(e)}

    rows_out, counts = [], {"identical": 0, "both throw, same message": 0, "DIFFERENT": 0}
    diffs: list[dict[str, Any]] = []
    for name, doc in allc.items():
        for mode in ("pending", "reply"):
            a, b = node_out[name][mode], python_side(doc, mode)
            if a == b and "error" in a:
                kind = "both throw, same message"
            elif a == b:
                kind = "identical"
            else:
                kind = "DIFFERENT"
                diffs.append({"case": name, "mode": mode, "node": a, "port": b})
            counts[kind] += 1
            if name in cases:
                rows_out.append({"set": name, "model_reply": mode, "result": kind, "message": a.get("error")})
    summary = {"recipe": SLUG, "node_version": subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip(), "clock_pinned_to": now_iso,
               "sets": len(cases), "generated_cases": len(gen), "runs_compared": sum(counts.values()), "results": counts,
               "generated_throwing": sum(1 for n in gen for m in ("pending",) if "error" in node_out[n][m]), "differences": diffs[:10]}
    doc = {"summary": summary, "sets": rows_out}
    for row in rows_out:
        print(f"{row['set']:24} reply={row['model_reply']:8} {row['result']}" + (f": {row['message']}" if row["message"] else ""))
    print(json.dumps(summary, indent=1))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main())
