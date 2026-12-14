"""Purpose: run every check on the run audit of recipes/what-if-simulation-agent.md and record what happened, including deliberate attempts
to break it. Each check states what it ran, what it saw and what was expected (SNICKERDOODLE's attestation shape). The question each break
test asks is the audit's own: if one thing in the run's outputs is changed, does the audit show the difference, and only the rows that
logically depend on it? (The expected rows are written from the logic of what each row compares, not copied from a run.)
Break tests work on a scratch copy of the repository's inputs; nothing in the repository is modified except the two results files below.
Output: logs/what-if-simulation-agent/run-audit-self-test-results.json and run-audit-self-test-results.md.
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
from typing import Callable

SLUG = "what-if-simulation-agent"
REPO = Path(__file__).resolve().parents[2]
PY = sys.executable
AUDIT = REPO / "scripts" / "gigo" / f"{SLUG}-run-audit.py"
OUT = REPO / "logs" / SLUG
SETS = ("clean", "defective", "quality-defaulted", "quality-duplicate", "quality-extreme")
BASELINE = {"clean": (34, 34, 0, 0), "defective": (34, 11, 0, 23), "quality-defaulted": (34, 17, 0, 17), "quality-duplicate": (34, 34, 0, 0), "quality-extreme": (34, 17, 0, 17)}
results: list[dict] = []
TMP: list[str] = []


def record(section: str, ran: str, saw: str, expected: str, ok: bool) -> None:
    for t in TMP:
        saw = saw.replace(t, "<tmp>")
    results.append({"section": section, "ran": ran, "saw": saw, "expected": expected, "as_expected": bool(ok)})
    print(f"{'ok  ' if ok else 'FAIL'} [{section}] {ran}: {saw}")


def stage(tmp: Path, name: str) -> Path:
    """A scratch repository root holding only what the audit reads."""
    root = tmp / name
    (root / "recipes").mkdir(parents=True)
    shutil.copyfile(REPO / "recipes" / f"{SLUG}.md", root / "recipes" / f"{SLUG}.md")
    wf = re.search(r"^\| Original workflow JSON \| JSON \| `([^`]+)` \|", (REPO / "recipes" / f"{SLUG}.md").read_text(), re.M).group(1)
    (root / wf).parent.mkdir(parents=True)
    shutil.copyfile(REPO / wf, root / wf)
    for sub in ("data/raw", "data/verified"):
        shutil.copytree(REPO / sub / SLUG, root / sub / SLUG, ignore=shutil.ignore_patterns("run-audit*"))
    for layer in ("ingest", "gigo", "tools"):
        (root / "scripts" / layer).mkdir(parents=True, exist_ok=True)
        for p in (REPO / "scripts" / layer).glob(f"{SLUG}-*.py"):
            shutil.copyfile(p, root / "scripts" / layer / p.name)
    (root / "logs").mkdir()
    for p in (REPO / "logs").glob(f"{SLUG}-*.json"):
        shutil.copyfile(p, root / "logs" / p.name)
    (root / "reports" / "generated").mkdir(parents=True)
    for p in (REPO / "reports" / "generated").glob(f"{SLUG}-*.md"):
        shutil.copyfile(p, root / "reports" / "generated" / p.name)
    return root


def audit(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([PY, str(root / "scripts" / "gigo" / f"{SLUG}-run-audit.py"), "--repo", str(root), *args], capture_output=True, text=True, cwd=REPO)


def result_of(root: Path, s: str) -> dict:
    return json.loads((root / "data" / "verified" / SLUG / s / "run-audit.json").read_text())


def tree_hash(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file() and "run-audit" not in p.name:
            h.update(str(p.relative_to(root)).encode() + hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()


def J(p: Path) -> dict:
    return json.loads(p.read_text())


def W(p: Path, d) -> None:
    p.write_text(json.dumps(d, indent=1))


def differing(res: dict) -> list[str]:
    return sorted(r["id"] for r in res["rows"] if r["found"] == "differs")


def na_count(res: dict) -> int:
    return res["counts"]["not available"]


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="wi-aud-"))
    TMP.append(str(tmp))
    base = stage(tmp, "base")
    V = lambda r, s, f: r / "data" / "verified" / SLUG / s / f        # noqa: E731
    RAW = lambda r: r / "data" / "raw" / SLUG                          # noqa: E731
    LG = lambda r, n: r / "logs" / n                                   # noqa: E731

    # ---- A: the committed run, every set
    before = tree_hash(base)
    r = audit(base)
    counts = {s: tuple(result_of(base, s)["counts"][k] for k in ("compared", "agree", "differ", "not available")) for s in SETS}
    record("A baseline", "the audit on every set of the committed run", f"exit {r.returncode}; (compared, agree, differ, n/a) {counts}",
           f"exit 0; {BASELINE}: nothing differs where both sides exist; the rest are outputs never produced for a set", r.returncode == 0 and counts == BASELINE)
    rows_ok = all(set(x) == {"id", "stage", "compares", "left", "right", "found", "note"} and x["found"] in ("agrees", "differs", "not available") for s in SETS for x in result_of(base, s)["rows"])
    record("A baseline", "every row of every set: its fields", "all rows complete" if rows_ok else "a row is incomplete",
           "each row names what it compares, shows both values and says agrees, differs or not available", rows_ok)
    stages = sorted({x["stage"] for x in result_of(base, "clean")["rows"]})
    record("A baseline", "the stages the comparisons cover on the clean set", ", ".join(stages), "corpus, step 2, step 3, step 4, step 5 and step 6, each compared",
           stages == ["corpus", "step 2", "step 3", "step 4", "step 5", "step 6"])
    s5 = [x for x in result_of(base, "clean")["rows"] if x["stage"] == "step 5"]
    record("A baseline", "the step 5 rows on the clean set", f"{len(s5)} rows, {sum(x['found'] == 'agrees' for x in s5)} agree: " + ", ".join(x["id"] for x in s5),
           "eleven rows (S0 to S10); every score, recommendation, probability, flag count and confidence of the 15 results recomputed from the workflow's own JavaScript constants, all agreeing",
           len(s5) == 11 and all(x["found"] == "agrees" for x in s5))
    record("A baseline", "the corpus, outputs and logs before and after the audit", "unchanged" if before == tree_hash(base) else "changed",
           "unchanged: the audit reads and writes only its own run-audit files", before == tree_hash(base))
    a1 = {p.name + p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (base / "data" / "verified" / SLUG).rglob("run-audit*")}
    audit(base)
    a2 = {p.name + p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (base / "data" / "verified" / SLUG).rglob("run-audit*")}
    record("A baseline", "the audit run twice", "same" if a1 == a2 and len(a1) == 11 else f"changed or incomplete ({len(a1)} files)", "byte-identical: eleven files (five audits and their JSON, one summary)", a1 == a2 and len(a1) == 11)
    committed = {p.name + p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (REPO / "data" / "verified" / SLUG).rglob("run-audit*")}
    record("A baseline", "the committed audits against a fresh run", "byte-identical" if committed == a1 else "differ", "byte-identical (the committed files are what the script writes)", committed == a1)
    verdict = [k for s in SETS for k in result_of(base, s) if k.lower() in ("pass", "passed", "verdict", "ok", "status", "result")]
    record("A baseline", "the audit's JSON for a verdict field", f"{verdict or 'none'}", "none: the audit surfaces; it never says pass", not verdict)
    src = AUDIT.read_text()
    bad = re.findall(r"^\s*(?:import|from)\s+(socket|urllib\S*|requests|http\S*|ssl|subprocess|smtplib)\b|os\.environ|getenv|datetime|time\.time", src, re.M)
    record("A baseline", "a search of the audit for network, subprocess, environment and clock use", f"{len(bad)} match(es)", "none", not bad)

    # ---- B: break tests. One change; the expected rows are those that logically depend on it.
    def scenario(name: str, what: str, mutate: Callable[[Path], None], expect: list[str], s: str = "clean", na: int | None = None, expect_text: str = "") -> None:
        root = stage(tmp, name)
        mutate(root)
        r = audit(root, "--set", s)
        res = result_of(root, s)
        got = differing(res)
        ok = r.returncode == 0 and got == sorted(expect) and (na is None or na_count(res) == na)
        record("B break tests", what, f"exit {r.returncode}; differing rows {got}" + (f"; not available {na_count(res)}" if na is not None else ""),
               f"exit 0 (a difference is a finding, not a failure); exactly {sorted(expect)}{expect_text}", ok)

    def sim_edit(fn: Callable[[dict], None], s: str = "clean", idx: int = 0) -> Callable[[Path], None]:
        def m(root: Path) -> None:
            p = V(root, s, "simulation-results.json")
            d = J(p)
            fn(d["results"][idx]["result"])
            W(p, d)
        return m

    scenario("b-byte", "one frozen fixture's byte changed (a price edited in c01)", lambda r: (RAW(r) / "sample" / "clean" / "c01-strong-buy-on-the-thresholds.json").write_text(
        (RAW(r) / "sample" / "clean" / "c01-strong-buy-on-the-thresholds.json").read_text().replace("48.2", "48.3")), ["C2", "I2"],
        expect_text=" (the file against the manifest, and against the hash step 2 recorded)")
    scenario("b-gone", "one corpus file removed", lambda r: (RAW(r) / "sample" / "clean" / "c05-both-bearish.json").unlink(), ["C1", "I1", "I2", "L4", "V1"],
             expect_text=" (the folder against the manifest and against what step 2 ingested; step 2's recorded hash has no file; step 3 saw one more file than exists; step 6's log names the file)")
    scenario("b-extra", "an extra file added to the corpus", lambda r: (RAW(r) / "sample" / "clean" / "zz-extra.json").write_text("{}"), ["C1", "I1", "V1"])

    def edit_accepted(root: Path) -> None:
        p = V(root, "clean", "validated.json")
        d = J(p)
        d["accepted"][1]["request"]["revenue_growth"] = 0.31
        W(p, d)
    scenario("b-step3-request", "the request step 3 recorded for c02 edited (growth 0.3 became 0.31)", edit_accepted, ["I4", "Q4", "S2"],
             expect_text=" (step 2's body, and what steps 4 and 5 carried, no longer match it)")

    def count_moved(root: Path) -> None:
        p = V(root, "clean", "validated.json")
        d = J(p)
        d["record_count"] = 14
        W(p, d)
    scenario("b-step3-count", "step 3's record count moved from 15 to 14", count_moved, ["V1", "V2", "V3"])

    def reject_one(root: Path) -> None:
        p = V(root, "clean", "validated.json")
        d = J(p)
        x = d["accepted"].pop(3)
        d["rejected"].append({"id": x["id"], "source": x["source"], "reasons": ["moved by the test"]})
        W(p, d)
    scenario("b-step3-reject", "one accepted request moved to step 3's rejected list", reject_one, ["L2", "Q1", "Q3", "S1", "V5"],
             expect_text=" (step 3's own acceptance recomputed; step 4 and step 5 saw one more than step 3 now accepts; the log's reject count)")

    def step4_value(root: Path) -> None:
        p = V(root, "clean", "quality-checked.json")
        d = J(p)
        d["verified_records"][0]["revenue_growth"] = 0.99
        W(p, d)
    scenario("b-step4-value", "one verified record's growth changed in step 4's output", step4_value, ["Q4"])

    def step4_flag(root: Path) -> None:
        p = V(root, "clean", "quality-checked.json")
        d = J(p)
        d["flags"] = [f for f in d["flags"] if f["code"] != "MANY_DEFAULTS"]
        W(p, d)
    scenario("b-step4-flag", "step 4's MANY_DEFAULTS flag removed", step4_flag, ["L2", "L5", "Q6"], expect_text=" (the recount, the log's flag count and the report's sentence)")

    def step4_dup(root: Path) -> None:
        p = V(root, "quality-duplicate", "quality-checked.json")
        d = J(p)
        d["duplicates"] = [x for x in d["duplicates"] if x["ticker"] != "BFS"]
        W(p, d)
    scenario("b-step4-dup", "step 4's identical-duplicate group (BFS) removed from its list", step4_dup, ["L2", "Q2", "Q3"], s="quality-duplicate",
             expect_text=" (verified + rejected + collapsed no longer adds up; the collapsed request is now expected in the verified ids; the log's duplicate count)")

    scenario("b-score", "one step 5 score raised by 0.1", sim_edit(lambda x: x["aggregate"].__setitem__("score", round(x["aggregate"]["score"] + 0.1, 2))), ["S4"])
    scenario("b-rec", "one step 5 final recommendation changed", sim_edit(lambda x: x["aggregate"].__setitem__("final_recommendation", "STRONG_SELL" if x["aggregate"]["final_recommendation"] != "STRONG_SELL" else "BUY")), ["S5"])
    scenario("b-prob", "one scenario probability moved by one point", sim_edit(lambda x: x["aggregate"]["scenarios"]["best_case"].__setitem__("probability", x["aggregate"]["scenarios"]["best_case"]["probability"] + 1), idx=2), ["S6"])
    scenario("b-flags", "one risk_flag_count raised by one (the list unchanged)", sim_edit(lambda x: x["aggregate"].__setitem__("risk_flag_count", x["aggregate"]["risk_flag_count"] + 1), idx=3), ["S7"])
    scenario("b-conf", "one confidence_pct changed", sim_edit(lambda x: x["aggregate"].__setitem__("confidence_pct", x["aggregate"]["confidence_pct"] + 5), idx=4), ["S8"])
    scenario("b-comp", "one component score changed", sim_edit(lambda x: x["aggregate"]["component_scores"].__setitem__("sim2_weighted", 9.99), idx=5), ["S3"])
    scenario("b-input", "one result's company name changed", sim_edit(lambda x: x.__setitem__("company", "Someone Else"), idx=6), ["S2"])
    scenario("b-prompt", "one prompt replaced by an empty string", sim_edit(lambda x: x.__setitem__("ai_prompt", ""), idx=7), ["S9"])

    def reorder(root: Path) -> None:
        p = V(root, "clean", "simulation-results.json")
        d = J(p)
        d["results"] = d["results"][1:]
        d["count"] = 14
        W(p, d)
    scenario("b-missing-result", "one step 5 result removed", reorder, ["S1"])

    def port_table(root: Path) -> None:
        p = root / "scripts" / "tools" / f"{SLUG}-run-approved-tools.py"
        p.write_text(p.read_text().replace('"BUY": 4.2,', '"BUY": 4.3,'))
    scenario("b-port-table", "one value in the step-5 port's own scoring table changed (BUY 4.2 to 4.3)", port_table, ["S0"],
             expect_text=" (the port's table against the workflow's JavaScript; the recorded results are still checked against the workflow's)")

    def log5_other(root: Path) -> None:
        p = next(x for x in (root / "logs").glob(f"{SLUG}-run-approved-tools-*.json") if J(x)["input_path"].endswith("/clean/validated.json"))
        d = J(p)
        d["input_path"] = d["input_path"].replace("/clean/", "/defective/")
        W(p, d)
    scenario("b-log5", "step 5's log made to name another set's file", log5_other, ["S10"])

    def log6_records(root: Path) -> None:
        p = LG(root, f"{SLUG}-2026-12-06.json")
        d = J(p)
        d["records_seen"] = 14
        W(p, d)
    scenario("b-log6-count", "step 6's log: records_seen changed to 14", log6_records, ["L1", "L5"], expect_text=" (against step 4, and against the report's sentence)")

    def report_sentence(root: Path) -> None:
        p = root / "reports" / "generated" / f"{SLUG}-2026-12-06.md"
        p.write_text(p.read_text().replace("raised 10 flag(s)", "raised 9 flag(s)"))
    scenario("b-report", "step 6's report: the flag count in its sentence changed", report_sentence, ["L5"])

    def log6_path(root: Path) -> None:
        p = LG(root, f"{SLUG}-2026-12-06.json")
        d = J(p)
        d["verified_output_paths"].append("data/verified/what-if-simulation-agent/clean/not-there.json")
        W(p, d)
    scenario("b-log6-path", "step 6's log names a file that does not exist", log6_path, ["L4"])

    def log6_steps(root: Path) -> None:
        p = LG(root, f"{SLUG}-2026-12-06.json")
        d = J(p)
        d["steps_completed"] = [1, 3, 4, 5, 6]
        W(p, d)
    scenario("b-log6-steps", "step 6's log: step 2 dropped from steps_completed", log6_steps, ["L3"])

    def stale(root: Path) -> None:
        p = root / "reports" / "generated" / f"{SLUG}-2026-12-06.md"
        p.write_text(p.read_text().replace("Steps 1, 2, 3, 4, 5, 6 of 6 ran for this set.", "Steps 1, 3, 4, 5, 6 of 6 ran for this set. Step 2 has no script yet."))
    scenario("b-stale", "step 6's report says step 2 has no script yet, while step 2's output exists", stale, ["L6"])

    def no_ingest(root: Path) -> None:
        shutil.rmtree(RAW(root) / "ingest" / "clean")
    scenario("b-no-ingest", "step 2's output for the clean set removed", no_ingest, ["L3", "L4"], na=7, expect_text="; seven comparisons become not available (I1 to I4 and V3 to V5); step 6's log still lists step 2 and names the missing file")

    def no_qc(root: Path) -> None:
        V(root, "clean", "quality-checked.json").unlink()
    scenario("b-no-step4", "step 4's output for the clean set removed", no_qc, ["L3", "L4"], na=8, expect_text="; eight become not available (Q1 to Q6, L2, L5); step 6's log still lists step 4 and names the missing file")

    def no_sim(root: Path) -> None:
        V(root, "quality-duplicate", "simulation-results.json").unlink()
    scenario("b-no-step5", "step 5's results for quality-duplicate removed", no_sim, ["L3", "L4"], s="quality-duplicate", na=11, expect_text="; eleven S rows become not available; step 6's log still lists step 5 and names the missing file")

    # ---- C: stop conditions (conformance), and options
    def stops(name: str, what: str, mutate: Callable[[Path], None], expect_exit: int, expect_text: str, set_: str = "clean") -> None:
        root = stage(tmp, name)
        mutate(root)
        r = audit(root, "--set", set_)
        wrote = any((root / "data" / "verified" / SLUG).rglob("run-audit*"))
        record("C stop conditions", what, f"exit {r.returncode}; {(r.stdout.strip() or r.stderr.strip())[:100]}; wrote files: {wrote}",
               f"exit {expect_exit}, nothing written, a message naming {expect_text!r}", r.returncode == expect_exit and not wrote and expect_text in r.stdout)

    stops("c-trunc", "step 3's output truncated", lambda r: V(r, "clean", "validated.json").write_text(V(r, "clean", "validated.json").read_text()[:100]), 1, "is not valid JSON")
    stops("c-noenv", "the run envelope removed", lambda r: (RAW(r) / "run-envelope.json").unlink(), 1, "no run envelope")
    stops("c-nowf", "the declared workflow removed", lambda r: next((r / "data" / "mycroft-main").rglob("What-If Simulation Agent.json")).unlink(), 1, "is not at")
    stops("c-badmanifest", "a manifest truncated", lambda r: (RAW(r) / "sample" / "manifest.json").write_text("{"), 1, "is not valid JSON")
    stops("c-unknown", "an unknown set", lambda r: None, 2, "unknown set", set_="no-such-set")

    root = stage(tmp, "nowrite")
    r = audit(root, "--no-write")
    record("C stop conditions", "--no-write", f"exit {r.returncode}; wrote files: {any((root / 'data' / 'verified' / SLUG).rglob('run-audit*'))}", "counts printed, nothing written",
           r.returncode == 0 and not any((root / "data" / "verified" / SLUG).rglob("run-audit*")) and "set clean" in r.stdout)
    root = stage(tmp, "outdir")
    audit(root, "--set", "clean", "--out-dir", str(tmp / "elsewhere"))
    record("C stop conditions", "--out-dir", f"audit written under the out dir: {(tmp / 'elsewhere' / 'clean' / 'run-audit.md').exists()}; beside the data: {(V(root, 'clean', 'run-audit.md')).exists()}",
           "written under the out dir and not beside the data", (tmp / "elsewhere" / "clean" / "run-audit.md").exists() and not V(root, "clean", "run-audit.md").exists())

    shutil.rmtree(tmp, ignore_errors=True)
    ok = all(x["as_expected"] for x in results)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "run-audit-self-test-results.json").write_text(json.dumps({"recipe": SLUG, "step": "run audit", "checks": results, "all_as_expected": ok}, indent=1, ensure_ascii=False) + "\n")
    md = [f"# Self-test results: {SLUG}, run audit", "",
          f"{sum(x['as_expected'] for x in results)} of {len(results)} checks behaved as expected. Each row says what was run, what was seen and what was expected; "
          "the break tests are the rows in sections B and C. Each break test changes one thing in a scratch copy and expects the audit to show exactly the rows that depend on it.", "",
          "| Section | Ran | Saw | Expected | As expected |", "|---|---|---|---|---|"]
    md += [f"| {x['section']} | {x['ran']} | {x['saw'].replace('|', '/')} | {x['expected'].replace('|', '/')} | {'yes' if x['as_expected'] else 'NO'} |" for x in results]
    md += ["", "## Did not test", "",
           "- Any live call: there is no approval record, and no Groq call or database write is involved.",
           "- Whether the simulators' investment logic is sound: the audit compares the recorded results with the workflow's own JavaScript constants and formulas, and does not judge them.",
           "- A change made to several outputs at once beyond the pairs above.",
           "- The recipe's status and TODO markers, which this contribution did not edit."]
    (OUT / "run-audit-self-test-results.md").write_text("\n".join(md) + "\n")
    print(f"\n{sum(x['as_expected'] for x in results)}/{len(results)} as expected → logs/{SLUG}/run-audit-self-test-results.{{json,md}}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
