"""Purpose: Check the Python port in run-approved-tools.py against the workflow's own JavaScript, node by node.
Input: the workflow JSON, every sample set, and generated cases from a fixed seed.
Output: data/verified/<recipe>/parity-check.json (cases, node outputs compared, mismatches).
Side effects: writes that file unless --no-write. Runs the workflow's code in Node with no network and no file system access
granted to the code beyond what Node allows by default: run it only on the workflow committed in this repository.
Idempotent: Yes.
Errors: exit 1 on any mismatch; exit 2 if Node is not installed.
Both sides follow the same wiring, so this shows the port is faithful to each node, not that n8n passes data that way.
Recipe: recipes/portfolio-intelligence-agent-complete-with-rag.md
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import random
import re
import shutil
import subprocess
from pathlib import Path

SLUG = "portfolio-intelligence-agent-complete-with-rag"
REPO = Path(__file__).resolve().parents[2]

JS = r"""
const fs = require('fs');
const {wf, cases, asOf} = JSON.parse(fs.readFileSync(0, 'utf8'));
const code = n => wf.nodes.find(x => x.name === n).parameters.jsCode;
const NOW = Date.parse(asOf);
class Pinned extends Date { constructor(...a) { super(...(a.length ? a : [NOW])); } static now() { return NOW; } }
const AsyncFn = Object.getPrototypeOf(async function () {}).constructor;
const bin = text => ({data: {data: Buffer.from(text || '').toString('base64')}});
async function one(doc) {
  const out = {};
  const $ = n => ({all: () => out[n], get item() { return out[n][0]; }});
  const run = async (name, items) => {
    const $input = {all: () => items, item: items[0]};
    const helpers = {request: async o => {
      const q = doc.quotes[o.url.match(/chart\/([^?]+)/)[1]];
      if (!q || q.error) throw new Error('no quote');
      return q; }};
    const r = await new AsyncFn('$input', '$', 'console', 'Date', code(name)).call({helpers}, $input, $, {log() {}}, Pinned);
    out[name] = Array.isArray(r) ? r : [r];
    return out[name];
  };
  let stopped = null;
  try {
    await run('Parse JSON Holdings', [{json: {}, binary: bin(JSON.stringify(doc.holdings))}]);
    await run('Fetch & Extract Stock Prices', out['Parse JSON Holdings']);
    await run('Calculate Portfolio Metrics', out['Fetch & Extract Stock Prices']);
    await run('Parse Portfolio History Data', [{json: {}, binary: bin(doc.portfolio_history_csv)}]);
    await run('Build Portfolio Analysis', out['Parse Portfolio History Data']);
    await run('Parse Summaries CSV', [{json: out['Build Portfolio Analysis'][0].json, binary: bin(doc.daily_summaries_csv)}]);
    await run('Calculate Daily Return', out['Parse Summaries CSV']);
    await run('Parse Knowledge Base CSV', [{json: {}, binary: bin(doc.knowledge_base_csv)}]);
    await run('RAG-Retrieve Context', out['Parse Knowledge Base CSV']);
    await run('Extract AI Summary', [{json: {choices: [{message: {content: doc.model_reply}}]}}]);
  } catch (e) { stopped = e.message; }
  const trace = {};
  for (const [k, v] of Object.entries(out))
    trace[k] = k === 'Parse JSON Holdings' || k === 'Fetch & Extract Stock Prices' ? v.map(i => i.json) : v[0] && v[0].json;
  return {stopped: !!stopped, trace};
}
(async () => { const r = []; for (const c of cases) r.push(await one(c)); process.stdout.write(JSON.stringify(r)); })();
"""


def load_port():
    p = Path(__file__).with_name(f"{SLUG}-run-approved-tools.py")
    spec = importlib.util.spec_from_file_location("pi_port", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def generated(n: int, seed: int = 37) -> list[dict]:
    r = random.Random(seed)
    cases = []
    for _ in range(n):
        tickers = [f"T{i}X" for i in range(r.randint(1, 8))]
        holdings = [{"ticker": t, "quantity": r.choice([0, 1, 2.5, 10, 37, 400]), "sector": r.choice(["A", "B", "C"])} for t in tickers]
        quotes = {t: ({"error": "x"} if r.random() < 0.08 else {"chart": {"result": [{"meta": {"regularMarketPrice":
                  r.choice([round(r.uniform(0.01, 900), 2), r.uniform(0.01, 900), 100, 2.675, "55.5"])}}]}}) for t in tickers}
        summ = "date,total_value,daily_return,top_holding,top_holding_weight,ai_summary\n"
        for d in range(r.randint(0, 12)):
            summ += f"2026-12-{d + 1:02d},{r.uniform(0, 90000):.2f},{r.uniform(-0.09, 0.09):.4f},{r.choice(tickers)},0.3,\"n\"\n"
        if r.random() < 0.15:
            summ += "a stray line, 40, 2\n\ntext, without, numbers\n"
        hist = "date,ticker,quantity,price,value,weight,sector\n"
        for d in range(r.randint(0, 6)):
            for t in tickers:
                hist += f"2026-12-{d + 1:02d},{t},1,{r.uniform(1, 500):.2f},{r.uniform(1, 5000):.2f},0.1,A\n"
        know = "id,date,category,content,relevance_score\n"
        for i in range(r.randint(0, 12)):
            words = " ".join(r.sample(["pattern", "concentration", "drawdown", "recovery", "note", "x,y", *tickers], 3))
            know += f'{i},2026-12-01,{r.choice(["user_preference", "pattern", "observation"])},"{words}",{r.choice(["high", "medium", "low", ""])}\n'
        cases.append({"holdings": holdings, "quotes": quotes, "daily_summaries_csv": summ, "portfolio_history_csv": hist,
                      "knowledge_base_csv": know, "model_reply": 'a "quoted"\nreply '})
    return cases


def differ(a, b, path="") -> list[str]:
    """JSON comparison; a missing key and null are the same thing (undefined is dropped by JSON)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return [x for k in sorted(set(a) | set(b)) for x in differ(a.get(k), b.get(k), f"{path}.{k}")]
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return [x for i, (p, q) in enumerate(zip(a, b)) for x in differ(p, q, f"{path}[{i}]")]
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return [] if math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12) else [f"{path}: {a} != {b}"]
    return [] if a == b else [f"{path}: {a!r} != {b!r}"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--generated", type=int, default=500)
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    if not shutil.which("node"):
        print("Node is not installed: parity not checked")
        return 2
    repo = Path(a.repo)
    port = load_port()
    raw = repo / f"data/raw/{SLUG}"
    as_of = json.loads((raw / "run-envelope.json").read_text())["as_of"]
    text = (repo / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8")
    wf = json.loads((repo / re.search(r"`(data/mycroft-main/[^`]+\.json)`", text).group(1)).read_text(encoding="utf-8"))
    samples = [json.loads(f.read_text()) for f in sorted((raw / "sample").glob("*/inputs.json"))]
    cases = samples + generated(a.generated)
    r = subprocess.run(["node", "-e", JS], input=json.dumps({"wf": wf, "cases": cases, "asOf": as_of}), capture_output=True, text=True, check=True)
    mismatches, compared = [], 0
    for i, (case, js) in enumerate(zip(cases, json.loads(r.stdout))):
        py = port.run(case, as_of, "")
        trace = json.loads(json.dumps(port.clean(py["trace"])))
        if bool(py["stopped"]) != js["stopped"]:
            mismatches.append(f"case {i}: stopped differs ({py['stopped']!r})")
        for node in sorted(set(trace) | set(js["trace"])):
            compared += 1
            mismatches += [f"case {i} {node}{d}" for d in differ(trace.get(node), js["trace"].get(node))]
    doc = {"recipe": SLUG, "sample_cases": len(samples), "generated_cases": a.generated, "node_outputs_compared": compared,
           "mismatches": len(mismatches), "first_mismatches": mismatches[:10]}
    if not a.no_write:
        (repo / f"data/verified/{SLUG}/parity-check.json").write_text(json.dumps(doc, indent=1) + "\n")
    print(json.dumps(doc, indent=1))
    return 1 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(main())
