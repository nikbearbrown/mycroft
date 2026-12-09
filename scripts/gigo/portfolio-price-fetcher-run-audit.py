"""Purpose: an audit of a whole sample run of recipes/portfolio-price-fetcher.md. Each step already writes an audit of itself; this one
reads what all six steps left behind for a fixture set and does what SNICKERDOODLE.md says an audit does: counts, compares and surfaces,
across the steps, for a person to read. It does not say pass. It says what it found.
Input (read only): the recipe, the workflow it declares, the run envelope, the frozen fixture corpus and its two manifests (data/raw/),
       step 2's ingested.json and source-check.json, step 3's validated.json, step 4's quality-checked.json, step 5's
       portfolio-summary.json, and, where they exist, step 1's record, step 5's log and step 6's agent log and report.
Output: data/verified/portfolio-price-fetcher/<set>/run-audit.md and run-audit.json beside the data they inspect, and, for --set all,
        data/verified/portfolio-price-fetcher/run-audit-summary.md.
What it compares (every row names the two things it compares and shows both values; a row is "agrees", "differs" or "not available"):
        - the corpus against its frozen manifest, file by file and by SHA-256;
        - step 2 against the corpus (every file is either ingested or rejected, hashes unchanged);
        - step 3 against steps 2 and the corpus (counts, rejects, the effective price recomputed from the ingested body with the
          workflow's own rule: regularMarketPrice unless it is null, absent or 0, then previousClose);
        - step 4 against step 3 (records in, verified plus rejected, coverage against the declared portfolio and against step 2's
          naming ledger, prices carried through, previous-close fallbacks counted again);
        - step 5 against step 4 and the workflow (tickers, prices, shares, buy prices, every product and total recomputed, with
          JavaScript's toFixed(2) rounding, which the recipe's porting notes describe);
        - step 6 against steps 3 to 5 (counts in the log and in the report's own sentences, every named path, steps completed
          against the outputs that exist now, gate decisions recorded).
        Then it surfaces, without judging: rejects with their reasons, duplicates, coverage gaps, flags, and what it did not look at.
Side effects: writes the files above. No network, no clock, no credentials; it never modifies an input (every input's SHA-256 is recorded).
Idempotent: Yes; byte-identical output for the same inputs.
Errors: exit 1 if an input that exists does not parse, or the recipe, the workflow or the run envelope cannot be read (a conformance
        failure: nothing is written). exit 2 for a bad option or an unknown set. A difference between two steps is a finding, never an
        exit code: the audit is for human judgment, and whether a difference matters is for a person to decide.
Recipe: recipes/portfolio-price-fetcher.md
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

SLUG = "portfolio-price-fetcher"
REPO = Path(__file__).resolve().parents[2]
ALL_SETS = ("clean", "defective", "quality-duplicate", "quality-far", "quality-missing", "quality-move")
AGREES, DIFFERS, NA = "agrees", "differs", "not available"
STALE_STEP2 = "step 2 (ingest) has no script yet"


class Conformance(Exception):
    """An input exists but cannot be read as what it claims to be: the run stops, nothing is written."""


class Audit:
    def __init__(self, repo: Path, raw_dir: Path, verified_dir: Path, log_dir: Path, report_dir: Path, workflow: Path):
        self.repo, self.raw, self.ver, self.logs, self.reports, self.workflow = repo, raw_dir, verified_dir, log_dir, report_dir, workflow
        self.inputs: dict[str, str] = {}

    # ---- reading (every read is recorded with its SHA-256; nothing is ever written back)
    def rel(self, p: Path) -> str:
        try:
            return p.resolve().relative_to(self.repo.resolve()).as_posix()
        except ValueError:
            return p.as_posix()

    def sha(self, p: Path) -> str:
        return hashlib.sha256(p.read_bytes()).hexdigest()

    def read(self, p: Path) -> bytes | None:
        if not p.exists():
            return None
        b = p.read_bytes()
        self.inputs[self.rel(p)] = hashlib.sha256(b).hexdigest()
        return b

    def load(self, p: Path) -> Any | None:
        b = self.read(p)
        if b is None:
            return None
        try:
            return json.loads(b)
        except ValueError as e:
            raise Conformance(f"{self.rel(p)} is not valid JSON ({e})")

    def text(self, p: Path) -> str | None:
        b = self.read(p)
        return None if b is None else b.decode("utf-8")


def to_fixed(x: float, places: int = 2) -> str:
    """JavaScript's Number.prototype.toFixed: the exact binary value, rounded half away from zero (the recipe's porting notes)."""
    q = Decimal(1).scaleb(-places)
    return str(Decimal(float(x)).quantize(q, rounding=ROUND_HALF_UP))


def js_truthy_price(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and v != 0


def effective_price(meta: dict[str, Any]) -> tuple[float, str]:
    """regularMarketPrice || previousClose, with JavaScript's truthiness (null, absent, 0 and NaN fall back)."""
    rmp, prev = meta.get("regularMarketPrice"), meta.get("previousClose")
    return (rmp, "regularMarketPrice") if js_truthy_price(rmp) else (prev, "previousClose")


def workflow_portfolio(wf: dict[str, Any]) -> list[tuple[str, float, float]]:
    code = next(n["parameters"]["jsCode"] for n in wf["nodes"] if n["name"] == "Define Portfolio")
    return [(t, float(s), float(b)) for t, s, b in re.findall(r"ticker:\s*'([^']+)',\s*shares:\s*([\d.]+),\s*buyPrice:\s*([\d.]+)", code)]


def recipe_steps(recipe: str) -> list[dict[str, Any]]:
    """The recipe's Steps section: each step's name, the script it names and whether the recipe still marks it [TODO: DEV]."""
    sec = re.search(r"\n## Steps\n(.*?)\n## Output Contract", recipe, re.S)
    out = []
    for m in re.finditer(r"^(\d+)\. Step name: (.+?)\. Labor:[^\n]*\n\s+Script called: `([^`]+)`([^\n]*)", sec.group(1) if sec else "", re.M):
        out.append({"step": int(m.group(1)), "name": m.group(2), "script": m.group(3), "todo_dev_in_recipe": "[TODO: DEV]" in m.group(4)})
    return out


def row(rid: str, stage: str, what: str, left: Any, right: Any, found: str, note: str = "") -> dict[str, Any]:
    return {"id": rid, "stage": stage, "compares": what, "left": left, "right": right, "found": found, "note": note}


def compare(rid: str, stage: str, what: str, left: Any, right: Any, note: str = "") -> dict[str, Any]:
    return row(rid, stage, what, left, right, AGREES if left == right else DIFFERS, note)


def subset(rid: str, stage: str, what: str, small: list[str], big: list[str], note: str = "") -> dict[str, Any]:
    return row(rid, stage, what, small, big, AGREES if set(small) <= set(big) else DIFFERS, note)


def unavailable(rid: str, stage: str, what: str, why: str) -> dict[str, Any]:
    return row(rid, stage, what, None, None, NA, why)


def short_hash(h: str) -> str:
    return h[:12]


# ---------------------------------------------------------------------------------------------------- one fixture set
def audit_set(a: Audit, s: str, portfolio: list[tuple[str, float, float]], recipe: str) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    surfaced: dict[str, Any] = {}
    port_tickers = [t for t, _, _ in portfolio]
    rsteps = recipe_steps(recipe)
    todo_marked = [r["step"] for r in rsteps if r["todo_dev_in_recipe"]]
    surfaced["recipe against scripts"] = [{"step": r["step"], "name": r["name"], "script": r["script"], "script exists": (a.repo / r["script"]).exists(),
                                           "recipe still marks it [TODO: DEV]": r["todo_dev_in_recipe"]} for r in rsteps]

    # --- the corpus and its frozen manifest
    corpus_dir = a.raw / "sample" / s
    corpus = sorted(p.name for p in corpus_dir.iterdir() if p.is_file()) if corpus_dir.is_dir() else []
    actual = {n: a.sha(corpus_dir / n) for n in corpus}
    for n in corpus:
        a.read(corpus_dir / n)
    frozen: dict[str, str] = {}
    manifest_used = None
    for mname in ("manifest.json", "quality-manifest.json"):
        m = a.load(a.raw / "sample" / mname)
        if m and any(k.startswith(f"{s}/") for k in m.get("files", {})):
            manifest_used = mname
            frozen = {k.split("/", 1)[1]: v["sha256"] for k, v in m["files"].items() if k.startswith(f"{s}/")}
    if not corpus_dir.is_dir():
        raise Conformance(f"no fixture set named {s} under {a.rel(a.raw / 'sample')}")
    rows.append(compare("C1", "corpus", "files in the folder against the files its manifest freezes", corpus, sorted(frozen),
                        f"manifest: {manifest_used or 'none names this set'}"))
    changed = sorted(n for n in corpus if n in frozen and actual[n] != frozen[n])
    rows.append(row("C2", "corpus", "each file's SHA-256 against the frozen one", {"files": len(corpus), "changed": changed}, {"files": len(corpus), "changed": []},
                    AGREES if not changed else DIFFERS, "files in the folder and in the manifest only" if frozen else "no manifest names this set"))

    # --- step 2
    ing = a.load(a.raw / "ingest" / s / "ingested.json")
    if ing is None:
        for rid, what in (("I1", "corpus files against ingested + rejected"), ("I2", "ingested hashes against the files"), ("I3", "step 2's reference to step 1")):
            rows.append(unavailable(rid, "step 2", what, f"no {a.rel(a.raw / 'ingest' / s / 'ingested.json')}"))
        ing_files, ing_rej_files = [], []
    else:
        ing_files = sorted(r["file"].split("/", 1)[-1] for r in ing["records"])
        ing_rej_files = sorted(r["file"].split("/", 1)[-1] for r in ing["rejects"])
        rows.append(compare("I1", "step 2", "corpus files against ingested + rejected", corpus, sorted(ing_files + ing_rej_files),
                            f"ingested {len(ing_files)}, rejected {len(ing_rej_files)}, corpus {len(corpus)}"))
        bad = sorted(r["file"].split("/", 1)[-1] for r in ing["records"] if actual.get(r["file"].split("/", 1)[-1]) != r["sha256"])
        rows.append(row("I2", "step 2", "ingested hashes against the files now on disk", {"ingested": len(ing_files), "hash differs": bad},
                        {"ingested": len(ing_files), "hash differs": []}, AGREES if not bad else DIFFERS))
        f1 = ing.get("follows_step_1") or {}
        ok1 = bool(f1.get("found")) and bool(f1.get("file")) and (a.repo / f1["file"]).exists()
        rows.append(row("I3", "step 2", "step 2's reference to step 1's record: the file named exists", f1.get("file"), "exists" if ok1 else "not found", AGREES if ok1 else DIFFERS,
                        f"what step 1's own record says, quoted not judged: result \"{f1.get('result')}\"; approval state: {f1.get('approval_state')}"))
        led = ing.get("naming_ledger", {})
        surfaced["step 2 naming ledger"] = {"holdings declared": led.get("holdings_declared"), "holdings with no file named for them": led.get("holdings_with_no_named_file"),
                                            "files named for no declared holding": led.get("files_named_for_no_holding")}
        surfaced["step 2 rejects"] = [{"file": r["file"], "reason": r["reason"]} for r in ing["rejects"]]

    # --- step 3
    val = a.load(a.ver / s / "validated.json")
    if val is None:
        for rid, what in (("V1", "records seen against the corpus"), ("V2", "promoted + rejected against records seen"), ("V3", "step 2's count against step 3's"),
                          ("V4", "what step 2 rejected against what step 3 rejected"), ("V5", "effective price recomputed from the ingested body")):
            rows.append(unavailable(rid, "step 3", what, f"no {a.rel(a.ver / s / 'validated.json')}"))
        promoted: list[dict[str, Any]] = []
        val_rej_files: list[str] = []
    else:
        promoted = val["records"]
        val_rej_files = sorted(r["file"] for r in val["rejects"])
        rows.append(compare("V1", "step 3", "records step 3 saw against the files in the corpus", val["record_count"], len(corpus)))
        rows.append(compare("V2", "step 3", "promoted + rejected against records seen", val["promoted_count"] + val["rejected_count"], val["record_count"],
                            f"promoted {val['promoted_count']}, rejected {val['rejected_count']}"))
        if ing is None:
            rows.append(unavailable("V3", "step 3", "step 2's ingested + rejected against step 3's records seen", "step 2 output not available"))
            rows.append(unavailable("V4", "step 3", "what step 2 rejected against what step 3 rejected", "step 2 output not available"))
        else:
            rows.append(compare("V3", "step 3", "step 2's ingested + rejected against step 3's records seen", len(ing_files) + len(ing_rej_files), val["record_count"]))
            rows.append(subset("V4", "step 3", "every file step 2 rejected is also rejected by step 3", ing_rej_files, val_rej_files,
                               "step 3 judges more than step 2 does, so it may reject more"))
        if ing is None:
            rows.append(unavailable("V5", "step 3", "effective price recomputed from the ingested body", "step 2 output not available"))
        else:
            bodies = {r["file"].split("/", 1)[-1]: r["body"] for r in ing["records"]}
            diffs = []
            for r in promoted:
                body = bodies.get(r["file"])
                if body is None:
                    diffs.append({"file": r["file"], "recomputed": "no ingested body"})
                    continue
                meta = body["chart"]["result"][0]["meta"]
                price, src = effective_price(meta)
                if price != r["effective_price"] or src != r["price_source"]:
                    diffs.append({"file": r["file"], "step 3": [r["effective_price"], r["price_source"]], "recomputed": [price, src]})
            rows.append(row("V5", "step 3", "effective price and its source, recomputed from step 2's ingested body", {"records": len(promoted), "differ": diffs},
                            {"records": len(promoted), "differ": []}, AGREES if not diffs else DIFFERS, "regularMarketPrice unless null, absent or 0, then previousClose"))
        surfaced["step 3 rejects"] = [{"file": r["file"], "reason": r["reason"]} for r in val["rejects"]]

    # --- step 4
    qc = a.load(a.ver / s / "quality-checked.json")
    if qc is None:
        why = ("step 3 promoted nothing, so there was nothing for step 4 to check" if val is not None and val["promoted_count"] == 0
               else f"no {a.rel(a.ver / s / 'quality-checked.json')}")
        for rid, what in (("Q1", "records step 4 saw against step 3's promoted"), ("Q2", "verified + rejected against records seen"),
                          ("Q3", "coverage against the declared portfolio"), ("Q4", "step 2's naming ledger against step 4's missing holdings"),
                          ("Q5", "prices carried from step 3 into step 4"), ("Q6", "previous-close fallbacks counted again")):
            rows.append(unavailable(rid, "step 4", what, why))
    else:
        ver = qc["verified_records"]
        rows.append(compare("Q1", "step 4", "records step 4 saw against step 3's promoted", qc["record_count"], val["promoted_count"], "step 3's promoted_count")
                    if val is not None else unavailable("Q1", "step 4", "records step 4 saw against step 3's promoted", "step 3 output not available"))
        rows.append(compare("Q2", "step 4", "verified + rejected against records seen", qc["verified_count"] + len(qc["rejects"]), qc["record_count"],
                            f"verified {qc['verified_count']}, rejected {len(qc['rejects'])}, duplicate groups {len(qc['duplicates'])}"))
        cov = qc["coverage"]
        present_missing = sorted(cov["present"] + cov["missing"])
        rows.append(row("Q3", "step 4", "coverage: present + missing against the tickers the workflow declares", present_missing, sorted(port_tickers),
                        AGREES if present_missing == sorted(port_tickers) and sorted(cov["expected"]) == sorted(port_tickers) else DIFFERS,
                        f"step 4's own 'expected' list: {cov['expected']}"))
        if ing is None:
            rows.append(unavailable("Q4", "step 4", "step 2's naming ledger against step 4's missing holdings", "step 2 output not available"))
        else:
            rows.append(subset("Q4", "step 4", "every holding step 2 saw no file for is also missing in step 4", ing["naming_ledger"]["holdings_with_no_named_file"], cov["missing"],
                               "step 4 may list more, for example a holding whose only files were rejected as conflicting duplicates"))
        if val is None:
            rows.append(unavailable("Q5", "step 4", "prices carried from step 3 into step 4", "step 3 output not available"))
        else:
            p3 = {r["ticker"]: r["effective_price"] for r in promoted}
            moved = [{"ticker": v["ticker"], "step 3": p3.get(v["ticker"]), "step 4": v["effective_price"]} for v in ver if p3.get(v["ticker"]) != v["effective_price"]]
            rows.append(row("Q5", "step 4", "each verified price against the price step 3 promoted for that ticker", {"verified": len(ver), "differ": moved},
                            {"verified": len(ver), "differ": []}, AGREES if not moved else DIFFERS))
        fell = sum(1 for v in ver if v["price_source"] == "previousClose")
        flagged = sum(1 for f in qc["flags"] if f["code"] == "PRICE_FELL_BACK")
        rows.append(compare("Q6", "step 4", "PRICE_FELL_BACK flags against verified records priced from previousClose", flagged, fell))
        by_code: dict[str, int] = {}
        for f in qc["flags"]:
            by_code[f["code"]] = by_code.get(f["code"], 0) + 1
        surfaced["step 4 flags"] = {"by code": by_code, "all": qc["flags"]}
        surfaced["step 4 duplicates"] = qc["duplicates"]
        surfaced["step 4 rejects"] = qc["rejects"]
        surfaced["step 4 coverage"] = {"expected": cov["expected"], "present": cov["present"], "missing": cov["missing"]}

    # --- step 5
    summ = a.load(a.ver / s / "portfolio-summary.json")
    if summ is None:
        for rid, what in (("S1", "tickers"), ("S2", "prices"), ("S3", "shares and buy prices against the workflow"), ("S4", "each holding's products recomputed"),
                          ("S5", "totals recomputed"), ("S6", "step 5's log names this set's files")):
            rows.append(unavailable(rid, "step 5", f"{what}", f"no {a.rel(a.ver / s / 'portfolio-summary.json')} (step 5 reads only a set step 3 promoted in full; its committed outputs cover clean)"))
    else:
        stocks, sm = summ["stocks"], summ["summary"]
        src_t = [v["ticker"] for v in qc["verified_records"]] if qc else [r["ticker"] for r in promoted]
        rows.append(compare("S1", "step 5", "tickers in the summary against the verified tickers", [x["ticker"] for x in stocks], src_t,
                            "from step 4" if qc else "from step 3 (no step 4 output)"))
        pr = {v["ticker"]: v["effective_price"] for v in qc["verified_records"]} if qc else {r["ticker"]: r["effective_price"] for r in promoted}
        moved = [{"ticker": x["ticker"], "summary": x["currentPrice"], "earlier step": pr.get(x["ticker"])} for x in stocks if pr.get(x["ticker"]) != x["currentPrice"]]
        rows.append(row("S2", "step 5", "each currentPrice against the price carried from the earlier step", {"stocks": len(stocks), "differ": moved},
                        {"stocks": len(stocks), "differ": []}, AGREES if not moved else DIFFERS))
        pf = {t: (sh, b) for t, sh, b in portfolio}
        off = [{"ticker": x["ticker"], "summary": [x["shares"], x["buyPrice"]], "workflow": list(pf.get(x["ticker"], (None, None)))} for x in stocks if pf.get(x["ticker"]) != (x["shares"], x["buyPrice"])]
        rows.append(row("S3", "step 5", "shares and buy price of each holding against the workflow's Define Portfolio node", {"stocks": len(stocks), "differ": off},
                        {"stocks": len(stocks), "differ": []}, AGREES if not off else DIFFERS))
        bad4: list[dict[str, Any]] = []
        tcv = tcb = 0.0
        for x in stocks:
            cv, cb = x["shares"] * x["currentPrice"], x["shares"] * x["buyPrice"]
            gl = cv - cb
            exp = {"currentValue": cv, "costBasis": cb, "gainLoss": gl, "gainLossPct": to_fixed(gl / cb * 100)}
            got = {k: x[k] for k in exp}
            if exp != got:
                bad4.append({"ticker": x["ticker"], "recomputed": exp, "summary": got})
            tcv += cv
            tcb += cb
        rows.append(row("S4", "step 5", "each holding's currentValue, costBasis, gainLoss and gainLossPct recomputed from its shares and prices", {"stocks": len(stocks), "differ": bad4},
                        {"stocks": len(stocks), "differ": []}, AGREES if not bad4 else DIFFERS, "gainLossPct as toFixed(2) of gain / cost x 100"))
        tg = tcv - tcb
        exp5 = {"totalStocks": len(stocks), "totalCurrentValue": to_fixed(tcv), "totalCostBasis": to_fixed(tcb), "totalGainLoss": to_fixed(tg), "totalReturn": to_fixed(tg / tcb * 100)}
        got5 = {k: sm[k] for k in exp5}
        rows.append(row("S5", "step 5", "the summary's totals recomputed from the holdings (toFixed(2), exact binary value, half away from zero)", got5, exp5, AGREES if got5 == exp5 else DIFFERS))
        log5 = next(iter(sorted(a.logs.glob(f"{SLUG}-run-approved-tools-*.json"))), None)
        l5 = a.load(log5) if log5 else None
        if l5 is None:
            rows.append(unavailable("S6", "step 5", "step 5's log names this set's files", "no step 5 log"))
        else:
            want = f"data/verified/{SLUG}/{s}/"
            rows.append(row("S6", "step 5", "step 5's log names this set's validated.json and portfolio-summary.json", [l5.get("input_path"), l5.get("output_path")],
                            [want + "validated.json", want + "portfolio-summary.json"],
                            AGREES if [l5.get("input_path"), l5.get("output_path")] == [want + "validated.json", want + "portfolio-summary.json"] else DIFFERS, a.rel(log5)))
        surfaced["step 5 summary"] = sm

    # --- step 6
    def step6_files() -> tuple[Path | None, Path | None]:
        pat = re.compile(rf"^{SLUG}-(\d{{4}}-\d{{2}}-\d{{2}})" + ("" if s == "clean" else f"-{s}") + r"\.json$")
        found = sorted((m.group(1), p) for p in a.logs.glob(f"{SLUG}-*.json") if (m := pat.match(p.name)))
        if not found:
            return None, None
        date, lp = found[-1]
        rp = a.reports / (lp.stem + ".md")
        return lp, rp
    lp, rp = step6_files()
    log6 = a.load(lp) if lp else None
    rep = a.text(rp) if rp else None
    if log6 is None:
        for rid, what in (("L1", "records seen"), ("L2", "rejects, duplicates and flags"), ("L3", "steps completed against the outputs that exist"), ("L4", "every path the log names"),
                          ("L5", "the report's counting sentence"), ("L6", "the report's step 2 sentence")):
            rows.append(unavailable(rid, "step 6", what, f"no step 6 agent log for the {s} set"))
        surfaced["step 6"] = "no agent log or report was committed for this set"
    else:
        ref = qc["record_count"] if qc else (val["record_count"] if val else None)
        rows.append(compare("L1", "step 6", "the log's records_seen against records the last step saw", log6["records_seen"], ref, "step 4's record_count" if qc else "step 3's record_count")
                    if ref is not None else unavailable("L1", "step 6", "the log's records_seen against records the last step saw", "neither step 3 nor step 4 output is available"))
        if qc is None:
            rows.append(unavailable("L2", "step 6", "rejects, duplicates and flags against step 4", "step 4 output not available"))
        else:
            got = {"rejects": len(log6["rejects"]), "duplicates": len(log6["duplicates"]), "flags": len(log6["flags"])}
            exp = {"rejects": len(qc["rejects"]), "duplicates": len(qc["duplicates"]), "flags": len(qc["flags"])}
            rows.append(compare("L2", "step 6", "the log's counts of rejects, duplicates and flags against step 4's lists", got, exp))
        exists2 = ing is not None
        done = set(log6["steps_completed"])
        have = {n for n, ok in ((1, bool(ing and ing.get("follows_step_1", {}).get("found"))), (2, exists2), (3, val is not None), (4, qc is not None), (5, summ is not None)) if ok}
        have.add(6)
        rows.append(row("L3", "step 6", "steps the log says were completed against the steps that have outputs now (steps 1 to 5 by their output files)",
                        sorted(done), sorted(have | ({1} if 1 in done else set())), AGREES if done == (have | ({1} if 1 in done else set())) else DIFFERS,
                        f"the log lists fewer steps than have outputs; the recipe still marks step(s) {todo_marked} [TODO: DEV] (see recipe against scripts below)" if todo_marked else "the log lists fewer steps than have outputs now"))
        missing_paths = sorted({p for key in ("source_files", "raw_output_paths", "verified_output_paths") for p in log6[key] if not (a.repo / p).exists()} |
                               ({log6["report_path"]} if not (a.repo / log6["report_path"]).exists() else set()))
        npaths = sum(len(log6[k]) for k in ("source_files", "raw_output_paths", "verified_output_paths")) + 1
        rows.append(row("L4", "step 6", "every path the log names exists", {"named": npaths, "missing": missing_paths}, {"named": npaths, "missing": []},
                        AGREES if not missing_paths else DIFFERS))
        if rep is None:
            rows.append(unavailable("L5", "step 6", "the report's counting sentence against the log and step 4", f"no {a.rel(rp)}"))
            rows.append(unavailable("L6", "step 6", "the report's step 2 sentence", f"no {a.rel(rp)}"))
        else:
            m = re.search(r"read (\d+) price response\(s\), verified (\d+) of (\d+) holdings and raised (\d+) flag\(s\) and (\d+) reject\(s\)", rep)
            if not m or qc is None:
                rows.append(unavailable("L5", "step 6", "the report's counting sentence against the log and step 4", "the sentence or step 4's output was not found"))
            else:
                got = {"read": int(m[1]), "verified": int(m[2]), "of": int(m[3]), "flags": int(m[4]), "rejects": int(m[5])}
                exp = {"read": log6["records_seen"], "verified": qc["verified_count"], "of": len(qc["coverage"]["expected"]), "flags": len(qc["flags"]), "rejects": len(qc["rejects"])}
                rows.append(compare("L5", "step 6", "the report's counting sentence against the log and step 4", got, exp, "read in the report's run summary"))
            stale = STALE_STEP2 in rep
            rows.append(row("L6", "step 6", "the report says step 2 has no script; whether step 2 has an output for this set", "report says step 2 has no script yet" if stale else "report does not say so",
                            "step 2 output exists" if ing is not None else "no step 2 output", DIFFERS if (stale and ing is not None) else AGREES,
                            ("the report says it, and the recipe still marks step 2 [TODO: DEV]" if 2 in todo_marked else "the report says it, though the recipe no longer marks step 2 [TODO: DEV]") if stale else ""))
        surfaced["step 6"] = {"agent log": a.rel(lp), "report": a.rel(rp) if rp else None, "gate_decisions recorded in the log": len(log6.get("gate_decisions", [])),
                              "todo_items in the log": len(log6.get("todo_items", [])), "stop_conditions listed": len(log6.get("stop_conditions", []))}
    gates = sorted(p.name for p in (a.repo / "logs" / "gate-decisions").glob(f"{SLUG}-*") if p.is_file()) if (a.repo / "logs" / "gate-decisions").is_dir() else []
    surfaced["gate decisions on file for this recipe"] = gates

    n = {AGREES: 0, DIFFERS: 0, NA: 0}
    for r in rows:
        n[r["found"]] += 1
    return {"recipe": SLUG, "set": s, "rows": rows, "counts": {"compared": len(rows), "agree": n[AGREES], "differ": n[DIFFERS], "not available": n[NA]}, "surfaced": surfaced}


# ---------------------------------------------------------------------------------------------------- writing
def md_val(v: Any) -> str:
    if v is None:
        return "—"
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    s = s.replace("|", "\\|").replace("\n", " ")
    return s if len(s) <= 150 else s[:147] + "..."


def to_markdown(res: dict[str, Any], inputs: dict[str, str]) -> str:
    s, c = res["set"], res["counts"]
    out = [f"# Run audit: Portfolio Price Fetcher, set `{s}`", "",
           "Written by `scripts/gigo/portfolio-price-fetcher-run-audit.py` for a person to read. It compares what the six steps left behind; it does not say pass. "
           "Whether a difference matters, and whether the numbers a step uses are adequate, is for a person to judge.", "",
           f"**{c['compared']} comparisons: {c['agree']} agree, {c['differ']} differ, {c['not available']} not available.**", ""]
    diff = [r for r in res["rows"] if r["found"] == DIFFERS]
    out += ["## Where two steps differ", ""]
    out += ([f"- **{r['id']}** ({r['stage']}): {r['compares']}. Left: {md_val(r['left'])}. Right: {md_val(r['right'])}." + (f" {r['note'][0].upper() + r['note'][1:]}." if r["note"] else "") for r in diff]
            if diff else ["Nothing differs among the comparisons that could be made."]) + [""]
    out += ["## Every comparison", "", "| # | Stage | Compares | Left | Right | Found | Note |", "|---|---|---|---|---|---|---|"]
    for r in res["rows"]:
        out.append(f"| {r['id']} | {r['stage']} | {md_val(r['compares'])} | {md_val(r['left'])} | {md_val(r['right'])} | {r['found']} | {md_val(r['note'])} |")
    out += ["", "## What the steps surfaced", ""]
    full = lambda v: v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)          # surfaced items are shown whole, never cut short
    for k, v in res["surfaced"].items():
        out.append(f"### {k}")
        out.append("")
        if isinstance(v, list):
            out += ([f"- {full(x)}" for x in v] or ["none"])
        elif isinstance(v, dict):
            for kk, vv in v.items():
                if isinstance(vv, list) and vv and isinstance(vv[0], dict):
                    out.append(f"- {kk}:")
                    out += [f"  - {full(x)}" for x in vv]
                else:
                    out.append(f"- {kk}: {full(vv)}")
        else:
            out.append(str(v))
        out.append("")
    out += ["## Not looked at", "",
            "- Whether the three quality lines (a 15% day move; 3 times and one third of the buy price) suit a real portfolio.",
            "- Anything about live data: every price here is invented, and no live call, approval record or credential is involved.",
            "- Whether the manifests list the right fixtures, and whether any gate has been cleared by a person (see the gate decisions above).", "",
            "## Inputs read (SHA-256, first 12 characters)", ""]
    out += [f"- `{k}` {short_hash(h)}" for k, h in sorted(inputs.items())]
    return "\n".join(out) + "\n"


def summary_markdown(results: list[dict[str, Any]]) -> str:
    out = ["# Run audit summary: Portfolio Price Fetcher", "",
           "One line per fixture set, from the run audits beside each set's data. Counts only; the audits say what differs and why. This does not say pass.", "",
           "| Set | Comparisons | Agree | Differ | Not available | Differing rows |", "|---|---:|---:|---:|---:|---|"]
    for r in results:
        c = r["counts"]
        ids = ", ".join(x["id"] for x in r["rows"] if x["found"] == DIFFERS) or "none"
        out.append(f"| {r['set']} | {c['compared']} | {c['agree']} | {c['differ']} | {c['not available']} | {ids} |")
    return "\n".join(out) + "\n"


def dump(obj: Any) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--set", default="all", help="a fixture set (clean, defective, quality-duplicate, quality-far, quality-missing, quality-move) or all")
    ap.add_argument("--repo", default=str(REPO), help="repository root (tests point this at a scratch copy)")
    ap.add_argument("--raw-dir", help="default: <repo>/data/raw/portfolio-price-fetcher")
    ap.add_argument("--verified-dir", help="default: <repo>/data/verified/portfolio-price-fetcher")
    ap.add_argument("--log-dir", help="default: <repo>/logs")
    ap.add_argument("--report-dir", help="default: <repo>/reports/generated")
    ap.add_argument("--out-dir", help="write the audits under <out-dir>/<set>/ instead of beside the verified data")
    ap.add_argument("--workflow", help="override the declared workflow (tests only)")
    ap.add_argument("--no-write", action="store_true", help="print the counts and write nothing")
    ap.add_argument("--sample", action="store_true", help="sample mode, as the recipe's step table lists it; this audit only ever reads local files")
    args = ap.parse_args()
    repo = Path(args.repo)
    sets = ALL_SETS if args.set == "all" else (args.set,)
    if args.set != "all" and args.set not in ALL_SETS:
        print(f"run audit stop: unknown set {args.set!r}; the sets are {', '.join(ALL_SETS)} or all")
        return 2
    try:
        recipe = (repo / "recipes" / f"{SLUG}.md").read_text()
        wf_rel = re.search(r"^\| Original workflow JSON \| JSON \| `([^`]+)` \|", recipe, re.M).group(1)
        a = Audit(repo, Path(args.raw_dir or repo / "data" / "raw" / SLUG), Path(args.verified_dir or repo / "data" / "verified" / SLUG),
                  Path(args.log_dir or repo / "logs"), Path(args.report_dir or repo / "reports" / "generated"), Path(args.workflow or repo / wf_rel))
        a.read(repo / "recipes" / f"{SLUG}.md")
        wf = a.load(a.workflow)
        if wf is None:
            raise Conformance(f"the workflow the recipe declares is not at {a.rel(a.workflow)}")
        env = a.load(a.raw / "run-envelope.json")
        if env is None:
            raise Conformance(f"no run envelope at {a.rel(a.raw / 'run-envelope.json')}")
        portfolio = workflow_portfolio(wf)
        results, per_inputs = [], []
        base_inputs = dict(a.inputs)                       # the recipe, the workflow and the envelope are read for every set
        for s in sets:
            a.inputs = dict(base_inputs)
            res = audit_set(a, s, portfolio, recipe)
            res["inputs_read"] = {k: v for k, v in sorted(a.inputs.items())}
            results.append(res)
            per_inputs.append(dict(a.inputs))
    except (Conformance, AttributeError, FileNotFoundError, KeyError, StopIteration) as e:
        print(f"run audit stop: {e if isinstance(e, Conformance) else 'an input is missing or is not what the recipe says it is (' + repr(e) + ')'}; nothing written")
        return 1
    for res in results:
        c = res["counts"]
        print(f"set {res['set']}: {c['compared']} comparisons, {c['agree']} agree, {c['differ']} differ, {c['not available']} not available")
    if args.no_write:
        return 0
    base = Path(args.out_dir) if args.out_dir else a.ver
    for res, inp in zip(results, per_inputs):
        d = base / res["set"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "run-audit.json").write_text(dump(res))
        (d / "run-audit.md").write_text(to_markdown(res, inp))
    if args.set == "all":
        base.mkdir(parents=True, exist_ok=True)
        (base / "run-audit-summary.md").write_text(summary_markdown(results))
    return 0


if __name__ == "__main__":
    sys.exit(main())
