"""
backtest.py — PRE_REGISTRATION.md Rule 14: mean market-adjusted returns of STRONG clusters, WATCH clusters
and all eligible buys, at 21 (primary) and 63 (secondary) trading days.

Writes reports/backtest_rule14.md (human) and logs/backtest_rule14.json (machine). Refuses to run if
either exists: Rule 14 is run once, and nothing is changed after a return has been seen.

Rule 14 as applied (PRE_REGISTRATION.md governs; `--check-rule14` compares this file with its text)
    Groups      STRONG clusters, WATCH clusters (data/verified/clusters.json, G4) and all eligible buys
                (Rules 1-6, 10, 12, recomputed with signals.eligible_buys; each buy at its own filing date).
    Outcomes    abnormal_return_21d (primary), abnormal_return_63d (secondary), as ENRICH computed them
                under Rule 7 (G3). A stored abnormal return must equal stock_return - spy_return
                (to the 8-decimal rounding ENRICH writes), or the run halts.
    Cluster     the completing filing's buys (Rule 13 clarification). Its abnormal return is the
                equal-weighted mean over those buys with price_status = priced and a closed window.
                None priced: counted as unpriced, never filled. Every completing-filing buy must be filed
                on the signal date and share one entry date after it, or the run halts.
    Windows     only window_status = closed enters a mean. Priced buys whose window is not_yet_closed or
                series_ends_before_exit are counted as "not closed".
    Test        two-sided, H0: mean = 0. Standard error of the mean clustered by entry date (main), by
                entry month and by issuer (sensitivities): CR1, variance = G/(G-1) * sum_g (sum_i e_i)^2 / N^2.
                p from the t distribution with G - 1 degrees of freedom.
    Holm        on the main (entry-date) p-values; one family of 9 per window (3 groups x 3 periods),
                family size fixed at 9. Sensitivity p-values are reported unadjusted.
    Periods     combined; Rule 11 periods by source_quarter (a buy's own; a cluster's completing filing's,
                recorded as `period` in clusters.json).
    Extras      median and share positive (abnormal return > 0), with N, N unpriced and N not closed.
    Caveats     every result table is followed by: the survivorship statement (recipe Risks), both coverage
                figures (enrich_summary.json, Rule 10), the T_strong limitation (clusters.json, Rule 13)
                and the 2026-12-07 price-exposure deviation (logs/RUN_LOG.md).

Halts (exit 1, nothing written) if: an output exists; any AGENT gate check fails (G2, G3, Rule 12, G4);
Rule 14 in code differs from PRE_REGISTRATION.md; PRE_REGISTRATION.md differs from the copy SIGNALS used;
the recomputed eligible buys differ from clusters.json; a cluster's buy is not eligible or not found.

Usage
    python backtest.py                 # run Rule 14 once
    python backtest.py --check-rule14  # compare code with Rule 14 (no data read)

Standard library only. No network.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Mapping

import signals

ROOT = Path(__file__).resolve().parent
VERIFIED = ROOT / "data" / "verified"
ENRICHED_CSV = VERIFIED / "enriched_buys.csv"
ENRICH_SUMMARY = VERIFIED / "enrich_summary.json"
FUND_CSV = VERIFIED / "fund_lookup.csv"
CLUSTERS_JSON = VERIFIED / "clusters.json"
PREREG = ROOT / "PRE_REGISTRATION.md"
RECIPE = ROOT / "recipes" / "insider-signal-agent.md"
OUT_MD = ROOT / "reports" / "backtest_rule14.md"
OUT_JSON = ROOT / "logs" / "backtest_rule14.json"

# ----------------------------------------------------------------------- Rule 14 values

WINDOWS = ("21d", "63d")                            # primary, secondary (Rule 7)
WINDOW_DAYS = {"21d": 21, "63d": 63}
WINDOW_ROLE = {"21d": "primary", "63d": "secondary"}
GROUPS = ("STRONG", "WATCH", "all_eligible_buys")
PERIOD_NAMES = ("combined",) + tuple(name for name, _, _ in signals.PERIODS)
PERIOD_LABEL = {"combined": "Combined", "2023q2-2024q2": "2023 Q2 – 2024 Q2", "2024q3-2026q3": "2024 Q3 – 2026 Q3"}
CLUSTER_BY = ("entry_date", "entry_month", "issuer")   # first = main
MAIN_CLUSTER_BY = CLUSTER_BY[0]
HOLM_FAMILY_SIZE = 9                                # 3 groups x 3 periods, per window
CLOSED = "closed"
PRICED = "priced"
ABNORMAL_TOLERANCE = 2e-8                           # ENRICH writes each return to 8 decimals

RETURN_COLUMNS = ("accession_number", "nonderiv_trans_sk", "issuer_cik", "filing_date", "source_quarter",
                  "price_status", "entry_date") + tuple(
    f"{k}_{w}" for w in WINDOWS for k in ("window_status", "abnormal_return", "stock_return", "spy_return"))

PRICE_EXPOSURE_NOTE = (
    "Deviation (2026-12-07, logs/RUN_LOG.md): before this backtest, one buy's entry price and 21-day and "
    "63-day exit prices (filing 0000950170-25-077397, 1 of 78,495 buys) were printed during the G6 review; "
    "no return was printed or computed.")


class BacktestError(Exception):
    exit_code = 1


# ----------------------------------------------------------------------- statistics

def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the regularized incomplete beta (modified Lentz)."""
    tiny, eps = 1e-300, 1e-15
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 10000):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > tiny else tiny)
        c = 1.0 + aa / c
        c = c if abs(c) > tiny else tiny
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            return h
    raise BacktestError("incomplete beta did not converge")


def betainc(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbt = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    if x < (a + 1.0) / (a + b + 2.0):
        return math.exp(lbt) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lbt) * _betacf(b, a, 1.0 - x) / b


def t_two_sided_p(t: float, df: float) -> float:
    """P(|T| >= |t|) for Student's t with df degrees of freedom."""
    return betainc(df / 2.0, 0.5, df / (df + t * t))


def clustered_mean_test(values: list[float], keys: list) -> dict:
    """Mean, CR1 clustered SE, t, df = G - 1, two-sided p. No SE with fewer than 2 clusters."""
    n = len(values)
    if n != len(keys):
        raise BacktestError("values and cluster keys differ in length")
    out = {"n": n, "n_clusters": len(set(keys)), "mean": None, "se": None, "t": None, "df": None, "p": None}
    if n == 0:
        return out
    mean = math.fsum(values) / n
    out["mean"] = mean
    g = out["n_clusters"]
    if g < 2:
        return out
    sums: dict = defaultdict(list)
    for v, k in zip(values, keys):
        sums[k].append(v - mean)
    meat = math.fsum(math.fsum(e) ** 2 for e in sums.values())
    var = g / (g - 1) * meat / (n * n)
    se = math.sqrt(var)
    out["se"], out["df"] = se, g - 1
    if se > 0:
        out["t"] = mean / se
        out["p"] = t_two_sided_p(out["t"], g - 1)
    return out


def holm(pvals: list, m: int = HOLM_FAMILY_SIZE) -> list:
    """Holm step-down adjusted p-values. Missing tests stay missing; the family size stays m."""
    have = sorted((p, i) for i, p in enumerate(pvals) if p is not None)
    if len(have) > m:
        raise BacktestError(f"{len(have)} tests in a Holm family of {m}")
    out: list = [None] * len(pvals)
    running = 0.0
    for j, (p, i) in enumerate(have):
        running = max(running, min(1.0, (m - j) * p))
        out[i] = running
    return out


def median(values: list[float]):
    if not values:
        return None
    s = sorted(values)
    k = len(s) // 2
    return s[k] if len(s) % 2 else (s[k - 1] + s[k]) / 2


def share_positive(values: list[float]):
    return sum(v > 0 for v in values) / len(values) if values else None


# ----------------------------------------------------------------------- observations

def buy_id(row: Mapping) -> str:
    return f"{row['accession_number']}#{row['nonderiv_trans_sk']}"


def buy_outcome(row: Mapping, w: str) -> tuple:
    """('closed', abnormal return, entry date) | ('not_closed', None, entry date) | ('unpriced', None, None)."""
    if row["price_status"] != PRICED:
        return ("unpriced", None, None)
    if row[f"window_status_{w}"] != CLOSED:
        return ("not_closed", None, row["entry_date"])
    return ("closed", float(row[f"abnormal_return_{w}"]), row["entry_date"])


def buy_observations(rows: Iterable[Mapping], w: str) -> tuple[list[dict], dict]:
    obs, counts = [], {"n_units": 0, "n_unpriced": 0, "n_not_closed": 0}
    for r in rows:
        counts["n_units"] += 1
        st, val, entry = buy_outcome(r, w)
        if st == "unpriced":
            counts["n_unpriced"] += 1
        elif st == "not_closed":
            counts["n_not_closed"] += 1
        else:
            obs.append({"value": val, "entry_date": entry, "issuer": r["issuer_cik"]})
    return obs, counts


def cluster_outcome(c: Mapping, ret_by_id: Mapping[str, Mapping], w: str) -> tuple:
    """The completing filing's priced closed buys, equal-weighted (Rule 14)."""
    comp = [m for m in c["members_at_signal"] if m["accession"] == c["completing_accession"]]
    if len(comp) != 1:
        raise BacktestError(f"{c['cluster_id']}: completing filing {c['completing_accession']} not among its members")
    rows = []
    for bid in comp[0]["buys"]:
        if bid not in ret_by_id:
            raise BacktestError(f"{c['cluster_id']}: buy {bid} is not an eligible buy")
        r = ret_by_id[bid]
        if r["filing_date"] != c["signal_date"]:
            raise BacktestError(f"{c['cluster_id']}: completing buy {bid} filed {r['filing_date']}, signal {c['signal_date']}")
        rows.append(r)
    outs = [buy_outcome(r, w) for r in rows]
    priced = [o for o in outs if o[0] != "unpriced"]
    if not priced:
        return ("unpriced", None, None)
    entries = {o[2] for o in priced}
    if len(entries) != 1:
        raise BacktestError(f"{c['cluster_id']}: completing buys have entry dates {sorted(entries)}")
    entry = entries.pop()
    if not entry > c["signal_date"]:
        raise BacktestError(f"{c['cluster_id']}: entry {entry} is not after the signal date {c['signal_date']}")
    closed = [o[1] for o in priced if o[0] == "closed"]
    if not closed:
        return ("not_closed", None, entry)
    return ("closed", math.fsum(closed) / len(closed), entry)


def _cluster_key(how: str, entry: str, issuer: str) -> str:
    return {"entry_date": entry, "entry_month": entry[:7], "issuer": issuer}[how]


def _cell(units: list[dict]) -> dict:
    vals = [u["value"] for u in units if u["status"] == "closed"]
    closed = [u for u in units if u["status"] == "closed"]
    cell = {"n_units": len(units), "n": len(vals),
            "n_unpriced": sum(u["status"] == "unpriced" for u in units),
            "n_not_closed": sum(u["status"] == "not_closed" for u in units),
            "mean": (math.fsum(vals) / len(vals)) if vals else None,
            "median": median(vals), "share_positive": share_positive(vals),
            "tests": {how: clustered_mean_test(vals, [_cluster_key(how, u["entry"], u["issuer"]) for u in closed])
                      for how in CLUSTER_BY}}
    return cell


def backtest(rows: list[Mapping], clusters: list[Mapping]) -> dict:
    """rows: every eligible buy with its return columns. clusters: clusters.json's clusters."""
    ret_by_id = {buy_id(r): r for r in rows}
    if len(ret_by_id) != len(rows):
        raise BacktestError("duplicate buy ids among eligible buys")
    res: dict = {}
    for w in WINDOWS:
        units: dict[str, list[dict]] = {g: [] for g in GROUPS}
        for r in rows:
            st, val, entry = buy_outcome(r, w)
            units["all_eligible_buys"].append({"status": st, "value": val, "entry": entry, "issuer": r["issuer_cik"],
                                               "period": signals.period_of(r["source_quarter"])})
        for c in clusters:
            if c["label"] not in ("STRONG", "WATCH"):
                raise BacktestError(f"{c['cluster_id']}: label {c['label']!r}")
            st, val, entry = cluster_outcome(c, ret_by_id, w)
            units[c["label"]].append({"status": st, "value": val, "entry": entry, "issuer": c["issuer_cik"],
                                      "period": c["period"], "cluster_id": c["cluster_id"]})
        grid = {p: {g: _cell([u for u in units[g] if p == "combined" or u["period"] == p]) for g in GROUPS}
                for p in PERIOD_NAMES}
        order = [(p, g) for p in PERIOD_NAMES for g in GROUPS]
        adj = holm([grid[p][g]["tests"][MAIN_CLUSTER_BY]["p"] for p, g in order])
        for (p, g), a in zip(order, adj):
            grid[p][g]["p_holm"] = a
        res[w] = grid
    return res


# ----------------------------------------------------------------------- caveats and report

CAVEAT_KEYS = ("survivorship", "coverage", "t_strong", "price_exposure")


def caveats(recipe: Path, enrich_summary: Mapping, t_strong_limitation: str) -> dict:
    risks = signals._section(recipe.read_text(encoding="utf-8"), "Risks")
    surv = [ln[2:].strip() for ln in risks.splitlines() if ln.startswith("- Survivorship risk:")]
    if len(surv) != 1:
        raise BacktestError("recipe Risks: expected one '- Survivorship risk:' line")
    cov = enrich_summary["findings"]["coverage"]["all"]
    byp = enrich_summary["findings"]["coverage_by_period"]
    p1, p2 = byp["2023 Q2 – 2024 Q2"], byp["2024 Q3 – 2026 Q3"]
    coverage = (f"Price coverage (Rule 10, both figures): over in-scope buys {cov['pct_in_scope']}% "
                f"(2023 Q2 – 2024 Q2 {p1['pct_in_scope']}%, 2024 Q3 – 2026 Q3 {p2['pct_in_scope']}%); "
                f"over all buys {cov['pct_in_scope_over_all']}% ({p1['pct_in_scope_over_all']}%, "
                f"{p2['pct_in_scope_over_all']}%).")
    if not t_strong_limitation:
        raise BacktestError("clusters.json: no t_strong_limitation")
    return {"survivorship": surv[0], "coverage": coverage,
            "t_strong": f"T_strong limitation (Rule 13): {t_strong_limitation}.",
            "price_exposure": PRICE_EXPOSURE_NOTE}


def _caveat_block(cav: Mapping) -> str:
    return "\n".join(["> **Caveats (with every result).**"] + [f"> - {cav[k]}" for k in CAVEAT_KEYS])


def _pct(x, places=2):
    return "—" if x is None else f"{x * 100:.{places}f}%"


def _num(x, places=4):
    return "—" if x is None else f"{x:.{places}f}"


def _p(x):
    return "—" if x is None else (f"{x:.4f}" if x >= 0.0001 else "< 0.0001")


def render_markdown(results: Mapping, cav: Mapping, meta: Mapping) -> str:
    missing = [k for k in CAVEAT_KEYS if not cav.get(k)]
    if missing:
        raise BacktestError(f"caveat(s) missing: {missing}")
    block = _caveat_block(cav)
    out = ["# Backtest — PRE_REGISTRATION.md Rule 14", "",
           *[f"- {k}: {v}" for k, v in meta.items()], "",
           "Abnormal return = stock return − SPY return over identical dates (Rule 7). Two-sided tests of mean = 0. "
           "Main SE clustered by entry date; Holm over the 9 main tests of each window. "
           "This is research, not financial advice.", ""]
    for w in WINDOWS:
        out += [f"## {WINDOW_DAYS[w]}-trading-day abnormal return ({WINDOW_ROLE[w]})", ""]
        out += ["| Period | Group | N units | N (closed) | N unpriced | N not closed | Mean | SE (entry date) | t | df | "
                "p | p (Holm) | Median | Share > 0 |",
                "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for p in PERIOD_NAMES:
            for g in GROUPS:
                c = results[w][p][g]
                m = c["tests"][MAIN_CLUSTER_BY]
                out.append(f"| {PERIOD_LABEL[p]} | {g} | {c['n_units']:,} | {c['n']:,} | {c['n_unpriced']:,} | "
                           f"{c['n_not_closed']:,} | {_pct(c['mean'])} | {_pct(m['se'])} | {_num(m['t'], 2)} | "
                           f"{m['df'] if m['df'] is not None else '—'} | {_p(m['p'])} | {_p(c['p_holm'])} | "
                           f"{_pct(c['median'])} | {_pct(c['share_positive'], 1)} |")
        out += ["", block, ""]
        out += [f"### {WINDOW_DAYS[w]}-day sensitivities: SE clustered by entry month and by issuer (p unadjusted)", ""]
        out += ["| Period | Group | Mean | SE (month) | clusters | p (month) | SE (issuer) | clusters | p (issuer) |",
                "|---|---|---|---|---|---|---|---|---|"]
        for p in PERIOD_NAMES:
            for g in GROUPS:
                c = results[w][p][g]
                mo, iss = c["tests"]["entry_month"], c["tests"]["issuer"]
                out.append(f"| {PERIOD_LABEL[p]} | {g} | {_pct(c['mean'])} | {_pct(mo['se'])} | {mo['n_clusters']:,} | "
                           f"{_p(mo['p'])} | {_pct(iss['se'])} | {iss['n_clusters']:,} | {_p(iss['p'])} |")
        out += ["", block, ""]
    return "\n".join(out).rstrip() + "\n"


# ----------------------------------------------------------------------- Rule 14 vs code

def check_rule14(path: Path = PREREG) -> list[dict]:
    sec = signals._section(path.read_text(encoding="utf-8"), "Rule 14 — backtest")
    w1, w2 = WINDOW_DAYS["21d"], WINDOW_DAYS["63d"]

    def row(name):
        r = signals._row(sec, name)
        return " ".join(r[1:]) if r else ""

    checks = [
        ("Groups", ["**STRONG** clusters", "**WATCH** clusters", "**all eligible buys**"]),
        ("Primary outcome", [f"mean {w1}-trading-day abnormal return"]),
        ("Secondary outcome", [f"mean {w2}-trading-day abnormal return"]),
        ("Cluster return", ["completing filing", "equal-weighted mean", "priced buys", "never filled"]),
        ("Windows", [f"window_status = {CLOSED}"]),
        ("Test", ["two-sided", "mean abnormal return = 0"]),
        ("Standard errors", ["**clustered by entry date**", "**entry month**", "**issuer**"]),
        ("p-values", ["**unadjusted and Holm-adjusted**", f"**{HOLM_FAMILY_SIZE} primary {w1}-day tests**",
                      f"**{HOLM_FAMILY_SIZE} secondary {w2}-day tests**", f"{len(GROUPS)} groups × {len(PERIOD_NAMES)} periods"]),
        ("Descriptive extras", ["median", "share positive", "N unpriced"]),
        ("Periods", ["**combined**", PERIOD_LABEL["2023q2-2024q2"], PERIOD_LABEL["2024q3-2026q3"]]),
        ("Caveat", ["survivorship", "both coverage figures", "T_strong limitation", "**every**"]),
    ]
    out = []
    for item, needles in checks:
        text = row(item)
        miss = [n for n in needles if n not in text]
        out.append({"item": f"Rule 14 {item}", "ok": bool(text) and not miss,
                    "detail": "row missing" if not text else (f"not found: {miss}" if miss else "match")})
    return out


# ----------------------------------------------------------------------- run

def refuse_existing(paths: Iterable[Path]) -> None:
    there = [str(p.name) for p in paths if p.exists()]
    if there:
        raise BacktestError(f"refusing to overwrite {there}: Rule 14 is run once")


def require_gates(checks: list[dict]) -> None:
    bad = [c["check"] for c in checks if not c["passed"]]
    if bad:
        raise BacktestError("gate check(s) failed: " + "; ".join(bad))


def check_abnormal(row: Mapping) -> None:
    for w in WINDOWS:
        if row["price_status"] == PRICED and row[f"window_status_{w}"] == CLOSED:
            a, s, m = (float(row[f"{k}_{w}"]) for k in ("abnormal_return", "stock_return", "spy_return"))
            if abs(a - (s - m)) > ABNORMAL_TOLERANCE:
                raise BacktestError(f"{buy_id(row)}: abnormal_return_{w} is not stock - SPY")


def _read_return_rows(path: Path, ids: set[str]) -> list[dict]:
    csv.field_size_limit(1 << 30)
    out = []
    with open(path, newline="", encoding="utf-8") as fh:
        rd = csv.reader(fh)
        header = next(rd)
        idx = [(c, header.index(c)) for c in RETURN_COLUMNS]
        for row in rd:
            r = {c: row[i] for c, i in idx}
            if buy_id(r) in ids:
                out.append(r)
    return out


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.stem}-", suffix=path.suffix)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.chmod(tmp, 0o644)
    os.replace(tmp, path)


def run() -> dict:
    refuse_existing([OUT_MD, OUT_JSON])
    import langgraph_pipeline as lp                       # the AGENT gate: G2, G3, Rule 12, G4
    gates = lp.gate_checks(lp.Paths())
    require_gates(gates)
    r14 = check_rule14(PREREG)
    if not all(r["ok"] for r in r14):
        raise BacktestError("Rule 14 differs from code: " + "; ".join(r["item"] for r in r14 if not r["ok"]))
    cj = json.loads(CLUSTERS_JSON.read_text(encoding="utf-8"))
    prereg_sha = signals.sha256_file(PREREG)
    if cj["inputs"]["PRE_REGISTRATION.md"] != prereg_sha:
        raise BacktestError("PRE_REGISTRATION.md changed since SIGNALS (clusters.json inputs)")

    # eligible buys, without reading any return column (signals.read_buys refuses them)
    eligible, funnel = signals.eligible_buys(signals.read_buys(ENRICHED_CSV), signals.read_fund(FUND_CSV))
    if len(eligible) != cj["summary"]["combined"]["eligible_buys"]:
        raise BacktestError(f"eligible buys {len(eligible)} != clusters.json {cj['summary']['combined']['eligible_buys']}")
    for name, _, _ in signals.PERIODS:
        n = sum(signals.period_of(b["source_quarter"]) == name for b in eligible)
        if n != cj["summary"][name]["eligible_buys"]:
            raise BacktestError(f"eligible buys in {name}: {n} != clusters.json")
    ids = {buy_id(b) for b in eligible}
    for c in cj["clusters"]:
        for m in c["members_at_signal"] + c["members_after_signal"]:
            stray = [b for b in m["buys"] if b not in ids]
            if stray:
                raise BacktestError(f"{c['cluster_id']}: buys {stray[:3]} are not eligible")

    # returns: read here for the first time
    rows = _read_return_rows(ENRICHED_CSV, ids)
    if len(rows) != len(ids):
        raise BacktestError(f"{len(ids) - len(rows)} eligible buys not found in enriched_buys.csv")
    for r in rows:
        check_abnormal(r)
    results = backtest(rows, cj["clusters"])

    cav = caveats(RECIPE, json.loads(ENRICH_SUMMARY.read_text(encoding="utf-8")), cj["t_strong_limitation"])
    inputs = {"enriched_buys.csv": signals.sha256_file(ENRICHED_CSV), "clusters.json": signals.sha256_file(CLUSTERS_JSON),
              "fund_lookup.csv": signals.sha256_file(FUND_CSV), "PRE_REGISTRATION.md": prereg_sha}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    meta = {"Run at": now, "Script": f"backtest.py `{signals.sha256_file(Path(__file__))[:12]}…`",
            **{f"`{k}`": f"`{v[:12]}…`" for k, v in inputs.items()},
            "T_strong": str(cj["t_strong"]), "Gate checks": f"{sum(g['passed'] for g in gates)} of {len(gates)} pass",
            "Rule 14 vs code": f"{sum(r['ok'] for r in r14)} of {len(r14)} match"}
    doc = {"generated_at": now, "script": "backtest.py", "script_sha256": signals.sha256_file(Path(__file__)),
           "inputs": inputs, "gate_checks": gates, "rule14_checks": r14, "t_strong": cj["t_strong"],
           "caveats": cav, "results": results, "eligible_buys": len(eligible)}
    _write(OUT_JSON, json.dumps(doc, indent=1, sort_keys=True, default=signals._json_default) + "\n")
    _write(OUT_MD, render_markdown(results, cav, meta))
    return doc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Rule 14 backtest (run once).")
    ap.add_argument("--check-rule14", action="store_true", help="compare code with Rule 14; read no data")
    args = ap.parse_args(argv)
    if args.check_rule14:
        res = check_rule14(PREREG)
        for r in res:
            print(f"{'PASS' if r['ok'] else 'FAIL'}  {r['item']}: {r['detail']}")
        return 0 if all(r["ok"] for r in res) else 1
    try:
        run()
    except BacktestError as err:
        print(f"backtest: HALT: {err}", file=sys.stderr)
        return err.exit_code
    print(f"backtest: wrote {OUT_MD.relative_to(ROOT)} and {OUT_JSON.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
