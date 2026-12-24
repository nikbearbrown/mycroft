"""Purpose: Prove the contribution's scripts can fail. Known answers for the JavaScript behaviours the port reproduces, a clean run of
steps 1 to 6 in a sandbox, and deliberate breaks (a corrupted input, a live-mode envelope, a missing field, a changed constant in the
port, an empty tree for each gate) that each script must catch.
Input: this repository's recipe, workflow, scripts and sample data, copied into a temporary sandbox; the sandbox is changed, never
       the repository.
Output: logs/n8n-risk-management-agent/self-test-results.json and .md (unless --no-write): every check, its expectation, what happened.
Side effects: a temporary folder, removed afterwards. No network.
Idempotent: Yes (the results file carries no clock).
Errors: exit 1 if any check fails.
Recipe: recipes/n8n-risk-management-agent.md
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
from typing import Callable

SLUG = "n8n-risk-management-agent"
REPO = Path(__file__).resolve().parents[2]
PY = sys.executable
SCRIPTS = {"verify": "tools/verify-provenance", "ingest": "ingest/ingest-inputs", "validate": "gigo/validate-data-shape", "quality": "gigo/transform-quality-check",
           "tools": "tools/run-approved-tools", "report": "tools/produce-human-report", "parity": "tools/parity-check", "gate": "tools/gate-check"}
results: list[dict] = []


def sp(root: Path, key: str) -> str:
    layer, step = SCRIPTS[key].split("/")
    return str(root / f"scripts/{layer}/{SLUG}-{step}.py")


def sandbox() -> Path:
    t = Path(tempfile.mkdtemp(prefix="rm-selftest-"))
    (t / "recipes").mkdir()
    shutil.copy(REPO / f"recipes/{SLUG}.md", t / f"recipes/{SLUG}.md")
    wf = next(l for l in (REPO / f"recipes/{SLUG}.md").read_text(encoding="utf-8").splitlines() if "| Original n8n workflow JSON |" in l).split("`")[1]
    (t / wf).parent.mkdir(parents=True)
    shutil.copy(REPO / wf, t / wf)
    for key in SCRIPTS:
        d = Path(sp(t, key))
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(sp(REPO, key), d)
    shutil.copytree(REPO / f"data/raw/{SLUG}/sample", t / f"data/raw/{SLUG}/sample")
    shutil.copy(REPO / f"data/raw/{SLUG}/run-envelope.json", t / f"data/raw/{SLUG}/run-envelope.json")
    return t


def run(root: Path, key: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([PY, sp(root, key), *args], capture_output=True, text=True, cwd=root)


def pipeline(root: Path, sets: list[str]) -> None:
    sa = [x for s in sets for x in ("--set", s)]
    run(root, "verify")
    run(root, "ingest", *sa)
    run(root, "validate", *sa)
    run(root, "quality", *sa)
    run(root, "tools", *sa)


def check(name: str, expect: str, fn: Callable[[], tuple[bool, str]]) -> None:
    try:
        ok, got = fn()
    except Exception as e:                                           # a crash is a failed check, not a pass
        ok, got = False, f"crashed: {e!r}"
    results.append({"check": name, "expected": expect, "got": got, "passed": ok})


def port_module(root: Path):
    spec = importlib.util.spec_from_file_location("p", sp(root, "tools"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def edit(root: Path, key: str, old: str, new: str) -> None:
    p = Path(sp(root, key))
    t = p.read_text(encoding="utf-8")
    assert old in t, old
    p.write_text(t.replace(old, new), encoding="utf-8")


def set_doc(root: Path, name: str) -> dict:
    return json.loads((root / f"data/raw/{SLUG}/sample/{name}/inputs.json").read_text(encoding="utf-8"))


def rewrite_set(root: Path, name: str, mut: Callable[[dict], None]) -> None:
    """change a sample document and re-freeze its SHA-256 in the manifest, so the change reaches the later steps"""
    import hashlib
    p = root / f"data/raw/{SLUG}/sample/{name}/inputs.json"
    d = json.loads(p.read_text(encoding="utf-8"))
    mut(d)
    text = json.dumps(d, indent=1, ensure_ascii=False) + "\n"
    p.write_text(text, encoding="utf-8")
    mp = root / f"data/raw/{SLUG}/sample/manifest.json"
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["files"][f"{name}/inputs.json"]["sha256"] = hashlib.sha256(text.encode()).hexdigest()
    mp.write_text(json.dumps(m, indent=1) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    P = port_module(REPO)

    # ---- known answers: what JavaScript does and the port must too
    for name, got, want in [
        ("toFixed rounds an exact tie half up (0.125 -> 0.13)", P.to_fixed(0.125), "0.13"), ("toFixed uses the binary value (1.005 -> 1.00)", P.to_fixed(1.005), "1.00"),
        ("toFixed keeps the sign of a small negative (-0.001 -> -0.00)", P.to_fixed(-0.001), "-0.00"), ("toFixed of NaN is the text NaN", P.to_fixed(float("nan")), "NaN"),
        ("toFixed of Infinity is the text Infinity", P.to_fixed(float("inf")), "Infinity"), ("toFixed of 1e21 is exponent text", P.to_fixed(1e21), "1e+21"),
        ("parseFloat reads a leading number (12abc -> 12)", P.parse_float("12abc"), 12.0), ("parseFloat of N/A is NaN", str(P.parse_float("N/A")), "nan"),
        ("parseFloat of undefined is NaN", str(P.parse_float(P.UNDEF)), "nan"), ("parseFloat reads Infinity", P.parse_float("Infinity"), float("inf")),
        ("Number to text: 1e-7", P.num_to_str(1e-7), "1e-7"), ("Number to text: 100 is 100", P.num_to_str(100.0), "100"),
        ("undefined === undefined is true (a quote with no symbol matches a row with no Ticker)", P.strict_eq(P.UNDEF, P.UNDEF), True),
        ("null === undefined is false", P.strict_eq(None, P.UNDEF), False), ("1 === '1' is false", P.strict_eq(1, "1"), False),
        ("0 / 0 is NaN", str(P.div(0.0, 0.0)), "nan"), ("1 / 0 is Infinity", P.div(1.0, 0.0), float("inf")), ("-1 / 0 is -Infinity", P.div(-1.0, 0.0), float("-inf")),
    ]:
        check(name, str(want), lambda g=got, w=want: (g == w, str(g)))

    # ---- a clean run in a sandbox
    S = sandbox()
    try:
        pipeline(S, ["clean", "odd-price-text"])
        outs = {f: (S / f"data/verified/{SLUG}/clean/{f}").exists() for f in ("validated.json", "quality-checked.json", "risk-output.json")}
        check("steps 1 to 5 write their outputs for a clean set", "all three files exist", lambda: (all(outs.values()), str(outs)))
        first = (S / f"data/verified/{SLUG}/clean/risk-output.json").read_bytes()
        pipeline(S, ["clean", "odd-price-text"])
        check("a second run is byte-identical", "same bytes", lambda: ((S / f"data/verified/{SLUG}/clean/risk-output.json").read_bytes() == first, "compared"))
        r = run(S, "report", "--now", "2026-12-24T00:00:00+00:00")
        check("step 6 writes a report and a log for a clean set", "exit 0", lambda: (r.returncode == 0 and (S / f"reports/generated/{SLUG}-2026-12-24-clean.md").exists(), f"exit {r.returncode}"))
        d = json.loads((S / f"data/verified/{SLUG}/odd-price-text/risk-output.json").read_text(encoding="utf-8"))
        check("a text price flows through as NaN and reads as risk score 0, HOLD (null in JSON)", "NVDA: score 0, HOLD, price NaN",
              lambda: ((d["items"][0]["report"]["risk_score"], d["items"][0]["report"]["action"], d["items"][0]["report"]["current_price"]) == (0, "HOLD", "NaN"), str((d["items"][0]["report"]["risk_score"], d["items"][0]["report"]["action"]))))
    finally:
        shutil.rmtree(S, ignore_errors=True)

    # ---- deliberate breaks
    def with_sandbox(fn):
        t = sandbox()
        try:
            return fn(t)
        finally:
            shutil.rmtree(t, ignore_errors=True)

    def t_sha(t: Path):
        p = t / f"data/raw/{SLUG}/sample/clean/inputs.json"
        p.write_text(p.read_text(encoding="utf-8").replace("NVDA", "NVDX", 1), encoding="utf-8")
        r = run(t, "ingest", "--set", "clean")
        rej = json.loads((t / f"data/raw/{SLUG}/ingest/clean/ingested.json").read_text(encoding="utf-8"))["rejects"]
        return r.returncode == 1 and "SHA-256" in json.dumps(rej), f"exit {r.returncode}, rejects {rej}"
    check("break: a changed byte in a frozen sample is caught at ingest", "exit 1 and a SHA-256 reject", lambda: with_sandbox(t_sha))

    def t_live(t: Path):
        p = t / f"data/raw/{SLUG}/run-envelope.json"
        e = json.loads(p.read_text(encoding="utf-8")); e["live_calls_approved"] = True
        p.write_text(json.dumps(e), encoding="utf-8")
        return run(t, "ingest").returncode == 1 and run(t, "tools", "--set", "clean").returncode == 1, "ingest and step 5 both refused"
    check("break: an envelope that approves live calls stops ingest and step 5", "both exit 1", lambda: with_sandbox(t_live))

    def t_manifest(t: Path):
        (t / f"data/raw/{SLUG}/sample/manifest.json").unlink()
        return run(t, "ingest").returncode == 1, "exit 1"
    check("break: a missing manifest stops ingest", "exit 1", lambda: with_sandbox(t_manifest))

    def t_wf_node(t: Path):
        wfp = next(t.glob("data/mycroft-main/**/Json_code.json"))
        wf = json.loads(wfp.read_text(encoding="utf-8")); wf["nodes"] = [n for n in wf["nodes"] if n["name"] != "Format Report"]
        wfp.write_text(json.dumps(wf), encoding="utf-8")
        return run(t, "verify").returncode == 1 and run(t, "ingest").returncode == 1, "both exit 1"
    check("break: a workflow missing a node is caught at steps 1 and 2", "both exit 1", lambda: with_sandbox(t_wf_node))

    def t_key(t: Path):
        wfp = next(t.glob("data/mycroft-main/**/Json_code.json"))
        wfp.write_text(wfp.read_text(encoding="utf-8").replace("YOUR_GROQ_API_KEY", "gsk_" + "a1B2" * 12), encoding="utf-8")
        return run(t, "verify").returncode == 1, "exit 1"
    check("break: something shaped like a real API key in the workflow stops step 1", "exit 1", lambda: with_sandbox(t_key))

    def validate_break(label: str, mut: Callable[[dict], None], name: str = "clean"):
        def f(t: Path):
            rewrite_set(t, name, mut)
            run(t, "verify"); run(t, "ingest", "--set", name)
            r = run(t, "validate", "--set", name)
            v = json.loads((t / f"data/verified/{SLUG}/{name}/validated.json").read_text(encoding="utf-8"))
            return r.returncode == 1 and v["document"] is None and v["promoted_count"] == 0, f"exit {r.returncode}, promoted {v['promoted_count']}, rejects {len(v['rejects'])}"
        check(f"break: {label} is rejected at step 3 and not promoted", "exit 1, nothing promoted", lambda: with_sandbox(f))
    validate_break("a row without Avg_Cost", lambda d: d["portfolio_rows"][0].pop("Avg_Cost"))
    validate_break("fewer quotes than rows", lambda d: d["quotes"].pop())
    validate_break("a quote with no Global Quote", lambda d: d["quotes"].__setitem__(1, {"Note": "limit"}))
    validate_break("a quote with an empty Global Quote", lambda d: d["quotes"].__setitem__(2, {"Global Quote": {}}))
    validate_break("a row whose Shares is a list", lambda d: d["portfolio_rows"][0].__setitem__("Shares", [1]))
    validate_break("a document that is not an object", lambda d: (d.clear(), d.update({"portfolio_rows": "x", "quotes": []})))

    def quality_case(label: str, mut: Callable[[dict], None], flag: str, reject: bool = False):
        def f(t: Path):
            rewrite_set(t, "clean", mut)
            pipeline(t, ["clean"])
            q = json.loads((t / f"data/verified/{SLUG}/clean/quality-checked.json").read_text(encoding="utf-8"))
            got = [x["flag"] for x in q["flags"]]
            tools_ran = (t / f"data/verified/{SLUG}/clean/risk-output.json").exists()
            ok = (flag in got) if not reject else (bool(q["rejects"]) and not tools_ran)
            return ok, f"flags {sorted(set(got))}, rejects {len(q['rejects'])}, step 5 ran: {tools_ran}"
        check(f"break: {label}", ("a reject and no step-5 output" if reject else f"flag {flag}"), lambda: with_sandbox(f))
    quality_case("a quote for a symbol that is not in the sheet is a reject and step 5 does not run it", lambda d: d["quotes"][0]["Global Quote"].__setitem__("01. symbol", "ZZZZ"), "", True)
    quality_case("a price of N/A is flagged", lambda d: d["quotes"][0]["Global Quote"].__setitem__("05. price", "N/A"), "price-not-a-number")
    quality_case("a portfolio value of 0 is flagged", lambda d: [r.__setitem__("Portfolio_Value", "0") for r in d["portfolio_rows"]], "portfolio-value-not-positive")
    quality_case("an Avg_Cost of 0 is flagged", lambda d: d["portfolio_rows"][0].__setitem__("Avg_Cost", "0"), "avg-cost-not-positive")
    quality_case("negative shares are flagged", lambda d: d["portfolio_rows"][0].__setitem__("Shares", "-3"), "shares-not-positive")
    quality_case("a repeated ticker is flagged", lambda d: (d["portfolio_rows"].append(dict(d["portfolio_rows"][0])), d["quotes"].append(json.loads(json.dumps(d["quotes"][0])))), "duplicate-ticker")
    quality_case("a price far from its previous close is flagged", lambda d: d["quotes"][0]["Global Quote"].__setitem__("05. price", "900.0000"), "far-from-previous-close")
    quality_case("a reported change that is not price minus previous close is flagged", lambda d: d["quotes"][0]["Global Quote"].__setitem__("09. change", "50.0000"), "change-not-price-minus-previous-close")
    quality_case("an old trading day is flagged as stale", lambda d: d["quotes"][0]["Global Quote"].__setitem__("07. latest trading day", "2020-01-02"), "stale-quote")
    quality_case("sheet rows that disagree on Portfolio_Value are flagged", lambda d: d["portfolio_rows"][0].__setitem__("Portfolio_Value", "1"), "portfolio-value-differs-between-rows")

    def t_parity(old: str, new: str):
        def f(t: Path):
            edit(t, "tools", old, new)
            r = run(t, "parity")
            return r.returncode == 1 and '"DIFFERENT"' in r.stdout and '"DIFFERENT": 0' not in r.stdout, f"exit {r.returncode}"
        return f
    check("break: a changed volatility constant in the port (252 -> 250) is caught by the Node parity check", "exit 1 with differences", lambda: with_sandbox(t_parity("math.sqrt(252)", "math.sqrt(250)")))
    check("break: a changed risk increment in the port (+40 -> +45) is caught by the Node parity check", "exit 1 with differences", lambda: with_sandbox(t_parity("risk_score += 40", "risk_score += 45")))
    check("break: a changed alert threshold in the port (70 -> 71) is caught by the Node parity check", "exit 1 with differences", lambda: with_sandbox(t_parity("score >= 70", "score >= 71")))

    def t_report_live(t: Path):
        pipeline(t, ["clean"])
        p = t / f"data/raw/{SLUG}/run-envelope.json"
        e = json.loads(p.read_text(encoding="utf-8")); e["live_calls_approved"] = True; p.write_text(json.dumps(e), encoding="utf-8")
        r = run(t, "report", "--set", "clean")
        return r.returncode == 2 and not list((t / "reports").glob("*")) if (t / "reports").exists() else r.returncode == 2, f"exit {r.returncode}"
    check("break: step 6 refuses an envelope that approves live calls and writes nothing", "exit 2", lambda: with_sandbox(t_report_live))

    def t_report_sha(t: Path):
        pipeline(t, ["clean"])
        p = t / f"data/raw/{SLUG}/ingest/clean/ingested.json"
        d = json.loads(p.read_text(encoding="utf-8")); d["sha256"] = "0" * 64; p.write_text(json.dumps(d), encoding="utf-8")
        return run(t, "report", "--set", "clean").returncode == 2, "exit 2"
    check("break: step 6 refuses when step 2's SHA-256 is not the manifest's", "exit 2", lambda: with_sandbox(t_report_sha))

    # ---- every gate fails on an empty tree, and the gate-5 and gate-3 failure paths
    for n in range(1, 7):
        def g(t: Path, n=n):
            empty = Path(tempfile.mkdtemp(prefix="rm-empty-"))
            try:
                r = subprocess.run([PY, sp(t, "gate"), "--gate", str(n), "--repo", str(empty)], capture_output=True, text=True)
                return r.returncode == 1, f"exit {r.returncode}"
            finally:
                shutil.rmtree(empty, ignore_errors=True)
        check(f"break: gate {n} fails on an empty tree", "exit 1", lambda g=g: with_sandbox(g))

    def t_gate5(t: Path):
        pipeline(t, ["clean"])
        (t / "logs").mkdir(exist_ok=True)
        (t / f"logs/{SLUG}-live.json").write_text('{"live_call_performed": true}', encoding="utf-8")
        return subprocess.run([PY, sp(t, "gate"), "--gate", "5", "--repo", str(t)], capture_output=True, text=True).returncode == 1, "exit 1"
    check("break: gate 5 fails when a log records a live call and no approval record exists", "exit 1", lambda: with_sandbox(t_gate5))

    def t_gate3(t: Path):
        pipeline(t, ["clean"])
        (t / f"data/verified/{SLUG}/clean/broken.json").write_text("{ not json", encoding="utf-8")
        return subprocess.run([PY, sp(t, "gate"), "--gate", "3", "--repo", str(t)], capture_output=True, text=True).returncode == 1, "exit 1"
    check("break: gate 3 fails on a corrupt JSON file beside valid ones", "exit 1", lambda: with_sandbox(t_gate3))

    passed = sum(1 for r in results if r["passed"])
    breaks = sum(1 for r in results if r["check"].startswith("break:"))
    for r in results:
        print(("PASS " if r["passed"] else "FAIL ") + r["check"] + ("" if r["passed"] else f"  [expected {r['expected']}; got {r['got']}]"))
    print(f"{passed}/{len(results)} checks passed ({breaks} deliberate breaks)")
    if not a.no_write:
        d = REPO / "logs" / SLUG
        d.mkdir(parents=True, exist_ok=True)
        (d / "self-test-results.json").write_text(json.dumps({"recipe": SLUG, "checks": len(results), "passed": passed, "deliberate_breaks": breaks, "results": results}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        L = [f"# Self-test results: {SLUG}", "", f"{passed} of {len(results)} checks passed; {breaks} of them are deliberate breaks that a script had to catch.", "", "| Check | Expected | Got | Result |", "|---|---|---|---|"]
        L += [f"| {r['check']} | {r['expected']} | {str(r['got'])[:90].replace('|', '/')} | {'pass' if r['passed'] else 'FAIL'} |" for r in results]
        (d / "self-test-results.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
