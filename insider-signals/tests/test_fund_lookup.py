"""
fund_lookup.py (Rule 12 issuer lookup): fair access, failure handling, criteria, outputs.

Pinned here:
  - no request without SEC_USER_AGENT carrying a name and a contact email; the header is sent, and
    the User-Agent value is never written to the request log or the outputs;
  - the default rate is INGEST's (1/s), a rate of 10/s or more is refused, requests are spaced;
  - every request is one line in the request log;
  - a failed lookup is "unknown", never "not a fund": 404 -> unknown; a halt (403 after back-off)
    stops the run and records nothing for that issuer; a missing older page -> unknown;
  - criteria: (a) name patterns (and what they must not match), (b) registered-fund form filed
    on or after 2023-04-01 (STUDY_START), (c) N-54A election in force at some time in the study
    period, i.e. not withdrawn by an N-54C before STUDY_START (found on an older page too), (d) Schedule 12;
  - the CSV carries is_fund true / false / unknown and the summary carries the CSV's SHA-256;
  - resume: an issuer already in the checkpoint is not requested again.

No network: the opener, clock and sleep are injected.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fund_lookup as fl  # noqa: E402
import ingest  # noqa: E402

UA = "Test Fellow test.fellow@example.org"
NOW = lambda: datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)  # noqa: E731


class Resp:
    def __init__(self, status=200, body=b"", headers=None):
        self.status, self.headers, self._b = status, dict(headers or {}), io.BytesIO(body)

    def read(self, n=-1):
        return self._b.read(n)

    def close(self):
        pass


def doc(forms, files=()):
    """A submissions JSON with `forms` = [(form, date, accession)]."""
    return {"name": "X", "entityType": "operating", "sic": "",
            "filings": {"recent": {"form": [f for f, _, _ in forms], "filingDate": [d for _, d, _ in forms],
                                   "accessionNumber": [a for _, _, a in forms]},
                        "files": [{"name": n} for n in files]}}


def page(forms):
    return {"form": [f for f, _, _ in forms], "filingDate": [d for _, d, _ in forms],
            "accessionNumber": [a for _, _, a in forms]}


class FakeSec:
    def __init__(self, routes):
        self.routes, self.calls = {u: list(r) for u, r in routes.items()}, []

    def __call__(self, url, headers, timeout):
        self.calls.append((url, dict(headers)))
        q = self.routes.get(url)
        if not q:
            return Resp(404)
        return q.pop(0) if len(q) > 1 else q[0]


def ok(obj):
    return Resp(200, json.dumps(obj).encode())


def url(cik):
    return fl.SUBMISSIONS_URL.format(cik=cik)


class Clock:
    def __init__(self):
        self.t, self.sleeps = 0.0, []

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.sleeps.append(s)
        self.t += s


def client(tmp, routes, rate=1.0):
    clk, sec = Clock(), FakeSec(routes)
    c = ingest.SecClient(UA, rate, Path(tmp) / "request_log.jsonl", opener=sec, clock=clk, sleep=clk.sleep,
                         now=NOW)
    return c, sec, clk


class FairAccess(unittest.TestCase):
    def test_refuses_without_user_agent_and_without_email(self):
        for env in ({}, {"SEC_USER_AGENT": "Just A Name"}, {"SEC_USER_AGENT": "x@y.org"}):
            with self.assertRaises(ingest.ConfigError):
                ingest.require_user_agent(env)

    def test_main_makes_no_request_without_user_agent(self):
        with tempfile.TemporaryDirectory() as t:
            buys = Path(t) / "b.csv"
            buys.write_text("x\n")
            rc = fl.main(["--buys", str(buys), "--lookup-dir", t], env={})
            self.assertEqual(rc, 2)

    def test_default_rate_is_ingest_default_and_fast_rate_refused(self):
        self.assertEqual(ingest.DEFAULT_RATE, 1.0)
        with self.assertRaises(ingest.ConfigError):
            ingest.check_rate(10)
        self.assertEqual(fl.main(["--rate", "10"], env={"SEC_USER_AGENT": UA}), 2)

    def test_requests_are_spaced_logged_and_ua_sent_but_never_stored(self):
        with tempfile.TemporaryDirectory() as t:
            c, sec, clk = client(t, {url("0000000001"): [ok(doc([]))], url("0000000002"): [ok(doc([]))]})
            for cik in ("0000000001", "0000000002"):
                fl.lookup_issuer(c, cik, NOW)
            self.assertEqual(len(sec.calls), 2)
            self.assertTrue(all(h["User-Agent"] == UA for _, h in sec.calls))
            self.assertGreaterEqual(sum(clk.sleeps), 1.0 - 1e-9)          # 1 request/second
            log = (Path(t) / "request_log.jsonl").read_text()
            self.assertEqual(len(log.splitlines()), 2)
            self.assertNotIn("example.org", log)
            self.assertNotIn(UA, log)


class Failures(unittest.TestCase):
    def test_404_is_unknown_not_a_fund(self):
        with tempfile.TemporaryDirectory() as t:
            c, _, _ = client(t, {})
            rec = fl.lookup_issuer(c, "0000000009", NOW)
            self.assertEqual((rec["status"], rec["http_status"]), ("unknown", 404))
            ev = fl.evaluate("0000000009", ["Plain Operating Inc"], rec)
            self.assertEqual(ev["is_fund"], "unknown")
            self.assertIsNone(ev["b"])
            self.assertIsNone(ev["c"])

    def test_unknown_lookup_is_still_true_when_the_name_decides(self):
        rec = {"status": "unknown", "forms": {}}
        self.assertTrue(fl.evaluate("0000000009", ["Some Municipal Income Fund"], rec)["is_fund"] is True)

    def test_403_backs_off_then_halts_and_nothing_is_recorded_for_the_issuer(self):
        with tempfile.TemporaryDirectory() as t:
            c, sec, clk = client(t, {url("0000000001"): [Resp(403)]})
            with self.assertRaises(ingest.HaltError):
                fl.run_lookups({"0000000001": {"A"}}, c, Path(t), NOW)
            self.assertEqual(len(sec.calls), ingest.MAX_RETRIES + 1)
            self.assertFalse((Path(t) / fl.CHECKPOINT_NAME).exists())

    def test_missing_older_page_makes_the_issuer_unknown(self):
        with tempfile.TemporaryDirectory() as t:
            routes = {url("0000000003"): [ok(doc([("40-APP", "2024-01-02", "A-1")], files=["old-001.json"]))]}
            c, _, _ = client(t, routes)
            rec = fl.lookup_issuer(c, "0000000003", NOW)
            self.assertEqual(rec["status"], "unknown")
            self.assertTrue(rec["reason"].startswith("older_page_404"))

    def test_bad_json_is_unknown(self):
        with tempfile.TemporaryDirectory() as t:
            c, _, _ = client(t, {url("0000000004"): [Resp(200, b"not json")]})
            self.assertEqual(fl.lookup_issuer(c, "0000000004", NOW)["status"], "unknown")


class Criteria(unittest.TestCase):
    def rec(self, forms, status="ok"):
        return {"status": status, "forms": fl.parse_submissions(doc(forms))}

    def test_name_patterns_match_funds_and_bdcs(self):
        for n in ("RENN Fund, Inc.", "Golub Capital BDC, Inc.", "Nuveen Churchill Direct Lending Corp.",
                  "PIMCO MUNICIPAL INCOME FUND", "Stellus Private Credit BDC", "Prospect Business Development Corp",
                  "Some Floating Rate Term Co", "Target Term Trust 2027"):
            self.assertTrue(fl.name_matches(n), n)

    def test_name_patterns_do_not_match_operating_companies_and_reits(self):
        for n in ("Open Lending Corp", "Blackstone Real Estate Income Trust, Inc.", "COMMUNITY TRUST BANCORP INC /KY/",
                  "ARBOR REALTY TRUST INC", "American Bitcoin Corp.", "FS KKR Capital Corp", "Fundamental Global Inc."):
            self.assertFalse(fl.name_matches(n), n)

    def test_b_registered_fund_form_on_or_after_study_start(self):
        self.assertEqual(fl.STUDY_START, "2023-04-01")
        self.assertTrue(fl.criterion_b(self.rec([("N-CSR", "2023-04-01", "A-1")])))
        self.assertFalse(fl.criterion_b(self.rec([("N-CSR", "2023-03-31", "A-1")])))
        self.assertFalse(fl.criterion_b(self.rec([("497", "2025-01-01", "A-2")])))     # offering form only
        self.assertIsNone(fl.criterion_b({"status": "unknown", "forms": {}}))

    def test_c_bdc_election_not_followed_by_withdrawal(self):
        self.assertTrue(fl.criterion_c(self.rec([("N-54A", "2012-03-01", "A-1")])))
        self.assertFalse(fl.criterion_c(self.rec([("N-54A", "2012-03-01", "A-1"), ("N-54C", "2020-05-01", "A-2")])))
        # withdrawn before the study started (NewtekOne, 2023-01-06): not a BDC in the study period
        self.assertFalse(fl.criterion_c(self.rec([("N-54A", "2014-11-12", "A-1"), ("N-54C", "2023-01-06", "A-2")])))
        # withdrawn during or after the study period (e.g. merged in 2025): a BDC in it, so true
        self.assertTrue(fl.criterion_c(self.rec([("N-54A", "2020-06-05", "A-1"), ("N-54C", "2025-01-13", "A-2")])))
        self.assertTrue(fl.criterion_c(self.rec([("N-54A", "2020-06-05", "A-1"), ("N-54C", "2023-04-01", "A-2")])))
        self.assertTrue(fl.criterion_c(self.rec([("N-54A", "2012-03-01", "A-1"), ("N-54C", "2015-05-01", "A-2"),
                                                 ("N-54A", "2018-01-01", "A-3")])))    # re-elected
        self.assertFalse(fl.criterion_c(self.rec([])))

    def test_c_finds_an_old_n54a_on_an_older_page(self):
        with tempfile.TemporaryDirectory() as t:
            routes = {url("0000000005"): [ok(doc([("497", "2025-02-01", "A-9")], files=["CIK0000000005-submissions-001.json"]))],
                      fl.OLDER_PAGE_URL.format(name="CIK0000000005-submissions-001.json"):
                          [ok(page([("N-54A", "2006-06-06", "0000000005-06-000001")]))]}
            c, sec, _ = client(t, routes)
            rec = fl.lookup_issuer(c, "0000000005", NOW)
            self.assertEqual(rec["status"], "ok")
            self.assertEqual(rec["pages_fetched"], 2)
            self.assertEqual(rec["forms"]["N-54A"]["last"], ["2006-06-06", "0000000005-06-000001"])
            self.assertEqual(len(rec["body_sha256"]), 2)
            self.assertTrue(fl.criterion_c(rec))

    def test_older_pages_are_not_fetched_for_an_issuer_with_no_fund_type_form(self):
        with tempfile.TemporaryDirectory() as t:
            routes = {url("0000000006"): [ok(doc([("10-K", "2025-02-01", "A-1")], files=["old.json"]))]}
            c, sec, _ = client(t, routes)
            fl.lookup_issuer(c, "0000000006", NOW)
            self.assertEqual(len(sec.calls), 1)

    def test_d_schedule_12_and_matched_list(self):
        old = dict(fl.SCHEDULE_12)
        try:
            fl.SCHEDULE_12["0000000007"] = {"name": "X", "form": "N-54A", "date": "2010-01-01", "accession": "A"}
            ev = fl.evaluate("0000000007", ["Plain Inc"], {"status": "ok", "forms": {}})
            self.assertEqual(ev["matched"], ["d_schedule12"])
            self.assertIs(ev["is_fund"], True)
        finally:
            fl.SCHEDULE_12.clear()
            fl.SCHEDULE_12.update(old)

    def test_plain_operating_company_with_ok_lookup_is_false(self):
        ev = fl.evaluate("0000000008", ["Plain Operating Inc"], self.rec([("10-K", "2025-02-01", "A-1")]))
        self.assertIs(ev["is_fund"], False)


class Schedule12(unittest.TestCase):
    def test_every_entry_cites_form_date_accession_and_only_issuers_a_to_c_cannot_catch(self):
        self.assertTrue(fl.SCHEDULE_12)
        for cik, e in fl.SCHEDULE_12.items():
            for k in ("name", "form", "date", "accession", "url", "statement", "why_not_a_to_c"):
                self.assertTrue(e.get(k), (cik, k))
            self.assertRegex(e["accession"], r"^\d{10}-\d{2}-\d{6}$")
            self.assertRegex(e["date"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertFalse(fl.name_matches(e["name"]), cik)

    def test_check_passes_when_the_citation_is_in_the_issuer_record_and_fails_when_not(self):
        with tempfile.TemporaryDirectory() as t:
            for cik, e in fl.SCHEDULE_12.items():
                good = ok(doc([(e["form"], e["date"], e["accession"])]))
                c, _, _ = client(t, {url(cik): [good]})
                self.assertEqual(fl.verify_schedule12(c), [])
                bad = ok(doc([(e["form"], e["date"], "0000000000-00-000000")]))
                c, _, _ = client(t, {url(cik): [bad]})
                self.assertEqual(len(fl.verify_schedule12(c)), 1)
                c, _, _ = client(t, {})
                self.assertEqual(len(fl.verify_schedule12(c)), 1)


class Outputs(unittest.TestCase):
    def test_csv_summary_hash_resume_and_unknown_kept(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            issuers = {"0000000001": {"Alpha Municipal Fund"}, "0000000002": {"Beta Operating Inc"},
                       "0000000003": {"Gamma Operating Inc"}, "0000000004": {"Delta Bdc Holdings"}}
            routes = {url("0000000001"): [ok(doc([("N-CSR", "2025-01-02", "A-1")]))],
                      url("0000000002"): [ok(doc([("10-K", "2025-01-02", "A-2")]))],
                      url("0000000003"): [Resp(404)],
                      url("0000000004"): [ok(doc([("N-54A", "2010-01-02", "A-4")]))]}
            c, sec, _ = client(t, routes)
            res = fl.run_lookups(issuers, c, t, NOW)
            self.assertEqual((res["looked_up"], res["skipped"]), (4, 0))
            c2, sec2, _ = client(t, routes)
            res2 = fl.run_lookups(issuers, c2, t, NOW)
            self.assertEqual((res2["looked_up"], sec2.calls), (0, []))                 # resumed: no requests
            out_csv, out_sum = t / "o.csv", t / "o.json"
            s = fl.write_outputs(issuers, fl.read_checkpoint(t / fl.CHECKPOINT_NAME), out_csv, out_sum, 1.0,
                                 t / "request_log.jsonl", NOW)
            self.assertEqual(s["csv_sha256"], hashlib.sha256(out_csv.read_bytes()).hexdigest())
            self.assertEqual(json.loads(out_sum.read_text())["csv_sha256"], s["csv_sha256"])
            with open(out_csv, newline="", encoding="utf-8") as fh:
                rows = {r["issuer_cik"]: r for r in csv.DictReader(fh)}
            self.assertEqual(rows["0000000001"]["is_fund"], "true")
            self.assertEqual(rows["0000000002"]["is_fund"], "false")
            self.assertEqual(rows["0000000003"]["is_fund"], "unknown")
            self.assertEqual(rows["0000000003"]["lookup_status"], "unknown")
            self.assertEqual(rows["0000000003"]["http_status"], "404")
            self.assertIn("c_bdc_election", rows["0000000004"]["criteria_matched"])
            self.assertEqual(rows["0000000001"]["fetch_time_utc"], "2026-12-05T12:00:00.000Z")
            self.assertEqual((s["is_fund_true"], s["is_fund_false"], s["is_fund_unknown"]), (2, 1, 1))
            self.assertEqual(s["request_log_lines"], 4)
            self.assertEqual((s["rate_requests_per_second"], s["workers"]), (1.0, 1))
            self.assertNotIn("example.org", out_sum.read_text() + out_csv.read_text())

    def test_issuer_missing_from_checkpoint_is_unknown_not_false(self):
        rows = fl.build_rows({"0000000010": {"Plain Inc"}}, {})
        self.assertEqual(rows[0]["is_fund"], "unknown")
        self.assertEqual(rows[0]["reason"], "not_looked_up")


if __name__ == "__main__":
    unittest.main()
