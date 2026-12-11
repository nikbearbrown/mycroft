"""
Edge cases across stages (conformance → ENRICH → SIGNALS → backtest), on synthetic data.

What is pinned here:
  - amended filings (Rules 2, 2b and the look-ahead rule):
      * a 4/A that repeats its original's buy is collapsed (end to end, from match_amendments to
        the cluster score): the purchase value is counted once;
      * a 4/A that changes only the price is not a repeat (trade date, shares and price must match);
      * the repeat of an excluded original is excluded with it, even when the 4/A alone would pass;
      * a 4/A with no original in the study is its own event at its own FILING_DATE (never
        DATE_OF_ORIG_SUB);
      * a matched 4/A that does not repeat a buy and is filed after the signal date is recorded
        after the signal and changes neither the signal date, the score nor the label inputs;
  - missing tickers:
      * a blank or placeholder ticker is unpriced in ENRICH, and the backtest counts it as unpriced
        (never as not closed, never as zero), for a buy and for a cluster whose completing filing
        has only such buys;
      * unpriced buys stay in the coverage denominator (Rule 10, both figures);
  - shared symbols:
      * two or more issuers on one symbol all use that symbol's series (no remapping); Rule 9
        catches a filed price far from it and does not catch one within 25% (known limitation);
      * ENRICH counts a symbol as shared only when it has more than one issuer CIK;
      * SIGNALS never merges issuers that share a symbol (identity is the CIK);
      * the backtest's issuer clustering uses the CIK;
  - joint filings across clusters:
      * owners who filed jointly in one cluster are separate insiders in a later cluster where
        their filings do not overlap (merging is per cluster);
      * a later joint filing does not merge two insiders of an earlier cluster;
      * a joint filing's purchase value is counted once, not once per owner.

No network. Data are synthetic.
"""

from __future__ import annotations

import csv
import json
import sys
import unittest
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import backtest as bt  # noqa: E402
import conformance  # noqa: E402
import enrich  # noqa: E402
import signals as sg  # noqa: E402
from tests import test_backtest as tb  # noqa: E402
from tests import test_conformance as tc  # noqa: E402
from tests import test_enrich as te  # noqa: E402
from tests import test_signals as ts  # noqa: E402

NO_FUND = {"0000000001": "false", "0000000002": "false"}


def eligible(rows):
    return sg.eligible_buys(rows, NO_FUND)


def day(n):
    return (ts.D0 + timedelta(days=n)).isoformat()


# ----------------------------------------------------------------------- amended filings

class AmendedFilings(unittest.TestCase):
    X, Y = ts.owner("0000000101"), ts.owner("0000000102")

    def test_repeat_4a_is_collapsed_end_to_end(self):
        # conformance links the 4/A to its original and marks the repeated buy
        o = tc.vrow("O-1", 1, filed=day(0), trade=day(-1), owners="0000000101", shares="1200", price="50")
        a = tc.vrow("O-1A", 2, doc="4/A", filed=day(10), orig=day(0), trade=day(-1), owners="0000000101",
                    shares="1200", price="50")
        conformance.match_amendments([o, a], [tc.orig_entry("O-1", filed=day(0), owners="0000000101")])
        self.assertEqual((a["amendment_match"], a["repeats_original_buy"]), ("unique", "O-1#1"))
        # SIGNALS: the repeat is dropped; X's value is the original's 60,000 once (factor 1, not 2)
        rows = [ts.buy("O-1", 0, [self.X], shares="1200"),
                ts.buy("O-1A", 10, [self.X], shares="1200", sk="2", document_type="4/A",
                       trans_date=day(-1), amendment_match=a["amendment_match"],
                       repeats_original_buy=a["repeats_original_buy"]),
                ts.buy("Y-1", 12, [self.Y], shares="1200")]
        el, funnel = eligible(rows)
        self.assertEqual(funnel["total"]["rule2_repeat_collapsed"], 1)
        self.assertEqual(sorted(r["accession_number"] for r in el), ["O-1", "Y-1"])
        (c,) = ts.clusters_of(el)
        x = next(i for i in c["insiders"] if i["owner_ciks"] == ["0000000101"])
        self.assertEqual((x["value_usd"], x["size_factor"], x["accessions"]), (Decimal("60000"), 1, ["O-1"]))
        self.assertEqual(c["signal_date"], day(12))

    def test_4a_that_corrects_only_the_price_is_not_a_repeat(self):
        o = tc.vrow("Q-1", 1, filed=day(0), trade=day(-1), owners="0000000101", shares="1200", price="50")
        a = tc.vrow("Q-1A", 2, doc="4/A", filed=day(10), orig=day(0), trade=day(-1), owners="0000000101",
                    shares="1200", price="51")
        res = conformance.match_amendments([o, a], [tc.orig_entry("Q-1", filed=day(0), owners="0000000101")])
        self.assertEqual((a["amendment_match"], a["amends_accession"], a["repeats_original_buy"]),
                         ("unique", "Q-1", ""))
        self.assertEqual(res["repeat_buys"], 0)

    def test_repeat_of_an_excluded_original_is_excluded(self):
        # the original carries a private-purchase footnote (Rule 1); the 4/A repeating it does not
        rows = [ts.buy("P-1", 0, [self.X], private_purchase_flag="true"),
                ts.buy("P-1A", 5, [self.X], document_type="4/A", trans_date=day(-1),
                       amendment_match="unique", repeats_original_buy="P-1#1"),
                ts.buy("Y-1", 6, [self.Y])]
        el, funnel = eligible(rows)
        self.assertEqual([r["accession_number"] for r in el], ["Y-1"])
        self.assertEqual((funnel["total"]["rule1_flagged"], funnel["total"]["rule2_repeat_collapsed"]), (1, 1))
        self.assertEqual(ts.clusters_of(el), [])

    def test_unmatched_4a_is_its_own_event_at_its_own_filing_date(self):
        rows = [ts.buy("X-1", 0, [self.X]),
                ts.buy("Y-1A", 20, [self.Y], document_type="4/A", date_of_orig_sub=day(5),
                       amendment_match="none_in_study")]
        (c,) = ts.clusters_of(eligible(rows)[0])
        self.assertEqual((c["signal_date"], c["completing_accession"]), (day(20), "Y-1A"))

    def test_late_non_repeat_4a_never_rewrites_the_signal(self):
        base = [ts.buy("X-1", 0, [self.X], shares="1200"), ts.buy("Y-1", 5, [self.Y], shares="1200")]
        (before,) = ts.clusters_of(eligible(base)[0])
        late = ts.buy("X-1A", 10, [self.X], shares="30000", document_type="4/A",
                      amendment_match="unique", repeats_original_buy="")
        (after,) = ts.clusters_of(eligible(base + [late])[0])
        for k in ("signal_date", "completing_accession", "score", "n_insiders", "insiders"):
            self.assertEqual(after[k], before[k], k)
        self.assertEqual([m["accession"] for m in after["members_after_signal"]], ["X-1A"])


# ----------------------------------------------------------------------- missing tickers

class MissingTickers(te.Base):
    def setUp(self):
        super().setUp()
        self.script = {"SPY": te.bars(te.CAL, 400.0, 1.0), "OK": te.flat(te.CAL, 10.0)}
        filing = te.CAL[29]
        self.rows = [te.vrow(1, filing, ""), te.vrow(2, filing, "NONE"), te.vrow(3, filing, "OK")]
        self.rows += [te.vrow(10 + i, filing, "OK") for i in range(40)]       # coverage ≥ 80%
        te.write_verified(self.vdir, self.rows, self.script)
        self.assertEqual(self.run_enrich(te.FakeSource(self.script)), 0, self.logs)
        with open(self.vdir / enrich.ENRICHED_NAME, newline="", encoding="utf-8") as fh:
            self.out = {r["accession_number"]: r for r in csv.DictReader(fh)}

    def acc(self, i):
        return self.rows[i]["accession_number"]

    def test_backtest_counts_missing_tickers_as_unpriced(self):
        blank, ph, ok = (self.out[self.acc(i)] for i in range(3))
        self.assertEqual((blank["price_status"], ph["price_status"]), ("blank_symbol", "placeholder_symbol"))
        for r in (blank, ph):
            for w in bt.WINDOWS:
                self.assertEqual(bt.buy_outcome(r, w), ("unpriced", None, None))
        self.assertEqual(bt.buy_outcome(ok, "21d")[0], "closed")
        obs, counts = bt.buy_observations([blank, ph, ok], "21d")
        self.assertEqual((len(obs), counts["n_unpriced"], counts["n_not_closed"]), (1, 2, 0))

    def test_cluster_with_only_missing_tickers_on_its_completing_filing_is_unpriced(self):
        blank, ok = self.out[self.acc(0)], self.out[self.acc(2)]
        ret = {bt.buy_id(r): r for r in (blank, ok)}
        c = tb.cluster("C1", "STRONG", issuer=blank["issuer_cik"], signal=blank["filing_date"],
                       completing=blank["accession_number"],
                       members=[{"accession": ok["accession_number"], "filing_date": ok["filing_date"],
                                 "buys": [bt.buy_id(ok)]},
                                {"accession": blank["accession_number"], "filing_date": blank["filing_date"],
                                 "buys": [bt.buy_id(blank)]}])
        for w in bt.WINDOWS:
            self.assertEqual(bt.cluster_outcome(c, ret, w), ("unpriced", None, None))

    def test_missing_tickers_stay_in_the_coverage_denominator(self):
        summary = json.loads((self.vdir / enrich.SUMMARY_NAME).read_text())
        cov = summary["findings"]["coverage"]["all"]
        self.assertEqual((cov["buys"], cov["priced"], cov["in_scope"], cov["priced_in_scope"]), (43, 41, 43, 41))
        self.assertEqual((cov["pct"], cov["pct_in_scope"]), (95.35, 95.35))


# ----------------------------------------------------------------------- shared symbols

class SharedSymbols(te.Base):
    def test_one_series_for_every_issuer_and_rule_9_catches_only_large_gaps(self):
        script = {"SPY": te.bars(te.CAL, 400.0, 1.0), "SHR": te.flat(te.CAL, 20.0), "FILL": te.flat(te.CAL, 10.0)}
        filing = te.CAL[29]
        a, b, c = te.vrow(1, filing, "SHR"), te.vrow(2, filing, "SHR"), te.vrow(3, filing, "shr")
        a["price"], b["price"], c["price"] = "20.00", "40.00", "24.00"      # same, +100%, +20%
        fill = [te.vrow(100 + i, filing, "FILL") for i in range(40)]
        for r in fill:
            r["issuer_cik"], r["price"] = "5000", "10.00"                     # one issuer, own symbol
        te.write_verified(self.vdir, [a, b, c] + fill)
        self.assertEqual(self.run_enrich(te.FakeSource(script)), 0, self.logs)
        with open(self.vdir / enrich.ENRICHED_NAME, newline="", encoding="utf-8") as fh:
            out = {r["accession_number"]: r for r in csv.DictReader(fh)}
        ra, rb, rc = (out[r["accession_number"]] for r in (a, b, c))
        self.assertEqual({r["symbol_used"] for r in (ra, rb, rc)}, {"SHR"})       # never remapped
        self.assertEqual((ra["price_status"], ra["filing_price_check"]), ("priced", "ok"))
        self.assertEqual((rb["price_status"], rb["filing_price_check"]), ("price_mismatch_vs_filing", "mismatch"))
        self.assertEqual(rb["entry_price"], "")
        # within 25%: priced on the shared series, the known limitation
        self.assertEqual((rc["price_status"], rc["filing_price_check"]), ("priced", "ok"))
        self.assertEqual(rc["entry_price"], ra["entry_price"])
        shared = json.loads((self.vdir / enrich.SUMMARY_NAME).read_text())["findings"]["symbols_shared_by_issuers"]
        self.assertEqual((shared["count"], shared["buys"]), (1, 3))
        self.assertEqual(shared["examples"], {"SHR": sorted({a["issuer_cik"], b["issuer_cik"], c["issuer_cik"]})})

    def test_signals_never_merges_issuers(self):
        rows = [ts.buy("A-1", 0, [ts.owner("0000000101")], issuer="0000000001", ticker_as_filed="SHR"),
                ts.buy("B-1", 1, [ts.owner("0000000102")], issuer="0000000002", ticker_as_filed="SHR")]
        el, _ = eligible(rows)
        self.assertEqual(len(el), 2)
        self.assertEqual(ts.clusters_of(el), [])

    def test_backtest_issuer_clustering_uses_the_cik(self):
        rows = [tb.ret_row("A1", 1, issuer="0000000001", ar21=0.01),
                tb.ret_row("B1", 1, issuer="0000000002", ar21=0.03)]
        cell = bt.backtest(rows, [])["21d"]["combined"]["all_eligible_buys"]
        self.assertEqual(cell["tests"]["issuer"]["n_clusters"], 2)
        self.assertEqual(cell["tests"]["entry_date"]["n_clusters"], 1)


# ----------------------------------------------------------------------- joint filings across clusters

class JointFilingsAcrossClusters(unittest.TestCase):
    X, Y, W = ts.owner("0000000101"), ts.owner("0000000102"), ts.owner("0000000103")

    def test_joint_owners_are_separate_insiders_in_a_later_cluster(self):
        rows = [ts.buy("J-1", 0, [self.X, self.Y]), ts.buy("W-1", 2, [self.W]),     # cluster 1
                ts.buy("X-2", 40, [self.X]), ts.buy("Y-2", 41, [self.Y])]          # cluster 2
        c1, c2 = ts.clusters_of(rows)
        self.assertEqual(c1["n_insiders"], 2)
        self.assertEqual([i["owner_ciks"] for i in c1["insiders"]],
                         [["0000000101", "0000000102"], ["0000000103"]])
        self.assertEqual((c2["n_insiders"], c2["signal_date"], c2["completing_accession"]), (2, day(41), "Y-2"))

    def test_later_joint_filing_does_not_merge_an_earlier_cluster(self):
        rows = [ts.buy("X-1", 0, [self.X]), ts.buy("Y-1", 1, [self.Y]),            # cluster 1
                ts.buy("J-2", 40, [self.X, self.Y])]                                # alone: no cluster
        clusters, skipped = [], []
        for issuer, fs in sg.filings_by_issuer(rows).items():
            cs, sk = sg.find_clusters(issuer, fs)
            clusters, skipped = clusters + cs, skipped + sk
        (c,) = clusters
        self.assertEqual((c["n_insiders"], c["signal_date"]), (2, day(1)))
        self.assertEqual([f.accession for f in skipped], ["J-2"])

    def test_joint_filing_value_is_counted_once(self):
        rows = [ts.buy("J-1", 0, [self.X, self.Y], shares="1200"), ts.buy("W-1", 1, [self.W], shares="1200")]
        (c,) = ts.clusters_of(rows)
        j = next(i for i in c["insiders"] if i["accessions"] == ["J-1"])
        self.assertEqual((j["value_usd"], j["size_factor"]), (Decimal("60000"), 1))
        self.assertEqual(c["n_buys_at_signal"], 2)


if __name__ == "__main__":
    unittest.main()
