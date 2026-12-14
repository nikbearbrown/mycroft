"""Purpose: run every check on steps 4 and 6 of recipes/what-if-simulation-agent.md and record what happened, including
deliberate attempts to break each one, and one comparison that shows what step 4 catches that steps 3 and 5 do not.
Each check states what it ran, what it saw and what was expected (SNICKERDOODLE's attestation shape).
Break tests work on temporary copies; nothing in the repository is modified except the two results files below.
Step 5's committed outputs are copied into the temporary trees, not rerun, because step 5 writes a dated log into logs/.
Output: logs/what-if-simulation-agent/quality-report-self-test-results.json and quality-report-self-test-results.md.
Side effects: writes those two files. No network, no clock (the report runs use a pinned --now).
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
NOW = "2026-12-06T12:00:00+00:00"
S3 = REPO / "scripts" / "gigo" / f"{SLUG}-validate-data-shape.py"
S4 = REPO / "scripts" / "gigo" / f"{SLUG}-transform-quality-check.py"
S6 = REPO / "scripts" / "tools" / f"{SLUG}-produce-human-report.py"
SAMPLE = REPO / "data" / "raw" / SLUG / "sample"
ENVELOPE = REPO / "data" / "raw" / SLUG / "run-envelope.json"
VERIFIED = REPO / "data" / "verified" / SLUG
OUT = REPO / "logs" / SLUG
SETS = ["clean", "defective", "quality-duplicate", "quality-defaulted", "quality-extreme"]
results: list[dict] = []
TMP: list[str] = []


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([PY, *args], capture_output=True, text=True, cwd=REPO)


def record(section: str, ran: str, saw: str, expected: str, ok: bool) -> None:
    for t in TMP:
        saw = saw.replace(t, "<tmp>")                       # temp paths are random; keep the committed results reproducible
    results.append({"section": section, "ran": ran, "saw": saw, "expected": expected, "as_expected": bool(ok)})
    print(f"{'ok  ' if ok else 'FAIL'} [{section}] {ran}: {saw}")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def stage(tmp: Path, name: str, sets: list[str]) -> dict[str, Path]:
    """A temp raw/ (sets, both manifests, the envelope), verified/ (step 3 run on each set; step 5's committed results copied) and logs/."""
    raw, ver, lg = tmp / name / "raw", tmp / name / "verified", tmp / name / "logs"
    (raw / "sample").mkdir(parents=True)
    for s in sets:
        shutil.copytree(SAMPLE / s, raw / "sample" / s)
    for m in ("manifest.json", "quality-manifest.json"):
        shutil.copyfile(SAMPLE / m, raw / "sample" / m)
    shutil.copyfile(ENVELOPE, raw / "run-envelope.json")
    shutil.copytree(REPO / "data" / "raw" / SLUG / "ingest", raw / "ingest")          # step 2's committed output, copied in
    lg.mkdir(parents=True)
    for p in (REPO / "logs").glob(f"{SLUG}-provenance-*.json"):
        shutil.copyfile(p, lg / p.name)
    for p in (REPO / "logs").glob(f"{SLUG}-run-approved-tools-*.json"):
        shutil.copyfile(p, lg / p.name)
    for s in sets:
        run(str(S3), "--sample-dir", str(raw / "sample" / s), "--out", str(ver / s))
        if s in ("clean", "quality-duplicate"):
            shutil.copyfile(VERIFIED / s / "simulation-results.json", ver / s / "simulation-results.json")
    return {"raw": raw, "ver": ver, "lg": lg}


def s4(st: dict[str, Path], s: str, ver: Path | None = None) -> subprocess.CompletedProcess:
    return run(str(S4), "--fixture-set", s, "--verified-dir", str(ver or st["ver"]))


def q(ver: Path, s: str) -> dict:
    return json.loads((ver / s / "quality-checked.json").read_text())


def codes(doc: dict) -> list[str]:
    return sorted(f"{f['id'].split('-')[0]}:{f['code']}" for f in doc["flags"])


def s6(st: dict[str, Path], s: str, *, ver: Path | None = None, raw: Path | None = None, now: str = NOW, rep: Path | None = None,
       repo: Path | None = None) -> subprocess.CompletedProcess:
    a = [str(S6), "--fixture-set", s, "--now", now, "--verified-dir", str(ver or st["ver"]), "--raw-dir", str(raw or st["raw"]),
         "--log-dir", str(st["lg"]), "--report-dir", str(rep or (st["lg"].parent / "rep"))]
    if repo:
        a += ["--repo", str(repo)]
    return run(*a)


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="wi-q-"))
    TMP.append(str(tmp))
    st = stage(tmp, "main", SETS)
    ver, raw, lg = st["ver"], st["raw"], st["lg"]
    rep = tmp / "main" / "rep"

    # ---- A: step 4 on the clean set
    r = s4(st, "clean")
    d = q(ver, "clean")
    record("A step 4 clean", "step 4 on the clean set", f"exit {r.returncode}; {d['verified_count']} verified; flags {codes(d)}; rejects {len(d['rejects'])}; duplicates {len(d['duplicates'])}",
           "exit 0; 15 verified; exactly ten flags (two threshold edges, the empty body's three, text numbers, the blank name's three, the zeros); no rejects; no duplicates",
           r.returncode == 0 and d["verified_count"] == 15 and not d["rejects"] and not d["duplicates"] and codes(d) == sorted([
               "c01:THRESHOLD_EDGE", "c04:THRESHOLD_EDGE", "c06:NO_TICKER", "c06:NO_COMPANY", "c06:MANY_DEFAULTS", "c08:TEXT_NUMBER",
               "c09:NO_TICKER", "c09:NO_COMPANY", "c09:HORIZON_COERCED", "c12:ZERO_VALUE"]))
    record("A step 4 clean", "c06 (empty body) and c09 (blank ticker) both normalise to the ticker N/A", f"duplicates {d['duplicates']}",
           "no duplicate group: the workflow's N/A stand-in is not a ticker", d["duplicates"] == [])
    c06 = next(v for v in d["verified_records"] if v["id"].startswith("c06"))
    record("A step 4 clean", "c06's normalised values", f"ticker {c06['ticker']}, company {c06['company']}, risk {c06['risk_appetite']}, supplied by the workflow {len(c06['supplied_by_workflow'])} of 10",
           "the workflow's own defaults: N/A, Unknown Company, medium; ten of ten supplied by the workflow",
           c06["ticker"] == "N/A" and c06["company"] == "Unknown Company" and c06["risk_appetite"] == "medium" and len(c06["supplied_by_workflow"]) == 10)
    c01 = next(v for v in d["verified_records"] if v["id"].startswith("c01"))
    record("A step 4 clean", "c01's ticker (sent as 'ald')", c01["ticker"], "ALD (upper-cased by the workflow's own rule)", c01["ticker"] == "ALD")
    c12 = next(f for f in d["flags"] if f["id"].startswith("c12"))
    record("A step 4 clean", "c12 (growth exactly 5.0, price and P/E and market cap 0)", f"{c12['code']}; flags on c12: {[f['code'] for f in d['flags'] if f['id'].startswith('c12')]}",
           "ZERO_VALUE only: growth 5.0 is on the line, not over it", [f["code"] for f in d["flags"] if f["id"].startswith("c12")] == ["ZERO_VALUE"])

    # ---- B: each quality set
    r = s4(st, "quality-duplicate")
    d = q(ver, "quality-duplicate")
    record("B quality sets", "step 4 on quality-duplicate (ALD twice with different growth; BFS twice, identical once normalised; CVL once)",
           f"exit {r.returncode}; rejects {sorted(x['id'] for x in d['rejects'])}; duplicates {[(x['ticker'], x['identical']) for x in d['duplicates']]}; verified {[v['id'][:3] for v in d['verified_records']]}",
           "exit 1; both ALD requests rejected, the conflicting field named; BFS collapsed to the first; verified q03 and q05; output still written",
           r.returncode == 1 and sorted(x["id"] for x in d["rejects"]) == ["q01-alder-first", "q02-alder-restated"]
           and [(x["ticker"], x["identical"]) for x in d["duplicates"]] == [("ALD", False), ("BFS", True)]
           and [v["id"][:3] for v in d["verified_records"]] == ["q03", "q05"] and "revenue_growth" in d["rejects"][0]["reason"])
    r = s4(st, "quality-defaulted")
    d = q(ver, "quality-defaulted")
    record("B quality sets", "step 4 on quality-defaulted (an empty object; a name and ticker only; a risk level and an unknown horizon only)",
           f"exit {r.returncode}; flags {codes(d)}",
           "exit 0; MANY_DEFAULTS on all three (10, 8 and 8 of 10), NO_TICKER and NO_COMPANY on q06 and q08, HORIZON_COERCED on q08",
           r.returncode == 0 and codes(d) == sorted(["q06:NO_TICKER", "q06:NO_COMPANY", "q06:MANY_DEFAULTS", "q07:MANY_DEFAULTS", "q08:NO_TICKER", "q08:NO_COMPANY",
                                                     "q08:MANY_DEFAULTS", "q08:HORIZON_COERCED"]))
    r = s4(st, "quality-extreme")
    d = q(ver, "quality-extreme")
    record("B quality sets", "step 4 on quality-extreme (P/E 400; growth 19.5 with debt/equity 8; zeros and text numbers; values on the thresholds)",
           f"exit {r.returncode}; flags {codes(d)}",
           "exit 0; EXTREME_VALUE on q09 and q10, TEXT_NUMBER and ZERO_VALUE on q11, THRESHOLD_EDGE on q12",
           r.returncode == 0 and codes(d) == sorted(["q09:EXTREME_VALUE", "q10:EXTREME_VALUE", "q11:TEXT_NUMBER", "q11:ZERO_VALUE", "q12:THRESHOLD_EDGE"]))

    # ---- C: an identical duplicate collapses
    sc = stage(tmp, "ident", ["clean"])
    shutil.copyfile(SAMPLE / "clean" / "c01-strong-buy-on-the-thresholds.json", sc["raw"] / "sample" / "clean" / "c01-copy.json")
    man = json.loads((sc["raw"] / "sample" / "manifest.json").read_text())
    man["files"]["clean/c01-copy.json"] = {"sha256": sha(sc["raw"] / "sample" / "clean" / "c01-copy.json")}
    (sc["raw"] / "sample" / "manifest.json").write_text(json.dumps(man))
    run(str(S3), "--sample-dir", str(sc["raw"] / "sample" / "clean"), "--out", str(sc["ver"] / "clean"))
    r = s4(sc, "clean")
    d = q(sc["ver"], "clean")
    record("C identical duplicate", "a byte-identical second ALD request added to a copy of the clean set", f"exit {r.returncode}; duplicates {[(x['ticker'], x['identical']) for x in d['duplicates']]}; verified {d['verified_count']}; rejects {len(d['rejects'])}",
           "exit 0; one identical duplicate collapsed to the first request; 15 verified; no rejects",
           r.returncode == 0 and [(x["ticker"], x["identical"]) for x in d["duplicates"]] == [("ALD", True)] and d["verified_count"] == 15 and not d["rejects"])

    # ---- D: break step 4
    r = s4(st, "defective")
    record("D break step 4", "step 4 on the defective set (step 3 rejected all ten)", f"exit {r.returncode}; quality-checked.json written: {(ver / 'defective' / 'quality-checked.json').exists()}",
           "exit 1; nothing written (the quality check reads accepted requests only)", r.returncode == 1 and not (ver / "defective" / "quality-checked.json").exists())
    r = s4(st, "no-such-set")
    record("D break step 4", "step 4 where step 3 never ran", f"exit {r.returncode}", "exit 2 and a message naming step 3", r.returncode == 2 and "run step 3 first" in r.stdout)
    h1 = sha(ver / "quality-extreme" / "quality-checked.json"), sha(ver / "quality-extreme" / "quality-audit.md")
    s4(st, "quality-extreme")
    record("D break step 4", "step 4 run twice on the same set", "same" if h1 == (sha(ver / "quality-extreme" / "quality-checked.json"), sha(ver / "quality-extreme" / "quality-audit.md")) else "changed",
           "byte-identical output and audit", h1 == (sha(ver / "quality-extreme" / "quality-checked.json"), sha(ver / "quality-extreme" / "quality-audit.md")))

    def fresh(name: str, mutate) -> dict[str, Path]:
        s = stage(tmp, name, ["quality-extreme"])
        mutate(s)
        return s

    def stops(name: str, what: str, mutate, expect: str, rerun_step3: bool = False) -> None:
        s = fresh(name, mutate)
        r = s4(s, "quality-extreme")
        wrote = (s["ver"] / "quality-extreme" / "quality-checked.json").exists()
        record("D break step 4", what, f"exit {r.returncode}; {r.stdout.strip()[:100]}; wrote output: {wrote}",
               f"exit 2, nothing written, message names {expect}", r.returncode == 2 and not wrote and expect in r.stdout)

    def flip_byte(s):
        p = s["raw"] / "sample" / "quality-extreme" / "q09-pe-four-hundred.json"
        p.write_text(p.read_text().replace("400", "401"))

    def drop_file(s):
        (s["raw"] / "sample" / "quality-extreme" / "q10-growth-nineteen-and-debt-eight.json").unlink()

    def alter_hash(s):
        m = json.loads((s["raw"] / "sample" / "quality-manifest.json").read_text())
        m["files"]["quality-extreme/q12-sitting-on-thresholds.json"]["sha256"] = "0" * 64
        (s["raw"] / "sample" / "quality-manifest.json").write_text(json.dumps(m))

    def no_manifests(s):
        (s["raw"] / "sample" / "quality-manifest.json").unlink()

    def truncate3(s):
        p = s["ver"] / "quality-extreme" / "validated.json"
        p.write_text(p.read_text()[:200])

    stops("brk-byte", "a changed byte in one frozen fixture (P/E 400 became 401) after step 3 ran", flip_byte, "changed since quality-manifest.json froze it")
    stops("brk-gone", "one fixture file removed after step 3 ran", drop_file, "is gone")
    stops("brk-hash", "a manifest hash altered", alter_hash, "changed since quality-manifest.json froze it")
    stops("brk-nomanifest", "the manifest that froze the set removed", no_manifests, "is not listed in any manifest")
    stops("brk-trunc", "step 3's output truncated", truncate3, "is not step 3's output")

    # ---- E: what step 4 catches that steps 3 and 5 do not
    sim = json.loads((VERIFIED / "quality-duplicate" / "simulation-results.json").read_text())
    d = q(ver, "quality-duplicate")
    v3 = json.loads((ver / "quality-duplicate" / "validated.json").read_text())
    alds = [r["result"]["revenue_growth"] for r in sim["results"] if r["result"]["ticker"] == "ALD"]
    record("E what step 4 adds", "steps 3 and 5 on quality-duplicate (two ALD requests with different growth, each valid alone), then step 4 on the same set",
           f"step 3 accepted {len(v3['accepted'])} of {v3['record_count']}; step 5 simulated {sim['count']}, ALD twice with growth {alds}, without complaint; step 4 rejected {len(d['rejects'])}",
           "step 3 accepts all five and step 5 simulates all five, ALD twice (step 3 judges each file alone); step 4 is where the pair is seen and rejected",
           len(v3["accepted"]) == 5 and sim["count"] == 5 and sorted(alds) == [0.22, 0.27] and len(d["rejects"]) == 2)

    # ---- F: step 6 on the clean set
    s4(st, "clean")
    r = s6(st, "clean")
    md = (rep / f"{SLUG}-2026-12-06.md").read_text()
    log = json.loads((lg.parent / "rep" / ".." / "logs" / f"{SLUG}-2026-12-06.json").read_text()) if False else json.loads((lg / f"{SLUG}-2026-12-06.json").read_text())
    heads = re.findall(r"^## (.+)$", md, re.M)
    want = [x for x in re.findall(r'"([^"]+)"', re.search(r"SECTIONS = \[(.*?)\]", S6.read_text(), re.S).group(1))]
    record("F step 6 clean", "step 6 on the clean set", f"exit {r.returncode}; {len(heads)} sections", "exit 0; the fifteen contract sections, in order", r.returncode == 0 and heads == want)
    record("F step 6 clean", "the agent log's fields", f"{len(log)} fields; stop conditions triggered {sum(s['triggered'] for s in log['stop_conditions'])}; steps {log['steps_completed']}",
           "the contract's sixteen fields in order; none of the four stop conditions triggered; steps 1 to 6",
           len(log) == 16 and not any(s["triggered"] for s in log["stop_conditions"]) and log["steps_completed"] == [1, 2, 3, 4, 5, 6])
    record("F step 6 clean", "the recommendation", "approves sample mode only" if "Approve the next phase in sample mode only" in md else "other",
           "approves the next phase in sample mode only and blocks live execution", "Approve the next phase in sample mode only" in md and "recommend: Block" in md)
    b1 = (sha(rep / f"{SLUG}-2026-12-06.md"), sha(lg / f"{SLUG}-2026-12-06.json"))
    s6(st, "clean")
    record("F step 6 clean", "step 6 run twice with --now pinned", "same" if b1 == (sha(rep / f"{SLUG}-2026-12-06.md"), sha(lg / f"{SLUG}-2026-12-06.json")) else "changed",
           "byte-identical report and log", b1 == (sha(rep / f"{SLUG}-2026-12-06.md"), sha(lg / f"{SLUG}-2026-12-06.json")))

    # ---- G: step 6 on a set with rejects
    s4(st, "quality-duplicate")
    r = s6(st, "quality-duplicate")
    md2 = (rep / f"{SLUG}-2026-12-06-quality-duplicate.md").read_text()
    record("G step 6 flagged", "step 6 on quality-duplicate", f"exit {r.returncode}; recommends fixes: {'Request source or data fixes' in md2}; quotes the conflict: {'conflicting requests for ALD' in md2}",
           "exit 0; the report recommends fixes and blocks live execution; the ALD conflict is quoted",
           r.returncode == 0 and "Request source or data fixes" in md2 and "conflicting requests for ALD" in md2 and "Block live execution" in md2)

    # ---- H: break step 6
    def refuses(what: str, expect: str, **kw) -> None:
        before = sorted(p.name for p in rep.glob("*")) + sorted(p.name for p in lg.glob("*"))
        r = s6(st, "clean", now="2027-01-01T00:00:00+00:00", **kw)
        after = sorted(p.name for p in rep.glob("*")) + sorted(p.name for p in lg.glob("*"))
        record("H break step 6", what, f"exit {r.returncode}; {r.stdout.strip()[:110]}; wrote nothing: {before == after}",
               f"exit 2, nothing written, message names {expect}", r.returncode == 2 and before == after and expect in r.stdout)

    def tampered_ver(name: str, fn) -> Path:
        v = tmp / name
        shutil.copytree(ver / "clean", v / "clean")
        fn(v / "clean")
        return v

    live = tmp / "live" / "raw"
    shutil.copytree(raw, live)
    env = json.loads(ENVELOPE.read_text())
    env["live_calls"] = True
    (live / "run-envelope.json").write_text(json.dumps(env))
    refuses("an envelope that declares live calls", "live calls", raw=live)
    live2 = tmp / "live2" / "raw"
    shutil.copytree(raw, live2)
    env = json.loads(ENVELOPE.read_text())
    env["mode"] = "live"
    (live2 / "run-envelope.json").write_text(json.dumps(env))
    refuses("an envelope whose mode is live", "live calls", raw=live2)
    no4 = tmp / "no4"
    shutil.copytree(ver / "clean", no4 / "clean")
    (no4 / "clean" / "quality-checked.json").unlink()
    refuses("step 4's output removed", "run step 4 first", ver=no4)

    def drop_verified(d: Path) -> None:
        doc = json.loads((d / "quality-checked.json").read_text())
        doc["verified_records"].pop(0)
        (d / "quality-checked.json").write_text(json.dumps(doc))
    refuses("one of step 4's verified requests removed", "are not step 3's accepted requests", ver=tampered_ver("t-q", drop_verified))

    def drop_result(d: Path) -> None:
        doc = json.loads((d / "simulation-results.json").read_text())
        doc["results"].pop()
        doc["count"] -= 1
        (d / "simulation-results.json").write_text(json.dumps(doc))
    refuses("one of step 5's results removed", "step 5 holds results for", ver=tampered_ver("t-5a", drop_result))

    def break_score(d: Path) -> None:
        doc = json.loads((d / "simulation-results.json").read_text())
        doc["results"][0]["result"]["aggregate"]["score"] = 1.2          # the recommendation stays STRONG_BUY or whatever it was
        (d / "simulation-results.json").write_text(json.dumps(doc))
    refuses("step 5's score changed so it no longer fits its recommendation", "does not agree with its recommendation", ver=tampered_ver("t-5b", break_score))

    def break_prob(d: Path) -> None:
        doc = json.loads((d / "simulation-results.json").read_text())
        doc["results"][2]["result"]["aggregate"]["scenarios"]["best_case"]["probability"] += 1
        (d / "simulation-results.json").write_text(json.dumps(doc))
    refuses("one scenario probability moved by one point", "do not add to 100", ver=tampered_ver("t-5c", break_prob))

    def break_prompt(d: Path) -> None:
        doc = json.loads((d / "simulation-results.json").read_text())
        doc["results"][1]["result"]["ai_prompt"] = ""
        (d / "simulation-results.json").write_text(json.dumps(doc))
    refuses("one result's prompt emptied", "has no prompt", ver=tampered_ver("t-5d", break_prompt))

    def trunc_json(d: Path) -> None:
        p = d / "quality-checked.json"
        p.write_text(p.read_text()[:150])
    refuses("step 4's output truncated", "cannot read", ver=tampered_ver("t-trunc", trunc_json))

    def tamper_ingest(d: Path) -> None:
        pass
    ing_bad = tmp / "ingbad" / "raw"
    shutil.copytree(raw, ing_bad)
    ip = ing_bad / "ingest" / "clean" / "ingested.json"
    idoc = json.loads(ip.read_text())
    idoc["record_count"] -= 1
    ip.write_text(json.dumps(idoc))
    refuses("step 2's ingested count moved by one", "step 2 read", raw=ing_bad)
    ing_none = tmp / "ingnone" / "raw"
    shutil.copytree(raw, ing_none)
    shutil.rmtree(ing_none / "ingest")
    r = s6(st, "clean", raw=ing_none, rep=tmp / "rep4")
    lg4 = json.loads((lg / f"{SLUG}-2026-12-06.json").read_text())
    record("H break step 6", "step 2's output removed (the step was never run)", f"exit {r.returncode}; steps {lg4['steps_completed']}",
           "exit 0; the report lists only the steps that ran, without step 2", r.returncode == 0 and lg4["steps_completed"] == [1, 3, 4, 5, 6])

    # credential scan: a hardcoded key in a copy of one of this recipe's scripts is recorded as a triggered stop condition
    fake = tmp / "fakerepo"
    for layer in ("gigo", "tools", "ingest"):
        (fake / "scripts" / layer).mkdir(parents=True)
        for p in (REPO / "scripts" / layer).glob(f"{SLUG}-*.py"):
            shutil.copyfile(p, fake / "scripts" / layer / p.name)
    (fake / "recipes").mkdir()
    shutil.copyfile(REPO / "recipes" / f"{SLUG}.md", fake / "recipes" / f"{SLUG}.md")
    wf_rel = re.search(r"^\| Original workflow JSON \| JSON \| `([^`]+)` \|", (REPO / "recipes" / f"{SLUG}.md").read_text(), re.M).group(1)
    (fake / wf_rel).parent.mkdir(parents=True)
    shutil.copyfile(REPO / wf_rel, fake / wf_rel)
    with open(fake / "scripts" / "tools" / f"{SLUG}-run-approved-tools.py", "a") as f:
        f.write("\nAPI_" + 'KEY = "abcdef0123456789abcdef"\n')       # built at run time so this file does not itself match the scan
    r = s6(st, "clean", repo=fake, rep=tmp / "rep2")
    log2 = json.loads((lg / f"{SLUG}-2026-12-06.json").read_text())
    trig = log2["stop_conditions"][0]["triggered"]
    record("H break step 6", "a hardcoded key planted in a copy of one of this recipe's scripts", f"exit {r.returncode}; credential stop condition triggered: {trig}",
           "the report is still written, and the agent log records stop condition 1 as triggered, naming the file",
           r.returncode == 0 and trig and "run-approved-tools.py" in log2["stop_conditions"][0]["evidence"])
    appr = tmp / "apprepo"
    shutil.copytree(fake, appr)
    (appr / "logs" / "gate-decisions").mkdir(parents=True)
    (appr / "logs" / "gate-decisions" / f"{SLUG}-approval.json").write_text("{}")
    r = s6(st, "clean", repo=appr, rep=tmp / "rep3")
    record("H break step 6", "an approval record present (the script reports sample runs only)", f"exit {r.returncode}; {r.stdout.strip()[:90]}",
           "exit 2 and a message naming the approval record", r.returncode == 2 and "approval record exists" in r.stdout)

    # ---- I: the existing steps are untouched
    r1 = run(str(S3), "--out", str(tmp / "chk3" / "clean"))
    same = sha(tmp / "chk3" / "clean" / "validated.json") == sha(VERIFIED / "clean" / "validated.json")
    record("I existing steps", "step 3 rerun into a temp folder against the committed clean output", "byte-identical" if same else "differs",
           "byte-identical (this contribution changes no existing file)", same)
    own = [p for p in (S4, S6) if re.search(r"https?://|import (socket|urllib|requests)|from (urllib|requests)", p.read_text())]
    record("I existing steps", "a search of the two new scripts for network use", f"{len(own)} file(s) match", "none: no URL, socket, urllib or requests", not own)

    shutil.rmtree(tmp, ignore_errors=True)
    ok = all(x["as_expected"] for x in results)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "quality-report-self-test-results.json").write_text(json.dumps({"recipe": SLUG, "steps": [4, 6], "checks": results,
                                                                         "all_as_expected": ok}, indent=1, ensure_ascii=False) + "\n")
    md = [f"# Self-test results: {SLUG}, steps 4 and 6", "",
          f"{sum(x['as_expected'] for x in results)} of {len(results)} checks behaved as expected. Each row says what was run, what was seen and what was expected; "
          "the break tests are the rows in sections D and H.", "", "| Section | Ran | Saw | Expected | As expected |", "|---|---|---|---|---|"]
    md += [f"| {x['section']} | {x['ran']} | {x['saw'].replace('|', '/')} | {x['expected']} | {'yes' if x['as_expected'] else 'NO'} |" for x in results]
    md += ["", "## Did not test", "",
           "- Any live call (there is no approval record, and the Groq call and the PostgreSQL write are never made).",
           "- Any real company or market data: every request in the sample corpus is invented.",
           "- Whether the numeric lines in step 4 (five defaulted fields, P/E over 150, debt/equity over 5, growth over 5.0) are the right lines for real requests; they are labelled our judgment.",
           "- Step 5 itself (it is copied in from its committed output, not rerun, because it writes a dated log into `logs/`).",
           "- The recipe's status and TODO markers, which this contribution did not edit."]
    (OUT / "quality-report-self-test-results.md").write_text("\n".join(md) + "\n")
    print(f"\n{sum(x['as_expected'] for x in results)}/{len(results)} as expected → logs/{SLUG}/quality-report-self-test-results.{{json,md}}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
