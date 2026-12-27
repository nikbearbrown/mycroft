"""Purpose: Step 6 of recipes/n8n-risk-management-agent.md: write the human report and the agent log for one sample set, from the
files steps 1 to 5 left behind. Every number in the report is read from, or recomputed from, those files, and the report says which.
Findings the files support are labelled verified; readings of an invented sample are labelled inferred. The recommendation only ever
approves a sample-mode next phase: live execution stays blocked while no approval record exists.
Input: data/raw/n8n-risk-management-agent/ingest/<set>/ingested.json and source-check.json (step 2), data/verified/n8n-risk-management-agent/
       <set>/ (validated.json, quality-checked.json, risk-output.json), parity-check.json if it exists, the latest step-1 and step-5 logs in
       logs/, the run envelope and the recipe.
Output: reports/generated/n8n-risk-management-agent-<DATE>-<set>.md (the recipe's Output Contract: reader, decision enabled, the fifteen
        sections in order) and logs/n8n-risk-management-agent-<DATE>-<set>.json (the contract's sixteen agent-output fields).
Judged from evidence, not asserted: the three stop conditions (the placeholders the workflow still carries, the envelope and approval
        record, the declined external writes), the phase gates (reported as what the files show, by scripts/tools/n8n-risk-management-agent-
        gate-check.py; none is cleared here, a named person clears a gate), and the typed TODOs still open in the recipe text.
Cross-checks: the SHA-256 step 2 recorded must equal the manifest's; step 3's promoted document must equal step 2's.
Side effects: writes those two files per set unless --no-write. No network, no credentials, no model call.
Idempotent: Yes when --now is pinned; the clock is read only for generated_at (the date is the envelope's as_of).
Errors: exit 2, nothing written, if step 2 output is missing, a cross-check disagrees, the envelope declares live calls, or an approval is
        claimed without a record. Exit 0 otherwise, including when step 3 or step 4 stopped the set: the report then says what stopped it.
Recipe: recipes/n8n-risk-management-agent.md
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SLUG = "n8n-risk-management-agent"
REPO = Path(__file__).resolve().parents[2]
READER = "the domain lead or human boss responsible for accepting the Risk Management Agent run"
DECISION = "approve the run for the next sample-mode phase, request source or data fixes, or block live execution"


def jl(p: Path) -> Any:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def gate_module(repo: Path):
    spec = importlib.util.spec_from_file_location("gatecheck", repo / f"scripts/tools/{SLUG}-gate-check.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def latest(logs: Path, pat: str) -> tuple[Path | None, Any]:
    c = sorted(logs.glob(pat))
    return (c[-1], jl(c[-1])) if c else (None, None)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--set", action="append")
    ap.add_argument("--raw-dir")
    ap.add_argument("--verified-dir")
    ap.add_argument("--log-dir")
    ap.add_argument("--report-dir")
    ap.add_argument("--now")
    ap.add_argument("--fixture-set", action="append", help="alias of --set")
    ap.add_argument("--no-write", action="store_true", help="print what would be written; write nothing")
    ap.add_argument("--sample", action="store_true", help="accepted because the recipe's command line names it; sample mode is the only mode this script runs")
    a = ap.parse_args()
    repo = Path(a.repo)
    raw = Path(a.raw_dir) if a.raw_dir else repo / f"data/raw/{SLUG}"
    ver = Path(a.verified_dir) if a.verified_dir else repo / f"data/verified/{SLUG}"
    logs = Path(a.log_dir) if a.log_dir else repo / "logs"
    rep_dir = Path(a.report_dir) if a.report_dir else repo / "reports/generated"
    env = jl(raw / "run-envelope.json")
    if not env or env.get("mode") != "sample" or env.get("live_calls_approved") is not False:
        print("the run envelope is missing or does not declare sample mode with no live calls", file=sys.stderr)
        return 2
    if (logs / "gate-decisions" / f"{SLUG}-approval.json").exists() is False and any(str(env.get(k)).lower() == "true" for k in ("live_calls_approved",)):
        print("an approval is claimed without a record", file=sys.stderr)
        return 2
    date, now = env["as_of"][:10], a.now or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    recipe_text = (repo / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8")
    purpose = re.search(r"## Purpose\s+(.*?)\n\n", recipe_text, re.S).group(1).strip()
    todos = Counter(re.findall(r"\[TODO: ([A-Z ]+)\]", recipe_text))
    manifest = (jl(raw / "sample/manifest.json") or {}).get("files", {})
    sc = jl(raw / "ingest/source-check.json")
    p1, step1 = latest(logs, f"{SLUG}-provenance-*.json")
    p5, step5 = latest(logs, f"{SLUG}-run-approved-tools-*.json")
    parity = jl(ver / "parity-check.json")
    gm = gate_module(repo)
    gate_rows = []
    for n in range(1, 6):
        ch = gm.gate(n, repo)
        gate_rows.append((n, gm.NAMES[n], "conditions hold" if all(ok for _, ok in ch) else "not met: " + "; ".join(c for c, ok in ch if not ok)))
    names = a.set or a.fixture_set or sorted(p.parent.name for p in (raw / "ingest").glob("*/ingested.json"))
    for name in names:
        ing = jl(raw / "ingest" / name / "ingested.json")
        if ing is None:
            print(f"{name}: step 2 output is missing; nothing written", file=sys.stderr)
            return 2
        key = f"{name}/inputs.json"
        if manifest and ing.get("sha256") != manifest.get(key, {}).get("sha256"):
            print(f"{name}: the SHA-256 step 2 recorded is not the manifest's; nothing written", file=sys.stderr)
            return 2
        val, qc, out = jl(ver / name / "validated.json"), jl(ver / name / "quality-checked.json"), jl(ver / name / "risk-output.json")
        if val and val.get("document") is not None and val["document"] != ing.get("document"):
            print(f"{name}: step 3's promoted document is not step 2's; nothing written", file=sys.stderr)
            return 2
        rows = (ing.get("document") or {}).get("portfolio_rows", [])
        quotes = (ing.get("document") or {}).get("quotes", [])
        s3 = "accepted" if val and val.get("document") is not None else "REJECTED" if val else "not run"
        s4 = "not run" if not qc else ("stopped: the original would throw" if qc["rejects"] else "checked")
        s5 = "not run" if not out else ("stopped" if out["stopped"] else "ran")
        stopped_at = None if (s3 == "accepted" and s4 == "checked") else (3 if s3 != "accepted" else 4)
        flags, rejects = (qc or {}).get("flags", []), ((val or {}).get("rejects") or []) + ((qc or {}).get("rejects") or [])
        steps = [(1, "Verify provenance", "done" if step1 and step1.get("exists") and step1.get("node_table_match") else "missing or failed"), (2, "Ingest declared inputs", "done"),
                 (3, "Validate data shape", s3), (4, "Transform and quality check", s4), (5, "Run approved tools", s5), (6, "Produce human report", "this report")]
        items = (out or {}).get("items", [])
        L = [f"# Risk Management Agent: human report, set {name}, {date}", "", f"**Reader:** {READER}", f"**Decision enabled:** {DECISION}", "",
             "## Run summary", f"Sample mode, set `{name}` ({ing.get('kind')}), run date {date}. Step 3 {s3}; step 4 {s4}; step 5 {s5}. "
             + (f"The run stopped at step {stopped_at}: {rejects[0].get('reason') if rejects else 'see rejects'}." if stopped_at else f"{len(items)} positions were scored by the ported code."),
             "No live call was made, no external write was made and no model was called. Every figure below is read from the files named.", "",
             "## Purpose", purpose, "", "## Source inventory"]
        L += [f"- {n['node']} ({n['status']}): {n['role']}. {n['reason']}" + (f" Placeholders: {', '.join(n['credential_placeholders'])}." if n.get('credential_placeholders') else "") for n in (sc or {}).get("nodes", [])]
        L += ["", "## Inputs used", f"- Workflow: `{(step1 or {}).get('workflow')}`, SHA-256 `{(step1 or {}).get('workflow_sha256')}` (step 1).",
              f"- Set file: `data/raw/{SLUG}/sample/{key}`, SHA-256 `{ing.get('sha256')}`, kind {ing.get('kind')}: {manifest.get(key, {}).get('from')}. Exercises: {manifest.get(key, {}).get('exercises')}.",
              f"- Run envelope: mode {env['mode']}, live calls approved {env['live_calls_approved']}, as_of {env['as_of']}.", "", "## Phase-gate results",
              "What the files show, by `scripts/tools/n8n-risk-management-agent-gate-check.py`. None is cleared here; a named person clears a gate."]
        L += [f"- Gate {n} {nm}: {res}." for n, nm, res in gate_rows] + [f"- Gate 6 Report gate: this step writes the files it examines; run the gate check after it.", "",
              "## Steps completed"] + [f"{i}. {nm}: {st}" for i, nm, st in steps]
        L += ["", "## Records seen", f"{len(rows)} portfolio rows and {len(quotes)} quote responses (step 2: {ing.get('record_count')} records).", "", "## Rejects"]
        L += [f"- {r.get('where', 'quote ' + str(r.get('quote_index')))}: {r['reason']}" for r in rejects] or ["- none"]
        L += ["", "## Duplicates", ("- " + ", ".join(map(str, qc["duplicates"])) + " appears more than once in the sheet") if qc and qc["duplicates"] else "- none found by step 4" if qc else "- not checked (step 4 did not run)", "", "## Flags"]
        L += [f"- {f['flag']}{' (' + str(f['ticker']) + ')' if 'ticker' in f else ''}: {f['evidence']}" for f in flags] or ["- none"]
        L += ["", "## Typed TODOs", "The recipe is not edited by this contribution, so its typed TODOs are all still open: " + ", ".join(f"{k}: {v}" for k, v in sorted(todos.items())) + ".", "",
              "## Human approvals", "None. No approval record exists (`logs/gate-decisions/" + SLUG + "-approval.json`), so no live call, external write or model call is approved.", "", "## Verified findings"]
        vf = []
        if items:
            vf.append("Per position (risk score, alert level, action): " + "; ".join(f"{i['report']['ticker']} {i['report']['risk_score']} {i['report']['alert_level']} {i['report']['action']}" for i in items) + ".")
            vf.append(f"The model call is declined, so ai_analysis reads \"Analysis pending\" on {sum(1 for i in items if i['report']['ai_analysis'] == 'Analysis pending')} of {len(items)} rows.")
            over = [i['report']['ticker'] for i in items if (i['risk']['risk']['risk_score'] or 0) > 100]
            if over:
                vf.append(f"{', '.join(over)} scored above 100, although the prompt to the model calls the score out of 100.")
            nulls = [i['report']['ticker'] for i in items if i['risk']['metrics']['current_price'] == "NaN"]
            if nulls:
                vf.append(f"{', '.join(map(str, nulls))}: the price is not a number, every figure is NaN, no rule fires and the row reads risk score 0, alert INFO, action HOLD.")
        if parity:
            sm = parity["summary"]
            vf.append(f"The port matches the original JavaScript in Node ({sm['runs_compared']} runs compared: {sm['results']['identical']} identical, {sm['results']['both throw, same message']} both throwing the same message, {sm['results']['DIFFERENT']} different; node {sm['node_version']}).")
        L += [f"- {x}" for x in vf] or ["- none (the set stopped before the tools ran)"]
        L += ["", "## Inferred findings", "Readings of an invented sample, not facts about any real portfolio:"]
        inf = []
        if rows:
            inf.append(f"With {len(rows)} holdings the average position is {100 / len(rows):.0f}% of the portfolio, so a 5% cap that fires 'Position oversized' above 5% and 'severely oversized' above 7.5% flags a portfolio this size whatever its holdings.")
        inf.append("The 'volatility' is one day's change scaled to a year; a quiet stock on a bad day reads as volatile and the stop-loss moves with it (step 4 note).")
        L += [f"- {x}" for x in inf]
        L += ["", "## Decision recommendation", "Approve the next phase **in sample mode only**. " + ("The set stopped at step " + str(stopped_at) + "; fix the input and rerun before anything else. " if stopped_at else "")
              + "Do not approve live execution: no approval record exists, the workflow's sheet ids and API keys are placeholders, and the ported rules' adequacy is a person's judgment (P1), not something this report establishes. Nothing here is investment advice.", ""]
        rp = rep_dir / f"{SLUG}-{date}-{name}.md"
        log = {"workflow": (step1 or {}).get("workflow"), "run_id": f"{SLUG}-{date}-{name}", "mode": "sample", "steps_completed": [i for i, _, st in steps if st in ("done", "accepted", "checked", "ran", "this report")],
               "records_seen": len(rows), "rejects": rejects, "duplicates": (qc or {}).get("duplicates", []), "flags": [f["flag"] for f in flags],
               "stop_conditions": {"credentials_or_ids_missing": (step1 or {}).get("placeholders", []), "approval_record": "none", "external_writes": "none performed (Log to Sheets declined)",
                                   "contradiction_with_live_data": "not judged: no live data was fetched"},
               "todo_items": dict(todos), "source_files": [f"data/raw/{SLUG}/sample/{key}", (step1 or {}).get("workflow")], "gate_decisions": [], "generated_at": now,
               "raw_output_paths": [f"data/raw/{SLUG}/ingest/{name}/ingested.json", f"data/raw/{SLUG}/ingest/source-check.json"],
               "verified_output_paths": [f"data/verified/{SLUG}/{name}/{f}" for f in ("validated.json", "quality-checked.json", "risk-output.json") if (ver / name / f).exists()],
               "report_path": f"reports/generated/{SLUG}-{date}-{name}.md"}
        if not a.no_write:
            rep_dir.mkdir(parents=True, exist_ok=True)
            rp.write_text("\n".join(L), encoding="utf-8")
            (logs / f"{SLUG}-{date}-{name}.json").write_text(json.dumps(log, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"{name:22} report + log {'not written (--no-write)' if a.no_write else 'written'} ({len(flags)} flags, {len(rejects)} rejects, {s5})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
