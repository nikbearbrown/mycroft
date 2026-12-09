"""
backtest.py (PRE_REGISTRATION.md Rule 14): every calculation on synthetic data.

Pinned here:
  - two-sided p-values from the t distribution with G - 1 degrees of freedom: exact against the closed
    forms for 1 and 2 degrees of freedom, symmetric in the sign of t, near the normal for large df;
  - the clustered standard error of a mean (CR1: G / (G - 1) small-sample factor): a hand-computed
    two-cluster case, singleton clusters = the ordinary s / sqrt(n), order does not matter, one
    cluster has no standard error;
  - Holm step-down: a textbook case, monotone, capped at 1, family size fixed at 9 even when a test
    is missing, a missing test stays missing;
  - median (even and odd n) and share positive (strictly > 0);
  - a buy's outcome: priced and closed enters; unpriced, not_yet_closed and series_ends_before_exit
    never enter and are counted;
  - a cluster's return: the completing filing only, the equal-weighted mean of its priced closed buys,
    a cluster with none priced is unpriced (never 0), a completing filing not on the signal date or
    with two entry dates halts;
  - the grid: 3 groups x 3 periods per window; a cluster's period is its own `period` field (Rule 13
    clarification), a buy's is its source_quarter; Holm runs over the 9 main tests of one window only;
    sensitivities use entry month and issuer;
  - the report: every table carries the four caveats; no return appears before the caveats are known;
  - Rule 14 values in code match PRE_REGISTRATION.md; a changed registered value fails;
  - run(): halts with nothing written if a gate check fails, if the output already exists, or if a
    stored abnormal return is not stock return - SPY return.

No network. Data are synthetic.
"""

from __future__ import annotations

import json
import math
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import backtest as bt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


# ----------------------------------------------------------------------- helpers

def ret_row(acc, sk, *, issuer="0000000001", filing="2025-01-02", quarter="2025q1", status="priced",
            entry="2025-01-03", w21="closed", ar21=0.01, w63="closed", ar63=0.02, spy21=0.0, spy63=0.0):
    def s(x):
        return "" if x is None else repr(x)
    priced = status == "priced"
    return {
        "accession_number": acc, "nonderiv_trans_sk": str(sk), "issuer_cik": issuer, "filing_date": filing,
        "source_quarter": quarter, "price_status": status, "entry_date": entry if priced else "",
        "window_status_21d": w21 if priced else "no_entry_price",
        "abnormal_return_21d": s(ar21) if priced and w21 == "closed" else "",
        "stock_return_21d": s(ar21 + spy21) if priced and w21 == "closed" else "",
        "spy_return_21d": s(spy21) if priced and w21 == "closed" else "",
        "window_status_63d": w63 if priced else "no_entry_price",
        "abnormal_return_63d": s(ar63) if priced and w63 == "closed" else "",
        "stock_return_63d": s(ar63 + spy63) if priced and w63 == "closed" else "",
        "spy_return_63d": s(spy63) if priced and w63 == "closed" else "",
    }


def cluster(cid, label, *, issuer="0000000001", signal="2025-01-02", period="2024q3-2026q3", completing="A1",
            members=None):
    members = members if members is not None else [{"accession": "A1", "filing_date": signal, "buys": ["A1#1"]}]
    return {"cluster_id": cid, "label": label, "issuer_cik": issuer, "signal_date": signal, "period": period,
            "completing_accession": completing, "members_at_signal": members}


def by_id(rows):
    return {bt.buy_id(r): r for r in rows}


# ----------------------------------------------------------------------- t distribution

class TDistribution(unittest.TestCase):
    def test_df1_closed_form(self):
        for t in (0.3, 1.0, 2.0, 7.5):
            self.assertAlmostEqual(bt.t_two_sided_p(t, 1), 1 - 2 / math.pi * math.atan(t), places=10)

    def test_df2_closed_form(self):
        for t in (0.3, 1.0, 2.0, 7.5):
            self.assertAlmostEqual(bt.t_two_sided_p(t, 2), 1 - t / math.sqrt(2 + t * t), places=10)

    def test_symmetric_and_zero(self):
        self.assertAlmostEqual(bt.t_two_sided_p(-2.1, 9), bt.t_two_sided_p(2.1, 9), places=12)
        self.assertAlmostEqual(bt.t_two_sided_p(0.0, 9), 1.0, places=12)

    def test_known_critical_value(self):
        self.assertAlmostEqual(bt.t_two_sided_p(2.228138852, 10), 0.05, places=6)

    def test_large_df_near_normal(self):
        self.assertAlmostEqual(bt.t_two_sided_p(1.959963985, 10**6), 0.05, places=4)


# ----------------------------------------------------------------------- clustered SE

class ClusteredMean(unittest.TestCase):
    def test_hand_computed_two_clusters(self):
        # mean 3; residuals -2, -1, 0, 3; cluster sums -3, 3; var = 2/1 * 18 / 16 = 2.25; se 1.5; t 2; df 1
        r = bt.clustered_mean_test([1.0, 2.0, 3.0, 6.0], ["a", "a", "b", "b"])
        self.assertEqual((r["n"], r["n_clusters"], r["df"]), (4, 2, 1))
        self.assertAlmostEqual(r["mean"], 3.0)
        self.assertAlmostEqual(r["se"], 1.5)
        self.assertAlmostEqual(r["t"], 2.0)
        self.assertAlmostEqual(r["p"], 1 - 2 / math.pi * math.atan(2.0), places=10)

    def test_singletons_equal_ordinary_se(self):
        v = [0.5, -1.0, 2.0, 0.25, 3.0]
        r = bt.clustered_mean_test(v, list("abcde"))
        m = sum(v) / len(v)
        s = math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))
        self.assertAlmostEqual(r["se"], s / math.sqrt(len(v)), places=12)

    def test_order_does_not_matter(self):
        v, k = [1.0, 4.0, -2.0, 0.5, 3.0, 1.5], ["x", "y", "x", "z", "y", "z"]
        a = bt.clustered_mean_test(v, k)
        b = bt.clustered_mean_test(v[::-1], k[::-1])
        self.assertAlmostEqual(a["se"], b["se"], places=12)

    def test_clustering_changes_se(self):
        v = [1.0, 1.1, -1.0, -0.9, 0.2, 0.3]
        self.assertNotAlmostEqual(bt.clustered_mean_test(v, list("aabbcc"))["se"],
                                  bt.clustered_mean_test(v, list("abcdef"))["se"], places=6)

    def test_one_cluster_or_empty(self):
        r = bt.clustered_mean_test([1.0, 2.0], ["a", "a"])
        self.assertIsNone(r["se"])
        self.assertIsNone(r["p"])
        self.assertAlmostEqual(r["mean"], 1.5)
        e = bt.clustered_mean_test([], [])
        self.assertEqual(e["n"], 0)
        self.assertIsNone(e["mean"])


# ----------------------------------------------------------------------- Holm

class Holm(unittest.TestCase):
    def test_textbook(self):
        got = bt.holm([0.01, 0.04, 0.03, 0.005], m=4)
        for g, e in zip(got, [0.03, 0.06, 0.06, 0.02]):
            self.assertAlmostEqual(g, e)

    def test_monotone_and_capped(self):
        got = bt.holm([0.02, 0.021, 0.5, 0.9], m=4)
        order = sorted(range(4), key=lambda i: [0.02, 0.021, 0.5, 0.9][i])
        adj = [got[i] for i in order]
        self.assertEqual(adj, sorted(adj))
        self.assertLessEqual(max(got), 1.0)
        self.assertAlmostEqual(got[3], 1.0)

    def test_family_size_fixed_at_nine(self):
        p = [0.001, None, 0.01] + [0.5] * 6
        got = bt.holm(p)
        self.assertIsNone(got[1])
        self.assertAlmostEqual(got[0], 0.009)          # 9 x 0.001
        self.assertAlmostEqual(got[2], 0.08)           # 8 x 0.01

    def test_default_family_is_nine(self):
        self.assertEqual(bt.HOLM_FAMILY_SIZE, 9)


# ----------------------------------------------------------------------- descriptive

class Descriptive(unittest.TestCase):
    def test_median(self):
        self.assertAlmostEqual(bt.median([3.0, 1.0, 2.0]), 2.0)
        self.assertAlmostEqual(bt.median([4.0, 1.0, 3.0, 2.0]), 2.5)
        self.assertIsNone(bt.median([]))

    def test_share_positive_is_strict(self):
        self.assertAlmostEqual(bt.share_positive([0.0, 0.1, -0.1, 0.2]), 0.5)
        self.assertIsNone(bt.share_positive([]))


# ----------------------------------------------------------------------- buys

class BuyOutcome(unittest.TestCase):
    def test_states(self):
        self.assertEqual(bt.buy_outcome(ret_row("A", 1, ar21=0.03), "21d"), ("closed", 0.03, "2025-01-03"))
        self.assertEqual(bt.buy_outcome(ret_row("A", 1, status="no_data"), "21d")[0], "unpriced")
        self.assertEqual(bt.buy_outcome(ret_row("A", 1, w63="not_yet_closed"), "63d")[0], "not_closed")
        self.assertEqual(bt.buy_outcome(ret_row("A", 1, w21="series_ends_before_exit"), "21d")[0], "not_closed")

    def test_buy_observations_counts(self):
        rows = [ret_row("A", 1, ar21=0.1), ret_row("B", 1, status="no_data"),
                ret_row("C", 1, w21="series_ends_before_exit"), ret_row("D", 1, ar21=-0.2)]
        obs, counts = bt.buy_observations(rows, "21d")
        self.assertEqual(sorted(o["value"] for o in obs), [-0.2, 0.1])
        self.assertEqual(counts, {"n_units": 4, "n_unpriced": 1, "n_not_closed": 1})


# ----------------------------------------------------------------------- clusters

class ClusterReturn(unittest.TestCase):
    def test_completing_filing_only_equal_weighted(self):
        rows = [ret_row("A1", 1, ar21=0.10), ret_row("A1", 2, ar21=0.00), ret_row("A1", 3, status="no_data"),
                ret_row("A2", 1, ar21=0.90)]                        # another filing on the signal date
        c = cluster("C1", "STRONG", members=[{"accession": "A1", "filing_date": "2025-01-02", "buys": ["A1#1", "A1#2", "A1#3"]},
                                             {"accession": "A2", "filing_date": "2025-01-02", "buys": ["A2#1"]}])
        st, val, entry = bt.cluster_outcome(c, by_id(rows), "21d")
        self.assertEqual(st, "closed")
        self.assertAlmostEqual(val, 0.05)                           # (0.10 + 0.00) / 2, A2 not used
        self.assertEqual(entry, "2025-01-03")

    def test_none_priced_is_unpriced_never_zero(self):
        rows = [ret_row("A1", 1, status="no_data")]
        st, val, _ = bt.cluster_outcome(cluster("C1", "WATCH"), by_id(rows), "21d")
        self.assertEqual((st, val), ("unpriced", None))

    def test_not_closed(self):
        rows = [ret_row("A1", 1, w63="not_yet_closed")]
        self.assertEqual(bt.cluster_outcome(cluster("C1", "WATCH"), by_id(rows), "63d")[0], "not_closed")

    def test_completing_filing_must_be_on_signal_date(self):
        rows = [ret_row("A1", 1, filing="2025-01-01")]
        with self.assertRaises(bt.BacktestError):
            bt.cluster_outcome(cluster("C1", "WATCH"), by_id(rows), "21d")

    def test_entry_after_signal_date(self):
        rows = [ret_row("A1", 1, entry="2025-01-02")]
        with self.assertRaises(bt.BacktestError):
            bt.cluster_outcome(cluster("C1", "WATCH"), by_id(rows), "21d")

    def test_two_entry_dates_halt(self):
        rows = [ret_row("A1", 1), ret_row("A1", 2, entry="2025-01-06")]
        c = cluster("C1", "WATCH", members=[{"accession": "A1", "filing_date": "2025-01-02", "buys": ["A1#1", "A1#2"]}])
        with self.assertRaises(bt.BacktestError):
            bt.cluster_outcome(c, by_id(rows), "21d")


# ----------------------------------------------------------------------- the grid

def grid_fixture():
    """Two periods; clusters and buys with known values."""
    rows = []
    clusters = []
    # 2024q3-2026q3: STRONG clusters on 3 entry dates; completing quarter 2024q3, anchor-like data in 2024q2
    for i, (ar, ent, iss) in enumerate([(0.10, "2025-01-03", "I1"), (0.20, "2025-01-03", "I2"),
                                        (0.05, "2025-02-04", "I1"), (-0.01, "2025-03-05", "I3")]):
        acc = f"S{i}"
        rows.append(ret_row(acc, 1, issuer=iss, entry=ent, filing=_prev(ent), quarter="2024q3", ar21=ar, ar63=2 * ar))
        clusters.append(cluster(f"CS{i}", "STRONG", issuer=iss, signal=_prev(ent), period="2024q3-2026q3", completing=acc,
                                members=[{"accession": acc, "filing_date": _prev(ent), "buys": [f"{acc}#1"]}]))
    # 2023q2-2024q2: WATCH clusters
    for i, (ar, ent, iss) in enumerate([(-0.05, "2023-06-02", "I4"), (0.01, "2023-07-04", "I5"), (0.02, "2023-07-04", "I6")]):
        acc = f"W{i}"
        rows.append(ret_row(acc, 1, issuer=iss, entry=ent, filing=_prev(ent), quarter="2023q2", ar21=ar, ar63=ar))
        clusters.append(cluster(f"CW{i}", "WATCH", issuer=iss, signal=_prev(ent), period="2023q2-2024q2", completing=acc,
                                members=[{"accession": acc, "filing_date": _prev(ent), "buys": [f"{acc}#1"]}]))
    # an unpriced WATCH cluster
    rows.append(ret_row("WU", 1, status="no_data", quarter="2023q3", filing="2023-08-01"))
    clusters.append(cluster("CWU", "WATCH", signal="2023-08-01", period="2023q2-2024q2", completing="WU",
                            members=[{"accession": "WU", "filing_date": "2023-08-01", "buys": ["WU#1"]}]))
    # a SKIP buy (eligible, not in a cluster)
    rows.append(ret_row("K", 1, issuer="I7", entry="2025-04-02", filing="2025-04-01", quarter="2025q2", ar21=0.30))
    return rows, clusters


def _prev(d):
    from datetime import date, timedelta
    return (date.fromisoformat(d) - timedelta(days=1)).isoformat()


class Grid(unittest.TestCase):
    def setUp(self):
        self.rows, self.clusters = grid_fixture()
        self.res = bt.backtest(self.rows, self.clusters)

    def cell(self, w, period, group):
        return self.res[w][period][group]

    def test_shape(self):
        for w in ("21d", "63d"):
            self.assertEqual(set(self.res[w]), {"combined", "2023q2-2024q2", "2024q3-2026q3"})
            for p in self.res[w].values():
                self.assertEqual(set(p), {"STRONG", "WATCH", "all_eligible_buys"})

    def test_cluster_values_and_periods(self):
        s = self.cell("21d", "2024q3-2026q3", "STRONG")
        self.assertEqual(s["n"], 4)
        self.assertAlmostEqual(s["mean"], (0.10 + 0.20 + 0.05 - 0.01) / 4)
        self.assertEqual(self.cell("21d", "2023q2-2024q2", "STRONG")["n"], 0)
        w = self.cell("21d", "2023q2-2024q2", "WATCH")
        self.assertEqual((w["n"], w["n_unpriced"], w["n_units"]), (3, 1, 4))
        self.assertEqual(self.cell("21d", "combined", "WATCH")["n_unpriced"], 1)

    def test_cluster_period_from_cluster_field(self):
        rows, cl = grid_fixture()
        cl[0]["period"] = "2023q2-2024q2"                    # completing filing's period differs from its row's quarter
        res = bt.backtest(rows, cl)
        self.assertEqual(res["21d"]["2023q2-2024q2"]["STRONG"]["n"], 1)

    def test_all_eligible_buys_each_own_return(self):
        a = self.cell("21d", "combined", "all_eligible_buys")
        # 7 priced cluster buys + SKIP buy K (0.30) + 1 unpriced buy = 9 eligible buys, 8 closed
        self.assertEqual((a["n"], a["n_unpriced"], a["n_units"]), (8, 1, 9))
        vals = [0.10, 0.20, 0.05, -0.01, -0.05, 0.01, 0.02, 0.30]
        self.assertAlmostEqual(a["mean"], sum(vals) / 8)
        self.assertEqual(self.cell("21d", "2024q3-2026q3", "all_eligible_buys")["n"], 5)
        self.assertEqual(self.cell("21d", "2023q2-2024q2", "all_eligible_buys")["n_units"], 4)

    def test_secondary_window_uses_63d(self):
        s = self.cell("63d", "2024q3-2026q3", "STRONG")
        self.assertAlmostEqual(s["mean"], 2 * (0.10 + 0.20 + 0.05 - 0.01) / 4)

    def test_main_se_clustered_by_entry_date_and_sensitivities(self):
        s = self.cell("21d", "2024q3-2026q3", "STRONG")
        vals = [0.10, 0.20, 0.05, -0.01]
        main = bt.clustered_mean_test(vals, ["2025-01-03", "2025-01-03", "2025-02-04", "2025-03-05"])
        month = bt.clustered_mean_test(vals, ["2025-01", "2025-01", "2025-02", "2025-03"])
        issuer = bt.clustered_mean_test(vals, ["I1", "I2", "I1", "I3"])
        self.assertAlmostEqual(s["tests"]["entry_date"]["se"], main["se"])
        self.assertAlmostEqual(s["tests"]["entry_month"]["se"], month["se"])
        self.assertAlmostEqual(s["tests"]["issuer"]["se"], issuer["se"])
        self.assertEqual(s["tests"]["entry_date"]["n_clusters"], 3)

    def test_entry_month_groups_different_days(self):
        rows, cl = [], []
        for i, (ent, ar) in enumerate([("2025-01-03", 0.1), ("2025-01-17", 0.3), ("2025-02-04", -0.2)]):
            rows.append(ret_row(f"M{i}", 1, issuer=f"J{i}", entry=ent, filing=_prev(ent), quarter="2025q1", ar21=ar))
            cl.append(cluster(f"CM{i}", "STRONG", issuer=f"J{i}", signal=_prev(ent), completing=f"M{i}",
                              members=[{"accession": f"M{i}", "filing_date": _prev(ent), "buys": [f"M{i}#1"]}]))
        t = bt.backtest(rows, cl)["21d"]["combined"]["STRONG"]["tests"]
        self.assertEqual((t["entry_date"]["n_clusters"], t["entry_month"]["n_clusters"], t["issuer"]["n_clusters"]), (3, 2, 3))
        self.assertAlmostEqual(t["entry_month"]["se"],
                               bt.clustered_mean_test([0.1, 0.3, -0.2], ["2025-01", "2025-01", "2025-02"])["se"])

    def test_holm_per_window_over_nine_main_tests(self):
        for w in ("21d", "63d"):
            ps = [self.res[w][p][g]["tests"]["entry_date"]["p"] for p in bt.PERIOD_NAMES for g in bt.GROUPS]
            exp = bt.holm(ps)
            got = [self.res[w][p][g]["p_holm"] for p in bt.PERIOD_NAMES for g in bt.GROUPS]
            for e, g in zip(exp, got):
                if e is None:
                    self.assertIsNone(g)
                else:
                    self.assertAlmostEqual(e, g)

    def test_families_are_separate(self):
        rows, cl = grid_fixture()
        for r in rows:                                      # change only 63-day values
            if r["abnormal_return_63d"]:
                r["abnormal_return_63d"] = repr(float(r["abnormal_return_63d"]) * 5 + 0.3)
                r["stock_return_63d"] = repr(float(r["abnormal_return_63d"]) + float(r["spy_return_63d"]))
        res2 = bt.backtest(rows, cl)
        for p in bt.PERIOD_NAMES:
            for g in bt.GROUPS:
                self.assertEqual(self.res["21d"][p][g]["p_holm"], res2["21d"][p][g]["p_holm"])

    def test_descriptives_present(self):
        s = self.cell("21d", "2024q3-2026q3", "STRONG")
        self.assertAlmostEqual(s["median"], (0.05 + 0.10) / 2)
        self.assertAlmostEqual(s["share_positive"], 0.75)


# ----------------------------------------------------------------------- report

class Report(unittest.TestCase):
    def caveats(self):
        return {"survivorship": "Survivorship risk: synthetic sentence.",
                "coverage": "Coverage over in-scope buys 81.96%; over all buys 78.98%.",
                "t_strong": "T_strong limitation: synthetic.",
                "price_exposure": bt.PRICE_EXPOSURE_NOTE}

    def test_every_table_carries_the_caveats(self):
        rows, cl = grid_fixture()
        md = bt.render_markdown(bt.backtest(rows, cl), self.caveats(), {"run": "synthetic"})
        blocks = md.split("\n\n")
        tables = [i for i, b in enumerate(blocks) if b.lstrip().startswith("|")]
        self.assertGreaterEqual(len(tables), 2)
        for i in tables:
            nxt = blocks[i + 1] if i + 1 < len(blocks) else ""
            for text in self.caveats().values():
                self.assertIn(text, nxt, f"table {i} lacks a caveat")

    def test_missing_caveat_refused(self):
        c = self.caveats()
        del c["price_exposure"]
        rows, cl = grid_fixture()
        with self.assertRaises(bt.BacktestError):
            bt.render_markdown(bt.backtest(rows, cl), c, {})

    def test_price_exposure_note_names_the_date(self):
        self.assertIn("2026-12-07", bt.PRICE_EXPOSURE_NOTE)

    def test_caveats_from_sources(self):
        d = Path(tempfile.mkdtemp())
        try:
            (d / "recipe.md").write_text("## Risks\n\n- Survivorship risk: X buys have no price data.\n  (note)\n- Other.\n",
                                         encoding="utf-8")
            summ = {"findings": {"coverage": {"all": {"pct_in_scope": 81.96, "pct_in_scope_over_all": 78.98}},
                                 "coverage_by_period": {"2023 Q2 – 2024 Q2": {"pct_in_scope": 76.2, "pct_in_scope_over_all": 73.62},
                                                        "2024 Q3 – 2026 Q3": {"pct_in_scope": 85.66, "pct_in_scope_over_all": 82.41}}}}
            c = bt.caveats(d / "recipe.md", summ, "the threshold uses scores from the whole study period")
            self.assertEqual(c["survivorship"], "Survivorship risk: X buys have no price data.")
            self.assertIn("81.96%", c["coverage"])
            self.assertIn("78.98%", c["coverage"])
            self.assertIn("76.2%", c["coverage"])
            self.assertIn("whole study period", c["t_strong"])
        finally:
            shutil.rmtree(d)


# ----------------------------------------------------------------------- Rule 14 vs code

class Rule14(unittest.TestCase):
    def test_real_prereg_passes(self):
        res = bt.check_rule14(ROOT / "PRE_REGISTRATION.md")
        self.assertTrue(res and all(r["ok"] for r in res), [r for r in res if not r["ok"]])

    def test_changed_value_fails(self):
        d = Path(tempfile.mkdtemp())
        try:
            t = (ROOT / "PRE_REGISTRATION.md").read_text(encoding="utf-8")
            for old, new in [("**mean 21-trading-day abnormal return**", "**mean 10-trading-day abnormal return**"),
                             ("the **9 primary 21-day tests**", "the **6 primary 21-day tests**"),
                             ("clustering by **entry month** and by **issuer**", "clustering by **issuer**")]:
                self.assertIn(old, t)
                p = d / "pr.md"
                p.write_text(t.replace(old, new), encoding="utf-8")
                self.assertFalse(all(r["ok"] for r in bt.check_rule14(p)), old)
        finally:
            shutil.rmtree(d)


# ----------------------------------------------------------------------- run() halts

class RunHalts(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_existing_output_refused(self):
        out = self.d / "backtest_results.json"
        out.write_text("{}", encoding="utf-8")
        with self.assertRaises(bt.BacktestError):
            bt.refuse_existing([out])

    def test_gate_failure_halts(self):
        with self.assertRaises(bt.BacktestError):
            bt.require_gates([{"check": "G4: clusters.json hash", "passed": False, "detail": ""},
                              {"check": "x", "passed": True, "detail": ""}])
        bt.require_gates([{"check": "x", "passed": True, "detail": ""}])

    def test_abnormal_must_equal_stock_minus_spy(self):
        r = ret_row("A", 1, ar21=0.05, spy21=0.01)
        bt.check_abnormal(r)
        r["abnormal_return_21d"] = "0.07"
        with self.assertRaises(bt.BacktestError):
            bt.check_abnormal(r)


if __name__ == "__main__":
    unittest.main()
