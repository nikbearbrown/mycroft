"""Purpose: Step 6 of the recipe: write the agent log and the human report its Output Contract names, one per sample set.
Input: the records of steps 1 to 5 and parity-check.json.
Output: logs/<recipe>-<date>-<set>.json and reports/generated/<recipe>-<date>-<set>.md.
Side effects: writes those files unless --no-write. Nothing is sent or published.
Idempotent: Yes.
Errors: exit 1 if a set has no step 5 output.
Recipe: recipes/portfolio-intelligence-agent-complete-with-rag.md
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SLUG = "portfolio-intelligence-agent-complete-with-rag"
REPO = Path(__file__).resolve().parents[2]
TODOS = ["[TODO: APPROVE] live quote calls, the model call, the email and the file appends stay declined",
         "[TODO: DEFINE] which data the model request should carry",
         "[TODO: DEFINE] which node owns the daily return, and where it reads yesterday's value",
         "[TODO: DEFINE] what a failed price fetch should do to the total"]


def load(p: Path, default=None):
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else default


def findings(q: dict, r: dict) -> tuple[list[str], str]:
    out = []
    if r["stopped"]:
        return [f"The run stopped: {r['stopped']}."], "Fix the source data before another run."
    used = r["computed_then_not_used"]
    out.append(f"History rows loaded: {r['history_rows_loaded']}; days the analysis saw: {r['history_days_in_analysis']}.")
    out.append(f"The summaries node computed a daily return of {used['daily_return_pct']}%; the email shows {r['email']['daily_return_pct']}%.")
    out.append(f"Notes retrieved: {r['context_retrieved']}; the email records rag_used: {str(r['email']['rag_used']).lower()}.")
    for row in r["input_reach"]:
        if row["changed_for_this_test"]:
            out.append(f"Changing {row['input']} changes the email: {'yes' if row['email_changes'] else 'no'}; "
                       f"changes the model request: {'yes' if row['model_request_changes'] else 'no'}.")
    out.append("The request body in the export is a fixed string, so no input can change it.")
    if q["rejects"]:
        out.append("The total leaves out: " + ", ".join(str(x["ticker"]) for x in q["rejects"]) + ".")
    return out, "Block live execution. The daily return, the history analysis and the model's context do not reach the output as this export is wired."


def report(date: str, name: str, ing: dict, val: dict, q: dict, r: dict, prov: dict, par: dict) -> tuple[dict, str]:
    verified, decision = findings(q, r)
    stop = (["hardcoded local file paths in the workflow export (recipe stop condition 1)"] if (prov.get("hardcoded_values") or {}).get("local_user_file_paths") else [])
    if r["stopped"]:
        stop.append(f"run stopped: {r['stopped']}")
    gates = {"source": "passed" if prov.get("node_table_match") else "failed", "scope": "sample mode declared", "data_shape": "parsed; see flags",
             "script_readiness": "six step scripts present", "approval": "nothing approved; live actions declined", "report": "this file"}
    base = f"data/verified/{SLUG}/{name}"
    log = {"workflow": SLUG, "run_id": f"{date}-{name}", "mode": "sample", "steps_completed": 6, "records_seen": ing["record_count"], "rejects": q["rejects"],
           "duplicates": q["duplicates"], "flags": [f["flag"] for f in q["flags"]], "stop_conditions": stop, "todo_items": TODOS,
           "source_files": [prov.get("workflow"), f"data/raw/{SLUG}/sample/{name}/inputs.json"], "gate_decisions": "none recorded by a person",
           "generated_at": ing["fetched_at"], "raw_output_paths": [f"data/raw/{SLUG}/ingest/{name}/ingested.json"],
           "verified_output_paths": [f"{base}/validated.json", f"{base}/quality-checked.json", f"{base}/run-output.json"],
           "report_path": f"reports/generated/{SLUG}-{date}-{name}.md"}

    def bullets(items):
        return [f"- {x}" for x in items] or ["- none"]

    L = [f"# Portfolio intelligence sample run: {name}", "",
         "**Reader:** domain lead or human boss responsible for accepting this run.",
         "**Decision enabled:** approve for the next phase, request source or schema fixes, or block live execution.", "",
         "> Invented sample data. Not market data, not a real portfolio, not investment advice.", ""]
    sections = [
        ("Run summary", [f"Set `{name}`: {ing['what']}. Sample mode, {date}."]),
        ("Purpose", ["Check what the workflow's code does with its inputs, without any live action."]),
        ("Source inventory", bullets([f"workflow `{prov.get('workflow')}` (SHA-256 {str(prov.get('sha256'))[:12]})", "frozen sample documents standing in for files, quotes and the model reply"])),
        ("Inputs used", bullets(log["source_files"][1:])),
        ("Phase-gate results", bullets([f"{k}: {v}" for k, v in gates.items()])),
        ("Steps completed", ["1 to 6."]),
        ("Records seen", [str(ing["record_count"])]),
        ("Rejects", bullets([f"{x['ticker']}: {x['reason']}" for x in q["rejects"]])),
        ("Duplicates", bullets(q["duplicates"])),
        ("Flags", bullets([f"{f['flag']}: {f['detail']}" for f in q["flags"]] + [f"shape: {e}" for e in val["parse_errors"]] + [f"missing: {m}" for m in val["missing_fields"]])),
        ("Typed TODOs", bullets(TODOS)),
        ("Human approvals", ["None. No person approved anything in this run."]),
        ("Verified findings", bullets(verified) + [f"- Port parity with the original JavaScript: {par.get('node_outputs_compared')} node outputs, {par.get('mismatches')} mismatches."]),
        ("Inferred findings", bullets(["n8n was not run. The wiring result assumes a code node passes on only what it returns.",
                                       "The live workflow may differ from the committed export."])),
        ("Decision recommendation", [decision]),
    ]
    for title, body in sections:
        L += [f"## {title}", ""] + body + [""]
    return log, "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--sample", action="store_true")
    a = ap.parse_args()
    repo = Path(a.repo)
    date = json.loads((repo / f"data/raw/{SLUG}/run-envelope.json").read_text())["as_of"][:10]
    prov = load(repo / f"logs/{SLUG}-provenance-{date}.json", {})
    par = load(repo / f"data/verified/{SLUG}/parity-check.json", {})
    files = sorted((repo / f"data/raw/{SLUG}/ingest").glob("*/ingested.json"))
    for f in files:
        name = f.parent.name
        v = repo / f"data/verified/{SLUG}/{name}"
        if not (v / "run-output.json").is_file():
            print(f"stop: no step 5 output for {name}")
            return 1
        log, text = report(date, name, load(f), load(v / "validated.json"), load(v / "quality-checked.json"), load(v / "run-output.json"), prov, par)
        if not a.no_write:
            (repo / "reports/generated").mkdir(parents=True, exist_ok=True)
            (repo / f"logs/{SLUG}-{date}-{name}.json").write_text(json.dumps(log, indent=1) + "\n")
            (repo / f"reports/generated/{SLUG}-{date}-{name}.md").write_text(text)
    print(f"{len(files)} report(s) written" if not a.no_write else f"{len(files)} report(s) checked")
    return 0 if files else 1


if __name__ == "__main__":
    raise SystemExit(main())
