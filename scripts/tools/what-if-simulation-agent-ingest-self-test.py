"""Purpose: run every check on step 2 (ingest the declared inputs) of recipes/what-if-simulation-agent.md and record what
happened, including deliberate attempts to break it, and a comparison with step 3 showing that the two see the same files.
Each check states what it ran, what it saw and what was expected (SNICKERDOODLE's attestation shape). Break tests work on a
scratch copy of the few repository files the ingest reads (the recipe, the declared workflow, the sample corpus and its
manifests, the run envelope, step 1's record); nothing in the repository is modified except the two results files below.
Output: logs/what-if-simulation-agent/ingest-self-test-results.json and ingest-self-test-results.md.
Side effects: writes those two files. No network, no clock (reruns pin --now).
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
SCRIPT = REPO / "scripts" / "ingest" / f"{SLUG}-ingest-inputs.py"
OUT = REPO / "logs" / SLUG
SETS = {"clean": (15, 0), "defective": (9, 1), "quality-duplicate": (5, 0), "quality-defaulted": (3, 0), "quality-extreme": (4, 0)}
results: list[dict] = []
TMP: list[str] = []


def record(section: str, ran: str, saw: str, expected: str, ok: bool) -> None:
    for t in TMP:
        saw = saw.replace(t, "<tmp>")
    results.append({"section": section, "ran": ran, "saw": saw, "expected": expected, "as_expected": bool(ok)})
    print(f"{'ok  ' if ok else 'FAIL'} [{section}] {ran}: {saw}")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def tree_hash(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(root)).encode() + sha(p).encode())
    return h.hexdigest()


def scratch(tmp: Path, name: str) -> Path:
    """A scratch repository: the recipe, the declared workflow, the raw corpus, the envelope and step 1's record."""
    root = tmp / name
    (root / "recipes").mkdir(parents=True)
    shutil.copyfile(REPO / "recipes" / f"{SLUG}.md", root / "recipes" / f"{SLUG}.md")
    wf_rel = re.search(r"^\| Original workflow JSON \| JSON \| `([^`]+)` \|", (REPO / "recipes" / f"{SLUG}.md").read_text(), re.M).group(1)
    (root / wf_rel).parent.mkdir(parents=True)
    shutil.copyfile(REPO / wf_rel, root / wf_rel)
    shutil.copytree(REPO / "data" / "raw" / SLUG / "sample", root / "data" / "raw" / SLUG / "sample")
    shutil.copyfile(REPO / "data" / "raw" / SLUG / "run-envelope.json", root / "data" / "raw" / SLUG / "run-envelope.json")
    (root / "logs").mkdir()
    for p in (REPO / "logs").glob(f"{SLUG}-provenance-*.json"):
        shutil.copyfile(p, root / "logs" / p.name)
    return root


def wf_path(root: Path) -> Path:
    rel = re.search(r"^\| Original workflow JSON \| JSON \| `([^`]+)` \|", (root / "recipes" / f"{SLUG}.md").read_text(), re.M).group(1)
    return root / rel


def ing(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([PY, str(SCRIPT), "--repo", str(root), *args], capture_output=True, text=True, cwd=REPO)


def out_of(root: Path) -> Path:
    return root / "data" / "raw" / SLUG / "ingest"


def doc(root: Path, s: str) -> dict:
    return json.loads((out_of(root) / s / "ingested.json").read_text())


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="wi-ing-"))
    TMP.append(str(tmp))
    base = scratch(tmp, "base")
    sample = base / "data" / "raw" / SLUG / "sample"

    # ---- A: the committed corpus, every set
    r = ing(base, "--set", "all", "--sample")
    got = {s: (doc(base, s)["record_count"], len(doc(base, s)["rejects"])) for s in SETS}
    record("A baseline", "step 2 on every set (--set all)", f"exit {r.returncode}; (ingested, rejected) per set {got}",
           f"exit 1 because the defective set holds one truncated file; counts {SETS}", r.returncode == 1 and got == SETS)
    r = ing(base)
    record("A baseline", "step 2 with no --set (the default set)", f"exit {r.returncode}; {r.stdout.splitlines()[0] if r.stdout else ''}",
           "exit 0; the clean set, 15 ingested", r.returncode == 0 and r.stdout.startswith("set clean: 15 ingested, 0 rejected"))
    c = doc(base, "clean")
    fidelity = all(json.loads((sample / x["file"]).read_text()) == x["body"] and x["sha256"] == sha(sample / x["file"]) for x in c["records"])
    record("A baseline", "every clean record's body and hash against its file", "all equal" if fidelity else "differs",
           "each body is the file's JSON unchanged and each hash is the file's SHA-256", fidelity)
    d = doc(base, "defective")
    by = {x["file"].split("/")[1][:3]: x for x in d["records"]}
    record("A baseline", "the defective set: out-of-range, list and truncated requests",
           f"d01 ingested {('d01' in by)}; d09 top-level {by['d09']['top_level_type']}; rejects {[x['file'] for x in d['rejects']]}; reason {d['rejects'][0]['reason'][:30]}",
           "d01 (growth above 20) and d09 (a list) are ingested without judgment; only the truncated .txt is rejected, as not valid JSON",
           "d01" in by and by["d09"]["top_level_type"] == "array" and [x["file"] for x in d["rejects"]] == ["defective/d10-truncated-json.txt"]
           and d["rejects"][0]["reason"].startswith("not valid JSON"))
    sc = json.loads((out_of(base) / "source-check.json").read_text())
    rows = [(x["node"][2:6], x["status"]) for x in sc["sources"]]
    record("A baseline", "source-check.json: the nodes that carry a source or a credential", f"{rows}; live calls performed: {any(x['live_call_performed'] for x in sc['sources'])}",
           "webhook skipped, Groq approval-required, PostgreSQL approval-required, respond skipped; none approved, none performed",
           [s for _, s in rows] == ["skipped", "approval-required", "approval-required", "skipped"]
           and not any(x["approved_for_live_action"] or x["live_call_performed"] for x in sc["sources"]) and "groqApi" in sc["sources"][1]["credential_env"])

    # ---- B: against step 3 (committed outputs)
    ok_all, notes = True, []
    for s, (n_in, n_rej) in SETS.items():
        v3 = json.loads((REPO / "data" / "verified" / SLUG / s / "validated.json").read_text())
        names3 = sorted([x["id"] for x in v3["accepted"]] + [x["id"] for x in v3["rejected"]])
        dd = doc(base, s)
        names2 = sorted([Path(x["file"]).stem for x in dd["records"]] + [Path(x["file"]).stem for x in dd["rejects"]])
        same = names2 == names3 and v3["record_count"] == dd["record_count"] + len(dd["rejects"])
        ok_all &= same
        notes.append(f"{s}: {len(names2)}/{v3['record_count']}")
    record("B with step 3", "the files step 2 ingested or rejected, against the requests step 3 read, per set", "; ".join(notes),
           "the same files in every set (step 2 and step 3 see one population)", ok_all)
    v3c = json.loads((REPO / "data" / "verified" / SLUG / "clean" / "validated.json").read_text())
    same_body = all(a["request"] == b["body"] for a, b in zip(v3c["accepted"], doc(base, "clean")["records"]))
    record("B with step 3", "each clean request step 3 accepted against the body step 2 ingested", "equal" if same_body else "differs",
           "equal: step 3's request is the ingested body", same_body)

    # ---- C: break step 2, one change at a time
    def broke(name: str, what: str, mutate, expect_rejects: list[str] | None = None, expect_stop: str | None = None, set_: str = "clean",
              want_exit: int = 1, cond=None) -> None:
        root = scratch(tmp, name)
        mutate(root)
        r = ing(root, "--set", set_)
        rej, stops = [], []
        if (out_of(root) / set_ / "ingested.json").exists():
            rej = [x["file"] for x in doc(root, set_)["rejects"]]
        if (out_of(root) / "source-check.json").exists():
            stops = json.loads((out_of(root) / "source-check.json").read_text())["stops"]
        good = r.returncode == want_exit
        if expect_rejects is not None:
            good &= rej == expect_rejects
        if expect_stop is not None:
            good &= any(expect_stop in s for s in stops) and expect_stop in r.stdout
        if cond is not None:
            good &= bool(cond(root, r))
        record("C break step 2", what, f"exit {r.returncode}; rejects {rej}; stops {[s[:70] for s in stops]}",
               f"exit {want_exit}" + (f"; rejects {expect_rejects}" if expect_rejects is not None else "") + (f"; a stop naming {expect_stop!r}" if expect_stop else ""), good)

    smp = lambda root: root / "data" / "raw" / SLUG / "sample"                    # noqa: E731
    wfp = lambda root: wf_path(root)                                              # noqa: E731
    envp = lambda root: root / "data" / "raw" / SLUG / "run-envelope.json"        # noqa: E731
    f01 = "clean/c01-strong-buy-on-the-thresholds.json"

    broke("c-byte", "one fixture's byte changed after it was frozen", lambda r: (smp(r) / f01).write_text((smp(r) / f01).read_text().replace("48.2", "48.3")),
          [f01], cond=lambda root, r: doc(root, "clean")["record_count"] == 14)
    broke("c-gone", "one fixture removed", lambda r: (smp(r) / f01).unlink(), [f01])
    broke("c-extra", "an unlisted file added to the set", lambda r: (smp(r) / "clean" / "zz-extra.json").write_text("{}"), ["clean/zz-extra.json"])

    def trunc_refrozen(root: Path) -> None:
        p = smp(root) / f01
        p.write_text(p.read_text()[:60])
        m = json.loads((smp(root) / "manifest.json").read_text())
        m["files"][f01]["sha256"] = sha(p)                                         # the hash is re-frozen, so only the JSON check can catch it
        (smp(root) / "manifest.json").write_text(json.dumps(m))
    broke("c-trunc", "a truncated fixture whose hash was re-frozen", trunc_refrozen, [f01])

    def alter_hash(root: Path) -> None:
        m = json.loads((smp(root) / "quality-manifest.json").read_text())
        m["files"]["quality-extreme/q10-growth-nineteen-and-debt-eight.json"]["sha256"] = "0" * 64
        (smp(root) / "quality-manifest.json").write_text(json.dumps(m))
    broke("c-hash", "a hash altered in the quality manifest", alter_hash, ["quality-extreme/q10-growth-nineteen-and-debt-eight.json"], set_="quality-extreme")

    def set_env(**kv):
        def f(root: Path) -> None:
            e = json.loads(envp(root).read_text())
            e.update(kv)
            envp(root).write_text(json.dumps(e))
        return f
    broke("c-live", "the envelope declares mode live", set_env(mode="live"), expect_stop="implements sample mode only")
    broke("c-calls", "the envelope declares live_calls true", set_env(live_calls=True), expect_stop="live_calls")
    broke("c-net", "the envelope declares network true", set_env(network=True), expect_stop="network")
    broke("c-db", "the envelope declares database_writes true", set_env(database_writes=True), expect_stop="database_writes")
    broke("c-noenv", "no run envelope", lambda r: envp(r).unlink(), expect_stop="run envelope is missing")

    def no_groq(root: Path) -> None:
        wf = json.loads(wfp(root).read_text())
        wf["nodes"] = [n for n in wf["nodes"] if n["type"] != "n8n-nodes-base.httpRequest"]
        wfp(root).write_text(json.dumps(wf))
    broke("c-nogroq", "a workflow with no Groq request node", no_groq, expect_stop="no Groq request")
    broke("c-nowf", "the declared workflow removed", lambda r: wfp(r).unlink(), expect_stop="workflow the recipe declares is missing")
    broke("c-badwf", "the declared workflow truncated", lambda r: wfp(r).write_text(wfp(r).read_text()[:100]), expect_stop="workflow is not readable JSON")
    broke("c-noman", "the quality manifest removed", lambda r: (smp(r) / "quality-manifest.json").unlink(), expect_stop="is missing",
          cond=lambda root, r: not (out_of(root) / "clean" / "ingested.json").exists())
    r = ing(base, "--set", "no-such-set")
    record("C break step 2", "a set that has no folder", f"exit {r.returncode}", "exit 2 and a message naming the set", r.returncode == 2 and "no-such-set" in r.stderr)

    # ---- D: approval record, live handoffs, no network
    root = scratch(tmp, "appr")
    (root / "logs" / "gate-decisions").mkdir(parents=True)
    (root / "logs" / "gate-decisions" / f"{SLUG}-approval.json").write_text("{}")
    r = ing(root)
    sc2 = json.loads((out_of(root) / "source-check.json").read_text())
    ar = [x for x in sc2["sources"] if x["status"] == "approval-required"]
    record("D handoffs", "an approval record present", f"exit {r.returncode}; approval_record_present {[x['approval_record_present'] for x in ar]}; approved_for_live_action {[x['approved_for_live_action'] for x in ar]}; performed {[x['live_call_performed'] for x in ar]}",
           "the record is noticed but nothing is called: the handoffs stay unapproved and unperformed",
           r.returncode == 0 and all(x["approval_record_present"] is True and not x["approved_for_live_action"] and not x["live_call_performed"] for x in ar))
    src = SCRIPT.read_text()
    bad = re.findall(r"^\s*(?:import|from)\s+(socket|urllib\S*|requests|http\S*|ssl|subprocess|smtplib)\b|os\.environ|getenv", src, re.M)
    record("D handoffs", "a search of the script for network, subprocess and environment access", f"{len(bad)} match(es)", "none: it imports nothing that can reach a network and never reads the environment", not bad)

    # ---- E: repeatability, read-only, regeneration
    h1 = tree_hash(out_of(base))
    ing(base, "--set", "all")
    record("E repeatability", "step 2 run twice on every set", "same" if h1 == tree_hash(out_of(base)) else "changed", "byte-identical outputs", h1 == tree_hash(out_of(base)))
    nw = scratch(tmp, "nowrite")
    r = ing(nw, "--no-write", "--set", "all")
    record("E repeatability", "--no-write", f"exit {r.returncode}; ingest folder exists: {out_of(nw).exists()}", "nothing written", not out_of(nw).exists())
    pinned = scratch(tmp, "pinned")
    ing(pinned, "--now", "2030-01-02T03:04:05+00:00")
    record("E repeatability", "--now pins fetched_at", doc(pinned, "clean")["fetched_at"], "2030-01-02T03:04:05+00:00", doc(pinned, "clean")["fetched_at"] == "2030-01-02T03:04:05+00:00")
    before = tree_hash(REPO / "data" / "raw" / SLUG / "sample")
    regen = tmp / "regen"
    r = subprocess.run([PY, str(SCRIPT), "--set", "all", "--out-dir", str(regen)], capture_output=True, text=True, cwd=REPO)
    after = tree_hash(REPO / "data" / "raw" / SLUG / "sample")
    record("E repeatability", "the real corpus before and after a run into a temp folder", "unchanged" if before == after else "changed", "the corpus is read, never written", before == after)
    committed = REPO / "data" / "raw" / SLUG / "ingest"
    if committed.exists():
        same = tree_hash(committed) == tree_hash(regen)
        record("E repeatability", "the committed ingest outputs against a fresh run", "byte-identical" if same else "differ", "byte-identical (the committed files are what the script writes)", same)

    shutil.rmtree(tmp, ignore_errors=True)
    ok = all(x["as_expected"] for x in results)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "ingest-self-test-results.json").write_text(json.dumps({"recipe": SLUG, "step": 2, "checks": results, "all_as_expected": ok}, indent=1, ensure_ascii=False) + "\n")
    md = [f"# Self-test results: {SLUG}, step 2 (ingest)", "",
          f"{sum(x['as_expected'] for x in results)} of {len(results)} checks behaved as expected. Each row says what was run, what was seen and what was expected; "
          "the break tests are the rows in section C.", "", "| Section | Ran | Saw | Expected | As expected |", "|---|---|---|---|---|"]
    md += [f"| {x['section']} | {x['ran']} | {x['saw'].replace('|', '/')} | {x['expected']} | {'yes' if x['as_expected'] else 'NO'} |" for x in results]
    md += ["", "## Did not test", "",
           "- Any live call: there is no approval record, and the Groq request and the PostgreSQL write are never made.",
           "- Any real request or company: every file in the sample corpus is invented.",
           "- Whether the manifests list the right fixtures (that is for a person to judge).",
           "- A running webhook: the step starts no listener.",
           "- The recipe's status and TODO markers, which this contribution did not edit."]
    (OUT / "ingest-self-test-results.md").write_text("\n".join(md) + "\n")
    print(f"\n{sum(x['as_expected'] for x in results)}/{len(results)} as expected → logs/{SLUG}/ingest-self-test-results.{{json,md}}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
