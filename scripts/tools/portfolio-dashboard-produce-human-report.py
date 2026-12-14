"""Purpose: Step 6 of recipes/portfolio-dashboard.md: write the human report and the agent log for one sample set, from the files
steps 1 to 5 left behind. Every number in the report is read from, or recomputed from, those files, and the report says which.
Findings the files support are labelled verified; readings of an invented sample are labelled inferred. The recommendation only
ever approves a sample-mode next phase: live execution stays blocked while no approval record exists.
Input: data/raw/portfolio-dashboard/ingest/<set>/ingested.json and source-check.json (step 2), data/verified/portfolio-dashboard/
       <set>/ (validated.json, quality-checked.json, dashboard.html), render-check.json, the latest step-1 and step-5 logs in logs/,
       the run envelope and the recipe.
Output: reports/generated/portfolio-dashboard-<DATE>-<set>.md (the recipe's Output Contract: reader, decision enabled, the fifteen
        sections in order) and logs/portfolio-dashboard-<DATE>-<set>.json (the contract's sixteen agent-output fields).
Judged from evidence, not asserted: the four stop conditions (a scan for hardcoded credentials, the envelope and approval record,
        the presence of the local data, and the page's own text against sample data), the six phase gates (reported as what the
        files show; none is cleared here, a named person clears a gate), and the typed TODOs still open in the recipe text.
Cross-checks: the SHA-256 step 2 recorded must equal the manifest's; step 3's promoted document must equal step 2's; step 5's page
        must equal what the port makes from step 3's document, character for character.
Side effects: writes those two files. No network, no credentials, no model call.
Idempotent: Yes when --now is pinned; the clock is read only for generated_at (the date is the envelope's as_of).
Errors: exit 2, nothing written, if step 2 or 3 output is missing, a cross-check disagrees, the envelope declares live calls, or an
        approval is claimed without a record. Exit 0 otherwise, including when step 3 or step 4 stopped the set: the report then
        says what stopped it and recommends fixes.
Recipe: recipes/portfolio-dashboard.md
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SLUG = "portfolio-dashboard"
REPO = Path(__file__).resolve().parents[2]
SECTIONS = ["Run summary", "Purpose", "Source inventory", "Inputs used", "Phase-gate results", "Steps completed", "Records seen",
            "Rejects", "Duplicates", "Flags", "Typed TODOs", "Human approvals", "Verified findings", "Inferred findings",
            "Decision recommendation"]
LOG_FIELDS = ["workflow", "run_id", "mode", "steps_completed", "records_seen", "rejects", "duplicates", "flags", "stop_conditions",
              "todo_items", "source_files", "gate_decisions", "generated_at", "raw_output_paths", "verified_output_paths", "report_path"]
CRED = re.compile(r"(api[_-]?key|apikey|secret|token|password|bearer)\s*[:=]\s*['\"][A-Za-z0-9_\-]{12,}['\"]", re.I)


class Refuse(Exception):
    pass


def rd(p: Path) -> Any:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Refuse(f"{p}: cannot read ({e})") from e


def load_port() -> Any:
    p = REPO / "scripts" / "tools" / f"{SLUG}-run-approved-tools.py"
    spec = importlib.util.spec_from_file_location("dashboard_port", p)
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def build(a: argparse.Namespace) -> tuple[str, dict[str, Any], str, str]:
    repo = Path(a.repo)
    raw, ver, logs = Path(a.raw_dir), Path(a.verified_dir) / a.fixture_set, Path(a.log_dir)
    env = rd(raw / "run-envelope.json")
    recipe = (repo / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8")
    approval = repo / "logs" / "gate-decisions" / f"{SLUG}-approval.json"
    if env.get("live_calls_approved") or env.get("mode") != "sample":
        raise Refuse("the run envelope declares live calls or a mode other than sample (a stop condition in the recipe)")
    if approval.exists():
        raise Refuse("an approval record exists; this script reports sample runs only")
    ing = rd(raw / "ingest" / a.fixture_set / "ingested.json")
    sc = rd(raw / "ingest" / "source-check.json")
    v3 = rd(ver / "validated.json")
    q = rd(ver / "quality-checked.json") if (ver / "quality-checked.json").exists() else None
    port = load_port()
    # cross-checks
    manifest = rd(raw / "sample" / "manifest.json")["files"]
    for rec in ing["records"]:
        if manifest.get(rec["file"].replace("sample/", ""), {}).get("sha256") != rec["sha256"]:
            raise Refuse(f"step 2's SHA-256 for {rec['file']} does not match the manifest")
    if not v3["rejects"] and (not ing["records"] or v3["document"] != ing["records"][0]["body"]):
        raise Refuse("step 3's promoted document is not step 2's document")
    page_path = ver / "dashboard.html"
    page = page_path.read_text(encoding="utf-8") if page_path.exists() else None
    if page is not None and page != port.render_dashboard(v3["document"]):
        raise Refuse("step 5's page is not what the port makes from step 3's document")
    tools_log = next(iter(sorted(logs.glob(f"{SLUG}-run-approved-tools-*-{a.fixture_set}.json"))[-1:]), None)
    tools = rd(tools_log) if tools_log else None
    prov_log = next(iter(sorted(logs.glob(f"{SLUG}-provenance-*.json"))[-1:]), None)
    prov = rd(prov_log) if prov_log else None
    rc = next((r for r in rd(ver.parent / "render-check.json")["sets"] if r["set"] == a.fixture_set), None) if (ver.parent / "render-check.json").exists() else None

    now = datetime.fromisoformat(a.now) if a.now else datetime.now(timezone.utc)
    date = env["as_of"][:10]
    run_id = f"{SLUG}-{date}-{a.fixture_set}"
    scan = sorted((repo / "scripts").glob(f"*/{SLUG}-*.py")) + [raw / "run-envelope.json", repo / "recipes" / f"{SLUG}.md"]
    hits = [str(p.relative_to(repo)) for p in scan if p.exists() and CRED.search(p.read_text(encoding="utf-8"))]
    claims_in_page = page is not None and "Real-time tracking" in page
    stops = [
        {"condition": "credentials, keys, database destinations, emails or tokens hardcoded", "triggered": bool(hits),
         "evidence": f"scanned {len(scan)} files for key/secret/token/password assignments: " + (f"found in {hits}" if hits else "none found")},
        {"condition": "live calls, writes, notifications, trades or publication without approval", "triggered": False,
         "evidence": f"envelope mode {env.get('mode')!r}, live_calls_approved {env.get('live_calls_approved')}; no approval record; every handoff in the step-5 log "
                     f"has approved_for_live_action {sorted({h['approved_for_live_action'] for h in (tools or {}).get('live_handoffs', [])}) or 'n/a (step 5 did not run)'}"},
        {"condition": "required local source data missing and no approved live path", "triggered": bool(ing["rejects"]),
         "evidence": f"step 2 ingested {ing['record_count']} document(s) for set {a.fixture_set!r} with {len(ing['rejects'])} reject(s)"},
        {"condition": "outputs omit provenance or make unsupported analytical claims", "triggered": claims_in_page,
         "evidence": ("the page this step wrote says \"Real-time tracking of your AI stock investments\" and \"Data from Yahoo Finance\" on frozen sample data: "
                      "text the original node writes on every page. This is a judgment for the person reading the report, not cleared here" if claims_in_page
                      else "no page was written for this set" if page is None else "the page carries no such claim")},
    ]
    steps = [(1, "Verify provenance", prov is not None), (2, "Ingest declared inputs", True),
             (3, "Validate data shape", not v3["rejects"]), (4, "Transform and quality check", q is not None),
             (5, "Run approved tools", page is not None), (6, "Produce human report", True)]
    stopped_at = next((n for n, _, ok in steps if not ok and n != 6), None)
    gates = [("1 Source", "the recipe and workflow exist, and step 1 recorded: " + (prov["result"] if prov else "no record")),
             ("2 Scope", f"envelope declares {env['mode']} mode, live calls approved: {env['live_calls_approved']}"),
             ("3 Data-shape", f"step 3: {'promoted' if not v3['rejects'] else str(len(v3['rejects'])) + ' reject(s)'}"),
             ("4 Script-readiness", "all six step scripts exist" if all((repo / "scripts" / d / f"{SLUG}-{n}.py").exists() for d, n in
                                    [("tools", "verify-provenance"), ("ingest", "ingest-inputs"), ("gigo", "validate-data-shape"), ("gigo", "transform-quality-check"),
                                     ("tools", "run-approved-tools"), ("tools", "produce-human-report")]) else "a script is missing"),
             ("5 Approval", "no approval record; live calls, the webhook and the Chart.js load stay approval-required"),
             ("6 Report", "this report and its log")]
    todos = re.findall(r"^\d\. Step name: ([^.]+)\..*?\n\s+Script called: `([^`]+)`( \[TODO: DEV\])?", recipe, re.M | re.S)
    open_todos = [f"[TODO: DEV] step: {n}: {s}" for n, s, t in todos if t]
    flags = (q or {}).get("flags", [])
    rejects = [{"stage": "step 3", **r} for r in v3["rejects"]] + [{"stage": "step 4", **r} for r in (q or {}).get("rejects", [])]
    raw_paths = [f"data/raw/{SLUG}/sample/{a.fixture_set}/portfolio-summary.json", f"data/raw/{SLUG}/ingest/{a.fixture_set}/ingested.json", f"data/raw/{SLUG}/ingest/source-check.json"]
    ver_paths = [f"data/verified/{SLUG}/{a.fixture_set}/{f}" for f in ("validated.json", "quality-checked.json", "dashboard.html") if (ver / f).exists()]
    report_path = f"reports/generated/{run_id}.md"
    log = {"workflow": "Portfolio Dashboard", "run_id": run_id, "mode": env["mode"], "steps_completed": [n for n, _, ok in steps if ok],
           "records_seen": v3["record_count"], "rejects": rejects, "duplicates": (q or {}).get("duplicates", []), "flags": flags,
           "stop_conditions": stops, "todo_items": open_todos, "source_files": raw_paths[:1], "gate_decisions": [],
           "generated_at": now.isoformat(timespec="seconds"), "raw_output_paths": raw_paths, "verified_output_paths": ver_paths, "report_path": report_path}
    assert list(log) == LOG_FIELDS

    verified = []
    verified.append(f"Step 2 ingested the frozen document ({ing['records'][0]['sha256'][:12] if ing['records'] else 'none'}), matching the manifest (`data/raw/{SLUG}/sample/manifest.json`).")
    verified.append(f"Step 3: {v3['record_count']} holdings; " + ("promoted." if not v3["rejects"] else "rejected: " + "; ".join(r["reason"] for r in v3["rejects"][:3]) + "."))
    if q:
        verified.append(f"Step 4: {q['verified_count']} of {q['record_count']} holdings without a reject, {len(q['rejects'])} reject(s), {len(q['flags'])} flag(s) (`quality-checked.json`).")
    if page is not None:
        verified.append(f"Step 5 wrote the page ({len(page)} characters); it equals what the port makes from step 3's document (checked here), and the parity check compares the port with the original's own JavaScript run in Node (`parity-check.json`).")
    if rc and "throws" not in rc:
        verified.append(f"Render check: table rows {rc['table_rows_vs_holdings']}; chart script parses: {rc['chart_script_parses']}; NaN cells {rc['nan_cells']}; elements the ticker added {rc['elements_not_in_control'] or 'none'}.")
    inferred = ["The sample is invented; nothing here says anything about a real portfolio or real prices.",
                "A flag is where the page would show a number or text a reader might trust and should not; whether that matters to a real reader is a judgment for the person who accepts the run."]
    if stopped_at:
        rec = f"Do not treat this set as dashboard-ready: it stopped at step {stopped_at}. Fix the cause named in Rejects, then re-run steps 3 to 5. Live execution stays blocked: no approval record exists."
    else:
        rec = "Approve a sample-mode next phase only. Live execution (the webhook, the fetcher call, the CDN script) stays blocked: no approval record exists, and the page's own \"Real-time\" and \"Yahoo Finance\" text is not supported by sample data."

    S: dict[str, str] = {}
    S["Run summary"] = (f"Run `{run_id}`, sample mode, set `{a.fixture_set}` ({ing['records'][0]['kind'] if ing['records'] else 'no document'}). Holdings in the document: {v3['record_count']}. "
                        f"Steps completed: {', '.join(str(n) for n, _, ok in steps if ok)}." + (f" Stopped at step {stopped_at}" + (" because step 4 rejected a ticker." if (stopped_at == 5 and q and q["rejects"]) else ".") if stopped_at else " Not stopped."))
    S["Purpose"] = "Portfolio Dashboard turns the Portfolio Price Fetcher's summary into the HTML page a person opens. This run asks what the page contains for this summary."
    S["Source inventory"] = "\n".join(f"- {s['node']}: {s['status']}. {s['reason']}" for s in sc["sources"])
    S["Inputs used"] = f"- `{raw_paths[0]}` (SHA-256 {ing['records'][0]['sha256'][:12] if ing['records'] else 'none'}…).\n- The workflow the recipe declares, and the Python port of its calculation node."
    S["Phase-gate results"] = "\n".join(f"- Gate {n}: {t}. Not cleared: no named person has logged a decision." for n, t in gates)
    S["Steps completed"] = "\n".join(f"- Step {n}, {name}: {'done' if ok else 'not done'}" for n, name, ok in steps)
    S["Records seen"] = f"{v3['record_count']} holdings in set `{a.fixture_set}`" + (f" ({q['verified_count']} without a reject)" if q else "") + "."
    S["Rejects"] = "\n".join(f"- {r['stage']}: `{r.get('field', r.get('where', ''))}`: {r['reason']}" for r in rejects) or "None."
    S["Duplicates"] = "\n".join(f"- {d['ticker']} x{d['count']}" for d in (q or {}).get("duplicates", [])) or "None."
    S["Flags"] = "\n".join(f"- `{f['code']}` at {f['where']}: expected {f['said']}, found {f['found']}." for f in flags) or ("None." if q else "Step 4 did not run for this set.")
    S["Typed TODOs"] = ("The recipe still lists these, and this change does not edit the recipe:\n" + "\n".join(f"- {t}" for t in open_todos)) if open_todos else "None open in the recipe text."
    S["Human approvals"] = "None. No approval record exists, so the webhook, the call to the fetcher and the Chart.js load remain approval-required."
    S["Verified findings"] = "\n".join(f"- {v}" for v in verified)
    S["Inferred findings"] = "\n".join(f"- {v}" for v in inferred)
    S["Decision recommendation"] = rec
    md = [f"# Portfolio Dashboard run report: {run_id}", "",
          "**Reader:** the domain lead or human boss responsible for accepting this run. **Decision enabled:** approve the run for a sample-mode next phase, request source or schema fixes, or block live execution.", ""]
    for name in SECTIONS:
        md += [f"## {name}", "", S[name], ""]
    md += [f"Full data: `{ver_paths[0] if ver_paths else raw_paths[1]}` and the files named in the log (`logs/{run_id}.json`).", ""]
    return run_id, log, "\n".join(md), report_path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fixture-set", default="clean")
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--raw-dir", default=str(REPO / "data" / "raw" / SLUG))
    ap.add_argument("--verified-dir", default=str(REPO / "data" / "verified" / SLUG))
    ap.add_argument("--log-dir", default=str(REPO / "logs"))
    ap.add_argument("--report-dir", default=str(REPO / "reports" / "generated"))
    ap.add_argument("--now", default=None, help="pin generated_at (ISO)")
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    try:
        run_id, log, md, _ = build(a)
    except Refuse as e:
        print(f"step 6 refuses, nothing written: {e}")
        return 2
    if not a.no_write:
        Path(a.log_dir).mkdir(parents=True, exist_ok=True)
        Path(a.report_dir).mkdir(parents=True, exist_ok=True)
        (Path(a.log_dir) / f"{run_id}.json").write_text(json.dumps(log, indent=1) + "\n", encoding="utf-8")
        (Path(a.report_dir) / f"{run_id}.md").write_text(md, encoding="utf-8")
    print(f"step 6: {run_id}: {len(log['flags'])} flag(s), {len(log['rejects'])} reject(s), {len(log['stop_conditions'])} stop conditions judged" + (" (not written)" if a.no_write else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
