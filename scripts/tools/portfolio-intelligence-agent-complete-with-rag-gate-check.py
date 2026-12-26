"""Purpose: The recipe's six phase gates, each with a real failure path: a gate fails on an empty tree.
Input: --gate 1..6 or --all; --repo.
Output: one JSON line per gate on stdout. Exit 0 = all conditions met, 1 = not met, 2 = unknown gate.
Side effects: none. A passing gate is not a decision: that is a named person's record under logs/gate-decisions/.
Idempotent: Yes.
Recipe: recipes/portfolio-intelligence-agent-complete-with-rag.md
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

SLUG = "portfolio-intelligence-agent-complete-with-rag"
REPO = Path(__file__).resolve().parents[2]
NAMES = {1: "Source gate", 2: "Scope gate", 3: "Data-shape gate", 4: "Script-readiness gate", 5: "Approval gate", 6: "Report gate"}
STEPS = ["tools/{}-verify-provenance.py", "ingest/{}-ingest-inputs.py", "gigo/{}-validate-data-shape.py", "gigo/{}-transform-quality-check.py",
         "tools/{}-run-approved-tools.py", "tools/{}-produce-human-report.py"]


def load(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def gate(n: int, repo: Path) -> list[tuple[str, bool]]:
    raw, ver = repo / f"data/raw/{SLUG}", repo / f"data/verified/{SLUG}"
    env = load(raw / "run-envelope.json") or {}
    date = str(env.get("as_of", ""))[:10]
    sets = sorted(p.parent.name for p in (raw / "ingest").glob("*/ingested.json"))
    if n == 1:
        recipe = repo / f"recipes/{SLUG}.md"
        m = re.search(r"`(data/mycroft-main/[^`]+\.json)`", recipe.read_text(encoding="utf-8")) if recipe.is_file() else None
        return [("the recipe names its workflow", bool(m)), ("the workflow parses and has nodes", bool(m and (load(repo / m.group(1)) or {}).get("nodes")))]
    if n == 2:
        return [("mode is sample", env.get("mode") == "sample"), ("live calls are not approved", env.get("live_calls_approved") is False)]
    if n == 3:
        files = [p for d in (raw, ver) if d.is_dir() for p in d.rglob("*.json")]
        return [("there are JSON outputs", bool(files)), ("every one parses", bool(files) and all(load(p) is not None for p in files)),
                ("every ingested set was validated", bool(sets) and all((ver / s / "validated.json").is_file() for s in sets))]
    if n == 4:
        checks = []
        for s in STEPS:
            p = repo / "scripts" / s.format(SLUG)
            checks.append((f"{p.name} exists", p.is_file()))
        par = load(ver / "parity-check.json") or {}
        checks.append(("parity check recorded with no mismatch", par.get("mismatches") == 0 and par.get("node_outputs_compared", 0) > 0))
        return checks
    if n == 5:
        log = load(repo / f"logs/{SLUG}-run-approved-tools-{date}.json") or {}
        handoffs = log.get("declined_handoffs", [])
        return [("step 5 recorded its declined actions", len(handoffs) >= 5),
                ("none was executed", bool(handoffs) and all(h.get("executed") is False and h.get("live_call_performed") is False for h in handoffs))]
    if n == 6:
        reports = [repo / f"reports/generated/{SLUG}-{date}-{s}.md" for s in sets]
        logs = [repo / f"logs/{SLUG}-{date}-{s}.json" for s in sets]
        need = ("**Reader:**", "**Decision enabled:**", "## Verified findings", "## Inferred findings", "## Decision recommendation")
        return [("every set has a log", bool(sets) and all(load(p) is not None for p in logs)),
                ("every set has a report with reader, decision and findings", bool(sets) and all(p.is_file() and all(k in p.read_text() for k in need) for p in reports))]
    return []


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--gate", type=int)
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--repo", default=str(REPO))
    a = ap.parse_args()
    if not a.all and a.gate not in NAMES:
        print(json.dumps({"gate": a.gate, "passed": False, "reason": "unknown gate"}))
        return 2
    rc = 0
    for n in (NAMES if a.all else [a.gate]):
        checks = gate(n, Path(a.repo))
        ok = bool(checks) and all(m for _, m in checks)
        rc = rc or (0 if ok else 1)
        print(json.dumps({"gate": n, "name": NAMES[n], "passed": ok, "not_met": [c for c, m in checks if not m]}))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
