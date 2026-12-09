"""Purpose: an audit of a whole sample run of recipes/what-if-simulation-agent.md. Each step already writes an audit of itself; this one
reads what all six steps left behind for a fixture set and does what SNICKERDOODLE.md says an audit does: counts, compares and surfaces,
across the steps, for a person to read. It does not say pass. It says what it found.
Input (read only): the recipe, the workflow it declares, the run envelope, the frozen fixture corpus and its two manifests (data/raw/),
       step 2's ingested.json and source-check.json, step 3's validated.json, step 4's quality-checked.json, step 5's
       simulation-results.json, and, where they exist, step 1's record, step 5's log and step 6's agent log and report.
Output: data/verified/what-if-simulation-agent/<set>/run-audit.md and run-audit.json beside the data they inspect, and, for --set all,
        data/verified/what-if-simulation-agent/run-audit-summary.md.
What it compares (every row names the two things it compares and shows both values; a row is "agrees", "differs" or "not available"):
        - the corpus against its frozen manifest, file by file and by SHA-256;
        - step 2 against the corpus (every file is either ingested or rejected, hashes unchanged) and against step 3 (the ingested
          body is the request step 3 judged);
        - step 3 against step 2 and the corpus (counts, rejects, and every acceptance and rejection recomputed from the ingested
          body with the workflow's own Parse & Validate Input rules, as the step-5 port writes them);
        - step 4 against step 3 (records in, verified plus rejected plus collapsed, the normalised values carried through, and the
          NO_TICKER and MANY_DEFAULTS flags counted again from the verified records);
        - step 5 against step 3 and against the workflow's own JavaScript (the scoring tables, weights, cut points and probability
          formulas are read from the Aggregate & Score node; every component, score, recommendation, scenario probability, risk-flag
          count and confidence is recomputed from that result's own simulation outputs, with JavaScript's Math.round);
        - step 6 against steps 2 to 4 (counts in the log and in the report's own sentence, every named path, steps completed against
          the outputs that exist now).
        Then it surfaces, without judging: rejects with their reasons, duplicates, flags, what the aggregate recommended, and what it did not look at.
Side effects: writes the files above. No network, no clock, no credentials; it never modifies an input (every input's SHA-256 is recorded).
Idempotent: Yes; byte-identical output for the same inputs.
Errors: exit 1 if an input that exists does not parse, or the recipe, the workflow or the run envelope cannot be read (a conformance
        failure: nothing is written). exit 2 for a bad option or an unknown set. A difference between two steps is a finding, never an
        exit code: the audit is for human judgment, and whether a difference matters is for a person to decide.
Recipe: recipes/what-if-simulation-agent.md
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

SLUG = "what-if-simulation-agent"
REPO = Path(__file__).resolve().parents[2]
ALL_SETS = ("clean", "defective", "quality-defaulted", "quality-duplicate", "quality-extreme")
AGREES, DIFFERS, NA = "agrees", "differs", "not available"
FIELDS = ("company", "ticker", "revenue_growth", "sentiment_score", "risk_appetite", "time_horizon",
          "current_price", "pe_ratio", "debt_equity", "market_cap_billions")
NUMERIC = FIELDS[2:4] + FIELDS[6:]
STALE_STEP2 = "step 2 has no script yet"


class Conformance(Exception):
    """An input exists but cannot be read as what it claims to be: the run stops, nothing is written."""


class Audit:
    def __init__(self, repo: Path, raw_dir: Path, verified_dir: Path, log_dir: Path, report_dir: Path, workflow: Path):
        self.repo, self.raw, self.ver, self.logs, self.reports, self.workflow = repo, raw_dir, verified_dir, log_dir, report_dir, workflow
        self.inputs: dict[str, str] = {}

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


def load_port(repo: Path):
    """The step-5 port, imported by path (its file name has hyphens): the audit asks it for the workflow's normalisation and rules."""
    p = repo / "scripts" / "tools" / f"{SLUG}-run-approved-tools.py"
    spec = importlib.util.spec_from_file_location("whatif_port_for_audit", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def js_round(x: float) -> float:
    """Math.round: halves go up (the inputs here are positive)."""
    return float(math.floor(x + 0.5))


def js_parse_int(v: Any) -> float:
    m = re.match(r"\s*[+-]?\d+", str(v))
    return float(m.group(0)) if m else float("nan")


def workflow_rules(wf: dict[str, Any]) -> dict[str, Any]:
    """The Aggregate & Score node's constants, read from its JavaScript: tables, weights, cut points, probability formulas."""
    js = next(n["parameters"]["jsCode"] for n in wf["nodes"] if "Aggregate" in n["name"])
    block = lambda name: dict((k, float(v)) for k, v in re.findall(r"'([A-Z_]+)':\s*([\d.]+)", re.search(name + r"\s*=\s*\{(.*?)\};", js, re.S).group(1)))  # noqa: E731
    w = re.search(r"weights\s*=\s*\{\s*sim1:\s*([\d.]+),\s*sim2:\s*([\d.]+),\s*sim3:\s*([\d.]+)\s*\}", js)
    best = re.search(r"bestCaseProb\s*=\s*Math\.round\(Math\.min\((\d+), Math\.max\((\d+),\s*norm \* (\d+) \+ (\d+)\)\)\)", js)
    worst = re.search(r"worstCaseProb\s*=\s*Math\.round\(Math\.min\((\d+), Math\.max\((\d+),\s*\(1 - norm\) \* (\d+) \+ (\d+)\)\)\)", js)
    return {"signal": block("signalScores"), "rec": block("recScores"), "weights": {"sim1": float(w[1]), "sim2": float(w[2]), "sim3": float(w[3])},
            "cuts": [(float(a), b) for a, b in re.findall(r"score >= ([\d.]+) \? '([A-Z_]+)'", js)],
            "best": tuple(float(x) for x in best.groups()), "worst": tuple(float(x) for x in worst.groups())}


def recipe_steps(recipe: str) -> list[dict[str, Any]]:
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


def none_differ(rid: str, stage: str, what: str, n: int, diffs: list[Any], note: str = "") -> dict[str, Any]:
    return row(rid, stage, what, {"checked": n, "differ": diffs}, {"checked": n, "differ": []}, AGREES if not diffs else DIFFERS, note)


def unavailable(rid: str, stage: str, what: str, why: str) -> dict[str, Any]:
    return row(rid, stage, what, None, None, NA, why)


def stem(f: str) -> str:
    return Path(f).stem


# ---------------------------------------------------------------------------------------------------- one fixture set
def audit_set(a: Audit, s: str, recipe: str, rules: dict[str, Any], port) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    surfaced: dict[str, Any] = {}
    rsteps = recipe_steps(recipe)
    todo_marked = [r["step"] for r in rsteps if r["todo_dev_in_recipe"]]
    surfaced["recipe against scripts"] = [{"step": r["step"], "name": r["name"], "script": r["script"], "script exists": (a.repo / r["script"]).exists(),
                                           "recipe still marks it [TODO: DEV]": r["todo_dev_in_recipe"]} for r in rsteps]

    # --- the corpus and its frozen manifest
    corpus_dir = a.raw / "sample" / s
    if not corpus_dir.is_dir():
        raise Conformance(f"no fixture set named {s} under {a.rel(a.raw / 'sample')}")
    corpus = sorted(p.name for p in corpus_dir.iterdir() if p.is_file())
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
    rows.append(compare("C1", "corpus", "files in the folder against the files its manifest freezes", corpus, sorted(frozen), f"manifest: {manifest_used or 'none names this set'}"))
    changed = sorted(n for n in corpus if n in frozen and actual[n] != frozen[n])
    rows.append(row("C2", "corpus", "each file's SHA-256 against the frozen one", {"files": len(corpus), "changed": changed}, {"files": len(corpus), "changed": []},
                    AGREES if not changed else DIFFERS, "files in the folder and in the manifest only" if frozen else "no manifest names this set"))

    # --- step 2
    ing = a.load(a.raw / "ingest" / s / "ingested.json")
    val = a.load(a.ver / s / "validated.json")
    if ing is None:
        for rid, what in (("I1", "corpus files against ingested + rejected"), ("I2", "ingested hashes against the files"),
                          ("I3", "step 2's reference to step 1's record"), ("I4", "the ingested bodies against the requests step 3 judged")):
            rows.append(unavailable(rid, "step 2", what, f"no {a.rel(a.raw / 'ingest' / s / 'ingested.json')}"))
        ing_files, ing_rej = [], []
        bodies: dict[str, Any] = {}
    else:
        ing_files = sorted(r["file"].split("/", 1)[-1] for r in ing["records"])
        ing_rej = sorted(r["file"].split("/", 1)[-1] for r in ing["rejects"])
        bodies = {stem(r["file"]): r["body"] for r in ing["records"]}
        rows.append(compare("I1", "step 2", "corpus files against ingested + rejected", corpus, sorted(ing_files + ing_rej), f"ingested {len(ing_files)}, rejected {len(ing_rej)}, corpus {len(corpus)}"))
        bad = sorted(r["file"].split("/", 1)[-1] for r in ing["records"] if actual.get(r["file"].split("/", 1)[-1]) != r["sha256"])
        rows.append(none_differ("I2", "step 2", "ingested hashes against the files now on disk", len(ing_files), bad))
        f1 = ing.get("follows_step_1") or {}
        ok1 = bool(f1.get("found")) and bool(f1.get("file")) and (a.repo / f1["file"]).exists()
        rows.append(row("I3", "step 2", "step 2's reference to step 1's record: the file named exists", f1.get("file"), "exists" if ok1 else "not found", AGREES if ok1 else DIFFERS,
                        f"what step 1's own record says, quoted not judged: approval state: {f1.get('approval_state')}; fixtures_ok: {f1.get('fixtures_ok')}"))
        if val is None:
            rows.append(unavailable("I4", "step 2", "the ingested bodies against the requests step 3 judged", "step 3 output not available"))
        else:
            diff = [x["id"] for x in val["accepted"] if bodies.get(x["id"]) != x["request"]]
            rows.append(none_differ("I4", "step 2", "each request step 3 accepted against the body step 2 ingested for that file", len(val["accepted"]), diff))
        surfaced["step 2 file ledger"] = ing.get("file_ledger")
        surfaced["step 2 rejects"] = [{"file": r["file"], "reason": r["reason"]} for r in ing["rejects"]]

    # --- step 3
    accepted: list[dict[str, Any]] = []
    if val is None:
        for rid, what in (("V1", "requests seen against the corpus"), ("V2", "accepted + rejected against requests seen"), ("V3", "step 2's count against step 3's"),
                          ("V4", "what step 2 rejected against what step 3 rejected"), ("V5", "acceptance recomputed from the ingested body")):
            rows.append(unavailable(rid, "step 3", what, f"no {a.rel(a.ver / s / 'validated.json')}"))
    else:
        accepted = val["accepted"]
        rej3 = sorted(r["id"] for r in val["rejected"])
        rows.append(compare("V1", "step 3", "requests step 3 saw against the files in the corpus", val["record_count"], len(corpus)))
        rows.append(compare("V2", "step 3", "accepted + rejected against requests seen", len(accepted) + len(rej3), val["record_count"], f"accepted {len(accepted)}, rejected {len(rej3)}"))
        if ing is None:
            rows.append(unavailable("V3", "step 3", "step 2's ingested + rejected against step 3's requests seen", "step 2 output not available"))
            rows.append(unavailable("V4", "step 3", "what step 2 rejected against what step 3 rejected", "step 2 output not available"))
            rows.append(unavailable("V5", "step 3", "acceptance recomputed from the ingested body", "step 2 output not available"))
        else:
            rows.append(compare("V3", "step 3", "step 2's ingested + rejected against step 3's requests seen", len(ing_files) + len(ing_rej), val["record_count"]))
            rows.append(subset("V4", "step 3", "every file step 2 rejected is also rejected by step 3", [stem(f) for f in ing_rej], rej3, "step 3 judges more than step 2 does, so it may reject more"))
            recomputed = []
            for fid, body in sorted(bodies.items()):
                if not isinstance(body, dict):
                    recomputed.append(fid)
                    continue
                parsed, errs = port.parse_input_collect(body)
                if errs or any(isinstance(parsed[k], float) and not math.isfinite(parsed[k]) for k in NUMERIC):
                    recomputed.append(fid)
            recomputed = sorted(recomputed + [stem(f) for f in ing_rej])
            rows.append(compare("V5", "step 3", "the requests rejected, recomputed from step 2's ingested bodies with the workflow's rules (plus the files step 2 could not read), against step 3's rejected",
                                recomputed, rej3, "the five Parse & Validate Input rules, then finite numbers"))
        surfaced["step 3 rejects"] = [{"id": r["id"], "reasons": r["reasons"]} for r in val["rejected"]]

    # --- step 4
    qc = a.load(a.ver / s / "quality-checked.json")
    norm = {x["id"]: port.parse_input_collect(x["request"])[0] for x in accepted}
    if qc is None:
        why = (f"step 3 rejected {len(val['rejected'])} request(s), so step 4 stopped without writing" if val is not None and val["rejected"] else f"no {a.rel(a.ver / s / 'quality-checked.json')}")
        for rid, what in (("Q1", "requests step 4 saw against step 3's accepted"), ("Q2", "verified + rejected + collapsed against requests seen"),
                          ("Q3", "the verified ids against step 3's accepted less the dropped"), ("Q4", "the normalised values carried into step 4"),
                          ("Q5", "NO_TICKER flags counted again"), ("Q6", "MANY_DEFAULTS flags counted again")):
            rows.append(unavailable(rid, "step 4", what, why))
    else:
        ver = qc["verified_records"]
        if val is None:
            for rid, what in (("Q1", "requests step 4 saw against step 3's accepted"), ("Q3", "the verified ids against step 3's accepted less the dropped"), ("Q4", "the normalised values carried into step 4")):
                rows.append(unavailable(rid, "step 4", what, "step 3 output not available"))
        else:
            rows.append(compare("Q1", "step 4", "requests step 4 saw against step 3's accepted", qc["record_count"], len(accepted), "step 3's accepted count"))
        collapsed = sum(len(d["ids"]) - 1 for d in qc["duplicates"] if d["identical"])
        rows.append(compare("Q2", "step 4", "verified + rejected + collapsed duplicates against requests seen", qc["verified_count"] + len(qc["rejects"]) + collapsed, qc["record_count"],
                            f"verified {qc['verified_count']}, rejected {len(qc['rejects'])}, collapsed {collapsed}, duplicate groups {len(qc['duplicates'])}"))
        if val is not None:
            dropped = {r["id"] for r in qc["rejects"]} | {i for d in qc["duplicates"] if d["identical"] for i in d["ids"][1:]}
            want = [x["id"] for x in accepted if x["id"] not in dropped]
            rows.append(compare("Q3", "step 4", "the verified ids against step 3's accepted ids less those step 4 rejected or collapsed", [v["id"] for v in ver], want))
            moved = [v["id"] for v in ver if v["id"] in norm and {k: v[k] for k in FIELDS} != {k: norm[v["id"]][k] for k in FIELDS}]
            rows.append(none_differ("Q4", "step 4", "each verified record's ten fields against the workflow's normalisation of step 3's request", len(ver), moved,
                                    "normalised by the step-5 port's own Parse & Validate Input function"))
        line = qc["parameters"]["DEFAULT_LINE"]
        rows.append(compare("Q5", "step 4", "NO_TICKER flags against verified records whose ticker is the workflow's N/A", sum(1 for f in qc["flags"] if f["code"] == "NO_TICKER"),
                            sum(1 for v in ver if v["ticker"] == "N/A")))
        rows.append(compare("Q6", "step 4", f"MANY_DEFAULTS flags against verified records with {line} or more fields supplied by the workflow", sum(1 for f in qc["flags"] if f["code"] == "MANY_DEFAULTS"),
                            sum(1 for v in ver if len(v["supplied_by_workflow"]) >= line)))
        by_code: dict[str, int] = {}
        for f in qc["flags"]:
            by_code[f["code"]] = by_code.get(f["code"], 0) + 1
        surfaced["step 4 flags"] = {"by code": by_code, "all": qc["flags"]}
        surfaced["step 4 duplicates"] = qc["duplicates"]
        surfaced["step 4 rejects"] = qc["rejects"]

    # --- step 5
    sim = a.load(a.ver / s / "simulation-results.json")
    s5 = ("S0", "S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9", "S10")
    what5 = {"S0": "the port's tables and weights against the workflow's JavaScript", "S1": "result ids against step 3's accepted", "S2": "each result's ten input fields against the normalised request",
             "S3": "the three component scores recomputed", "S4": "the score recomputed and clamped", "S5": "final recommendation against the workflow's cut points",
             "S6": "scenario probabilities recomputed", "S7": "risk-flag count recounted from the simulation outputs", "S8": "confidence recomputed",
             "S9": "the prompt carries this request's ticker and score", "S10": "step 5's log names this set's files"}
    if sim is None:
        for rid in s5:
            rows.append(unavailable(rid, "step 5", what5[rid], f"no {a.rel(a.ver / s / 'simulation-results.json')} (step 5 reads only a set step 3 accepted in full; its committed outputs cover clean and quality-duplicate)"))
    else:
        res = sim["results"]
        w = rules["weights"]
        sw = {k: v for k, v in (res[0]["result"]["aggregate"]["simulation_weights"].items())} if res else {}
        tabs = {"signal": dict(port.SIGNAL_SCORES), "rec": dict(port.REC_SCORES)}
        rows.append(row("S0", "step 5", what5["S0"], {"signal table": tabs["signal"] == rules["signal"], "recommendation table": tabs["rec"] == rules["rec"], "weights written into results": sw == w},
                        {"signal table": True, "recommendation table": True, "weights written into results": True},
                        AGREES if tabs["signal"] == rules["signal"] and tabs["rec"] == rules["rec"] and sw == w else DIFFERS, "the workflow's tables are read from its Aggregate & Score node"))
        ids5 = [r["id"] for r in res]
        rows.append(compare("S1", "step 5", what5["S1"], ids5, [x["id"] for x in accepted], "step 3's accepted ids, in order") if val is not None
                    else unavailable("S1", "step 5", what5["S1"], "step 3 output not available"))
        if val is None:
            rows.append(unavailable("S2", "step 5", what5["S2"], "step 3 output not available"))
        else:
            off = [r["id"] for r in res if r["id"] in norm and {k: r["result"][k] for k in FIELDS} != {k: norm[r["id"]][k] for k in FIELDS}]
            rows.append(none_differ("S2", "step 5", what5["S2"], len(res), off))
        bad3, bad4, bad5, bad6, bad7, bad8, bad9 = [], [], [], [], [], [], []
        for r in res:
            x = r["result"]
            ag, s1, s2, s3 = x["aggregate"], x["sim1_growth_sentiment"], x["sim2_risk_appetite"], x["sim3_threshold_break"]
            r1 = (rules["signal"].get(s1["output"]["signal"]) or 3.0) * s1["output"]["confidence"]
            r2 = rules["rec"].get(s2["recommendation"]) or 3.0
            r3 = s3["stability_score"] * 5.0
            comp = {"sim1_weighted": js_round(r1 * w["sim1"] * 100) / 100, "sim2_weighted": js_round(r2 * w["sim2"] * 100) / 100, "sim3_weighted": js_round(r3 * w["sim3"] * 100) / 100}
            if comp != ag["component_scores"]:
                bad3.append({"id": r["id"], "recomputed": comp, "step 5": ag["component_scores"]})
            score = js_round(min(5.0, max(1.0, r1 * w["sim1"] + r2 * w["sim2"] + r3 * w["sim3"])) * 100) / 100
            if score != ag["score"] or ag["score_label"] != f"{score:g}/5.0":
                bad4.append({"id": r["id"], "recomputed": score, "step 5": ag["score"]})
            rec = next((n for cut, n in rules["cuts"] if score >= cut), "STRONG_SELL")
            if rec != ag["final_recommendation"]:
                bad5.append({"id": r["id"], "recomputed": rec, "step 5": ag["final_recommendation"]})
            nrm = score / 5.0
            hi, lo, mul, add = rules["best"]
            best = js_round(min(hi, max(lo, nrm * mul + add)))
            hi, lo, mul, add = rules["worst"]
            worst = js_round(min(hi, max(lo, (1 - nrm) * mul + add)))
            probs = {k: ag["scenarios"][k]["probability"] for k in ("best_case", "expected_case", "worst_case")}
            if probs != {"best_case": best, "expected_case": 100 - best - worst, "worst_case": worst}:
                bad6.append({"id": r["id"], "recomputed": [best, 100 - best - worst, worst], "step 5": list(probs.values())})
            n = 0
            n += bool(s1["conflict_detected"]) + (s1["bubble_risk_score"] > 0.60) + (s3["stability_score"] < 0.40) + (s3["sensitivity"]["sentiment_breaks_nearby"] > 2)
            n += (x["pe_ratio"] > 60 and x["revenue_growth"] < 0.20) + (x["debt_equity"] > 1.0) + (js_parse_int(s3["sensitivity"]["stress_breach_count"]) > 4)
            if n != ag["risk_flag_count"] or ag["risk_flag_count"] != len(ag["risk_flags"]):
                bad7.append({"id": r["id"], "recounted": n, "step 5": [ag["risk_flag_count"], len(ag["risk_flags"])]})
            conf = js_round(sum([s1["output"]["confidence"], s2["weighted_pass_rate"], s3["stability_score"]]) / 3 * 100)
            if conf != ag["confidence_pct"]:
                bad8.append({"id": r["id"], "recomputed": conf, "step 5": ag["confidence_pct"]})
            if not (isinstance(x.get("ai_prompt"), str) and x["ai_prompt"] and x["ticker"] in x["ai_prompt"] and ag["score_label"] in x["ai_prompt"]):
                bad9.append(r["id"])
        n_res = len(res)
        rows.append(none_differ("S3", "step 5", what5["S3"], n_res, bad3, "round(raw x weight x 100) / 100 per simulation, tables and weights from the workflow"))
        rows.append(none_differ("S4", "step 5", what5["S4"], n_res, bad4, "the weighted sum clamped to 1 to 5, then round(x x 100) / 100, with Math.round"))
        rows.append(none_differ("S5", "step 5", what5["S5"], n_res, bad5, "cuts read from the workflow: " + ", ".join(f"{c:g} {n}" for c, n in rules["cuts"])))
        rows.append(none_differ("S6", "step 5", what5["S6"], n_res, bad6, "best and worst from the score by the workflow's formulas; expected is 100 less both"))
        rows.append(none_differ("S7", "step 5", what5["S7"], n_res, bad7, "the seven conditions of the workflow's Risk Flag Engine, evaluated on the result's own fields"))
        rows.append(none_differ("S8", "step 5", what5["S8"], n_res, bad8, "round(mean of the three confidence inputs x 100)"))
        rows.append(none_differ("S9", "step 5", what5["S9"], n_res, bad9, "a string search of the prompt; the prompt is never sent"))
        logs5 = [(p, a.load(p) or {}) for p in sorted(a.logs.glob(f"{SLUG}-run-approved-tools-*.json"))]
        want = [f"data/verified/{SLUG}/{s}/validated.json", f"data/verified/{SLUG}/{s}/simulation-results.json"]
        mine = [(p, d) for p, d in logs5 if d.get("input_path", "").endswith(f"/{s}/validated.json") or d.get("output_path", "").endswith(f"/{s}/simulation-results.json")]
        if mine:
            p, l5 = mine[-1]
            rows.append(compare("S10", "step 5", what5["S10"], [l5.get("input_path"), l5.get("output_path")], want, a.rel(p)))
        elif logs5:
            rows.append(row("S10", "step 5", what5["S10"], sorted({d.get("input_path") for _, d in logs5}), want, DIFFERS,
                            "results exist for this set, but no step 5 log names this set's files; the logs found name the other files on the left"))
        else:
            rows.append(unavailable("S10", "step 5", what5["S10"], "no step 5 log at all"))
        recs: dict[str, int] = {}
        for r in res:
            k = r["result"]["aggregate"]["final_recommendation"]
            recs[k] = recs.get(k, 0) + 1
        surfaced["step 5 recommendations"] = {"results": n_res, "final recommendations": dict(sorted(recs.items())),
                                              "risk flags raised in all": sum(r["result"]["aggregate"]["risk_flag_count"] for r in res)}

    # --- step 6
    pat = re.compile(rf"^{SLUG}-(\d{{4}}-\d{{2}}-\d{{2}})" + ("" if s == "clean" else f"-{s}") + r"\.json$")
    found = sorted((m.group(1), p) for p in a.logs.glob(f"{SLUG}-*.json") if (m := pat.match(p.name)))
    lp = found[-1][1] if found else None
    rp = a.reports / (lp.stem + ".md") if lp else None
    log6 = a.load(lp) if lp else None
    rep = a.text(rp) if rp else None
    what6 = {"L1": "the log's records_seen against the records the last step saw", "L2": "the log's rejects, duplicates and flags against steps 3 and 4",
             "L3": "steps completed against the outputs that exist", "L4": "every path the log names exists", "L5": "the report's counting sentence against the log and step 4",
             "L6": "the report's step 2 sentence against step 2's output"}
    if log6 is None:
        for rid, what in what6.items():
            rows.append(unavailable(rid, "step 6", what, f"no step 6 agent log for the {s} set"))
        surfaced["step 6"] = "no agent log or report was committed for this set"
    else:
        ref = qc["record_count"] if qc else (val["record_count"] if val else None)
        rows.append(compare("L1", "step 6", what6["L1"], log6["records_seen"], ref, "step 4's record_count" if qc else "step 3's record_count")
                    if ref is not None else unavailable("L1", "step 6", what6["L1"], "neither step 3 nor step 4 output is available"))
        if qc is None or val is None:
            rows.append(unavailable("L2", "step 6", what6["L2"], "step 3 or step 4 output not available"))
        else:
            got = {"rejects": len(log6["rejects"]), "duplicates": len(log6["duplicates"]), "flags": len(log6["flags"])}
            exp = {"rejects": len(val["rejected"]) + len(qc["rejects"]), "duplicates": len(qc["duplicates"]), "flags": len(qc["flags"])}
            rows.append(compare("L2", "step 6", what6["L2"], got, exp, "log rejects = step 3's rejected + step 4's rejects"))
        have = {n for n, ok in ((1, any(a.logs.glob(f"{SLUG}-provenance-*.json"))), (2, ing is not None), (3, val is not None), (4, qc is not None), (5, sim is not None)) if ok} | {6}
        done = set(log6["steps_completed"])
        rows.append(row("L3", "step 6", what6["L3"], sorted(done), sorted(have), AGREES if done == have else DIFFERS,
                        (f"the recipe still marks step(s) {todo_marked} [TODO: DEV] (see recipe against scripts below)" if todo_marked else "") if done != have else ""))
        paths = [p for k in ("source_files", "raw_output_paths", "verified_output_paths") for p in log6[k]] + [log6["report_path"]]
        missing = sorted(p for p in paths if not (a.repo / p).exists())
        rows.append(none_differ("L4", "step 6", what6["L4"], len(paths), missing))
        if rep is None:
            rows.append(unavailable("L5", "step 6", what6["L5"], f"no {a.rel(rp)}"))
            rows.append(unavailable("L6", "step 6", what6["L6"], f"no {a.rel(rp)}"))
        else:
            m = re.search(r"read (\d+) request\(s\), verified (\d+) and raised (\d+) flag\(s\) and (\d+) reject\(s\)", rep)
            if not m or qc is None:
                rows.append(unavailable("L5", "step 6", what6["L5"], "the sentence or step 4's output was not found"))
            else:
                got = {"read": int(m[1]), "verified": int(m[2]), "flags": int(m[3]), "rejects": int(m[4])}
                exp = {"read": log6["records_seen"], "verified": qc["verified_count"], "flags": len(qc["flags"]), "rejects": len(qc["rejects"])}
                rows.append(compare("L5", "step 6", what6["L5"], got, exp, "read in the report's run summary"))
            stale = STALE_STEP2 in rep.lower()
            rows.append(row("L6", "step 6", what6["L6"], "report says step 2 has no script yet" if stale else "report does not say so",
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
    out = [f"# Run audit: What-If Simulation Agent, set `{s}`", "",
           "Written by `scripts/gigo/what-if-simulation-agent-run-audit.py` for a person to read. It compares what the six steps left behind; it does not say pass. "
           "Whether a difference matters, and whether the rules a step uses are adequate, is for a person to judge.", "",
           f"**{c['compared']} comparisons: {c['agree']} agree, {c['differ']} differ, {c['not available']} not available.**", ""]
    diff = [r for r in res["rows"] if r["found"] == DIFFERS]
    out += ["## Where two steps differ", ""]
    out += ([f"- **{r['id']}** ({r['stage']}): {r['compares']}. Left: {md_val(r['left'])}. Right: {md_val(r['right'])}." + (f" {r['note'][0].upper() + r['note'][1:]}." if r["note"] else "") for r in diff]
            if diff else ["Nothing differs among the comparisons that could be made."]) + [""]
    out += ["## Every comparison", "", "| # | Stage | Compares | Left | Right | Found | Note |", "|---|---|---|---|---|---|---|"]
    for r in res["rows"]:
        out.append(f"| {r['id']} | {r['stage']} | {md_val(r['compares'])} | {md_val(r['left'])} | {md_val(r['right'])} | {r['found']} | {md_val(r['note'])} |")
    out += ["", "## What the steps surfaced", ""]
    full = lambda v: v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)          # noqa: E731  surfaced items are shown whole, never cut short
    for k, v in res["surfaced"].items():
        out += [f"### {k}", ""]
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
            "- Whether the simulators' investment logic is sound: it is compared with the workflow's own JavaScript, not judged.",
            "- Whether the numeric lines in step 4 (five defaulted fields, P/E over 150, debt/equity over 5, growth over 5.0) suit real requests; they are labelled our judgment.",
            "- Anything about live services: every request here is invented, and no Groq call, database write, approval record or credential is involved.",
            "- Whether the manifests list the right fixtures, and whether any gate has been cleared by a person (see the gate decisions above).", "",
            "## Inputs read (SHA-256, first 12 characters)", ""]
    out += [f"- `{k}` {h[:12]}" for k, h in sorted(inputs.items())]
    return "\n".join(out) + "\n"


def summary_markdown(results: list[dict[str, Any]]) -> str:
    out = ["# Run audit summary: What-If Simulation Agent", "",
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
    ap.add_argument("--set", default="all", help=f"a fixture set ({', '.join(ALL_SETS)}) or all")
    ap.add_argument("--repo", default=str(REPO), help="repository root (tests point this at a scratch copy)")
    ap.add_argument("--raw-dir", help="default: <repo>/data/raw/what-if-simulation-agent")
    ap.add_argument("--verified-dir", help="default: <repo>/data/verified/what-if-simulation-agent")
    ap.add_argument("--log-dir", help="default: <repo>/logs")
    ap.add_argument("--report-dir", help="default: <repo>/reports/generated")
    ap.add_argument("--out-dir", help="write the audits under <out-dir>/<set>/ instead of beside the verified data")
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
                  Path(args.log_dir or repo / "logs"), Path(args.report_dir or repo / "reports" / "generated"), repo / wf_rel)
        a.read(repo / "recipes" / f"{SLUG}.md")
        wf = a.load(a.workflow)
        if wf is None:
            raise Conformance(f"the workflow the recipe declares is not at {a.rel(a.workflow)}")
        env = a.load(a.raw / "run-envelope.json")
        if env is None:
            raise Conformance(f"no run envelope at {a.rel(a.raw / 'run-envelope.json')}")
        port = load_port(repo)
        a.read(repo / "scripts" / "tools" / f"{SLUG}-run-approved-tools.py")
        rules = workflow_rules(wf)
        results, per_inputs = [], []
        base_inputs = dict(a.inputs)
        for s in sets:
            a.inputs = dict(base_inputs)
            res = audit_set(a, s, recipe, rules, port)
            res["inputs_read"] = {k: v for k, v in sorted(a.inputs.items())}
            results.append(res)
            per_inputs.append(dict(a.inputs))
    except (Conformance, AttributeError, FileNotFoundError, KeyError, StopIteration, TypeError) as e:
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
