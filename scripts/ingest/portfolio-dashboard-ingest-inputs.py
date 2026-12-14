"""Purpose: Step 2 of recipes/portfolio-dashboard.md: ingest the declared inputs, and account for every source the
workflow names, without a live call (the conductor's "Source and Credential Check").
Input: the run envelope (data/raw/portfolio-dashboard/run-envelope.json), the workflow JSON the recipe declares (its four
       nodes and the script tag inside the page it generates), the frozen sample summaries under
       data/raw/portfolio-dashboard/sample/ with the SHA-256 frozen in manifest.json, step 1's provenance record if one
       exists, and the approval record at logs/gate-decisions/portfolio-dashboard-approval.json if one exists.
Output: under data/raw/portfolio-dashboard/ingest/:
        <set>/ingested.json     the recipe's step-2 fields (records, source_name, source_type, fetched_at, sample_mode,
                                rejects) plus record_count and the step-1 record it follows; each record keeps the
                                document unchanged;
        <set>/ingest-audit.md   the same, for a person to read;
        source-check.json       every node and script the workflow names that carries a source, each available, skipped
                                with a reason, or approval-required, with the prior step's result beside it.
Side effects: writes those files unless --no-write. No network, no model call, no credential read: the environment is
              never asked for a value.
Idempotent: Yes; byte-identical files for the same inputs (fetched_at is the envelope's as_of unless --now pins another).
Errors: exit 1 (stop before transformation) if the run envelope is missing, is not sample mode or approves live calls; if the
        workflow is missing, unparseable or lacks one of its four nodes; if the manifest is missing; or if a summary is
        missing, is not listed in the manifest, differs from the SHA-256 frozen there, or is not valid JSON. The files are
        still written, so the reason is kept. Exit 2 is argparse, or a set folder that does not exist.
What this step does not do: it does not judge a document. A summary with no `summary` object, text where a number belongs,
        an empty stocks list, a ticker with a tag in it or totals that do not add up is valid JSON and is ingested like any
        other; judging shape is step 3's work and judging the document is step 4's.
DELIBERATELY ABSENT: the live Call Portfolio Price Fetcher (it runs the fetcher against Yahoo Finance), the Webhook that
        would serve the page, and the Chart.js script the page loads from a CDN when a person opens it. This step names
        each as an approval-required handoff and never makes it.
Recipe: recipes/portfolio-dashboard.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SLUG = "portfolio-dashboard"
REPO = Path(__file__).resolve().parents[2]
SOURCE_NAME = "Portfolio Price Fetcher summary {stocks, summary} (stood in for by frozen sample documents)"
SOURCE_TYPE = "sample fixtures (five derived from the fetcher's own verified records, seven invented odd hands)"
NODES = ("Webhook", "Call Portfolio Price Fetcher", "Generate HTML Dashboard", "Respond to Webhook")
FILE = "portfolio-summary.json"


def rel(repo: Path, p: Path) -> str:
    try:
        return str(p.relative_to(repo))
    except ValueError:
        return str(p)


def recipe_workflow_path(repo: Path) -> str | None:
    text = (repo / "recipes" / f"{SLUG}.md").read_text(encoding="utf-8")
    m = re.search(r"^\| Original workflow JSON \| JSON \| `([^`]+)` \|", text, re.M)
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


def read_manifest(sample_dir: Path, repo: Path) -> tuple[dict[str, dict[str, Any]], list[str]]:
    p = sample_dir / "manifest.json"
    if not p.exists():
        return {}, [f"the manifest {rel(repo, p)} is missing"]
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("files", {}), []
    except (OSError, ValueError) as e:
        return {}, [f"the manifest {rel(repo, p)} is not readable JSON ({e})"]


def latest_step1(logs_dir: Path, repo: Path) -> dict[str, Any]:
    cands = sorted(logs_dir.glob(f"{SLUG}-provenance-*.json"))
    if not cands:
        return {"found": False, "note": "no step-1 provenance record under logs/; step 1 is a separate gate and this step does not run it"}
    p = cands[-1]
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"found": True, "file": rel(repo, p), "readable": False}
    return {"found": True, "file": rel(repo, p), "readable": True, "result": doc.get("result"), "checked_at": doc.get("checked_at"),
            "approval_state": doc.get("approval_state")}


def classify_sources(wf: dict[str, Any], n_sets: int, approval_present: bool) -> list[dict[str, Any]]:
    """One row per source-bearing node or script: its role, and its sample-mode status."""
    rows: list[dict[str, Any]] = []
    for node in wf.get("nodes", []):
        ntype, name, params = node.get("type", ""), node.get("name", ""), node.get("parameters", {}) or {}
        row: dict[str, Any] | None = None
        if ntype.endswith(".webhook"):
            row = {"role": "trigger: a live HTTP listener that would serve the page", "status": "approval-required",
                   "reason": "a listener on the network; sample mode starts none (the run envelope stands in for the request)"}
        elif ntype.endswith(".executeWorkflow"):
            wid = (params.get("workflowId") or {}).get("value", "")
            row = {"role": "live call to the Portfolio Price Fetcher workflow", "status": "approval-required",
                   "reason": (f"it runs the fetcher, which calls Yahoo Finance; sample mode reads {n_sets} frozen documents instead. "
                              f"The node's workflow id is the placeholder {wid!r}, so the link to the fetcher holds by name only")}
        elif ntype.endswith(".code") and name == "Generate HTML Dashboard":
            row = {"role": "calculation: builds the page from the fetcher's summary", "status": "available",
                   "reason": "local code, no source; run as a Python port in step 5 and checked against the original in Node"}
            code = params.get("jsCode", "") or ""
            for src in re.findall(r"<script[^>]+src=\"([^\"]+)\"", code):
                rows.append({"role": "script the generated page loads when a person opens it", "status": "approval-required",
                             "reason": f"a request from the viewer's browser to {src}; this step never opens the page and never fetches it",
                             "node": name + " (page script)", "node_type": "script tag", "url": src, "credential_env": "none known",
                             "approval_record_present": approval_present, "approved_for_live_action": False, "live_call_performed": False})
        elif ntype.endswith(".respondToWebhook"):
            row = {"role": "reply to the caller of the webhook", "status": "skipped",
                   "reason": "nothing called the webhook in sample mode; the page is written to a file in step 5 instead"}
        elif node.get("credentials"):
            row = {"role": f"credentialed node of type {ntype}", "status": "approval-required",
                   "reason": "an unrecognised node type that carries credentials; held back until a person has read what it does"}
        if row is None:
            continue
        needs = row["status"] == "approval-required"
        row.update({"node": name, "node_type": ntype, "credential_env": "none known",
                    "approval_record_present": approval_present if needs else None,
                    "approved_for_live_action": False, "live_call_performed": False})
        rows.append(row)
    return rows


def ingest_set(sample_dir: Path, set_name: str, entries: dict[str, dict[str, Any]], step1: dict[str, Any], now: str) -> dict[str, Any]:
    """Read the one document of a set, trust it only if it matches the frozen manifest, keep its body unchanged."""
    key = f"{set_name}/{FILE}"
    p = sample_dir / key
    records: list[dict[str, Any]] = []
    rejects: list[dict[str, str]] = []
    if key not in entries:
        rejects.append({"file": key, "reason": "not listed in the frozen manifest, so its origin is not vouched for"})
    elif not p.exists():
        rejects.append({"file": key, "reason": "listed in the manifest but missing"})
    else:
        data = p.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != entries[key].get("sha256"):
            rejects.append({"file": key, "reason": f"differs from the SHA-256 frozen in manifest.json (frozen {str(entries[key].get('sha256'))[:12]}, found {digest[:12]})"})
        else:
            try:
                body = json.loads(data.decode("utf-8"))
            except (UnicodeDecodeError, ValueError) as e:
                rejects.append({"file": key, "reason": f"not valid JSON ({getattr(e, 'msg', e)})"})
            else:
                e = entries[key]
                records.append({"file": key, "sha256": digest, "kind": e.get("kind", ""), "derived_from": e.get("from", ""),
                                "exercises": e.get("exercises", ""), "body": body})
    return {"recipe": SLUG, "set": set_name, "source_name": SOURCE_NAME, "source_type": SOURCE_TYPE, "fetched_at": now, "sample_mode": True,
            "record_count": len(records), "records": records, "rejects": rejects, "follows_step_1": step1}


def audit_md(doc: dict[str, Any]) -> str:
    L = [f"# Step 2 ingest audit: {SLUG}, set `{doc['set']}`", "",
         f"Source: {doc['source_name']}. Type: {doc['source_type']}. Fetched at {doc['fetched_at']} (sample mode: {str(doc['sample_mode']).lower()}).",
         f"Records ingested: {doc['record_count']}. Rejects: {len(doc['rejects'])}.", "",
         "| File | Kind | SHA-256 (first 12) | What it exercises |", "|---|---|---|---|"]
    L += [f"| {r['file']} | {r['kind']} | {r['sha256'][:12]} | {r['exercises'] or '-'} |" for r in doc["records"]]
    L += ["", "## Rejects", ""]
    L += [f"- `{r['file']}`: {r['reason']}" for r in doc["rejects"]] or ["None."]
    L += ["", "This step ingests; it does not judge. A document with no summary, text where a number belongs, an empty stocks list, a ticker "
          "with markup in it or totals that do not add up is ingested like any other. Step 3 judges its shape and step 4 judges the document.", "",
          f"Follows step 1: {json.dumps(doc['follows_step_1'], sort_keys=True)}", ""]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", dest="sets", default=None, help="a set name, or 'all' (default: all)")
    ap.add_argument("--raw-dir", default=None, help="the data/raw/<slug> directory (default: the repository's)")
    ap.add_argument("--out-dir", default=None, help="where ingest/ is written (default: <raw-dir>/ingest)")
    ap.add_argument("--now", default=None, help="pin fetched_at (default: the envelope's as_of, so reruns are byte-identical)")
    ap.add_argument("--sample", action="store_true", help="sample mode, the only mode this step implements (the run envelope must still say sample)")
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--repo", default=str(REPO), help="the repository root (the self-test points this at a scratch copy)")
    args = ap.parse_args()
    repo = Path(args.repo).resolve()
    raw = Path(args.raw_dir).resolve() if args.raw_dir else repo / "data" / "raw" / SLUG
    out = Path(args.out_dir).resolve() if args.out_dir else raw / "ingest"
    sample_dir = raw / "sample"
    stops: list[str] = []

    env, p1 = read_envelope(raw / "run-envelope.json", repo)
    stops += p1
    wf_rel = recipe_workflow_path(repo) if (repo / "recipes" / f"{SLUG}.md").exists() else None
    wf, p2 = read_workflow(repo / wf_rel if wf_rel else None, repo)
    stops += p2
    entries, p3 = read_manifest(sample_dir, repo)
    stops += p3
    now = args.now or (env or {}).get("as_of") or datetime.now(timezone.utc).isoformat(timespec="seconds")

    all_sets = sorted(d.name for d in sample_dir.iterdir() if d.is_dir()) if sample_dir.exists() else []
    wanted = all_sets if args.sets in (None, "all") else [args.sets]
    for s in wanted:
        if s not in all_sets:
            print(f"set {s!r} has no folder under {rel(repo, sample_dir)}", file=sys.stderr)
            return 2

    step1 = latest_step1(repo / "logs", repo)
    approval_present = (repo / "logs" / "gate-decisions" / f"{SLUG}-approval.json").exists()
    docs = [ingest_set(sample_dir, s, entries, step1, now) for s in wanted] if not p3 else []
    sources = classify_sources(wf, len(all_sets), approval_present) if wf else []
    source_doc = {"recipe": SLUG, "checked_at": now, "mode": (env or {}).get("mode"), "live_calls_approved": (env or {}).get("live_calls_approved"),
                  "sources": sources, "prior_step_outputs": {"step_1_provenance": step1}, "stops": stops}

    rejects = sum(len(d["rejects"]) for d in docs)
    if not args.no_write and (docs or stops):
        out.mkdir(parents=True, exist_ok=True)
        (out / "source-check.json").write_text(json.dumps(source_doc, indent=1) + "\n", encoding="utf-8")
        for d in docs:
            (out / d["set"]).mkdir(parents=True, exist_ok=True)
            (out / d["set"] / "ingested.json").write_text(json.dumps(d, indent=1) + "\n", encoding="utf-8")
            (out / d["set"] / "ingest-audit.md").write_text(audit_md(d), encoding="utf-8")
    for d in docs:
        print(f"set {d['set']}: {d['record_count']} ingested, {len(d['rejects'])} rejected")
    for s_ in stops:
        print(f"STOP: {s_}")
    for r in sources:
        print(f"source {r['node']}: {r['status']}")
    return 1 if (stops or rejects) else 0


if __name__ == "__main__":
    sys.exit(main())
