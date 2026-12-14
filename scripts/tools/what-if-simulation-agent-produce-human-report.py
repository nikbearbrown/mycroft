"""Purpose: Step 6 of recipes/what-if-simulation-agent.md: write the human report and the agent log for one sample run, from the
files steps 1, 3, 4 and 5 left behind. Every number in the report is read from, or recomputed from, those files, and the
report says which. Findings the files support are labelled verified; readings of an invented sample are labelled inferred.
The recommendation only ever approves a sample-mode next phase: live execution (the Groq call and the PostgreSQL write)
stays blocked while no approval record exists.
Input: data/verified/what-if-simulation-agent/<set>/ (validated.json from step 3, quality-checked.json from step 4,
       simulation-results.json from step 5 if it ran for the set), data/raw/what-if-simulation-agent/ingest/<set>/ingested.json
       from step 2 if it ran, data/raw/what-if-simulation-agent/run-envelope.json, the
       latest step-1 log and the step-5 log whose input is this set, in logs/, and the recipe.
Output: reports/generated/what-if-simulation-agent-<DATE>[-<set>].md (the recipe's Output Contract: reader, decision enabled,
        the fifteen sections in order, then a pointer to the full data) and logs/what-if-simulation-agent-<DATE>[-<set>].json
        (the contract's agent-output fields). <set> is omitted for the clean set.
Judged from evidence, not asserted: the recipe's four stop conditions (a scan for hardcoded credentials, the run envelope and
        approval record, the presence of the local data, the report's own provenance), the six phase gates (reported as what the
        files show; none is cleared here, a named person clears a gate), and the typed TODOs still open in the recipe text.
Cross-checks: step 2, if it ran, must have read as many files as step 3 did (ingested plus rejected); step 4's verified requests must be exactly step 3's accepted requests less the ones step 4 dropped; step 5 must hold one
        result per step-3 accepted request, each with its prompt, each score inside 1 to 5 and agreeing with its own
        recommendation band, and each scenario's probabilities adding to 100.
Side effects: writes those two files. No network, no credentials, no model call.
Idempotent: Yes when --now is pinned; the clock is read only for the date and generated_at.
Errors: exit 2, nothing written, if step 4's output is missing, disagrees with step 3 or step 5, or the run envelope declares
        live calls or an approval is claimed without a record. Exit 0 otherwise, including when step 4 rejected requests: the
        report then recommends fixes.
Recipe: recipes/what-if-simulation-agent.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

SLUG = "what-if-simulation-agent"
TITLE = "What-If Simulation Agent"
REPO = Path(__file__).resolve().parents[2]
SECTIONS = ["Run summary", "Purpose", "Source inventory", "Inputs used", "Phase-gate results", "Steps completed", "Records seen",
            "Rejects", "Duplicates", "Flags", "Typed TODOs", "Human approvals", "Verified findings", "Inferred findings",
            "Decision recommendation"]
LOG_FIELDS = ["workflow", "run_id", "mode", "steps_completed", "records_seen", "rejects", "duplicates", "flags", "stop_conditions",
              "todo_items", "source_files", "gate_decisions", "generated_at", "raw_output_paths", "verified_output_paths", "report_path"]
CRED = re.compile(r"(api[_-]?key|apikey|secret|token|password|bearer)\s*[:=]\s*['\"][A-Za-z0-9_\-]{12,}['\"]", re.I)
BANDS = [(4.2, "STRONG_BUY"), (3.6, "BUY"), (2.8, "HOLD"), (1.8, "SELL")]   # the workflow's Aggregate & Score cuts, as the step-5 port writes them
SCRIPTS = {1: "tools/{s}-verify-provenance.py", 2: "ingest/{s}-ingest-inputs.py", 3: "gigo/{s}-validate-data-shape.py",
           4: "gigo/{s}-transform-quality-check.py", 5: "tools/{s}-run-approved-tools.py", 6: "tools/{s}-produce-human-report.py"}


class Refuse(Exception):
    pass


def rel(p: Path, repo: Path) -> str:
    try:
        return str(p.resolve().relative_to(repo.resolve()))
    except ValueError:
        return str(p)


def read_json(p: Path, repo: Path) -> Any:
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError) as e:
        raise Refuse(f"{rel(p, repo)}: cannot read ({e})") from e


def latest(logs: Path, name: str) -> Optional[Path]:
    found = sorted(logs.glob(f"{SLUG}-{name}-*.json"))
    return found[-1] if found else None


def step5_log_for(logs: Path, fixture_set: str, repo: Path) -> Optional[Path]:
    """The step-5 log whose input is this set's validated.json (each run writes one dated log)."""
    match = [p for p in sorted(logs.glob(f"{SLUG}-run-approved-tools-*.json"))
             if read_json(p, repo).get("input_path", "").endswith(f"/{fixture_set}/validated.json")]
    return match[-1] if match else None


def band(score: float) -> str:
    return next((name for cut, name in BANDS if score >= cut), "STRONG_SELL")


def build(a: argparse.Namespace) -> tuple[str, dict[str, Any], str, str]:
    repo = Path(a.repo)
    recipe_path = repo / "recipes" / f"{SLUG}.md"
    verified = Path(a.verified_dir) / a.fixture_set
    raw = Path(a.raw_dir)
    logs = Path(a.log_dir)
    now = datetime.fromisoformat(a.now) if a.now else datetime.now(timezone.utc)
    date = now.date().isoformat()
    suffix = "" if a.fixture_set == "clean" else f"-{a.fixture_set}"
    run_id = f"{SLUG}-{date}{suffix}"

    recipe = recipe_path.read_text()
    envelope = read_json(raw / "run-envelope.json", repo)
    validated = read_json(verified / "validated.json", repo)
    qpath = verified / "quality-checked.json"
    if not qpath.exists():
        raise Refuse(f"{rel(qpath, repo)} not found; run step 4 first")
    quality = read_json(qpath, repo)
    ipath = raw / "ingest" / a.fixture_set / "ingested.json"
    ingest = read_json(ipath, repo) if ipath.exists() else None
    rpath = verified / "simulation-results.json"
    sim = read_json(rpath, repo) if rpath.exists() else None
    p1 = latest(logs, "provenance")
    p5 = step5_log_for(logs, a.fixture_set, repo) if sim else None
    prov = read_json(p1, repo) if p1 else None
    tools = read_json(p5, repo) if p5 else None

    # ---- refusals and cross-checks
    approval = repo / "logs" / "gate-decisions" / f"{SLUG}-approval.json"
    if envelope.get("live_calls") or envelope.get("network") or envelope.get("database_writes") or envelope.get("mode") != "sample":
        raise Refuse("the run envelope declares live calls, network, database writes or a mode other than sample (a stop condition in the recipe)")
    if approval.exists():
        raise Refuse(f"an approval record exists at {rel(approval, repo)}; this script reports sample runs only")
    accepted_ids = [r["id"] for r in validated["accepted"]]
    if ingest and ingest["record_count"] + len(ingest["rejects"]) != validated["record_count"]:
        raise Refuse(f"step 2 read {ingest['record_count'] + len(ingest['rejects'])} file(s) but step 3 read {validated['record_count']}")
    dropped = {i for d in quality["duplicates"] for i in (d["ids"] if not d["identical"] else d["ids"][1:])}
    expected = [i for i in accepted_ids if i not in dropped]
    got = [v["id"] for v in quality["verified_records"]]
    if got != expected:
        raise Refuse(f"step 4's verified requests {got} are not step 3's accepted requests less the dropped ones {expected}")
    if quality["record_count"] != len(accepted_ids):
        raise Refuse(f"step 4 read {quality['record_count']} requests but step 3 accepted {len(accepted_ids)}")
    if sim:
        ids5 = [r["id"] for r in sim["results"]]
        if ids5 != accepted_ids or sim["count"] != len(ids5):
            raise Refuse(f"step 5 holds results for {ids5}, not step 3's accepted requests {accepted_ids}")
        for r in sim["results"]:
            ag = r["result"]["aggregate"]
            if not (isinstance(r["result"].get("ai_prompt"), str) and r["result"]["ai_prompt"]):
                raise Refuse(f"step 5's result for {r['id']} has no prompt")
            if not 1.0 <= ag["score"] <= 5.0 or ag["final_recommendation"] != band(ag["score"]):
                raise Refuse(f"step 5's score {ag['score']} for {r['id']} does not agree with its recommendation {ag['final_recommendation']}")
            if sum(ag["scenarios"][k]["probability"] for k in ("best_case", "expected_case", "worst_case")) != 100:
                raise Refuse(f"step 5's scenario probabilities for {r['id']} do not add to 100")
    live = (tools or {}).get("live_handoffs", [])

    # ---- stop conditions, judged from evidence
    scan_files = sorted((repo / "scripts").glob(f"*/{SLUG}-*.py")) + [raw / "run-envelope.json", recipe_path]
    hits = [rel(p, repo) for p in scan_files if p.exists() and CRED.search(p.read_text())]
    stops = [
        {"condition": "credentials, keys, database destinations, emails or tokens hardcoded", "triggered": bool(hits),
         "evidence": f"scanned {len(scan_files)} files (this recipe's scripts, the envelope, the recipe) for key/secret/token/password assignments: "
                     + (f"found in {hits}" if hits else "none found")},
        {"condition": "live calls, writes, notifications, trades or publication without approval", "triggered": False,
         "evidence": f"envelope mode {envelope.get('mode')!r}, live_calls {envelope.get('live_calls')}, network {envelope.get('network')}, "
                     f"database_writes {envelope.get('database_writes')}; no approval record at {rel(approval, repo)}; step 5's live handoffs "
                     + (", ".join(f"{h['node']}: approved_for_live_action {h['approved_for_live_action']}" for h in live) if live else "not recorded for this set")},
        {"condition": "required local source data missing and no approved live path", "triggered": False,
         "evidence": f"step 3 and step 4 outputs present for set {a.fixture_set!r}"
                     + ("; step 5 results present" if sim else "; step 5 results absent for this set")},
        {"condition": "outputs omit provenance or make unsupported analytical claims", "triggered": False,
         "evidence": "every figure below names the file it came from; findings are labelled verified or inferred; all fifteen sections are present"},
    ]

    # ---- steps and gates
    exists = {k: (repo / "scripts" / v.format(s=SLUG)).exists() for k, v in SCRIPTS.items()}
    done = ([1] if prov else []) + ([2] if ingest else []) + [3, 4] + ([5] if sim else []) + [6]
    not_built = [k for k, v in exists.items() if not v]
    steps_text = recipe.split("\n## Steps\n", 1)[1].split("\n## Output Contract", 1)[0]
    todos = re.findall(r"^(\d)\. Step name: ([^.]+)\. Labor.*?\n\s+Script called: `[^`]+`( \[TODO: DEV\])?", steps_text, re.M)
    open_todos = [{"step": int(n), "name": name.strip(), "text": "[TODO: DEV] marker still in the recipe text"} for n, name, t in todos if t]
    wf_rel = re.search(r"^\| Original workflow JSON \| JSON \| `([^`]+)` \|", recipe, re.M).group(1)
    json_files = sorted(set(verified.glob("*.json")) | set((raw / "sample" / a.fixture_set).glob("*.json")) | {raw / "run-envelope.json"})
    bad_json = []
    for p in json_files:
        try:
            json.loads(p.read_text())
        except ValueError:
            bad_json.append(rel(p, repo))
    gates = [
        (1, "Source gate", (repo / wf_rel).exists(), f"the declared workflow {'exists' if (repo / wf_rel).exists() else 'is missing'} at `{wf_rel}`"),
        (2, "Scope gate", envelope.get("mode") == "sample", f"run-envelope.json declares mode {envelope.get('mode')!r} (sample)"),
        (3, "Data-shape gate", not bad_json, f"{len(json_files)} JSON files for this set parse" if not bad_json else f"does not parse: {bad_json}"),
        (4, "Script-readiness gate", not not_built,
         "scripts exist for steps " + ", ".join(str(k) for k, v in exists.items() if v)
         + ("" if not not_built else f"; step {', '.join(map(str, not_built))} has no script (still [TODO: DEV])")),
        (5, "Approval gate", False, "no approval record: live actions are not approved, and none was attempted"),
        (6, "Report gate", True, "this report and its agent log are written (the human clears the gate by reading them)"),
    ]

    q = quality
    nflags = len(q["flags"])
    high = [f for f in q["flags"] if f["severity"] == "high"]
    problem = bool(q["rejects"])          # flags are advisory (a flag asks a person to look; it is not a verdict); only a conflict blocks
    codes = Counter(f["code"] for f in q["flags"])

    # ---- findings
    vf, inf = [], []
    if ingest:
        vf.append(f"Step 2 ingested {ingest['record_count']} file(s) and rejected {len(ingest['rejects'])} (`{rel(ipath, repo)}`); step 3 read the same {validated['record_count']}.")
    vf.append(f"Step 3 read {validated['record_count']} request file(s), accepted {len(validated['accepted'])} and rejected "
              f"{len(validated['rejected'])} (`{rel(verified / 'validated.json', repo)}`).")
    vf.append(f"Step 4 verified {q['verified_count']} of {q['record_count']} accepted request(s): "
              f"{', '.join(codes[c] and f'{codes[c]} {c}' for c in sorted(codes)) or 'no flags'} (`{rel(qpath, repo)}`).")
    for f in q["flags"]:
        vf.append(f"`{f['id']}` {f['code']} ({f['severity']}): {f['detail']}.")
    for d in q["duplicates"]:
        vf.append(f"{d['ticker']} has {len(d['ids'])} requests ({', '.join(d['ids'])}); {d['action']}.")
    if sim:
        recs = Counter(r["result"]["aggregate"]["final_recommendation"] for r in sim["results"])
        nrf = sum(r["result"]["aggregate"]["risk_flag_count"] for r in sim["results"])
        vf.append(f"Step 5 ran {sim['count']} request(s) through the six ported nodes (`{rel(rpath, repo)}`); final recommendations: "
                  f"{', '.join(f'{n} x {recs[n]}' for n in sorted(recs))}; the aggregate raised {nrf} risk flag(s) in all.")
        vf.append("Each of step 5's scores was recomputed against its own recommendation band and each scenario's probabilities were summed; "
                  "all agree (a mismatch would have stopped this report).")
        if a.fixture_set != "clean" or q["rejects"] or dropped:
            vf.append("Step 5 reads step 3's output, not step 4's, so these results have not had step 4's checks applied.")
    else:
        vf.append("Step 5 produced no results for this set.")
    vf.append("Every company, ticker and number in the sample corpus is invented (each quality fixture says so); nothing here describes a real company or market.")
    if "HORIZON_COERCED" in codes or "MANY_DEFAULTS" in codes or "NO_TICKER" in codes:
        inf.append("A request that leaves most fields empty still gets a full simulation from the workflow's defaults; whether a user would expect "
                   "that, or an error, is not something these files show. The five-default line is our judgment.")
    if "ZERO_VALUE" in codes:
        inf.append("A price of zero is kept by the workflow's `??` rule on purpose (the sample exercises it); whether a real request would mean it is an inference.")
    if "THRESHOLD_EDGE" in codes:
        inf.append("A value exactly on a Sim 1 threshold lands on the higher level; the step-5 port copies JavaScript's comparison, "
                   "so the signal there is faithful but fragile to any upstream rounding.")
    if "EXTREME_VALUE" in codes:
        inf.append("A P/E of several hundred or growth near the upper limit may be real or a data error; the lines are our judgment.")
    if q["duplicates"] and any(not d["identical"] for d in q["duplicates"]):
        inf.append("Two requests that disagree for one ticker cannot be ranked from the files; which one a person meant is theirs to say.")
    if not inf:
        inf.append("Nothing in this run needed an inference beyond the labelled sample setup.")

    # ---- recommendation
    if problem:
        rec = (f"Request source or data fixes before the next phase: {len(q['rejects'])} request(s) rejected by step 4"
               + (f"; {len(high)} high-severity flag(s) also listed" if high else "") + ". Block live execution.")
    else:
        rec = ("Approve the next phase in sample mode only. "
               f"{nflags} flag(s)" + (f" ({len(high)} high severity)" if high else "") +
               " are listed for a person to read; live execution (the Groq call and the PostgreSQL write) stays blocked.")
    decision = [("Accept the sample run for the next phase", "Accept / Rerun / Reject / Escalate",
                 "recommend: " + ("Rerun after fixes" if problem else "Accept (sample mode)")),
                ("Any live Groq call or PostgreSQL write", "Approve / Block", "recommend: Block (no approval record, none requested)")]

    # ---- the report
    summary_text = (f"The sample run for `{a.fixture_set}` read {validated['record_count']} request(s), verified {q['verified_count']} and raised "
                    f"{nflags} flag(s) and {len(q['rejects'])} reject(s). "
                    + (f"Step 5 simulated {sim['count']} request(s) from invented inputs. " if sim else "No simulation results exist for this set. ")
                    + rec)
    m_status = re.search(r"^status: (\S+)", recipe, re.M)
    status = m_status.group(1) if m_status else "unknown"
    L = [f"# {TITLE}: {date}" + (f" ({a.fixture_set})" if suffix else ""), "",
         f"Reader: domain lead or human boss responsible for accepting the `{TITLE}` run. Decision enabled: approve the run for the next "
         f"phase, request source/schema fixes, or block live execution. Run id `{run_id}`; mode `{envelope.get('mode')}`; recipe status "
         f"`{status}`.", ""]
    manifest_name = "manifest.json" if a.fixture_set in ("clean", "defective") else "quality-manifest.json"
    sec = {
        "Run summary": [summary_text, "", f"Stop conditions triggered: {sum(1 for s in stops if s['triggered'])} of {len(stops)}."],
        "Purpose": [re.search(r"^## Purpose\n\n(.+)$", recipe, re.M).group(1)],
        "Source inventory": [f"- Declared workflow: `{wf_rel}` ({'present' if (repo / wf_rel).exists() else 'missing'}); "
                             f"fixture set `{a.fixture_set}` under `{rel(raw / 'sample' / a.fixture_set, repo)}` (frozen by `sample/{manifest_name}`).",
                             "- Live services named by the workflow: a Groq chat-completions call and a PostgreSQL write, recorded only as unapproved handoffs."],
        "Inputs used": ([f"- `{rel(ipath, repo)}` (step 2)"] if ingest else []) + [f"- `{rel(verified / 'validated.json', repo)}` (step 3)", f"- `{rel(qpath, repo)}` (step 4)"]
                       + ([f"- `{rel(rpath, repo)}` (step 5)"] if sim else [])
                       + [f"- `{rel(raw / 'run-envelope.json', repo)}`"] + ([f"- `{rel(p1, repo)}` (step 1)"] if p1 else [])
                       + ([f"- `{rel(p5, repo)}` (step 5 log)"] if p5 else []),
        "Phase-gate results": ["| Gate | What the files show | Cleared by a person? |", "|---|---|---|"]
                              + [f"| {n}. {name} | {'consistent' if ok else 'not met'}: {why} | no, reported only |" for n, name, ok, why in gates],
        "Steps completed": [f"Steps {', '.join(map(str, done))} of 6 ran for this set."
                            + (f" Step {', '.join(map(str, not_built))} has no script yet." if not_built else "")],
        "Records seen": [f"{validated['record_count']} request file(s) read by step 3; {len(validated['accepted'])} accepted; "
                         f"{q['record_count']} read by step 4; {q['verified_count']} verified records."],
        "Rejects": ([f"- step 3: `{r['id']}`: {'; '.join(r['reasons'])}" for r in validated["rejected"]]
                    + [f"- step 4: `{r['id']}`: {r['reason']}" for r in q["rejects"]]) or ["None."],
        "Duplicates": [f"- {d['ticker']}: {', '.join(d['ids'])}; {'identical' if d['identical'] else 'conflicting'}; {d['action']}." for d in q["duplicates"]] or ["None."],
        "Flags": (["| Request | Code | Severity | Detail |", "|---|---|---|---|"]
                  + [f"| `{f['id']}` | {f['code']} | {f['severity']} | {f['detail'].replace('|', chr(92) + '|')} |" for f in q["flags"]]) if q["flags"] else ["None."],
        "Typed TODOs": [f"- Step {t['step']} ({t['name']}): {t['text']}." for t in open_todos]
                       + ["- The recipe text was not edited by this contribution, so a `[TODO: DEV]` marker can remain on a step whose script now exists; "
                          "closing it, and the recipe's status fields, is left to a maintainer or a follow-up change."],
        "Human approvals": ["No approval record exists, and none was requested. Gate decisions: none recorded; these gates are reported, not cleared."],
        "Verified findings": [f"- {t}" for t in vf],
        "Inferred findings": [f"- {t}" for t in inf],
        "Decision recommendation": [rec, "", "| Decision | Options | Recommendation |", "|---|---|---|"] + [f"| {d} | {o} | {r} |" for d, o, r in decision],
    }
    for name in SECTIONS:
        L += [f"## {name}", ""] + sec[name] + [""]
    L += [f"Full data: agent log `logs/{run_id}.json`; audits `{rel(verified / 'quality-audit.md', repo)}`"
          f"{', ' + rel(verified / 'validate-audit.md', repo) if (verified / 'validate-audit.md').exists() else ''}."]
    report_rel = f"reports/generated/{run_id}.md"
    agent = {
        "workflow": TITLE, "run_id": run_id, "mode": envelope.get("mode"), "steps_completed": done,
        "records_seen": validated["record_count"], "rejects": validated["rejected"] + q["rejects"], "duplicates": q["duplicates"],
        "flags": q["flags"], "stop_conditions": stops,
        "todo_items": open_todos, "source_files": [wf_rel, rel(raw / "run-envelope.json", repo)] + sorted({str(rel(p, repo)) for p in raw.joinpath("sample", a.fixture_set).glob("*")}),
        "gate_decisions": [], "generated_at": now.isoformat(),
        "raw_output_paths": [rel(raw / "sample" / a.fixture_set, repo)] + ([rel(ipath, repo)] if ingest else []),
        "verified_output_paths": [rel(verified / n, repo) for n in ("validated.json", "validate-audit.md", "quality-checked.json", "quality-audit.md", "simulation-results.json")
                                  if (verified / n).exists()],
        "report_path": report_rel,
    }
    assert list(agent) == LOG_FIELDS
    return "\n".join(L) + "\n", agent, run_id, report_rel


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fixture-set", default="clean")
    ap.add_argument("--now", help="ISO timestamp; pin it to reproduce a committed report")
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--verified-dir", default=str(REPO / "data" / "verified" / SLUG))
    ap.add_argument("--raw-dir", default=str(REPO / "data" / "raw" / SLUG))
    ap.add_argument("--log-dir", default=str(REPO / "logs"))
    ap.add_argument("--report-dir", default=str(REPO / "reports" / "generated"))
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--sample", action="store_true", help="sample mode, as the recipe's step table lists it; this script reports sample runs only")
    a = ap.parse_args()
    try:
        md, agent, run_id, report_rel = build(a)
    except Refuse as e:
        print(f"step 6 stop: {e}")
        return 2
    if a.no_write:
        print(md)
        return 0
    Path(a.report_dir).mkdir(parents=True, exist_ok=True)
    Path(a.log_dir).mkdir(parents=True, exist_ok=True)
    (Path(a.report_dir) / f"{run_id}.md").write_text(md)
    (Path(a.log_dir) / f"{run_id}.json").write_text(json.dumps(agent, indent=1, ensure_ascii=False) + "\n")
    print(f"step 6 done: {report_rel} and logs/{run_id}.json ({len(agent['flags'])} flag(s), {len(agent['rejects'])} reject(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
