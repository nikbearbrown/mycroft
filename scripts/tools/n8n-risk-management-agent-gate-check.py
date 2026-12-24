"""Purpose: The recipe's six phase-gate conditions, each with a real failure path: a gate passes only when its handoff condition is
demonstrably met, and fails on an empty tree. Also, with --demonstrate, run the recipe's own gate test commands (the text after
"Test:" in its Phase Gates) against scratch trees that break each gate on purpose, and show that most of them still exit 0.
Input: --gate 1..6 (or --all) and --repo (default: this repository); reads the recipe, the workflow, the run envelope, the step
       scripts, the raw and verified JSON, the step logs and the reports for every sample set.
Output: one JSON line per gate {gate, name, passed, checks[], reason} on stdout. Exit 0 = every condition met, 1 = not met, 2 = unknown
        gate. With --demonstrate: logs/n8n-risk-management-agent/gate-test-demonstration-<date>.{json,md} (nothing else is written).
Side effects: none for --gate and --all (gate 4 runs the parity check, which itself writes nothing). --demonstrate builds scratch trees
        under the system temp folder and removes them.
Idempotent: Yes.
Recipe: recipes/n8n-risk-management-agent.md

Why a script, not a one-liner. P4 asks every gate to have a real failure path. A passing test here is necessary, not sufficient:
clearing a gate is still a recorded decision by a named human (logs/gate-decisions/), which this script never writes.
The recipe's own six test commands are left exactly as they are (this contribution never edits the recipe); --demonstrate shows what
they do. ripgrep is not installed on every machine; the demonstration puts a two-line stand-in named rg first on the PATH (same exit
status: 0 when the string is found, 1 when not) and says so in its output.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SLUG = "n8n-risk-management-agent"
REPO = Path(__file__).resolve().parents[2]
NAMES = {1: "Source gate", 2: "Scope gate", 3: "Data-shape gate", 4: "Script-readiness gate", 5: "Approval gate", 6: "Report gate"}
STEP_SCRIPTS = ["tools/verify-provenance", "ingest/ingest-inputs", "gigo/validate-data-shape", "gigo/transform-quality-check", "tools/run-approved-tools", "tools/produce-human-report"]
REPORT_SECTIONS = ["Run summary", "Purpose", "Source inventory", "Inputs used", "Phase-gate results", "Steps completed", "Records seen", "Rejects", "Duplicates", "Flags",
                   "Typed TODOs", "Human approvals", "Verified findings", "Inferred findings", "Decision recommendation"]
LOG_FIELDS = ["workflow", "run_id", "mode", "steps_completed", "records_seen", "rejects", "duplicates", "flags", "stop_conditions", "todo_items", "source_files",
              "gate_decisions", "generated_at", "raw_output_paths", "verified_output_paths", "report_path"]


def load(p: Path) -> Any:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def script(repo: Path, rel: str) -> Path:
    layer, step = rel.split("/")
    return repo / f"scripts/{layer}/{SLUG}-{step}.py"


def sets_of(repo: Path) -> list[str]:
    return sorted(p.parent.name for p in (repo / f"data/raw/{SLUG}/ingest").glob("*/ingested.json"))


def run_date(repo: Path) -> str:
    env = load(repo / f"data/raw/{SLUG}/run-envelope.json") or {}
    return str(env.get("as_of", ""))[:10]


def gate(n: int, repo: Path) -> list[tuple[str, bool]]:
    env = load(repo / f"data/raw/{SLUG}/run-envelope.json")
    recipe = repo / "recipes" / f"{SLUG}.md"
    approval = load(repo / f"logs/gate-decisions/{SLUG}-approval.json")
    if n == 1:
        text = recipe.read_text(encoding="utf-8") if recipe.exists() else ""
        m = re.search(r"^\| Original n8n workflow JSON \| JSON \| `([^`]+)` \|", text, re.M)
        wf = repo / m.group(1) if m else None
        return [("the recipe file exists", recipe.exists()), ("the recipe declares its source workflow", bool(m)), ("the declared workflow file exists", bool(wf and wf.exists())),
                ("the workflow parses and has nodes", bool(wf and (load(wf) or {}).get("nodes")))]
    if n == 2:
        mode = (env or {}).get("mode")
        live_ok = mode == "live" and bool(approval) and approval.get("decision") == "approve" and approval.get("approved_for_live_action") is True
        return [("the run envelope exists and parses", env is not None), ("the mode is sample, or live with an approve record that names approved_for_live_action", mode == "sample" or live_ok),
                ("in sample mode the envelope declares live_calls_approved false", mode != "sample" or (env or {}).get("live_calls_approved") is False),
                ("the run's date (as_of) is declared", bool((env or {}).get("as_of")))]
    if n == 3:
        files = [p for d in (repo / f"data/raw/{SLUG}", repo / f"data/verified/{SLUG}") if d.exists() for p in d.rglob("*.json")]
        bad = [str(p.relative_to(repo)) for p in files if load(p) is None]
        return [("there are raw and verified JSON outputs", len(files) > 0), (f"every one parses ({len(files)} files; failing: {bad[:3]})", len(files) > 0 and not bad),
                ("every ingested set has a validated.json", bool(sets_of(repo)) and all((repo / f"data/verified/{SLUG}/{s}/validated.json").exists() for s in sets_of(repo)))]
    if n == 4:
        checks = []
        for s in STEP_SCRIPTS:
            p = script(repo, s)
            ok = p.exists()
            if ok:
                try:
                    compile(p.read_text(encoding="utf-8"), str(p), "exec")      # in memory: a readiness check must not write .pyc files
                except SyntaxError:
                    ok = False
            checks.append((f"{p.name} exists and compiles", ok))
        par = repo / f"scripts/tools/{SLUG}-parity-check.py"
        r = subprocess.run([sys.executable, str(par)], capture_output=True, text=True) if par.exists() and shutil.which("node") else None
        checks.append(("the port matches the original workflow's JavaScript in Node (parity check exit 0)", bool(r) and r.returncode == 0))
        return checks
    if n == 5:
        live = []
        for d in (repo / "logs", repo / f"data/raw/{SLUG}", repo / f"data/verified/{SLUG}"):
            if d.exists():
                for p in d.rglob("*.json"):
                    if SLUG in str(p) and re.search(r'"(live_call_performed|approved_for_live_action)": true', p.read_text(encoding="utf-8")):
                        live.append(str(p.relative_to(repo)))
        decided = bool(approval) and approval.get("decision") in ("approve", "deny") and bool((approval.get("decided_by") or {}).get("name"))
        step5 = sorted((repo / "logs").glob(f"{SLUG}-run-approved-tools-*.json"))
        d5 = load(step5[-1]) if step5 else None
        declined = [h["node"] for h in (d5 or {}).get("declined_handoffs", []) if h.get("executed") is False and h.get("live_call_performed") is False]
        return [("step 5 logged its declined handoffs (sheet read, quote call, model call, sheet append) as not executed", len(declined) >= 4),
                (f"no artifact records a live call or an approved live action unless a decision record approves it (found: {live[:3]})", not live or (decided and approval.get("decision") == "approve")),
                ("a decision record, if one exists, names a human and records approve or deny", approval is None or decided)]
    if n == 6:
        date, names = run_date(repo), sets_of(repo)
        miss_s, miss_f, absent = [], [], []
        for s in names:
            rp = repo / f"reports/generated/{SLUG}-{date}-{s}.md"
            lg = load(repo / f"logs/{SLUG}-{date}-{s}.json")
            if not rp.exists() or lg is None:
                absent.append(s)
                continue
            t = rp.read_text(encoding="utf-8")
            miss_s += [f"{s}:{x}" for x in REPORT_SECTIONS if f"## {x}" not in t]
            miss_f += [f"{s}:{x}" for x in LOG_FIELDS if x not in lg]
            if "**Reader:**" not in t or "**Decision enabled:**" not in t:
                miss_s.append(f"{s}:reader/decision")
        return [("there are sample sets to report on", bool(names)), (f"every set has a report and a log for the run's date (absent: {absent[:3]})", bool(names) and not absent),
                (f"every report has every contract section and its Reader and Decision enabled (missing: {miss_s[:3]})", bool(names) and not miss_s and not absent),
                (f"every log has every contract field (missing: {miss_f[:3]})", bool(names) and not miss_f and not absent)]
    return []


def recipe_tests(repo: Path) -> dict[int, str]:
    out = {}
    for line in (repo / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^(\d)\. .*? Test: `(.*)`\. Human capacity", line)
        if m:
            out[int(m.group(1))] = m.group(2)
    return out


RG_STANDIN = '#!/bin/sh\n# stand-in for ripgrep: same exit status (0 if a match, 1 if none) for the two uses the recipe makes of it\nargs=""\nfor a in "$@"; do case "$a" in --fixed-strings) f=-F;; -n) ;; *) set -- "$@";; esac; done\nif [ "$1" = "--fixed-strings" ]; then shift; exec grep -F -- "$@"; fi\nif [ "$1" = "-n" ]; then shift; exec grep -nE -- "$@"; fi\nexec grep -E -- "$@"\n'


def demonstrate(repo: Path) -> dict[str, Any]:
    tests, results = recipe_tests(repo), []
    recipe_text = (repo / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8")
    wf_rel = re.search(r"^\| Original n8n workflow JSON \| JSON \| `([^`]+)` \|", recipe_text, re.M).group(1)
    bindir = Path(tempfile.mkdtemp(prefix="rg-standin-"))
    (bindir / "rg").write_text(RG_STANDIN)
    (bindir / "rg").chmod(0o755)
    env = {**os.environ, "PATH": f"{bindir}:{os.environ['PATH']}"}

    def scratch(case: str) -> Path:
        d = Path(tempfile.mkdtemp(prefix=f"gate{case}-"))
        (d / "recipes").mkdir()
        return d

    def literal(n: int, d: Path) -> tuple[int, str]:
        r = subprocess.run(["bash", "-c", tests[n]], cwd=d, capture_output=True, text=True, env=env)
        return r.returncode, (r.stdout + r.stderr).strip()[:200]

    def ours(n: int, d: Path) -> bool:
        return all(ok for _, ok in gate(n, d)) and bool(gate(n, d))

    plan = {
        1: ("no recipe file and no workflow at all", lambda d: None),
        2: ("a run envelope that declares live mode and approves live calls, with no approval record", lambda d: (d.joinpath(f"data/raw/{SLUG}").mkdir(parents=True), d.joinpath(f"data/raw/{SLUG}/run-envelope.json").write_text(json.dumps({"mode": "live", "live_calls_approved": True, "as_of": "2026-12-24T00:00:00Z"})))),
        3: ("one raw JSON file that is not valid JSON, beside a valid one in each folder the test searches", lambda d: (d.joinpath(f"data/raw/{SLUG}").mkdir(parents=True), d.joinpath(f"data/verified/{SLUG}").mkdir(parents=True), d.joinpath(f"data/raw/{SLUG}/broken.json").write_text("{ not json"), d.joinpath(f"data/raw/{SLUG}/ok.json").write_text("{}"), d.joinpath(f"data/verified/{SLUG}/ok.json").write_text("{}"))),
        4: ("no step script exists, and the recipe's step-level [TODO: DEV] markers are gone (only the gate's own test text still contains the string)", lambda d: d.joinpath(f"recipes/{SLUG}.md").write_text("\n".join(l for l in recipe_text.splitlines() if "Test:" in l or "[TODO: DEV]" not in l))),
        5: ("a log that records a live call, no approval record, and no [TODO: APPROVE] marker left except inside the gate's own test text", lambda d: (d.joinpath(f"recipes/{SLUG}.md").write_text("\n".join(l for l in recipe_text.splitlines() if "Test:" in l or "[TODO: APPROVE]" not in l)), d.joinpath("logs").mkdir(), d.joinpath(f"logs/{SLUG}-run.json").write_text('{"live_call_performed": true}'))),
        6: ("every report and log present under the run's date (nothing is missing)", lambda d: None),
    }
    for n in range(1, 7):
        d = scratch(str(n))
        what, build = plan[n]
        if n in (4, 5):
            build(d)
        elif n == 6:
            ds = "2026-12-24"
            (d / "logs").mkdir()
            (d / "reports/generated").mkdir(parents=True)
            (d / f"data/raw/{SLUG}/ingest/clean").mkdir(parents=True)
            (d / f"data/raw/{SLUG}/ingest/clean/ingested.json").write_text("{}")
            (d / f"data/raw/{SLUG}/run-envelope.json").write_text(json.dumps({"mode": "sample", "live_calls_approved": False, "as_of": ds + "T00:00:00Z"}))
            (d / f"logs/{SLUG}-{ds}-clean.json").write_text(json.dumps({f: 1 for f in LOG_FIELDS}))
            (d / f"reports/generated/{SLUG}-{ds}-clean.md").write_text("**Reader:** x\n**Decision enabled:** y\n" + "".join(f"## {s}\n" for s in REPORT_SECTIONS))
            (d / f"logs/{SLUG}-{ds}.json").write_text("{}")                          # also the file the recipe's own test names
            (d / f"reports/generated/{SLUG}-{ds}.md").write_text("x")
        elif n != 1:
            build(d)
        code, out = literal(n, d)
        mine = ours(n, d)
        results.append({"gate": n, "name": NAMES[n], "recipe_test": tests[n], "scratch_tree": what, "recipe_test_exit": code, "recipe_test_output": out,
                        "recipe_test_verdict": "passes (exit 0)" if code == 0 else f"fails (exit {code})", "this_script_passes": mine,
                        "finding": ("the recipe's test exits 0 although the gate's condition is broken: it cannot fail here" if code == 0 and not mine else
                                    "the recipe's test fails although every file the gate asks about is present: it cannot pass" if code != 0 and mine else
                                    "the recipe's test and this script agree")})
        shutil.rmtree(d, ignore_errors=True)
    shutil.rmtree(bindir, ignore_errors=True)
    return {"recipe": SLUG, "date": run_date(repo), "note": "Scratch trees only; nothing under this repository's data, logs or reports is touched. ripgrep stand-in used for rg (see the script's header).", "gates": results}


def write_demo(repo: Path, doc: dict[str, Any]) -> None:
    d = repo / "logs" / SLUG
    d.mkdir(parents=True, exist_ok=True)
    (d / f"gate-test-demonstration-{doc['date']}.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    L = [f"# Gate test demonstration: {SLUG}", "", f"Date: {doc['date']}. {doc['note']}", "", "| Gate | Scratch tree | The recipe's own test | This script | Finding |", "|---|---|---|---|---|"]
    for g in doc["gates"]:
        L.append(f"| {g['gate']} {g['name']} | {g['scratch_tree']} | {g['recipe_test_verdict']} | {'passes' if g['this_script_passes'] else 'fails'} | {g['finding']} |")
    L += ["", "The recipe is not edited by this contribution, so these tests stay as written; this file records what they do.", ""]
    (d / f"gate-test-demonstration-{doc['date']}.md").write_text("\n".join(L), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gate", type=int)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--demonstrate", action="store_true")
    ap.add_argument("--repo", default=str(REPO))
    a = ap.parse_args()
    repo = Path(a.repo)
    if a.demonstrate:
        doc = demonstrate(repo)
        write_demo(repo, doc)
        for g in doc["gates"]:
            print(f"gate {g['gate']} {g['name']:22} recipe test: {g['recipe_test_verdict']:16} this script: {'passes' if g['this_script_passes'] else 'fails':6} | {g['finding']}")
        return 0
    gates = list(NAMES) if a.all else [a.gate]
    if a.gate not in NAMES and not a.all:
        print(json.dumps({"gate": a.gate, "passed": False, "reason": "unknown gate"}))
        return 2
    rc = 0
    for n in gates:
        checks = gate(n, repo)
        passed = bool(checks) and all(ok for _, ok in checks)
        rc = rc or (0 if passed else 1)
        print(json.dumps({"gate": n, "name": NAMES[n], "passed": passed, "checks": [{"condition": c, "met": ok} for c, ok in checks],
                          "reason": "all conditions met" if passed else "not met: " + "; ".join(c for c, ok in checks if not ok)}, sort_keys=True, ensure_ascii=False))
    return rc


if __name__ == "__main__":
    sys.exit(main())
