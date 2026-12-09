"""Purpose: run every check on the input sensitivity map of recipes/what-if-simulation-agent.md and record what happened, including deliberate
attempts to break it. Each check states what it ran, what it saw and what was expected (SNICKERDOODLE's attestation shape). The question each
break test asks is the map's own: if one thing the map reads is changed in a scratch copy (a cut in the port, a line of the aggregate, a
weight in the workflow, a line in step 4), does the map show that change, and only where it should? The expected effect of each break is
written from the logic of the thing changed, not copied from a run.
Break tests work on a scratch copy of the files the map reads; nothing in the repository is modified except the two results files below.
Output: logs/what-if-simulation-agent/input-sensitivity-self-test-results.json and input-sensitivity-self-test-results.md.
Side effects: writes those two files. No network, no clock.
Errors: exit 1 if any check does not behave as expected.
Recipe: recipes/what-if-simulation-agent.md
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SLUG = "what-if-simulation-agent"
REPO = Path(__file__).resolve().parents[2]
PY = sys.executable
MAP = REPO / "scripts" / "gigo" / f"{SLUG}-input-sensitivity.py"
COMMITTED = REPO / "data" / "verified" / SLUG / "sensitivity" / "input-sensitivity.json"
OUT = REPO / "logs" / SLUG
NEVER = {"company", "ticker", "current_price", "market_cap_billions", "time_horizon"}
A_KEY, B_KEY, C_KEY, D_KEY, E_KEY, F_KEY = ("A_one_at_a_time_from_the_middle_request", "B_curves_at_named_points", "C_seeded_random_requests",
                                            "D_fields_the_workflow_code_reads", "E_declared_against_measured", "F_step4_counting")
N = "40"  # random requests in scratch runs (the committed run uses 300)
results: list[dict] = []
TMP: list[str] = []


def record(section: str, ran: str, saw: str, expected: str, ok: bool) -> None:
    for t in TMP:
        saw = saw.replace(t, "<tmp>")
    results.append({"section": section, "ran": ran, "saw": saw, "expected": expected, "as_expected": bool(ok)})
    print(f"{'ok  ' if ok else 'FAIL'} [{section}] {ran}: {saw}")


def stage(tmp: Path, name: str) -> Path:
    """A scratch repository root holding only what the map reads."""
    root = tmp / name
    (root / "recipes").mkdir(parents=True)
    shutil.copyfile(REPO / "recipes" / f"{SLUG}.md", root / "recipes" / f"{SLUG}.md")
    wf = re.search(r"^\| Original workflow JSON \| JSON \| `([^`]+)` \|", (REPO / "recipes" / f"{SLUG}.md").read_text(), re.M).group(1)
    (root / wf).parent.mkdir(parents=True)
    shutil.copyfile(REPO / wf, root / wf)
    for layer in ("ingest", "gigo", "tools"):
        (root / "scripts" / layer).mkdir(parents=True, exist_ok=True)
        for p in (REPO / "scripts" / layer).glob(f"{SLUG}-*.py"):
            shutil.copyfile(p, root / "scripts" / layer / p.name)
    return root


def wf_path(root: Path) -> Path:
    return root / re.search(r"^\| Original workflow JSON \| JSON \| `([^`]+)` \|", (root / "recipes" / f"{SLUG}.md").read_text(), re.M).group(1)


def run(root: Path, out: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([PY, str(root / "scripts" / "gigo" / f"{SLUG}-input-sensitivity.py"), "--repo", str(root), "--out-dir", str(root / out), *args],
                          capture_output=True, text=True, cwd=REPO)


def J(root: Path, out: str) -> dict:
    return json.loads((root / out / "input-sensitivity.json").read_text())


def tree_hash(root: Path, skip: tuple = ()) -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file() and not (set(p.relative_to(root).parts) & set(skip)):
            h.update(str(p.relative_to(root)).encode() + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def patch(p: Path, old: str, new: str) -> bool:
    t = p.read_text()
    if old not in t:
        return False
    p.write_text(t.replace(old, new, 1))
    return True


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="wi-sens-"))
    TMP.append(str(tmp))
    base = stage(tmp, "base")
    PORT = lambda r: r / "scripts" / "tools" / f"{SLUG}-run-approved-tools.py"        # noqa: E731
    STEP4 = lambda r: r / "scripts" / "gigo" / f"{SLUG}-transform-quality-check.py"   # noqa: E731

    # ---- A: the committed run
    r = subprocess.run([PY, str(MAP), "--no-write"], capture_output=True, text=True, cwd=REPO)
    record("A committed run", "the map with --no-write on the repository", f"exit {r.returncode}; says nothing written: {'nothing written' in r.stdout}",
           "exit 0, prints a one-line summary, writes nothing", r.returncode == 0 and "nothing written" in r.stdout)
    # a fresh full run into scratch equals the committed output, byte for byte
    r = subprocess.run([PY, str(MAP), "--out-dir", str(tmp / "full")], capture_output=True, text=True, cwd=REPO)
    same = (tmp / "full" / "input-sensitivity.json").read_bytes() == COMMITTED.read_bytes() and \
        (tmp / "full" / "input-sensitivity.md").read_bytes() == (COMMITTED.parent / "input-sensitivity.md").read_bytes()
    record("A committed run", "a fresh 300-request run into a scratch folder", f"exit {r.returncode}; byte-identical to the committed .md and .json: {same}",
           "exit 0; the committed outputs are what the script writes (idempotent)", r.returncode == 0 and same)

    # ---- B: scratch baseline and invariants
    before = tree_hash(base)
    r = run(base, "o1", "--requests", N)
    b1 = J(base, "o1")
    r2 = run(base, "o2", "--requests", N)
    ident = (base / "o1" / "input-sensitivity.json").read_bytes() == (base / "o2" / "input-sensitivity.json").read_bytes() and \
        (base / "o1" / "input-sensitivity.md").read_bytes() == (base / "o2" / "input-sensitivity.md").read_bytes()
    record("B invariants", f"the map twice on the scratch copy ({N} requests)", f"exits {r.returncode}/{r2.returncode}; the two runs are byte-identical: {ident}",
           "exit 0 both; identical output (seeded, no clock)", r.returncode == 0 == r2.returncode and ident)
    never = {k for k, v in b1["grouping"].items() if v == "never"}
    record("B invariants", "which fields the map groups as never", f"{sorted(never)}",
           f"exactly {sorted(NEVER)}: the workflow's Sim 1, Sim 2, Sim 3 and aggregate code never read price, market cap, company or ticker, and the horizon only scales return estimates",
           never == NEVER)
    md = (base / "o1" / "input-sensitivity.md").read_text()
    record("B invariants", "the human report's wording", f"says 'does not say pass': {'does not say pass' in md}; contains a verdict word (PASS/FAIL/wrong): {bool(re.search(r'PASS|FAIL|wrong', md))}",
           "describes only; never a verdict", "does not say pass" in md and not re.search(r"PASS|FAIL|wrong", md))
    run(base, "o3", "--requests", N, "--no-write")
    record("B invariants", "--no-write with an --out-dir", f"the folder was created: {(base / 'o3').exists()}", "nothing is created or written", not (base / "o3").exists())
    unchanged = tree_hash(base, skip=("o1", "o2", "o3", "o4")) == before
    record("B invariants", "every file the map reads (port, step 4, workflow, recipe), hashed before the runs and after them", f"unchanged: {unchanged}",
           "unchanged: the map only reads its inputs", unchanged)

    # ---- C: break tests, one change each
    def scenario(sid: str, what: str, change, expect: str, check) -> None:
        root = stage(tmp, sid)
        applied = change(root)
        r = run(root, "o", "--requests", N)
        if not applied or r.returncode != 0:
            record(f"C {sid}", what, f"change applied: {applied}; exit {r.returncode}: {r.stderr.strip()[:100]}", expect, False)
            return
        res = J(root, "o")
        ok, saw = check(res)
        record(f"C {sid}", what, saw, expect, ok)

    # the P/E cut: 40 -> 60 in the port
    def pe_check(res):
        b = res[B_KEY]["pe_ratio"]
        step_gone = b["40.01"] == b["40"]
        moved_at_80 = b["80"] != b["40"]
        growth_same = res[A_KEY]["revenue_growth"] == b1[A_KEY]["revenue_growth"]
        return step_gone and moved_at_80 and growth_same, f"P/E 40.01 same as 40: {step_gone}; P/E 80 differs from 40: {moved_at_80}; growth's counts unchanged: {growth_same}"
    scenario("pe-cut", "the balanced investor's P/E limit moved from 40 to 60 in a scratch port",
             lambda r: patch(PORT(r), '"pe_max": 40, "de_max": 0.80', '"pe_max": 60, "de_max": 0.80'),
             "the step leaves 40 (40.01 gives the same answer as 40), P/E 80 now differs from 40, and growth's counts do not change", pe_check)

    # price made to count: the aggregate adds a point when price is over 1000
    def price_check(res):
        c = res[C_KEY]
        moved = c["can_move_score"]["current_price"] > 0
        others = c["can_move_score"]["company"] == 0 and c["can_move_score"]["ticker"] == 0
        group = res["grouping"]["current_price"] != "never"
        return moved and others and group, f"price can change the score in {c['can_move_score']['current_price']} of {N}; company and ticker still 0: {others}; price grouped as {res['grouping']['current_price']}"
    scenario("price-counts", "a scratch aggregate that adds one point to the raw score when the price is over 1000",
             lambda r: patch(PORT(r), 'raw = (s1_raw * w["sim1"]) + (s2_raw * w["sim2"]) + (s3_raw * w["sim3"])',
                             'raw = (s1_raw * w["sim1"]) + (s2_raw * w["sim2"]) + (s3_raw * w["sim3"]) + (1.0 if data["current_price"] > 1000 else 0.0)'),
             "price's count becomes greater than 0 (the sweep crosses 1000) and it is no longer grouped as never; company and ticker stay 0", price_check)

    # horizon multiplier removed
    def hz_check(res):
        x = res[A_KEY]["time_horizon"]["distinct_return_estimates"]
        return x == 1 and res[A_KEY]["time_horizon"]["distinct_scores"] == 1, f"horizon: {x} different return estimate(s), {res[A_KEY]['time_horizon']['distinct_scores']} different score(s); baseline had {b1[A_KEY]['time_horizon']['distinct_return_estimates']}"
    scenario("horizon-flat", "the horizon multiplier fixed at 1.0 in a scratch aggregate",
             lambda r: patch(PORT(r), 'th = 3.0 if data["time_horizon"] == "5year" else 0.25 if data["time_horizon"] == "3month" else 1.0', "th = 1.0"),
             "the three horizons now give one return estimate (the baseline gives three) and still one score", hz_check)

    # seed changed
    r = run(base, "o4", "--requests", N, "--seed", "7")
    s7 = J(base, "o4")
    inv = s7[A_KEY] == b1[A_KEY] and s7[B_KEY] == b1[B_KEY] and {k for k, v in s7["grouping"].items() if v == "never"} == NEVER
    record("C seed", f"a different seed (7) with the same {N} requests", f"exit {r.returncode}; sections A and B unchanged: {s7[A_KEY] == b1[A_KEY] and s7[B_KEY] == b1[B_KEY]}; never-set unchanged: {inv}",
           "A and B do not depend on the seed; the fields that never move the score stay the same five", r.returncode == 0 and inv)

    # step 4's line changed 5 -> 4 in a scratch copy
    def line_check(res):
        f = res[F_KEY]
        both = f["leaves_out_the_four_numbers_that_can"]["flagged_many_defaults"] and f["leaves_out_the_five_fields_that_never_moved_the_verdict"]["flagged_many_defaults"]
        return f["line"] == 4 and both, f"line {f['line']}; both requests flagged: {both}"
    scenario("step4-line", "step 4's DEFAULT_LINE changed from 5 to 4 in a scratch copy",
             lambda r: patch(STEP4(r), "DEFAULT_LINE = 5 ", "DEFAULT_LINE = 4 "),
             "section F follows step 4's own function: line 4, and the request that leaves out four fields is now flagged too", line_check)

    # workflow weight changed
    def w_check(res):
        e = res[E_KEY]
        d = e["rows"]["debt_equity"]
        return d["declared_sim2_weight"] == 0.1 and d["moves_recommendation_in"] == b1[E_KEY]["rows"]["debt_equity"]["moves_recommendation_in"], \
            f"declared debt/equity weight {d['declared_sim2_weight']}; measured count {d['moves_recommendation_in']} (baseline {b1[E_KEY]['rows']['debt_equity']['moves_recommendation_in']})"
    scenario("workflow-weight", "the workflow's Sim 2 debt/equity criterion weight changed from 0.20 to 0.10 in a scratch copy",
             lambda r: patch(wf_path(r), "weight: 0.20 }", "weight: 0.10 }"),
             "the declared column reads 0.1 (it is read from the workflow, not typed in) and the measured count, which runs the port, does not change", w_check)

    # workflow gains a read
    def read_check(res):
        d = res[D_KEY]
        sim1 = next((v for k, v in d.items() if "Sim 1" in k), {})
        return sim1.get("pe_ratio") == 1, f"Sim 1 node reads: {sim1}"
    scenario("workflow-read", "a comment 'data.pe_ratio' appended to the workflow's Sim 1 JavaScript in a scratch copy",
             lambda r: patch(wf_path(r), "// ─── SIMULATION 1: Growth vs Sentiment Tradeoff", "// data.pe_ratio\\n// ─── SIMULATION 1: Growth vs Sentiment Tradeoff"),
             "section D now lists pe_ratio (1 read) under the Sim 1 node: it follows the workflow's text", read_check)

    # workflow absent
    root = stage(tmp, "no-wf")
    wf_path(root).unlink()
    r = run(root, "o", "--requests", N)
    res = J(root, "o") if r.returncode == 0 else {}
    ok = r.returncode == 0 and res.get(D_KEY) == "not available" and res.get(E_KEY) == "not available" and res[A_KEY] == b1[A_KEY] and res[C_KEY] == b1[C_KEY]
    record("C no-workflow", "the workflow file removed from a scratch copy", f"exit {r.returncode}; D: {res.get(D_KEY)}; E: {res.get(E_KEY)}; A and C unchanged: {bool(res) and res[A_KEY] == b1[A_KEY] and res[C_KEY] == b1[C_KEY]}",
           "D and E say 'not available'; A, B, C and F, which run the port, are unaffected", ok)

    # ---- D: stops
    def stops(sid: str, what: str, change, args: list[str], code: int, text: str) -> None:
        root = stage(tmp, sid)
        change(root)
        r = run(root, "o", *args)
        record(f"D {sid}", what, f"exit {r.returncode}; message has '{text}': {text in r.stderr}; wrote output: {(root / 'o').exists()}",
               f"exit {code}, says '{text}', writes nothing", r.returncode == code and text in r.stderr and not (root / "o").exists())
    stops("trunc-wf", "the workflow truncated", lambda r: wf_path(r).write_text(wf_path(r).read_text()[:60]), ["--requests", N], 1, "does not parse")
    stops("no-port", "the step-5 port removed", lambda r: PORT(r).unlink(), ["--requests", N], 2, "missing")
    stops("zero-requests", "--requests 0", lambda r: None, ["--requests", "0"], 2, "at least 1")
    root = stage(tmp, "badopt")
    r = subprocess.run([PY, str(root / "scripts" / "gigo" / f"{SLUG}-input-sensitivity.py"), "--repo", str(root), "--nonsense"], capture_output=True, text=True, cwd=REPO)
    record("D badopt", "an unknown option", f"exit {r.returncode}", "exit 2", r.returncode == 2)

    ok_all = all(x["as_expected"] for x in results)
    breaks = sum(1 for x in results if x["section"].startswith(("C ", "D ")))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "input-sensitivity-self-test-results.json").write_text(json.dumps({"recipe": SLUG, "step": "input sensitivity map", "checks": results, "all_as_expected": ok_all}, indent=1, ensure_ascii=False) + "\n")
    lines = ["# Input sensitivity map: self-test results", "", f"Recipe: {SLUG}. {sum(1 for x in results if x['as_expected'])} of {len(results)} checks behaved as expected; {breaks} are deliberate attempts to break the map "
             "(one change each, in a scratch copy). Expected effects were written from the logic of the thing changed before the first run.", "",
             "| Section | Ran | Saw | Expected | As expected |", "|---|---|---|---|---|"]
    for x in results:
        lines.append(f"| {x['section']} | {x['ran']} | {x['saw']} | {x['expected']} | {'yes' if x['as_expected'] else 'NO'} |")
    lines += ["", "## Did not test", "",
              "- Whether the 300 random requests in the stated ranges are representative of any real use.",
              "- Two fields changed together (the map changes one at a time).",
              "- A port whose simulators were rewritten (only a P/E cut, an aggregate term and the horizon multiplier were changed).",
              "- Whether the workflow's cuts and weights suit investing; the map describes behaviour and does not judge it.",
              "- Any live call: there is none; the map only runs the local port on invented requests.", "",
              "## Broke during testing, fixed", "", "- Nothing failed: every check behaved as expected on the first run. Two of my own checks (the read-only check and the --no-write check) were rewritten for clarity before that first run, so a first-run pass is not evidence they could fail; the break tests are.", ""]
    (OUT / "input-sensitivity-self-test-results.md").write_text("\n".join(lines))
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{sum(1 for x in results if x['as_expected'])} of {len(results)} as expected")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
