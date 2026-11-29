"""Purpose: run every check on the run audit of recipes/portfolio-price-fetcher.md and record what happened, including deliberate attempts
to break it. Each check states what it ran, what it saw and what was expected (SNICKERDOODLE's attestation shape). The question each break
test asks is the audit's own: if one thing in the run's outputs is changed, does the audit show the difference, and only that one?
Break tests work on a scratch copy of the repository's inputs; nothing in the repository is modified except the two results files below.
Output: logs/portfolio-price-fetcher/run-audit-self-test-results.json and run-audit-self-test-results.md.
Side effects: writes those two files (not with --no-write). No network, no clock.
Errors: exit 1 if any check does not behave as expected.
Recipe: recipes/portfolio-price-fetcher.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SLUG = "portfolio-price-fetcher"
REPO = Path(__file__).resolve().parents[2]
PY = sys.executable
AUDIT = REPO / "scripts" / "gigo" / f"{SLUG}-run-audit.py"
OUT = REPO / "logs" / SLUG
results: list[dict] = []
TMP: list[str] = []
SETS = ("clean", "defective", "quality-duplicate", "quality-far", "quality-missing", "quality-move")


def record(section: str, ran: str, saw: str, expected: str, ok: bool) -> None:
    for t in TMP:
        saw = saw.replace(t, "<tmp>")                       # temp paths are random; keep the committed results reproducible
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
    for layer in ("ingest", "gigo", "tools"):                  # the audit records whether each step's script exists, so the scratch copy holds them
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


def audit(root: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([PY, str(AUDIT), "--repo", str(root), "--out-dir", str(root / "out"), *extra], capture_output=True, text=True)


def load(root: Path, s: str) -> dict:
    return json.loads((root / "out" / s / "run-audit.json").read_text())


def ids(res: dict, kind: str) -> list[str]:
    return sorted(r["id"] for r in res["rows"] if r["found"] == kind)


def jedit(path: Path, fn) -> None:
    d = json.loads(path.read_text())
    fn(d)
    path.write_text(json.dumps(d, indent=2) + "\n")


def tree_hash(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(x for x in root.rglob("*") if x.is_file() and "out" not in x.relative_to(root).parts[:1]):
        h.update(str(p.relative_to(root)).encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-write", action="store_true", help="do not write the results files")
    a = ap.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix="pf-ra-"))
    TMP.append(str(tmp))
    V = f"data/verified/{SLUG}"
    R = f"data/raw/{SLUG}"

    # ---- 1. baseline: the committed outputs
    r0 = stage(tmp, "base")
    p = audit(r0)
    res = {s: load(r0, s) for s in SETS} if p.returncode == 0 else {}
    record("baseline", "audit all six sets over the committed outputs", f"exit {p.returncode}; compared per set {[res[s]['counts']['compared'] for s in SETS] if res else None}",
           "exit 0; 28 comparisons per set", p.returncode == 0 and all(res[s]["counts"]["compared"] == 28 for s in SETS))
    diff_all = {s: ids(res[s], "differs") for s in SETS} if res else {}
    record("baseline", "which rows differ on the committed outputs", f"{ {s: d for s, d in diff_all.items() if d} }",
           "only step 6 rows: L3 and L6 for clean (step 6 takes step 2's status from the recipe, which still marks it [TODO: DEV]), L3 for quality-duplicate",
           diff_all == {"clean": ["L3", "L6"], "defective": [], "quality-duplicate": ["L3"], "quality-far": [], "quality-missing": [], "quality-move": []})
    record("baseline", "any difference among steps 2 to 5 on the committed outputs", f"{[(s, i) for s, d in diff_all.items() for i in d if not i.startswith('L')]}",
           "none: every difference is in step 6", all(i.startswith("L") for d in diff_all.values() for i in d))
    na_def = ids(res["defective"], "not available") if res else []
    record("baseline", "defective set: rows that cannot be compared", f"{len(na_def)} not available: {na_def}",
           "18: step 3 promoted nothing, so steps 4 to 6 have no output for it, and each says so", len(na_def) == 18 and all(i[0] in "QSL" for i in na_def))
    c = res["clean"]["rows"] if res else []
    s5 = next((r for r in c if r["id"] == "S5"), {})
    record("baseline", "clean set: the portfolio total, 65098.125 held in binary, written by step 5 as 65098.13", f"S5 {s5.get('found')}: {s5.get('left', {}).get('totalCurrentValue')}",
           "agrees: JavaScript's toFixed(2) rounds half away from zero (Python's default would give 65098.12)", s5.get("found") == "agrees" and s5.get("left", {}).get("totalCurrentValue") == "65098.13")

    # ---- 2. the audit's own properties
    before = tree_hash(r0)
    p1 = audit(r0)
    after = tree_hash(r0)
    record("read only", "hash every input file, run the audit, hash again", f"inputs unchanged: {before == after}", "no input file changes", before == after and p1.returncode == 0)
    out1 = {str(f.relative_to(r0 / "out")): f.read_bytes() for f in (r0 / "out").rglob("*") if f.is_file()}
    audit(r0)
    out2 = {str(f.relative_to(r0 / "out")): f.read_bytes() for f in (r0 / "out").rglob("*") if f.is_file()}
    record("idempotent", "run the audit twice and compare every output file", f"{len(out1)} files; identical: {out1 == out2}", "byte-identical", out1 == out2 and len(out1) == 13)
    text = " ".join(v.decode() for k, v in out1.items() if k.endswith(".md"))
    stripped = re.sub(r"does not say pass", "", text)
    stripped = re.sub(r'quoted not judged: result "[^"]*"', "", stripped)             # step 1's own result field, quoted
    record("no verdict", "search the written audits for a verdict word", f"'PASS' count {len(re.findall(r'PASS', stripped))}; 'pass' count outside 'does not say pass': {len(re.findall(r'(?i)pass', stripped))}",
           "none: an audit says what it found, not pass", not re.search(r"(?i)pass", stripped))
    sj = (r0 / "out" / "clean" / "run-audit.json").read_text()
    record("provenance", "the audit records the SHA-256 of every input it read", f"{len(json.loads(sj)['inputs_read'])} inputs listed for the clean set", "15 or more, each a 64-character hash",
           len(json.loads(sj)["inputs_read"]) >= 15 and all(len(v) == 64 for v in json.loads(sj)["inputs_read"].values()))
    src = AUDIT.read_text()
    hits = sorted(set(re.findall(r"\b(socket|urllib|http\.client|requests|ftplib|smtplib|os\.environ|getenv|subprocess|time\.time|datetime)\b", src)))
    record("no network, credentials or clock", "search the audit script's source for network, environment, subprocess and clock access", f"found: {hits or 'none'}",
           "none: it only reads files, so it cannot make a live call or read a key", not hits)
    ras = res["clean"]["surfaced"]["recipe against scripts"] if res else []
    record("recipe against scripts", "read the audit's table of the recipe's six steps against their scripts", f"{[(r['step'], r['script exists'], r['recipe still marks it [TODO: DEV]']) for r in ras]}",
           "six steps; every script exists; the recipe marks steps 2, 4 and 6 [TODO: DEV]",
           len(ras) == 6 and all(r["script exists"] for r in ras) and [r["step"] for r in ras if r["recipe still marks it [TODO: DEV]"]] == [2, 4, 6])
    r1 = stage(tmp, "noscript")
    (r1 / "scripts" / "ingest" / f"{SLUG}-ingest-inputs.py").unlink()
    audit(r1, "--set", "clean")
    r1s = load(r1, "clean")["surfaced"]["recipe against scripts"]
    record("break: a step's script removed", "delete step 2's script in a scratch copy", f"step 2 script exists: {next(r['script exists'] for r in r1s if r['step'] == 2)}",
           "the table shows step 2's script as missing; no comparison row changes", next(r["script exists"] for r in r1s if r["step"] == 2) is False and ids(load(r1, "clean"), "differs") == ["L3", "L6"])
    pn = subprocess.run([PY, str(AUDIT), "--repo", str(r0), "--no-write", "--out-dir", str(r0 / "nowrite")], capture_output=True, text=True)
    record("--no-write", "run with --no-write", f"exit {pn.returncode}; output folder exists: {(r0 / 'nowrite').exists()}", "exit 0, nothing written", pn.returncode == 0 and not (r0 / "nowrite").exists())

    # ---- 3. attempts to break it: change one thing, expect that one difference
    def broken(name: str, ran: str, change, set_: str, expect_diff: list[str], also_na: list[str] | None = None, expect_exit: int = 0, drop: list[str] | None = None) -> None:
        root = stage(tmp, name)
        change(root)
        pr = audit(root, "--set", set_)
        if expect_exit != 0:
            record(f"break: {name}", ran, f"exit {pr.returncode}; {pr.stdout.strip().splitlines()[0][:110] if pr.stdout.strip() else ''}; written: {(root / 'out').exists()}",
                   f"exit {expect_exit} and nothing written", pr.returncode == expect_exit and not (root / "out").exists())
            return
        r = load(root, set_)
        d, n = ids(r, "differs"), ids(r, "not available")
        base_d = [x for x in diff_all.get(set_, [])]
        want = sorted((set(base_d) - set(drop or [])) | set(expect_diff))
        ok = pr.returncode == 0 and d == want and (also_na is None or all(x in n for x in also_na))
        record(f"break: {name}", ran, f"exit {pr.returncode}; differs {d}" + (f"; not available {n}" if also_na else ""),
               f"exit 0; differs {want} (the baseline's {base_d or 'none'}" + (f" less {drop}" if drop else "") + f" plus {expect_diff})" + (f"; {also_na} not available" if also_na else ""), ok)

    def nvda_byte(root: Path) -> None:
        f = root / R / "sample" / "clean" / "NVDA.json"
        f.write_text(f.read_text().replace("504.5625", "504.5626") if "504.5625" in f.read_text() else f.read_text().replace("regularMarketPrice\": ", "regularMarketPrice\": 1"))
    broken("a changed byte in a fixture", "change one digit of clean/NVDA.json", nvda_byte, "clean", ["C2", "I2"])
    broken("a removed fixture", "delete clean/AMD.json", lambda r: (r / R / "sample" / "clean" / "AMD.json").unlink(), "clean", ["C1", "I1", "I2", "L4", "V1"])
    broken("a stray fixture", "add clean/TSLA.json (in no manifest)", lambda r: (r / R / "sample" / "clean" / "TSLA.json").write_text('{"x": 1}\n'), "clean", ["C1", "I1", "V1"])
    broken("a changed ingest hash", "alter the SHA-256 step 2 recorded for one file", lambda r: jedit(r / R / "ingest" / "clean" / "ingested.json", lambda d: d["records"][0].update(sha256="0" * 64)), "clean", ["I2"])
    broken("step 3 counts moved", "raise step 3's promoted_count by one", lambda r: jedit(r / V / "clean" / "validated.json", lambda d: d.update(promoted_count=d["promoted_count"] + 1)), "clean", ["V2", "Q1"])
    broken("a price changed in step 3", "change AMD's effective price in step 3's output", lambda r: jedit(r / V / "clean" / "validated.json", lambda d: next(x for x in d["records"] if x["ticker"] == "AMD").update(effective_price=103.0)), "clean", ["V5", "Q5"])
    broken("step 4 counts moved", "raise step 4's verified_count by one", lambda r: jedit(r / V / "clean" / "quality-checked.json", lambda d: d.update(verified_count=d["verified_count"] + 1)), "clean", ["Q2", "L5"])
    broken("a flag removed in step 4", "delete one PRICE_FELL_BACK flag from step 4's output", lambda r: jedit(r / V / "clean" / "quality-checked.json", lambda d: d["flags"].pop(0)), "clean", ["Q6", "L2", "L5"])
    broken("a total changed in step 5", "change the summary's totalCurrentValue", lambda r: jedit(r / V / "clean" / "portfolio-summary.json", lambda d: d["summary"].update(totalCurrentValue="65098.12")), "clean", ["S5"])
    broken("shares changed in step 5", "change NVDA's shares in the summary", lambda r: jedit(r / V / "clean" / "portfolio-summary.json", lambda d: d["stocks"][0].update(shares=51)), "clean", ["S3", "S4", "S5"])
    broken("a stray holding in step 5", "add a sixth stock to the summary", lambda r: jedit(r / V / "clean" / "portfolio-summary.json", lambda d: d["stocks"].append(dict(d["stocks"][0], ticker="TSLA"))), "clean", ["S1", "S2", "S3", "S5"])
    broken("step 6 log count moved", "change records_seen in step 6's agent log", lambda r: jedit(r / "logs" / f"{SLUG}-2026-11-17.json", lambda d: d.update(records_seen=6)), "clean", ["L1", "L5"])
    broken("a report sentence changed", "change 'verified 5 of 5' to 'verified 4 of 5' in step 6's report",
           lambda r: (r / "reports" / "generated" / f"{SLUG}-2026-11-17.md").write_text((r / "reports" / "generated" / f"{SLUG}-2026-11-17.md").read_text().replace("verified 5 of 5", "verified 4 of 5")), "clean", ["L5"])
    broken("a report removed", "delete step 6's report", lambda r: (r / "reports" / "generated" / f"{SLUG}-2026-11-17.md").unlink(), "clean", ["L4"], ["L5", "L6"], drop=["L6"])
    broken("a path named in the log is gone", "delete one fixture a step 6 log names as a source", lambda r: (r / R / "sample" / "clean" / "MSFT.json").unlink(), "clean", ["C1", "I1", "I2", "V1", "L4"])
    broken("step 3's output removed", "delete step 3's validated.json for the clean set", lambda r: (r / V / "clean" / "validated.json").unlink(), "clean", ["L4"], ["V1", "V2", "V3", "V4", "V5", "Q1", "Q5"])
    broken("step 2's output removed", "delete step 2's ingested.json for the clean set", lambda r: (r / R / "ingest" / "clean" / "ingested.json").unlink(), "clean", [], ["I1", "I2", "I3", "V3", "V4", "V5", "Q4"], drop=["L3", "L6"])
    broken("a duplicate's rejects removed", "empty step 4's rejects for the quality-duplicate set", lambda r: jedit(r / V / "quality-duplicate" / "quality-checked.json", lambda d: d.update(rejects=[])), "quality-duplicate", ["Q2", "L2", "L5"])
    # conformance failures stop the run and write nothing
    broken("broken JSON in step 3", "truncate step 3's validated.json", lambda r: (r / V / "clean" / "validated.json").write_text('{"recipe": "portfolio-pr'), "clean", [], expect_exit=1)
    broken("no run envelope", "delete the run envelope", lambda r: (r / R / "run-envelope.json").unlink(), "clean", [], expect_exit=1)
    broken("workflow missing", "delete the workflow the recipe declares", lambda r: next((r / "data").rglob("Portfolio Price Fetcher.json")).unlink(), "clean", [], expect_exit=1)
    pu = subprocess.run([PY, str(AUDIT), "--repo", str(r0), "--set", "no-such-set"], capture_output=True, text=True)
    record("break: a set that does not exist", "audit --set no-such-set", f"exit {pu.returncode}", "exit 2", pu.returncode == 2)

    # ---- 4. the committed audits are what the audit writes now
    com = REPO / V / "clean" / "run-audit.json"
    if com.exists():
        same = all((REPO / V / s / f).read_bytes() == (r0 / "out" / s / f).read_bytes() for s in SETS for f in ("run-audit.md", "run-audit.json")) \
            and (REPO / V / "run-audit-summary.md").read_bytes() == (r0 / "out" / "run-audit-summary.md").read_bytes()
        record("committed outputs", "compare the committed run audits with a fresh run", f"identical: {same}", "byte-identical for all 13 files", same)
    else:
        record("committed outputs", "compare the committed run audits with a fresh run", "no committed run audits yet", "not run until the audits are written", True)

    ok_all = all(r["as_expected"] for r in results)
    n_ok = sum(r["as_expected"] for r in results)
    if not a.no_write:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "run-audit-self-test-results.json").write_text(json.dumps({"recipe": SLUG, "checks": results, "as_expected": n_ok, "total": len(results)}, indent=2) + "\n")
        md = [f"# Run audit self-test results: {SLUG}", "", f"**{n_ok} of {len(results)} checks behaved as expected.** Each row: what was run, what was seen, what was expected. "
              "The break tests change one thing in a scratch copy of the run's outputs and expect the audit to show that difference and no other.", "",
              "| Section | Ran | Saw | Expected | As expected |", "|---|---|---|---|---|"]
        for r in results:
            md.append("| " + " | ".join(x.replace("|", "\\|").replace("\n", " ") for x in (r["section"], r["ran"], r["saw"], r["expected"])) + f" | {'yes' if r['as_expected'] else 'NO'} |")
        md += ["", "## Did not test", "",
               "- Any live call, any approval record or any real price: every price in the fixtures is invented.",
               "- Whether the manifests list the right fixtures, or whether the quality lines suit a real portfolio.",
               "- Sets or outputs added after this was written: the baseline rows state today's expected differences and will need updating when steps 5 and 6 are run on more sets.",
               "- Windows paths and Python older than 3.9."]
        (OUT / "run-audit-self-test-results.md").write_text("\n".join(md) + "\n")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{n_ok} of {len(results)} checks behaved as expected")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
