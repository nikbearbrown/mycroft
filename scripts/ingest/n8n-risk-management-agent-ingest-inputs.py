"""Purpose: Step 2 of recipes/n8n-risk-management-agent.md: ingest the declared inputs, and account for every source the workflow
names, without a live call (the "Source and Credential Check" the recipe's stop conditions call for).
Input: the run envelope (data/raw/n8n-risk-management-agent/run-envelope.json), the workflow JSON the recipe declares (its eight
       nodes), the frozen sample sets under data/raw/n8n-risk-management-agent/sample/ with the SHA-256 frozen in manifest.json,
       step 1's provenance record if one exists, and the approval record at logs/gate-decisions/n8n-risk-management-agent-approval.json
       if one exists.
Output: under data/raw/n8n-risk-management-agent/ingest/:
        <set>/ingested.json     the recipe's step-2 fields (records, source_name, source_type, fetched_at, sample_mode, rejects)
                                plus record_count, the step-1 record it follows and the document unchanged; one record per
                                portfolio row, holding the row and the quote at the same position;
        <set>/ingest-audit.md   the same, for a person to read;
        source-check.json       every node the workflow names, each available, skipped or approval-required, with the credential
                                placeholder it carries and the prior step's result beside it.
Side effects: writes those files unless --no-write. No network, no model call, no credential read: the environment is never asked
              for a value.
Idempotent: Yes; byte-identical files for the same inputs (fetched_at is the envelope's as_of unless --now pins another).
Errors: exit 1 (stop before transformation) if the run envelope is missing, is not sample mode or approves live calls; if the
        workflow is missing, unparseable or lacks one of its eight nodes; if the manifest is missing; or if a set's file is missing,
        is not listed in the manifest, differs from the SHA-256 frozen there, or is not valid JSON. The files are still written, so
        the reason is kept. Exit 2 is argparse, or a set folder that does not exist.
What this step does not do: it does not judge a document. A quote that is a rate-limit message, a price that is text, a portfolio
        value of zero or a ticker that is not in the sheet is valid JSON and is ingested like any other; judging shape is step 3's work
        and judging the document is step 4's.
DELIBERATELY ABSENT: the Google Sheets read and append, the Alpha Vantage call and the Groq call. This step names each as an
        approval-required handoff and never makes it.
Recipe: recipes/n8n-risk-management-agent.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

SLUG = "n8n-risk-management-agent"
REPO = Path(__file__).resolve().parents[2]
SOURCE_NAME = "portfolio rows, quote responses and a recorded model reply (stood in for by frozen sample documents)"
SOURCE_TYPE = "sample fixtures (five derived from this repository's own invented dashboard and fetcher data, seven invented odd hands)"
NODES = ("Manual Trigger", "Get Portfolio from Sheets", "Fetch Live Prices", "Calculate Advanced Risk", "Prepare for LLM", "Call Groq API", "Format Report", "Log to Sheets")
FILE = "inputs.json"


def rel(repo: Path, p: Path) -> str:
    try:
        return str(p.relative_to(repo))
    except ValueError:
        return str(p)


def recipe_workflow_path(repo: Path) -> str | None:
    m = re.search(r"^\| Original n8n workflow JSON \| JSON \| `([^`]+)` \|", (repo / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else None


def read_envelope(path: Path, repo: Path) -> tuple[dict[str, Any] | None, list[str]]:
    if not path.exists():
        return None, [f"the run envelope is missing ({rel(repo, path)}); no scope was declared"]
    try:
        env = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return None, [f"the run envelope is not readable JSON ({e})"]
    problems = []
    if env.get("mode") != "sample":
        problems.append(f"the run envelope declares mode {env.get('mode')!r}; this step implements sample mode only")
    if env.get("live_calls_approved") is not False:
        problems.append(f"the run envelope declares live_calls_approved: {env.get('live_calls_approved')!r}; sample mode needs false")
    return env, problems


def read_workflow(path: Path | None, repo: Path) -> tuple[dict[str, Any] | None, list[str]]:
    if path is None or not path.exists():
        return None, [f"the workflow the recipe declares is missing ({rel(repo, path) if path else 'recipe names none'})"]
    try:
        wf = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return None, [f"the workflow is not readable JSON ({e})"]
    names = {n.get("name") for n in wf.get("nodes", [])}
    return wf, [f"the workflow has no {n!r} node" for n in NODES if n not in names]


def classify(wf: dict[str, Any], n_sets: int, approval_present: bool) -> list[dict[str, Any]]:
    rows = []
    why = {
        "Manual Trigger": ("trigger: a person clicks run", "skipped", "no click in sample mode; the run envelope stands in for it"),
        "Get Portfolio from Sheets": ("source: reads the Portfolio sheet of a Google Sheet", "approval-required", f"a read of an external sheet; sample mode reads {n_sets} frozen portfolio documents instead"),
        "Fetch Live Prices": ("source: one Alpha Vantage GLOBAL_QUOTE call per portfolio row", "approval-required", "a live network call that needs an API key; sample mode reads frozen quote responses instead"),
        "Calculate Advanced Risk": ("calculation: position share, unrealized profit and loss, volatility from the day's change, stop-loss, risk score, action", "available", "local code, no source; run as a Python port in step 5 and checked against the original in Node"),
        "Prepare for LLM": ("calculation: builds the summary the model is asked about", "available", "local code; run as a port in step 5"),
        "Call Groq API": ("source: a chat-completion call to a hosted model", "approval-required", "a model call over the network with an API key; declined, so Format Report uses its own fallback text"),
        "Format Report": ("calculation: alert level and the report row", "available", "local code; run as a port in step 5"),
        "Log to Sheets": ("sink: appends the report row to a Google Sheet", "approval-required", "an external write; declined (no_write), whatever the approval state"),
    }
    for node in wf.get("nodes", []):
        name = node.get("name", "")
        if name not in why:
            rows.append({"node": name, "type": node.get("type"), "role": "not named by the recipe", "status": "unclassified", "reason": "a node the recipe's table does not list"})
            continue
        role, status, reason = why[name]
        blob = json.dumps(node.get("parameters", {}) | {"credentials": node.get("credentials", {})})
        rows.append({"node": name, "type": node.get("type"), "role": role, "status": status, "reason": reason,
                     "credential_placeholders": sorted(set(re.findall(r"YOUR_[A-Z_]+", blob))), "approval_record_present": approval_present})
    return rows


def latest_step1(logs_dir: Path, repo: Path) -> dict[str, Any]:
    cands = sorted(logs_dir.glob(f"{SLUG}-provenance-*.json"))
    if not cands:
        return {"found": False, "note": "no step-1 provenance record under logs/; step 1 is a separate gate and this step does not run it"}
    p = cands[-1]
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"found": True, "file": rel(repo, p), "readable": False}
    ok = doc.get("exists") and doc.get("parsed_ok") and doc.get("node_table_match")
    return {"found": True, "file": rel(repo, p), "readable": True, "result": "passed" if ok else "failed", "checked_at": doc.get("checked_at"), "approval_state": doc.get("approval_state")}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--set", action="append", help="a sample set to ingest (default: every set in the manifest)")
    ap.add_argument("--raw-dir", help="override data/raw/<recipe>")
    ap.add_argument("--out-dir", help="override data/raw/<recipe>/ingest")
    ap.add_argument("--now", help="ISO-8601 timestamp for fetched_at (default: the envelope's as_of)")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--sample", action="store_true", help="accepted because the recipe's command line names it; sample mode is the only mode this script runs")
    a = ap.parse_args()
    repo = Path(a.repo)
    raw = Path(a.raw_dir) if a.raw_dir else repo / f"data/raw/{SLUG}"
    out = Path(a.out_dir) if a.out_dir else raw / "ingest"
    sample = raw / "sample"
    problems: list[str] = []
    env, p = read_envelope(raw / "run-envelope.json", repo)
    problems += p
    wf, p = read_workflow((repo / w) if (w := recipe_workflow_path(repo)) else None, repo)
    problems += p
    manifest: dict[str, Any] = {}
    mp = sample / "manifest.json"
    if not mp.exists():
        problems.append(f"the manifest {rel(repo, mp)} is missing")
    else:
        try:
            manifest = json.loads(mp.read_text(encoding="utf-8")).get("files", {})
        except (OSError, ValueError) as e:
            problems.append(f"the manifest is not readable JSON ({e})")
    fetched_at = a.now or (env or {}).get("as_of")
    names = a.set or sorted({m["set"] for m in manifest.values()})
    approval = repo / "logs/gate-decisions" / f"{SLUG}-approval.json"
    step1 = latest_step1(repo / "logs", repo)
    stop = 0
    summaries = []
    for name in names:
        d = sample / name
        if not d.is_dir():
            print(f"no such set: {name}", file=sys.stderr)
            return 2
        rejects, records, doc = [], [], None
        key = f"{name}/{FILE}"
        f = d / FILE
        if not f.exists():
            rejects.append({"file": key, "reason": "file is missing"})
        elif key not in manifest:
            rejects.append({"file": key, "reason": "not listed in the manifest"})
        else:
            data = f.read_bytes()
            if hashlib.sha256(data).hexdigest() != manifest[key]["sha256"]:
                rejects.append({"file": key, "reason": "SHA-256 differs from the one frozen in the manifest"})
            else:
                try:
                    doc = json.loads(data)
                except ValueError as e:
                    rejects.append({"file": key, "reason": f"not valid JSON ({e})"})
        if doc is not None:
            rows, quotes = doc.get("portfolio_rows"), doc.get("quotes")
            if isinstance(rows, list) and isinstance(quotes, list):
                for i in range(max(len(rows), len(quotes))):
                    records.append({"index": i, "portfolio_row": rows[i] if i < len(rows) else None, "quote": quotes[i] if i < len(quotes) else None})
        stop += 1 if rejects else 0
        rec = {"recipe": SLUG, "set": name, "records": records, "source_name": SOURCE_NAME, "source_type": SOURCE_TYPE, "fetched_at": fetched_at, "sample_mode": True,
               "rejects": rejects, "record_count": len(records), "sha256": manifest.get(key, {}).get("sha256"), "kind": manifest.get(key, {}).get("kind"),
               "step1": step1, "document": doc}
        summaries.append(rec)
        if not a.no_write:
            (out / name).mkdir(parents=True, exist_ok=True)
            (out / name / "ingested.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
            lines = [f"# Ingest audit: {SLUG}, set {name}", "", f"- sample mode: yes (live calls approved: {(env or {}).get('live_calls_approved')})", f"- fetched_at (the run's date): {fetched_at}",
                     f"- kind: {rec['kind']}; SHA-256 {rec['sha256']}", f"- records: {len(records)} (one per portfolio row, holding the row and the quote at the same position)",
                     f"- rejects: {len(rejects)}" + "".join(f"\n  - {r['file']}: {r['reason']}" for r in rejects),
                     f"- step 1 record: {step1.get('file', 'none')} ({step1.get('result', 'not found')})", "", "This step ingests; it does not judge. Step 3 checks shape and step 4 checks the document.", ""]
            (out / name / "ingest-audit.md").write_text("\n".join(lines), encoding="utf-8")
    sc = {"recipe": SLUG, "workflow": rel(repo, repo / (recipe_workflow_path(repo) or "")), "mode": "sample", "approval_record": rel(repo, approval) if approval.exists() else None,
          "nodes": classify(wf, len(names), approval.exists()) if wf else [], "step1": step1, "problems": problems}
    if not a.no_write:
        out.mkdir(parents=True, exist_ok=True)
        (out / "source-check.json").write_text(json.dumps(sc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(names)} set(s) ingested, {stop} with a reject, {len(problems)} scope problem(s)")
    for pr in problems:
        print("  -", pr, file=sys.stderr)
    return 1 if (problems or stop) else 0


if __name__ == "__main__":
    sys.exit(main())
