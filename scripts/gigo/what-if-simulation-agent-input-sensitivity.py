"""Purpose: an input sensitivity map for the sample run of recipes/what-if-simulation-agent.md. The run audit asks whether the six steps agree
with each other and with the workflow's JavaScript. This asks a different question of the same step-5 port: across everything step 3 accepts,
which of the request's ten fields can change the answer, and by how much? It changes one field at a time, counts the different answers that
come out, and puts the count beside what the workflow's own code declares for that field. It describes; it does not judge the simulators'
investment logic, and it does not say pass.
Input (read only): the step-5 port (scripts/tools/what-if-simulation-agent-run-approved-tools.py, or --port), step 4's counting function
       (scripts/gigo/what-if-simulation-agent-transform-quality-check.py), and the workflow the recipe declares (for sections D and E; if it
       is absent those sections say "not available" and A to C and F are unaffected). No request file is read: every request is invented here.
Output: data/verified/what-if-simulation-agent/sensitivity/input-sensitivity.md and input-sensitivity.json (or under --out-dir).
What it measures (sample mode, no live call):
        A. one field at a time from a middle request (the workflow's own defaults for the eight fields it defaults; company and ticker are placeholders), across the field's whole accepted range: how many different
           recommendations, scores, confidences and return estimates come out;
        B. the port's answer at named points on the growth, P/E and debt/equity curves;
        C. the same one-at-a-time change from N seeded random valid requests: in how many can varying the field change the recommendation and
           the score;
        D. which of the ten fields each code node of the workflow reads (property reads, by regular expression over its JavaScript);
        E. the workflow's declared Sim 2 criterion weights beside the counts from C (two different measures, labelled as such);
        F. step 4's own MANY_DEFAULTS counting function applied to two requests (a measurement of a documented line; nothing in step 4 changes).
        The grouping "dial / step / never" is ours, a judgment, with its rule written into the output.
Side effects: writes the two files above. No network, no clock, no credentials. Idempotent: byte-identical output for the same inputs and seed.
Errors: exit 1 if the workflow exists but does not parse (nothing written); exit 2 for a bad option or a port or step-4 module that cannot be
        loaded (nothing written).
Recipe: recipes/what-if-simulation-agent.md
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import random
import re
import sys
from pathlib import Path
from typing import Any

SLUG = "what-if-simulation-agent"
REPO = Path(__file__).resolve().parents[2]
FIELDS = ("company", "ticker", "revenue_growth", "sentiment_score", "risk_appetite", "time_horizon",
          "current_price", "pe_ratio", "debt_equity", "market_cap_billions")
MIDDLE = {"company": "Test Co", "ticker": "TST", "revenue_growth": 0.15, "sentiment_score": 0.5, "risk_appetite": "medium", "time_horizon": "1year",
          "current_price": 100, "pe_ratio": 25, "debt_equity": 0.5, "market_cap_billions": 10}
NA = "not available"
FIXED_ID, FIXED_TS = "SIM-SENSITIVITY", "2026-12-06T00:00:00Z"
DIAL_FROM = 10  # ours: a dial gives this many different scores or more at the middle request


class Stop(Exception):
    def __init__(self, code: int, msg: str):
        super().__init__(msg)
        self.code = code


def load_module(path: Path, name: str):
    try:
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception as e:  # noqa: BLE001
        raise Stop(2, f"cannot load {path}: {e}")


def lin(lo: float, hi: float, n: int) -> list[float]:
    return [round(lo + (hi - lo) * i / (n - 1), 4) for i in range(n)]


def sweep_grid() -> dict[str, list[Any]]:
    """Section A's values: each field across its accepted range (the ranges step 3 enforces; P/E, price and market cap have no upper limit)."""
    return {"revenue_growth": lin(-1, 20, 2101), "sentiment_score": lin(0, 1, 1001), "pe_ratio": lin(0, 2000, 2001), "debt_equity": lin(0, 20, 2001),
            "current_price": lin(0, 5000, 501), "market_cap_billions": lin(0, 5000, 501), "risk_appetite": ["low", "medium", "high"],
            "time_horizon": ["3month", "1year", "5year"], "company": ["A", "B", "Unknown Company"], "ticker": ["AAA", "BBB", "N/A"]}


def random_grid() -> dict[str, list[Any]]:
    """Section C's values tried per field, per random request."""
    return {"revenue_growth": [-1 + 21 * i / 60 for i in range(61)] + [0.05 * i for i in range(-2, 14)], "sentiment_score": [i / 40 for i in range(41)],
            "pe_ratio": [0, 10, 20, 26, 30, 41, 50, 81, 100, 500, 2000], "debt_equity": [0, 0.4, 0.6, 0.9, 1.6, 3, 10, 20],
            "current_price": [0, 1, 50, 1000, 5000], "market_cap_billions": [0, 0.1, 5, 500, 5000], "risk_appetite": ["low", "medium", "high"],
            "time_horizon": ["3month", "1year", "5year"], "company": ["A", "B"], "ticker": ["AAA", "BBB"]}


RANDOM_RANGES = "growth -0.2..1.0, sentiment 0..1, P/E 5..120, debt/equity 0..3, price 1..500, market cap 0.1..300; risk and horizon drawn from their allowed values"
POINTS = {"revenue_growth": [0.0999, 0.1, 0.15, 0.25, 0.5, 0.9, 1, 2, 5, 10, 19.5, 20], "pe_ratio": [0, 25, 40, 40.01, 80, 150, 400, 2000],
          "debt_equity": [0, 0.5, 0.8, 1.5, 5, 20]}


class Probe:
    def __init__(self, port):
        self.port = port

    def run(self, req: dict[str, Any]) -> dict[str, Any]:
        a = self.port.run_chain(req, FIXED_ID, FIXED_TS)["aggregate"]
        return {"rec": a["final_recommendation"], "score": a["score"], "conf": a["confidence_pct"], "ret": a["scenarios"]["expected_case"]["return_estimate"]}


def section_a(p: Probe) -> dict[str, Any]:
    out = {}
    for k, vals in sweep_grid().items():
        res = [p.run({**MIDDLE, k: v}) for v in vals]
        out[k] = {"values_tried": len(vals), "distinct_recommendations": sorted({r["rec"] for r in res}), "distinct_scores": len({r["score"] for r in res}),
                  "distinct_confidences": len({r["conf"] for r in res}), "distinct_return_estimates": len({r["ret"] for r in res})}
    return out


def section_b(p: Probe) -> dict[str, Any]:
    return {k: {str(v): p.run({**MIDDLE, k: v}) for v in vals} for k, vals in POINTS.items()}


def section_c(p: Probe, n: int, seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    grid = random_grid()
    mr = {k: 0 for k in grid}
    ms = {k: 0 for k in grid}
    for _ in range(n):
        b = {"company": "C", "ticker": "TST", "revenue_growth": round(rng.uniform(-0.2, 1.0), 3), "sentiment_score": round(rng.uniform(0, 1), 2),
             "risk_appetite": rng.choice(["low", "medium", "high"]), "time_horizon": rng.choice(["3month", "1year", "5year"]),
             "current_price": round(rng.uniform(1, 500), 2), "pe_ratio": round(rng.uniform(5, 120), 1), "debt_equity": round(rng.uniform(0, 3), 2),
             "market_cap_billions": round(rng.uniform(0.1, 300), 1)}
        r0 = p.run(b)
        for k, vals in grid.items():
            rs = [p.run({**b, k: v}) for v in vals]
            mr[k] += any(r["rec"] != r0["rec"] for r in rs)
            ms[k] += any(r["score"] != r0["score"] for r in rs)
    return {"seed": seed, "n": n, "ranges": RANDOM_RANGES, "can_move_recommendation": mr, "can_move_score": ms}


def workflow_path(repo: Path, override: str | None) -> Path | None:
    if override:
        return Path(override)
    rp = repo / "recipes" / f"{SLUG}.md"
    if not rp.exists():
        return None
    m = re.search(r"^\| Original workflow JSON \| JSON \| `([^`]+)` \|", rp.read_text(), re.M)
    return repo / m.group(1) if m else None


def section_d_e(wf: dict[str, Any] | None, c: dict[str, Any]) -> tuple[Any, Any]:
    if wf is None:
        return NA, NA
    d = {}
    for n in wf["nodes"]:
        js = n.get("parameters", {}).get("jsCode")
        if not js:
            continue
        hits = {f: len(re.findall(r"\." + f + r"\b", js)) for f in FIELDS}
        d[n["name"]] = {f: v for f, v in hits.items() if v}
    sim2 = next((n["parameters"]["jsCode"] for n in wf["nodes"] if "Sim 2" in n["name"]), "")
    crit = re.search(r"const criteria = \[(.*?)\];", sim2, re.S)
    weights, names = [], []
    if crit:
        names = re.findall(r"name: '([^']+)'", crit.group(1))
        weights = [float(x) for x in re.findall(r"weight: ([\d.]+)", crit.group(1))]
    bands = [float(x) for x in re.findall(r"weightedPassRate >= ([\d.]+) \?", sim2)]
    declared = dict(zip(("revenue_growth", "sentiment_score", "pe_ratio", "debt_equity"), weights))
    agg = next((n["parameters"]["jsCode"] for n in wf["nodes"] if "Aggregate" in n["name"]), "")
    w = re.search(r"weights\s*=\s*\{\s*sim1:\s*([\d.]+),\s*sim2:\s*([\d.]+),\s*sim3:\s*([\d.]+)\s*\}", agg)
    e = {"sim2_criteria": names, "sim2_criterion_weights": declared, "sim2_band_cuts": bands,
         "simulation_weights": {"sim1": float(w[1]), "sim2": float(w[2]), "sim3": float(w[3])} if w else NA,
         "rows": {f: {"declared_sim2_weight": declared.get(f, "none"), "moves_recommendation_in": c["can_move_recommendation"][f],
                      "moves_score_in": c["can_move_score"][f], "of": c["n"]} for f in FIELDS}}
    return d, e


def section_f(step4, port) -> dict[str, Any]:
    s3 = step4.load_step3()
    p4 = s3.load_port() if hasattr(s3, "load_port") else port

    def counted(body: dict[str, Any]) -> dict[str, Any]:
        sup = step4.supplied_by_workflow(body, p4)
        return {"defaulted": sup, "count": len(sup), "flagged_many_defaults": len(sup) >= step4.DEFAULT_LINE}
    return {"line": step4.DEFAULT_LINE,
            "leaves_out_the_five_fields_that_never_moved_the_verdict": counted(
                {"revenue_growth": 0.2, "sentiment_score": 0.6, "risk_appetite": "medium", "pe_ratio": 30, "debt_equity": 0.7}),
            "leaves_out_the_four_numbers_that_can": counted(
                {"company": "Acme", "ticker": "ACM", "risk_appetite": "low", "time_horizon": "1year", "current_price": 50, "market_cap_billions": 4})}


def grouping(a: dict[str, Any], c: dict[str, Any]) -> dict[str, str]:
    g = {}
    for f in FIELDS:
        if c["can_move_score"][f] == 0:
            g[f] = "never"
        elif a[f]["distinct_scores"] >= DIAL_FROM:
            g[f] = "dial"
        else:
            g[f] = "step"
    return g


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def render_md(r: dict[str, Any]) -> str:
    a, b, c, f = r["A_one_at_a_time_from_the_middle_request"], r["B_curves_at_named_points"], r["C_seeded_random_requests"], r["F_step4_counting"]
    L = ["# Input sensitivity map: what-if-simulation-agent (sample mode)", "",
         "What this shows: for each of the request's ten fields, how many different answers the step-5 port gives when only that field changes,"
         " across everything step 3 accepts. It describes the workflow's own rules as they behave; it does not judge whether they suit investing,"
         " and it does not say pass. Every request here is invented; this is not investment advice.", "",
         f"Procedure: middle request = the workflow's own defaults for the eight fields it defaults (company and ticker are placeholder names) {json.dumps(r['middle_request'], sort_keys=True)}; random requests: {c['n']}, seed {c['seed']} ({c['ranges']}).", "",
         "## A. One field at a time, from the middle request, across its whole accepted range", "",
         "| Field | Values tried | Different recommendations | Different scores | Different confidences | Different return estimates | Group (ours) |", "|---|---:|---|---:|---:|---:|---|"]
    for k in FIELDS:
        x = a[k]
        L.append(f"| `{k}` | {x['values_tried']} | {', '.join(x['distinct_recommendations'])} | {x['distinct_scores']} | {x['distinct_confidences']} | "
                 f"{x['distinct_return_estimates']} | {r['grouping'][k]} |")
    L += ["", f"The grouping is ours, a judgment, not the workflow's: **never** = the field changed the score in 0 of {c['n']} random requests; **dial** = "
          f"{DIAL_FROM} or more different scores at the middle request; **step** = anything between. It is a label for the counts, not a verdict.", "",
          "## B. The answer at named points", ""]
    for k, pts in b.items():
        L += [f"**{k}** (other fields at the middle request)", "", "| Value | Recommendation | Score | Confidence | Expected return |", "|---|---|---:|---:|---|"]
        for v, x in pts.items():
            L.append(f"| {v} | {x['rec']} | {x['score']} | {x['conf']:g} | {x['ret']} |")
        L.append("")
    L += [f"## C. In how many of {c['n']} random valid requests can varying one field change the answer?", "",
          "| Field | Can change the recommendation | Can change the score |", "|---|---:|---:|"]
    for k in FIELDS:
        L.append(f"| `{k}` | {c['can_move_recommendation'][k]} of {c['n']} | {c['can_move_score'][k]} of {c['n']} |")
    L += ["", "One middle request can mislead: a field can sit still there and move the answer elsewhere (see debt_equity in A and C).", "", "## D. Which code nodes of the workflow read each field", ""]
    d = r["D_fields_the_workflow_code_reads"]
    if d == NA:
        L.append("not available: the workflow the recipe declares was not found.")
    else:
        L += ["| Node | Fields read (property reads) |", "|---|---|"]
        for n, hits in d.items():
            L.append(f"| {n} | {', '.join(f'{k} ({v})' for k, v in hits.items()) or '(none)'} |")
    L += ["", "## E. Declared weights beside measured counts", "",
          "These are two different measures. A Sim 2 criterion weight is a share of one simulator's fit score; the count is how often the final recommendation changed. "
          "A weight says how much a criterion counts when it counts; it does not say how often it counts."]
    e = r["E_declared_against_measured"]
    if e == NA:
        L += ["", "not available: the workflow the recipe declares was not found."]
    else:
        L += ["", f"Sim 2 fit score bands (cuts): {e['sim2_band_cuts']}. Simulation weights in the final score: {e['simulation_weights']}.", "",
              "| Field | Declared Sim 2 weight | Moves the recommendation in | Moves the score in |", "|---|---:|---:|---:|"]
        for k in FIELDS:
            x = e["rows"][k]
            L.append(f"| `{k}` | {x['declared_sim2_weight']} | {x['moves_recommendation_in']} of {x['of']} | {x['moves_score_in']} of {x['of']} |")
    L += ["", "## F. Step 4's own counting, applied to two requests", "",
          f"Step 4 raises MANY_DEFAULTS when {f['line']} or more of the ten fields were supplied by the workflow (its line, labelled there as a judgment). "
          "This applies its own function, unchanged, to two invented requests.", "", "| Request leaves out | Fields supplied by the workflow | Count | Flagged |", "|---|---|---:|---|"]
    for key, label in (("leaves_out_the_five_fields_that_never_moved_the_verdict", "the five fields that moved the verdict in 0 requests"),
                       ("leaves_out_the_four_numbers_that_can", "the four numbers that can move it")):
        x = f[key]
        L.append(f"| {label} | {', '.join(x['defaulted'])} | {x['count']} | {'yes' if x['flagged_many_defaults'] else 'no'} |")
    L += ["", "This is a measurement of a documented line. Nothing in step 4 was changed.", "", "## What this does not cover", "",
          "- Whether the simulators' investment logic is sound, or whether any flat region or cut suits investing: not judged.",
          "- Any real company or real request: every request is invented.",
          "- What the AI briefing does with price, market cap, company and ticker: sample mode never calls the AI.",
          f"- Whether {c['n']} random requests in these ranges are representative of any real use.",
          "- Interactions between two fields changed together: only one field changes at a time here.", "",
          "This map reports what it found; it does not say pass. Whether a flat region, a cut or a count matters is a human call.", ""]
    return "\n".join(L)


def build(a_args: argparse.Namespace) -> dict[str, Any]:
    repo = Path(a_args.repo)
    port_path = Path(a_args.port) if a_args.port else repo / "scripts" / "tools" / f"{SLUG}-run-approved-tools.py"
    step4_path = repo / "scripts" / "gigo" / f"{SLUG}-transform-quality-check.py"
    for p in (port_path, step4_path):
        if not p.exists():
            raise Stop(2, f"missing {p}")
    port = load_module(port_path, "whatif_port")
    step4 = load_module(step4_path, "whatif_step4")
    probe = Probe(port)
    wf_path = workflow_path(repo, a_args.workflow)
    wf = None
    if wf_path is not None and wf_path.exists():
        try:
            wf = json.loads(wf_path.read_text())
        except ValueError as e:
            raise Stop(1, f"the workflow at {wf_path} does not parse: {e}")
    a, b, c = section_a(probe), section_b(probe), section_c(probe, a_args.requests, a_args.seed)
    d, e = section_d_e(wf, c)
    rel = lambda p: p.resolve().relative_to(repo.resolve()).as_posix() if repo.resolve() in p.resolve().parents else p.as_posix()  # noqa: E731
    return {"procedure": "one field at a time; every other field held at the middle request (A, B) or at a seeded random valid request (C); sample mode, no live call",
            "middle_request": MIDDLE, "A_one_at_a_time_from_the_middle_request": a, "B_curves_at_named_points": b, "C_seeded_random_requests": c,
            "D_fields_the_workflow_code_reads": d, "E_declared_against_measured": e, "F_step4_counting": section_f(step4, port),
            "grouping": grouping(a, c), "grouping_rule": f"ours: never = 0 requests where the field changed the score; dial = {DIAL_FROM}+ different scores at the middle request; step = otherwise",
            "inputs_sha256": {rel(port_path): sha(port_path), rel(step4_path): sha(step4_path), **({rel(wf_path): sha(wf_path)} if wf is not None else {})}}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--requests", type=int, default=300, help="random valid requests for section C (default 300)")
    ap.add_argument("--seed", type=int, default=34, help="seed for section C (default 34)")
    ap.add_argument("--repo", default=str(REPO), help="repository root (tests point this at a scratch copy)")
    ap.add_argument("--port", help="a step-5 port to measure instead of the repository's (tests point this at a scratch copy)")
    ap.add_argument("--workflow", help="the workflow JSON, default: the path the recipe declares")
    ap.add_argument("--out-dir", help="default: <repo>/data/verified/what-if-simulation-agent/sensitivity")
    ap.add_argument("--no-write", action="store_true", help="print a one-line summary and write nothing")
    ap.add_argument("--sample", action="store_true", help="sample mode, as the recipe's step table lists it; this only ever runs the local port on invented requests")
    try:
        args = ap.parse_args()
    except SystemExit as e:
        return 2 if e.code else 0
    if args.requests < 1:
        print("--requests must be at least 1", file=sys.stderr)
        return 2
    try:
        r = build(args)
    except Stop as s:
        print(f"stop: {s}", file=sys.stderr)
        return s.code
    c = r["C_seeded_random_requests"]
    summary = ", ".join(f"{k} {v}/{c['n']}" for k, v in c["can_move_recommendation"].items())
    if args.no_write:
        print(f"sensitivity map (nothing written): can change the recommendation in: {summary}")
        return 0
    out = Path(args.out_dir) if args.out_dir else Path(args.repo) / "data" / "verified" / SLUG / "sensitivity"
    out.mkdir(parents=True, exist_ok=True)
    (out / "input-sensitivity.json").write_text(json.dumps(r, indent=1, sort_keys=True) + "\n")
    (out / "input-sensitivity.md").write_text(render_md(r))
    print(f"wrote {out / 'input-sensitivity.md'} and .json; can change the recommendation in: {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
