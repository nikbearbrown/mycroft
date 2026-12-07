"""
signals.py (SIGNALS, gate G4): PRE_REGISTRATION.md Rules 1-6, 10, 12 and 13.

Pinned here:
  - role mapping (Rule 13): CEO / CFO by title words, co- and interim included, with or without the
    officer flag; FORMER titles never CEO/CFO; whole words only; highest weight wins;
  - size buckets at their edges; nearest-rank T_strong;
  - insiders: owners on one filing are one insider; filings whose owner sets overlap merge,
    transitively; a later bridging filing does not undo an earlier signal (look-ahead);
  - window: day 30 inclusive, day 31 outside; no cluster -> the next filing is the anchor; after a
    cluster the next anchor is the first filing after d0 + 30;
  - the label is fixed at the signal date: later members are recorded and change nothing;
  - every STRONG condition (score >= T, score > 0, insiders, 10b5-1 plan / unknown);
  - eligibility: Rule 2 repeats dropped, Rules 1/3/4, Rule 10, Rule 12 fund and unknown excluded,
    unknown issuers counted; a missing issuer or a hash mismatch halts with nothing written;
  - no return column is ever read: the read list holds none, a read list naming one is refused,
    and the output is identical whether the return columns hold garbage or are absent;
  - G4: the real PRE_REGISTRATION.md passes; a changed registered value fails.

No network. Data are synthetic.
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
import tempfile
import unittest
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import signals as sg  # noqa: E402

D0 = date(2025, 3, 3)
RETURN_COLUMNS = ["entry_date", "entry_price", "spy_entry_price", "exit_price_21d", "stock_return_21d",
                  "spy_return_21d", "abnormal_return_21d", "window_status_21d", "abnormal_return_63d",
                  "price_status", "symbol_used"]


def owner(cik, rel=("director",), title=""):
    return {"cik": cik, "name": f"Owner {cik}", "relationship": list(rel), "title": title, "other_text": ""}


def buy(acc, day, owners, issuer="0000000001", shares="1000", price="50", sk="1", plan="no_plan", **kw):
    r = {"accession_number": acc, "nonderiv_trans_sk": sk, "document_type": "4",
         "filing_date": (D0 + timedelta(days=day)).isoformat(),
         "trans_date": (D0 + timedelta(days=day - 1)).isoformat(),
         "issuer_cik": issuer, "issuer_name": f"Issuer {issuer}", "owners": json.dumps(owners),
         "shares": shares, "price": price, "is_10b5_1": plan, "private_purchase_flag": "false",
         "espp_or_drip_flag": "false", "source_quarter": "2025q1", "amendment_match": "",
         "repeats_original_buy": "", "rule10_scope": "in", "security_title": "Common Stock"}
    r.update(kw)
    return r


def clusters_of(rows):
    out = []
    for issuer, fs in sg.filings_by_issuer(rows).items():
        out += sg.find_clusters(issuer, fs)[0]
    return out


class RoleMapping(unittest.TestCase):
    def w(self, rel, title):
        return sg.owner_role(owner("1", rel, title))

    def test_ceo_and_cfo_titles(self):
        for t in ("Chief Executive Officer", "CEO", "Co-CEO", "Interim CEO", "Interim Chief Executive Officer",
                  "President and CEO", "Principal Executive Officer", "co-chief executive officer"):
            self.assertEqual(self.w(["officer"], t)[:2], (Decimal("3"), True), t)
        for t in ("CFO", "Chief Financial Officer", "Interim CFO", "Co-CFO", "Principal Financial Officer",
                  "EVP & Chief Financial Officer"):
            wt, ceo, cfo = self.w(["officer"], t)
            self.assertEqual((wt, ceo, cfo), (Decimal("3"), False, True), t)

    def test_title_counts_without_officer_flag(self):
        self.assertEqual(self.w(["director"], "CEO")[:2], (Decimal("3"), True))
        self.assertEqual(self.w([], "Chief Financial Officer"), (Decimal("3"), False, True))
        self.assertEqual(self.w(["ten_percent_owner"], "Principal Executive Officer")[:2], (Decimal("3"), True))

    def test_former_never_ceo_or_cfo(self):
        self.assertEqual(self.w(["director"], "Former CEO"), (Decimal("2"), False, False))
        self.assertEqual(self.w(["officer"], "Former Chief Financial Officer"), (Decimal("1.5"), False, False))
        self.assertEqual(self.w([], "former CEO"), (Decimal("0.5"), False, False))
        self.assertEqual(self.w(["ten_percent_owner"], "CEO (former)"), (Decimal("1"), False, False))

    def test_whole_words_only(self):
        self.assertEqual(self.w(["officer"], "PROCEO Holdings VP"), (Decimal("1.5"), False, False))
        self.assertEqual(self.w(["officer"], "CFOO"), (Decimal("1.5"), False, False))

    def test_relationship_roles_and_highest_wins(self):
        self.assertEqual(self.w(["officer"], "General Counsel")[0], Decimal("1.5"))
        self.assertEqual(self.w(["director"], "")[0], Decimal("2"))
        self.assertEqual(self.w(["ten_percent_owner"], "")[0], Decimal("1"))
        self.assertEqual(self.w(["other"], "")[0], Decimal("0.5"))
        self.assertEqual(self.w([], "")[0], Decimal("0.5"))
        self.assertEqual(self.w(["officer", "director"], "SVP")[0], Decimal("2"))       # director > officer
        self.assertEqual(self.w(["director", "ten_percent_owner"], "")[0], Decimal("2"))


class SizeAndThreshold(unittest.TestCase):
    def test_size_bucket_edges(self):
        for v, f in (("0", 0), ("24999.99", 0), ("25000", 1), ("99999.99", 1), ("100000", 2),
                     ("999999.99", 2), ("1000000", 3), ("50000000", 3)):
            self.assertEqual(sg.size_factor(Decimal(v)), f, v)

    def test_t_strong_nearest_rank(self):
        D = lambda *xs: [Decimal(str(x)) for x in xs]
        self.assertEqual(sg.t_strong(D(*range(1, 11))), Decimal("9"))      # ceil(0.9*10) = 9th
        self.assertEqual(sg.t_strong(D(*range(1, 12))), Decimal("10"))     # ceil(9.9) = 10th
        self.assertEqual(sg.t_strong(D(5)), Decimal("5"))
        self.assertEqual(sg.t_strong(D(3, 1, 2)), Decimal("3"))            # ceil(2.7) = 3rd
        self.assertIsNone(sg.t_strong([]))


class Insiders(unittest.TestCase):
    def test_joint_filing_is_one_insider(self):
        rows = [buy("A", 0, [owner("10"), owner("11")])]
        self.assertEqual(clusters_of(rows), [])

    def test_overlapping_owner_sets_merge(self):
        # joint filing {10, 11}, then a filing by 11 alone: one insider, no cluster
        rows = [buy("A", 0, [owner("10"), owner("11")]), buy("B", 5, [owner("11")])]
        self.assertEqual(clusters_of(rows), [])

    def test_transitive_merge(self):
        # {10,11} on day 0, {12} day 2, {11,12} day 1 links them all: one insider before day 2 ends
        rows = [buy("A", 0, [owner("10"), owner("11")]), buy("B", 1, [owner("11"), owner("12")]),
                buy("C", 2, [owner("12")])]
        self.assertEqual(clusters_of(rows), [])

    def test_later_bridge_does_not_undo_signal(self):
        rows = [buy("A", 0, [owner("10")]), buy("B", 3, [owner("20")]), buy("C", 9, [owner("10"), owner("20")])]
        [c] = clusters_of(rows)
        self.assertEqual(c["signal_date"], (D0 + timedelta(days=3)).isoformat())
        self.assertEqual(c["n_insiders"], 2)
        self.assertEqual([m["accession"] for m in c["members_after_signal"]], ["C"])

    def test_insider_value_summed_across_its_filings(self):
        rows = [buy("A", 0, [owner("10")], shares="400", price="50"), buy("B", 1, [owner("10")], shares="200", price="50"),
                buy("C", 2, [owner("20")], shares="100", price="10")]
        [c] = clusters_of(rows)
        ins = {tuple(i["owner_ciks"]): i for i in c["insiders"]}
        self.assertEqual(ins[("10",)]["value_usd"], Decimal("30000"))
        self.assertEqual(ins[("10",)]["size_factor"], 1)
        self.assertEqual(ins[("20",)]["size_factor"], 0)


class Window(unittest.TestCase):
    def test_day_30_inclusive(self):
        [c] = clusters_of([buy("A", 0, [owner("10")]), buy("B", 30, [owner("20")])])
        self.assertEqual(c["signal_date"], (D0 + timedelta(days=30)).isoformat())
        self.assertEqual(c["window_end"], (D0 + timedelta(days=30)).isoformat())

    def test_day_31_outside(self):
        self.assertEqual(clusters_of([buy("A", 0, [owner("10")]), buy("B", 31, [owner("20")])]), [])

    def test_no_cluster_next_filing_becomes_anchor(self):
        # anchor A (day 0): only insider 10 within 30 days. Next anchor B (day 20): C (day 45) is within 30.
        rows = [buy("A", 0, [owner("10")]), buy("B", 20, [owner("10")]), buy("C", 45, [owner("20")])]
        [c] = clusters_of(rows)
        self.assertEqual(c["anchor_date"], (D0 + timedelta(days=20)).isoformat())
        self.assertEqual(c["signal_date"], (D0 + timedelta(days=45)).isoformat())
        fs = sg.filings_by_issuer(rows)["0000000001"]
        skipped = sg.find_clusters("0000000001", fs)[1]
        self.assertEqual([f.accession for f in skipped], ["A"])

    def test_after_a_cluster_next_anchor_is_after_window(self):
        rows = [buy("A", 0, [owner("10")]), buy("B", 5, [owner("20")]), buy("C", 25, [owner("30")]),
                buy("D", 31, [owner("40")]), buy("E", 40, [owner("50")])]
        cs = clusters_of(rows)
        self.assertEqual(len(cs), 2)
        self.assertEqual([m["accession"] for m in cs[0]["members_after_signal"]], ["C"])   # C joins the first
        self.assertEqual(cs[1]["anchor_date"], (D0 + timedelta(days=31)).isoformat())     # D anchors the second

    def test_completing_filing_and_same_day_members(self):
        rows = [buy("A", 0, [owner("10")]), buy("B", 4, [owner("20")]), buy("C", 4, [owner("30")])]
        [c] = clusters_of(rows)
        self.assertEqual(c["completing_accession"], "B")
        self.assertEqual(c["signal_date_accessions"], ["B", "C"])
        self.assertEqual(c["n_insiders"], 3)      # every filing on the signal date is a member


class LabelFixedAtSignal(unittest.TestCase):
    def test_later_member_changes_nothing(self):
        big = dict(shares="100000", price="20")    # $2M -> factor 3
        base = [buy("A", 0, [owner("10", ["director"])], **big), buy("B", 2, [owner("20", ["director"])], **big)]
        later = base + [buy("C", 10, [owner("30", ["officer"], "CEO")], **big)]
        [c0], [c1] = clusters_of(base), clusters_of(later)
        for k in ("signal_date", "score", "n_insiders", "has_ceo_or_cfo", "completing_accession"):
            self.assertEqual(c0[k], c1[k], k)
        self.assertEqual(c1["n_buys_after_signal"], 1)
        t = Decimal("0")
        self.assertFalse(sg.is_strong(c1, t))      # 2 insiders, no CEO at the signal date -> WATCH
        self.assertEqual(c1["score"], Decimal("12"))

    def test_later_plan_buy_does_not_block_strong(self):
        big = dict(shares="100000", price="20")
        rows = [buy("A", 0, [owner("10", ["officer"], "CEO")], **big), buy("B", 2, [owner("20")], **big),
                buy("C", 10, [owner("30")], plan="plan", **big)]
        [c] = clusters_of(rows)
        self.assertEqual(c["n_plan_or_unknown_buys"], 0)
        self.assertTrue(sg.is_strong(c, c["score"]))


class StrongConditions(unittest.TestCase):
    def c(self, **kw):
        base = {"score": Decimal("10"), "n_insiders": 3, "has_ceo_or_cfo": False, "n_plan_or_unknown_buys": 0}
        base.update(kw)
        return base

    def test_each_condition(self):
        T = Decimal("10")
        self.assertTrue(sg.is_strong(self.c(), T))
        self.assertFalse(sg.is_strong(self.c(score=Decimal("9.5")), T))                 # below T_strong
        self.assertTrue(sg.is_strong(self.c(score=Decimal("10")), T))                   # equal passes
        self.assertFalse(sg.is_strong(self.c(score=Decimal("0")), Decimal("0")))        # score must be > 0
        self.assertFalse(sg.is_strong(self.c(n_insiders=2), T))                         # 2 without CEO/CFO
        self.assertTrue(sg.is_strong(self.c(n_insiders=2, has_ceo_or_cfo=True), T))     # 2 with CEO/CFO
        self.assertFalse(sg.is_strong(self.c(n_plan_or_unknown_buys=1), T))             # plan or unknown member
        self.assertFalse(sg.is_strong(self.c(), None))

    def test_plan_and_unknown_both_counted(self):
        for plan, n in (("plan", 1), ("unknown", 1), ("no_plan", 0)):
            [c] = clusters_of([buy("A", 0, [owner("10")], plan=plan), buy("B", 1, [owner("20")])])
            self.assertEqual(c["n_plan_or_unknown_buys"], n, plan)


class Eligibility(unittest.TestCase):
    def test_rules_in_order(self):
        fund = {"0000000001": "false", "0000000002": "true", "0000000003": "unknown"}
        rows = [buy("A", 0, [owner("1")]),
                buy("B", 0, [owner("1")], repeats_original_buy="A#1"),
                buy("C", 0, [owner("1")], private_purchase_flag="true"),
                buy("D", 0, [owner("1")], price="0.99"),
                buy("E", 0, [owner("1")], rule10_scope="out"),
                buy("F", 0, [owner("1")], issuer="0000000002"),
                buy("G", 0, [owner("1")], issuer="0000000003"),
                buy("H", 40, [owner("1")], trans_date=D0.isoformat())]
        el, fun = sg.eligible_buys(rows, fund)
        self.assertEqual([r["accession_number"] for r in el], ["A"])
        t = fun["total"]
        self.assertEqual((t["rule2_repeat_collapsed"], t["rule1_flagged"], t["rule4_below_1"], t["rule10_out_of_scope"],
                          t["rule12_fund"], t["rule12_fund_unknown"], t["rule3_stale"]), (1, 1, 1, 1, 1, 1, 1))
        self.assertEqual(fun["rule12_unknown_issuers"], 1)

    def test_missing_issuer_halts(self):
        with self.assertRaises(sg.SignalsError):
            sg.eligible_buys([buy("A", 0, [owner("1")], issuer="0000000009")], {"0000000001": "false"})

    def test_excluded_buy_of_missing_issuer_does_not_halt(self):
        el, _ = sg.eligible_buys([buy("A", 0, [owner("1")], issuer="0000000009", rule10_scope="out")], {})
        self.assertEqual(el, [])


class Files(unittest.TestCase):
    """End to end on temporary files: hashes, no returns, nothing written on a halt."""

    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t)
        self.rows = [buy("A", 0, [owner("10", ["officer"], "CEO")], shares="100000", price="20"),
                     buy("B", 3, [owner("20")], shares="10000", price="20"),
                     buy("C", 60, [owner("30")])]

    def write(self, returns="garbage", fund_rows=None):
        cols = list(sg.READ_COLUMNS) + ([] if returns is None else RETURN_COLUMNS)
        p = self.t / "enriched_buys.csv"
        with open(p, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            for r in self.rows:
                w.writerow({**r, **({} if returns is None else {c: "NOT-A-NUMBER" if returns == "garbage" else "0.5"
                                                               for c in RETURN_COLUMNS})})
        (self.t / "enrich_summary.json").write_text(json.dumps({"enriched_buys_sha256": sg.sha256_file(p)}))
        f = self.t / "fund_lookup.csv"
        f.write_text("issuer_cik,is_fund\n" + "".join(f"{k},{v}\n" for k, v in (fund_rows or {"0000000001": "false"}).items()))
        (self.t / "fund_lookup_summary.json").write_text(json.dumps({"csv_sha256": sg.sha256_file(f)}))
        return sg.sha256_file(f)

    def go(self, fund_sha, out="clusters.json"):
        return sg.run(self.t / "enriched_buys.csv", self.t / "enrich_summary.json", self.t / "fund_lookup.csv",
                      self.t / "fund_lookup_summary.json", self.t / out, fund_sha_expected=fund_sha,
                      check_prereg_first=False)

    def strip(self, doc):
        return {k: v for k, v in doc.items() if k not in ("generated_at", "inputs")}

    def test_end_to_end_and_no_return_in_output(self):
        doc = self.go(self.write())
        s = doc["summary"]["combined"]
        self.assertEqual((s["eligible_buys"], s["clusters"], s["SKIP_buys"]), (3, 1, 1))
        self.assertFalse(doc["returns_read"])
        text = (self.t / "clusters.json").read_text()
        for c in RETURN_COLUMNS:
            self.assertNotIn(c, text)
        self.assertNotIn("NOT-A-NUMBER", text)

    def test_output_identical_with_garbage_values_or_without_return_columns(self):
        a = self.strip(self.go(self.write("garbage"), "a.json"))
        b = self.strip(self.go(self.write("numbers"), "b.json"))
        c = self.strip(self.go(self.write(None), "c.json"))
        self.assertEqual(json.dumps(a, default=str), json.dumps(b, default=str))
        self.assertEqual(json.dumps(a, default=str), json.dumps(c, default=str))

    def test_output_numbers_mode_and_both_skip_rates(self):
        self.rows.append(buy("Z", 0, [owner("10")], rule10_scope="out"))     # verified, not eligible
        self.go(self.write())
        p = self.t / "clusters.json"
        self.assertEqual(p.stat().st_mode & 0o777, 0o644)
        doc = json.loads(p.read_text())
        [c] = doc["clusters"]
        ins = {tuple(i["owner_ciks"]): i for i in c["insiders"]}
        # CEO $2M -> 3 x 3; director $200k -> 2 x 2; plain decimal strings, no trailing ".0"
        self.assertEqual((c["score"], ins[("10",)]["role_weight"], ins[("10",)]["value_usd"]), ("13", "3", "2000000"))
        self.assertEqual(doc["t_strong"], "13")
        s = doc["summary"]["combined"]
        self.assertEqual((s["eligible_buys"], s["verified_buys"], s["SKIP_buys"]), (3, 4, 1))
        self.assertEqual((s["skip_rate_of_eligible"], s["skip_rate_of_verified"]), (round(1 / 3, 6), 0.25))

    def test_decimal_formatting(self):
        for d, s in (("35.0", "35"), ("1.50", "1.5"), ("30000.00", "30000"), ("0.0", "0"), ("12", "12"), ("2E+6", "2000000")):
            self.assertEqual(sg._json_default(Decimal(d)), s, d)

    def test_read_list_holds_no_return_column_and_refuses_one(self):
        self.assertEqual([c for c in sg.READ_COLUMNS if sg.FORBIDDEN_COLUMN_RE.search(c)], [])
        for c in RETURN_COLUMNS:
            self.assertRegex(c, sg.FORBIDDEN_COLUMN_RE)
        self.write()
        with self.assertRaises(sg.SignalsError):
            list(sg.read_buys(self.t / "enriched_buys.csv", list(sg.READ_COLUMNS) + ["abnormal_return_21d"]))
        rows = list(sg.read_buys(self.t / "enriched_buys.csv"))
        self.assertEqual(set(rows[0]), set(sg.READ_COLUMNS))

    def test_hash_mismatch_halts_and_writes_nothing(self):
        sha = self.write()
        with open(self.t / "enriched_buys.csv", "a", encoding="utf-8") as fh:
            fh.write("\n")
        with self.assertRaises(sg.SignalsError):
            self.go(sha)
        self.assertFalse((self.t / "clusters.json").exists())
        sha = self.write()
        with self.assertRaises(sg.SignalsError):
            self.go("0" * 64)                     # fund file does not match Rule 12's hash
        self.assertFalse((self.t / "clusters.json").exists())

    def test_missing_issuer_in_fund_file_halts_and_writes_nothing(self):
        sha = self.write(fund_rows={"0000000099": "false"})
        with self.assertRaises(sg.SignalsError):
            self.go(sha)
        self.assertFalse((self.t / "clusters.json").exists())


class G4(unittest.TestCase):
    def test_real_preregistration_passes(self):
        res = sg.check_prereg()
        self.assertTrue(all(r["ok"] for r in res), [r for r in res if not r["ok"]])
        self.assertGreaterEqual(len(res), 25)

    def tampered(self, old, new):
        text = sg.PREREG.read_text(encoding="utf-8")
        self.assertIn(old, text)
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "PRE_REGISTRATION.md"
            p.write_text(text.replace(old, new, 1), encoding="utf-8")
            return [r["item"] for r in sg.check_prereg(p) if not r["ok"]]

    def test_changed_values_fail(self):
        self.assertEqual(self.tampered("| Director | relationship includes director | 2 |",
                                       "| Director | relationship includes director | 2.5 |"), ["Rule 13: Director weight"])
        self.assertEqual(self.tampered("*d₀* + 30 calendar days (inclusive)", "*d₀* + 45 calendar days (inclusive)"),
                         ["Rule 13: window (calendar days after d0, inclusive)"])
        self.assertEqual(self.tampered("**90th percentile, nearest-rank**", "**95th percentile, nearest-rank**"),
                         ["Rule 13: T_strong percentile (nearest-rank)"])
        self.assertEqual(self.tampered("| $25,000 to under $100,000 | 1 |", "| $25,000 to under $100,000 | 2 |"),
                         ["Rule 13: size buckets (lower bound, factor)"])
        self.assertIn("Rule 13: CEO title words", self.tampered("`CEO`, `CHIEF EXECUTIVE` or", "`CEO` or"))
        self.assertIn("Rule 12: fund_lookup.csv SHA-256", self.tampered("`ee8262ad1cd94bf8", "`ff8262ad1cd94bf8"))

    def test_unparseable_value_fails(self):
        self.assertIn("Rule 13: FORMER excludes CEO/CFO",
                      self.tampered("A title containing `FORMER` does not count", "Titles are taken as filed and do not count"))


if __name__ == "__main__":
    unittest.main()
