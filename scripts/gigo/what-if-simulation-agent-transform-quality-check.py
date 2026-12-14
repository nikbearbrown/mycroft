"""Purpose: Step 4 of recipes/what-if-simulation-agent.md: take the requests step 3 accepted and ask the questions a
shape check cannot. Step 3 accepts any request inside the workflow's five ranges and lets the workflow fill every
missing field with a default, so a request that says nothing, a repeated ticker, an unknown horizon quietly turned
into "1year", or a price of zero all pass it. This step normalises each accepted request exactly as the workflow's
Parse & Validate Input node does (it calls the step-5 port's own function) and reports what it found beside the
result: duplicates, rejects and flags for a person to read.
Input: data/verified/what-if-simulation-agent/<set>/validated.json (step 3's accepted requests) and the sample
       manifest that froze the fixtures (manifest.json or quality-manifest.json beside the set).
Output: data/verified/what-if-simulation-agent/<set>/quality-checked.json with the recipe's step-4 fields
        (verified_records, record_count, duplicates, rejects, flags, quality_notes) plus the parameters used; and
        quality-audit.md beside it, for a person to read.
What it checks (the numeric lines are ours, a judgment, and are written into the output so nobody has to guess them):
        - duplicates: two requests for one ticker (the workflow's "N/A" stand-in is not a ticker, so it never
          groups). Identical normalised requests are collapsed; ones that disagree are BOTH rejected, since nothing
          in the files says which is right (a person decides);
        - NO_TICKER / NO_COMPANY: the workflow supplied "N/A" or "Unknown Company" because the field was empty;
        - MANY_DEFAULTS: DEFAULT_LINE (5) or more of the ten fields were supplied by the workflow, not the request;
        - HORIZON_COERCED: a time_horizon that is not 3month, 1year or 5year was turned into 1year;
        - TEXT_NUMBER: a numeric field arrived as text;
        - ZERO_VALUE: current_price, pe_ratio or market_cap_billions is exactly 0 (a value in JavaScript's `??`
          sense, so the workflow keeps it, but a company with no price is not one a simulation describes);
        - THRESHOLD_EDGE: revenue_growth or sentiment_score sits exactly on a threshold of Sim 1 (growth 0.25, 0.10;
          sentiment 0.65, 0.40), where one rounding difference moves the signal;
        - EXTREME_VALUE: pe_ratio over PE_LINE (150), debt_equity over DE_LINE (5) or revenue_growth over
          GROWTH_LINE (5.0), inside the workflow's ranges but far outside what the sample's own cases use.
Side effects: writes those two files. No network, no clock, no credentials.
Idempotent: Yes; byte-identical output for the same input.
Errors: exit 2, nothing written, if step 3's output is missing, a fixture no longer matches the SHA-256 its manifest
        froze, or a source file is gone. Exit 1 if step 3 rejected anything (this step reads accepted requests only,
        nothing is written) or if this step rejects a record (conflicting duplicates): the output is still written so a
        person can see the whole picture. Flags alone never fail the run; they are for the human report.
Recipe: recipes/what-if-simulation-agent.md
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

SLUG = "what-if-simulation-agent"
REPO = Path(__file__).resolve().parents[2]
DEFAULT_LINE = 5          # our line, a judgment: this many of the ten fields supplied by the workflow
PE_LINE = 150.0           # our line, a judgment
DE_LINE = 5.0             # our line, a judgment
GROWTH_LINE = 5.0         # our line, a judgment (the workflow allows up to 20.0)
EDGES = {"revenue_growth": (0.25, 0.10), "sentiment_score": (0.65, 0.40)}   # Sim 1's own thresholds
NUMERIC = ("revenue_growth", "sentiment_score", "current_price", "pe_ratio", "debt_equity", "market_cap_billions")
TEXT_FIELDS = ("company", "ticker", "risk_appetite", "time_horizon")
FIELDS = ("company", "ticker", "revenue_growth", "sentiment_score", "risk_appetite", "time_horizon",
          "current_price", "pe_ratio", "debt_equity", "market_cap_billions")
SEVERITY = {"NO_TICKER": "medium", "NO_COMPANY": "medium", "MANY_DEFAULTS": "high", "HORIZON_COERCED": "medium",
            "TEXT_NUMBER": "low", "ZERO_VALUE": "medium", "THRESHOLD_EDGE": "low", "EXTREME_VALUE": "medium"}


def load_step3():
    """Step 3's module, imported by path (its file name has hyphens): one source of truth for the port and the repo root."""
    p = REPO / "scripts" / "gigo" / f"{SLUG}-validate-data-shape.py"
    spec = importlib.util.spec_from_file_location("whatif_step3", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(REPO))
    except ValueError:
        return str(p)


def frozen_problems(sources: list[Path]) -> list[str]:
    """Every source file must still match the SHA-256 the manifest beside its set froze (manifest.json or quality-manifest.json)."""
    problems = []
    for f in sources:
        if not f.exists():
            problems.append(f"{rel(f)} is gone")
            continue
        key = f"{f.parent.name}/{f.name}"
        listed = False
        for name in ("manifest.json", "quality-manifest.json"):
            m = f.parent.parent / name
            if not m.exists():
                continue
            frozen = json.loads(m.read_text())["files"]
            if key in frozen:
                listed = True
                if hashlib.sha256(f.read_bytes()).hexdigest() != frozen[key]["sha256"]:
                    problems.append(f"{key} changed since {name} froze it")
        if not listed:
            problems.append(f"{key} is not listed in any manifest beside its set")
    return problems


def body_of(req: dict, port) -> dict:
    return req.get("body") if port.js_truthy(req.get("body")) else req


def supplied_by_workflow(body: dict, port) -> list[str]:
    """Fields whose value the workflow supplied (its own rule per field: ?? for numbers, || for text)."""
    out = []
    for k in FIELDS:
        v = body.get(k)
        if (k in NUMERIC and v is None) or (k in TEXT_FIELDS and not port.js_truthy(v)):
            out.append(k)
    return out


def flag(rid: str, code: str, detail: str) -> dict[str, str]:
    return {"id": rid, "code": code, "severity": SEVERITY[code], "detail": detail}


def record_flags(rid: str, req: dict, norm: dict, port) -> list[dict[str, str]]:
    body = body_of(req, port)
    fl = []
    sup = supplied_by_workflow(body, port)
    if "ticker" in sup:
        fl.append(flag(rid, "NO_TICKER", 'the request names no ticker; the workflow supplied "N/A"'))
    if "company" in sup:
        fl.append(flag(rid, "NO_COMPANY", 'the request names no company; the workflow supplied "Unknown Company"'))
    if len(sup) >= DEFAULT_LINE:
        fl.append(flag(rid, "MANY_DEFAULTS", f"{len(sup)} of 10 fields were supplied by the workflow ({', '.join(sup)}); "
                                              f"line: {DEFAULT_LINE} or more"))
    raw_h = body.get("time_horizon")
    if port.js_truthy(raw_h) and port.js_string(raw_h).lower() not in port.HORIZONS:
        fl.append(flag(rid, "HORIZON_COERCED", f"time_horizon {port.js_string(raw_h)!r} is not one of {', '.join(port.HORIZONS)}; the workflow used 1year"))
    texts = [k for k in NUMERIC if isinstance(body.get(k), str)]
    if texts:
        fl.append(flag(rid, "TEXT_NUMBER", f"sent as text: {', '.join(f'{k}={body[k]!r}' for k in texts)}"))
    zeros = [k for k in ("current_price", "pe_ratio", "market_cap_billions") if norm[k] == 0 and k not in sup]
    if zeros:
        fl.append(flag(rid, "ZERO_VALUE", f"{', '.join(zeros)} is exactly 0; the workflow keeps a zero as a value"))
    edges = [f"{k}={norm[k]:g}" for k, ts in EDGES.items() for t in ts if norm[k] == t]
    if edges:
        fl.append(flag(rid, "THRESHOLD_EDGE", f"on a Sim 1 threshold: {', '.join(edges)}; one rounding difference changes the signal"))
    ext = []
    if norm["pe_ratio"] > PE_LINE:
        ext.append(f"pe_ratio {norm['pe_ratio']:g} > {PE_LINE:g}")
    if norm["debt_equity"] > DE_LINE:
        ext.append(f"debt_equity {norm['debt_equity']:g} > {DE_LINE:g}")
    if norm["revenue_growth"] > GROWTH_LINE:
        ext.append(f"revenue_growth {norm['revenue_growth']:g} > {GROWTH_LINE:g}")
    if ext:
        fl.append(flag(rid, "EXTREME_VALUE", "; ".join(ext)))
    return fl


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fixture-set", default="clean", help="the set step 3 validated: clean, defective or any quality-* set")
    ap.add_argument("--verified-dir", default=str(REPO / "data" / "verified" / SLUG))
    ap.add_argument("--sample", action="store_true", help="sample mode, as the recipe's step table lists it; this step is always sample mode (it only reads step 3's output)")
    a = ap.parse_args()

    src = Path(a.verified_dir) / a.fixture_set / "validated.json"
    if not src.exists():
        print(f"step 4 stop: {src} not found; run step 3 first")
        return 2
    try:
        validated = json.loads(src.read_text())
        accepted_probe = validated["accepted"]
    except (ValueError, KeyError, TypeError):
        print(f"step 4 stop: {src} is not step 3's output (does not parse, or has no accepted list)")
        return 2
    if validated.get("rejected"):
        print(f"step 4 stop: step 3 rejected {len(validated['rejected'])} request(s); the quality check reads accepted requests only")
        return 1
    step3 = load_step3()
    port = step3.load_port()
    accepted = accepted_probe
    problems = frozen_problems([REPO / r["source"] for r in accepted])
    if problems:
        print("step 4 stop: " + "; ".join(problems))
        return 2

    norms: list[tuple[dict, dict]] = [(r, port.parse_input_collect(r["request"])[0]) for r in accepted]

    # duplicates: group by real ticker, in file order
    groups: dict[str, list[tuple[dict, dict]]] = {}
    for r, n in norms:
        if n["ticker"] != "N/A":
            groups.setdefault(n["ticker"], []).append((r, n))
    drop: set[str] = set()
    duplicates: list[dict[str, Any]] = []
    rejects: list[dict[str, str]] = []
    for ticker, members in groups.items():
        if len(members) == 1:
            continue
        ids = [r["id"] for r, _ in members]
        if all(n == members[0][1] for _, n in members):
            duplicates.append({"ticker": ticker, "ids": ids, "identical": True, "differing_fields": [],
                               "action": f"kept {ids[0]}, collapsed the rest"})
            drop.update(ids[1:])
        else:
            differing = [k for k in FIELDS if len({repr(n[k]) for _, n in members}) > 1]
            detail = "; ".join(f"{k}: " + " vs ".join(f"{n[k]!r} ({r['id']})" for r, n in members) for k in differing)
            duplicates.append({"ticker": ticker, "ids": ids, "identical": False, "differing_fields": differing,
                               "action": "rejected every request for this ticker; a person decides which is right"})
            for r, _ in members:
                rejects.append({"id": r["id"], "reason": f"conflicting requests for {ticker}: {detail}"})
            drop.update(ids)

    flags: list[dict[str, str]] = []
    verified = []
    for r, n in norms:
        if r["id"] in drop:
            continue
        fl = record_flags(r["id"], r["request"], n, port)
        flags += fl
        verified.append({"id": r["id"], "source": r["source"], **{k: n[k] for k in FIELDS},
                         "supplied_by_workflow": supplied_by_workflow(body_of(r["request"], port), port),
                         "quality_flags": [f["code"] for f in fl]})

    notes = [
        f"The numeric lines are ours, a judgment, not the workflow's: {DEFAULT_LINE} or more defaulted fields, P/E over {PE_LINE:g}, "
        f"debt/equity over {DE_LINE:g}, revenue growth over {GROWTH_LINE:g}. A flag asks a person to look; it is not a verdict.",
        "Every request in the sample corpus is invented. These checks say nothing about any real company.",
        "Step 5 still reads step 3's output; this step's verified_records are written beside it for the report and the audit to cross-check.",
    ]
    out = {
        "recipe": SLUG, "fixture_set": a.fixture_set,
        "parameters": {"DEFAULT_LINE": DEFAULT_LINE, "PE_LINE": PE_LINE, "DE_LINE": DE_LINE, "GROWTH_LINE": GROWTH_LINE,
                       "THRESHOLD_EDGES": {k: list(v) for k, v in EDGES.items()}, "note": "ours, a judgment"},
        "record_count": len(accepted), "verified_count": len(verified),
        "verified_records": verified, "duplicates": duplicates, "rejects": rejects, "flags": flags, "quality_notes": notes,
    }
    dest = Path(a.verified_dir) / a.fixture_set
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "quality-checked.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    audit = [f"# Step 4 audit: {SLUG}, fixture set `{a.fixture_set}`", "",
             f"Requests read from step 3: {out['record_count']} · verified: {len(verified)} · duplicate groups: {len(duplicates)} · "
             f"rejected: {len(rejects)} · flags: {len(flags)}", "",
             "## Verified records", "", "| Request | Ticker | Growth | Sentiment | Risk | Horizon | Supplied by the workflow | Flags |",
             "|---|---|---|---|---|---|---|---|"]
    audit += [f"| `{v['id']}` | {v['ticker']} | {v['revenue_growth']:g} | {v['sentiment_score']:g} | {v['risk_appetite']} | {v['time_horizon']} | "
              f"{len(v['supplied_by_workflow'])} of 10 | {', '.join(v['quality_flags']) or 'none'} |" for v in verified] or ["| (none) | | | | | | | |"]
    audit += ["", "## Flags", "", "| Request | Code | Severity | Detail |", "|---|---|---|---|"]
    audit += [f"| `{f['id']}` | {f['code']} | {f['severity']} | {f['detail'].replace('|', chr(92) + '|')} |" for f in flags] or ["| (none) | | | |"]
    audit += ["", "## Duplicates and rejects", "", "| Ticker | Requests | Identical | Action |", "|---|---|---|---|"]
    audit += [f"| {d['ticker']} | {', '.join(d['ids'])} | {d['identical']} | {d['action']} |" for d in duplicates] or ["| (none) | | | |"]
    audit += (["", "| Rejected request | Reason |", "|---|---|"] + [f"| `{r['id']}` | {r['reason'].replace('|', chr(92) + '|')} |" for r in rejects]) if rejects else ["", "Rejects: none."]
    audit += ["", "## Notes", ""] + [f"- {n}" for n in notes]
    audit += ["", "This audit reports what it found; it does not say pass. Whether a flag matters, and which of two conflicting "
              "requests is right, is a human call (gate 3)."]
    (dest / "quality-audit.md").write_text("\n".join(audit) + "\n")
    print(f"step 4 {'pass' if not rejects else 'stop'}: {len(verified)} of {len(accepted)} request(s) verified, "
          f"{len(flags)} flag(s), {len(duplicates)} duplicate group(s), {len(rejects)} reject(s) → {rel(dest)}")
    for f in flags:
        print(f"  - {f['id']} {f['code']}: {f['detail']}")
    for r in rejects:
        print(f"  - rejected {r['id']}: {r['reason']}")
    return 0 if not rejects else 1


if __name__ == "__main__":
    sys.exit(main())
