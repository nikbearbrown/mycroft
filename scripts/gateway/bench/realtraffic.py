"""Sprint 16: compare two forced-tier runs over the recipe's own requests.

Sprint 14 ran `contradiction-detection-agent`'s eleven real requests on cheap
and on mid and worked the comparison out by hand in the findings. This does
the same arithmetic from the result files, for three reasons.

  - A re-measure is a command rather than a page of mental arithmetic.
  - The break-even rule gets applied the same way every time. Sprint 14 had to
    state three derived figures by hand; two were later restated in a video and
    one was restated wrongly.
  - It refuses to name a winner on censored data, which is the defect that
    suspended the recommendation in the first place.

**The censoring guard.** A run whose answers stop at the budget has a
right-censored length distribution: the lengths you did not observe are exactly
the ones that would have told you where the ceiling belongs. Sprint 13 set a
1,024 ceiling from three observations, two of which had themselves been cut off
at 512. Sprint 14 then found four of twenty-one calls stopped at exactly 1,024.

**Why four corrections and not one.** Truncation is this project's defect, not
the model's, so Sprint 14 reported the comparison with truncated calls taken
out. There is more than one defensible way to take them out, and they do not
agree -- so the tool prints all of them rather than picking the flattering one:

  as observed            every served call, censoring included.
  pass rate only         what Sprint 14 published: truncated calls leave the
                         pass rate but stay in the cost means.
  excluded from both     they leave the cost means too -- but then the two
                         tiers are averaged over different requests, because
                         they truncated on different ones.
  paired complete cases  only requests served and untruncated on BOTH tiers,
                         which keeps "identical work" intact and costs most of
                         the sample to do it.

The break-even rule, unchanged since Sprint 3 and first measurable in Sprint 8:
starting cheap costs c_cheap, plus c_mid again whenever the cheap answer fails
its check, so cheap is worth starting iff

    c_cheap + (1 - p_cheap) * c_mid  <  c_mid

Usage:
    python scripts/gateway/bench/realtraffic.py --cheap <a.json> --mid <b.json>
    python scripts/gateway/bench/realtraffic.py --cheap <a> --mid <b> --json out.json
"""
from __future__ import annotations

import argparse
import json
import statistics as st
from pathlib import Path
from typing import Any

RESULTS = Path(__file__).resolve().parent / "results"


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def ceiling_of(run: dict[str, Any], given: int | None) -> int | None:
    """The output budget the run actually used.

    `--max-tokens` is recorded when it was passed. Otherwise the budget came
    from policy and is not in the file, so it is inferred from the rows
    recorded as truncated -- they stopped at it by definition.
    """
    if given:
        return given
    budgets = run.get("budgets") or sorted({r["budget"] for r in run.get("rows", [])
                                            if r.get("budget")})
    if len(budgets) == 1:
        return int(budgets[0])
    if budgets:
        return None          # a run spanning budgets has no single ceiling
    if run.get("max_tokens_override"):
        return int(run["max_tokens_override"])
    at = [r["tokens_out"] for r in run["rows"] if r.get("reason") == "truncated"]
    return max(at) if at else None


def served_rows(run: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {r["file"]: r for r in run["rows"] if r.get("tier")}


def describe(run: dict[str, Any], ceiling: int | None) -> dict[str, Any]:
    rows = list(served_rows(run).values())
    toks = [r["tokens_out"] for r in rows]
    return {
        "tier": run.get("forced_tier"),
        "run_id": run.get("run_id"),
        "requests": len(run["rows"]),
        "served": len(rows),
        "passed": sum(1 for r in rows if r.get("passed")),
        "pass_rate": sum(1 for r in rows if r.get("passed")) / len(rows) if rows else None,
        "truncated": sum(1 for r in rows if r.get("reason") == "truncated"),
        "missing_keys": sum(1 for r in rows if r.get("reason") == "missing_keys"),
        "other_reasons": sorted({r["reason"] for r in rows if r.get("reason")
                                 not in ("", None, "truncated", "missing_keys")}),
        "cost_total": sum(r["cost_usd"] for r in rows),
        "cost_mean": sum(r["cost_usd"] for r in rows) / len(rows) if rows else None,
        "latency_p50": st.median(r["latency_ms"] for r in rows) if rows else None,
        "tokens_min": min(toks) if toks else None,
        "tokens_median": st.median(toks) if toks else None,
        "tokens_max": max(toks) if toks else None,
        "ceiling": ceiling,
        "at_ceiling": sum(1 for t in toks if ceiling and t >= ceiling),
    }


def stats(rows: list[dict[str, Any]]) -> tuple[int, float | None, float | None]:
    if not rows:
        return 0, None, None
    return (len(rows),
            sum(1 for r in rows if r.get("passed")) / len(rows),
            sum(r["cost_usd"] for r in rows) / len(rows))


def break_even(c_cheap: float | None, p_cheap: float | None,
               c_mid: float | None) -> dict[str, Any] | None:
    if None in (c_cheap, p_cheap, c_mid):
        return None
    start_cheap = c_cheap + (1 - p_cheap) * c_mid
    return {"start_cheap": start_cheap, "start_mid": c_mid,
            "winner": "cheap" if start_cheap < c_mid else "mid",
            "margin": abs(start_cheap - c_mid)}


def corrections(cheap: dict[str, dict[str, Any]],
                mid: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """The four ways of taking truncation out, each applied end to end."""
    def untrunc(d): return [r for r in d.values() if r.get("reason") != "truncated"]
    all_c, all_m = list(cheap.values()), list(mid.values())
    n_c, p_c, k_c = stats(all_c)
    n_m, p_m, k_m = stats(all_m)
    _, p_cu, k_cu = stats(untrunc(cheap))
    _, p_mu, k_mu = stats(untrunc(mid))

    hurt = {f for d in (cheap, mid) for f, r in d.items() if r.get("reason") == "truncated"}
    paired = sorted((set(cheap) & set(mid)) - hurt)
    n_p, p_cp, k_cp = stats([cheap[f] for f in paired])
    _, p_mp, k_mp = stats([mid[f] for f in paired])

    return [
        {"name": "as observed", "n_cheap": n_c, "n_mid": n_m,
         "p_cheap": p_c, "p_mid": p_m, "c_cheap": k_c, "c_mid": k_m,
         "be": break_even(k_c, p_c, k_m)},
        {"name": "pass rate only (Sprint 14 as published)",
         "n_cheap": len(untrunc(cheap)), "n_mid": len(untrunc(mid)),
         "p_cheap": p_cu, "p_mid": p_mu, "c_cheap": k_c, "c_mid": k_m,
         "be": break_even(k_c, p_cu, k_m)},
        {"name": "excluded from both, unpaired",
         "n_cheap": len(untrunc(cheap)), "n_mid": len(untrunc(mid)),
         "p_cheap": p_cu, "p_mid": p_mu, "c_cheap": k_cu, "c_mid": k_mu,
         "be": break_even(k_cu, p_cu, k_mu)},
        {"name": "paired complete cases", "n_cheap": n_p, "n_mid": n_p,
         "p_cheap": p_cp, "p_mid": p_mp, "c_cheap": k_cp, "c_mid": k_mp,
         "paired_files": paired, "be": break_even(k_cp, p_cp, k_mp)},
    ]


def pct(x: float | None) -> str:
    return "--" if x is None else "%.0f%%" % (100 * x)


def money(x: float | None) -> str:
    return "--" if x is None else "$%.6f" % x


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--cheap", required=True, help="result JSON from --tier cheap")
    p.add_argument("--mid", required=True, help="result JSON from --tier mid")
    p.add_argument("--budget", type=int, default=0,
                   help="the output budget in force, if the files do not record it")
    p.add_argument("--json", help="write the computed summary here")
    args = p.parse_args()

    def resolve(name: str) -> Path:
        q = Path(name)
        return q if q.exists() else RESULTS / name

    raw = {t: load(resolve(getattr(args, t))) for t in ("cheap", "mid")}
    desc = {t: describe(raw[t], ceiling_of(raw[t], args.budget or None))
            for t in ("cheap", "mid")}
    c, m = desc["cheap"], desc["mid"]

    print("%-22s %14s %14s" % ("", c["tier"] or "?", m["tier"] or "?"))
    for label, val in [
        ("served", lambda d: "%d of %d" % (d["served"], d["requests"])),
        ("check passed", lambda d: "%d (%s)" % (d["passed"], pct(d["pass_rate"]))),
        ("truncated", lambda d: "%d" % d["truncated"]),
        ("missing keys", lambda d: "%d" % d["missing_keys"]),
        ("output tokens p50", lambda d: "%g" % d["tokens_median"]),
        ("output tokens max", lambda d: "%g" % d["tokens_max"]),
        ("at the ceiling", lambda d: "%d" % d["at_ceiling"]),
        ("total cost", lambda d: money(d["cost_total"])),
        ("mean per request", lambda d: money(d["cost_mean"])),
        ("p50 latency", lambda d: "%g ms" % d["latency_p50"]),
    ]:
        print("%-22s %14s %14s" % (label, val(c), val(m)))

    corr = corrections(served_rows(raw["cheap"]), served_rows(raw["mid"]))
    print()
    print("break-even, by how truncation is taken out")
    print("  %-38s %7s %7s %11s %11s   %s"
          % ("correction", "p_cheap", "p_mid", "start cheap", "start mid", "winner"))
    for k in corr:
        be = k["be"]
        print("  %-38s %7s %7s %11s %11s   %s"
              % (k["name"], pct(k["p_cheap"]), pct(k["p_mid"]),
                 money(be["start_cheap"]) if be else "--",
                 money(be["start_mid"]) if be else "--",
                 ("%s by %s" % (be["winner"], money(be["margin"]))) if be else "--"))

    winners = {k["be"]["winner"] for k in corr if k["be"]}
    censored = c["at_ceiling"] + m["at_ceiling"]
    total = c["served"] + m["served"]
    print()
    if censored:
        print("CENSORED: %d of %d served calls stopped at the budget." % (censored, total))
        print("  The length distribution is right-censored, so none of the pass")
        print("  rates or break-even figures above is quotable.")
        verdict = "not quotable -- censored"
    else:
        print("UNCENSORED: no served call reached the budget%s."
              % (" of %d" % c["ceiling"] if c["ceiling"] else ""))
        print("  Observed maximum %g (cheap), %g (mid). A production ceiling set"
              % (c["tokens_max"], m["tokens_max"]))
        print("  from these is set from data the ceiling did not shape.")
        verdict = "%s wins" % sorted(winners)[0] if len(winners) == 1 else "corrections disagree"
    if len(winners) > 1:
        print("  The corrections also disagree on the winner (%s), so the choice"
              % ", ".join(sorted(winners)))
        print("  of correction decides the answer. That is not a result.")

    if args.json:
        Path(args.json).write_text(json.dumps(
            {"cheap": c, "mid": m, "corrections": corr,
             "censored_calls": censored, "verdict": verdict}, indent=1), encoding="utf-8")
        print("\nwrote", args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
