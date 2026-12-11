"""
G5 link check (link_check.py).

What is pinned here:
  - links are extracted only in the packet's filing-folder form, de-duplicated and sorted;
  - the sample is seeded from the packet's SHA-256: same packet, same sample; k is enforced;
  - a link resolves only on HTTP 200 with the accession number on the page; a 404 is recorded
    as not resolving; 403 halts (through ingest.SecClient);
  - every request is logged, at the configured spacing, and neither the request log nor the
    results file contains the User-Agent value.

No network: the opener, clock and sleep are injected (fakes from test_ingest).
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ingest  # noqa: E402
import link_check  # noqa: E402
from test_ingest import UA, FakeClock, FakeResponse, FakeSec  # noqa: E402


def url(cik: int, acc: str) -> str:
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc}/"


ACCS = [f"{i:010d}25{i:06d}" for i in range(1, 31)]
LINKS = [url(1000 + i, a) for i, a in enumerate(ACCS)]


def packet_text(links=LINKS) -> str:
    rows = "\n".join(f"- member · [filing]({u})" for u in links)
    # a duplicate, a non-folder link and a bare URL must not be counted
    return (f"# NOT ATTESTED — NOT A REPORT\n{rows}\n- dup [f]({links[0]})\n"
            f"- [x](https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany)\n{links[1]}\n")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.packet = self.dir / "review_packet_isa-20261206T070023Z.md"
        self.packet.write_text(packet_text(), encoding="utf-8")
        self.clock = FakeClock()

    def tearDown(self):
        self.tmp.cleanup()

    def client(self, routes):
        self.sec = FakeSec(routes)
        return ingest.SecClient(UA, 1.0, self.dir / "out" / "request_log.jsonl",
                                opener=self.sec, clock=self.clock.monotonic,
                                sleep=self.clock.sleep, now=self.clock.now)


class TestSample(Base):
    def test_extract_unique_sorted_folder_links_only(self):
        self.assertEqual(link_check.extract_links(packet_text()), sorted(LINKS))

    def test_seeded_sample_is_reproducible_and_sized(self):
        sha = hashlib.sha256(self.packet.read_bytes()).hexdigest()
        seed = link_check.seed_from_sha(sha)
        a = link_check.draw_sample(sorted(LINKS), seed, 25)
        self.assertEqual(a, link_check.draw_sample(sorted(LINKS), seed, 25))
        self.assertEqual(len(set(a)), 25)
        self.assertNotEqual(a, link_check.draw_sample(sorted(LINKS), seed + 1, 25))
        with self.assertRaises(ValueError):
            link_check.draw_sample(sorted(LINKS[:5]), seed, 25)


class TestRun(Base):
    def ok(self, u, named=True):
        acc = link_check.accession_of(u)
        dashed = f"{acc[:10]}-{acc[10:12]}-{acc[12:]}"
        return FakeResponse(200, f"<html>Index of {dashed if named else 'other'}</html>".encode())

    def test_all_resolve_logged_spaced_no_user_agent_stored(self):
        client = self.client({u: [self.ok(u)] for u in LINKS})
        s = link_check.run(self.packet, client, self.dir / "out", k=25)
        self.assertEqual((s["resolved"], s["requests"], s["links_in_packet"]), (25, 25, 30))
        log = (self.dir / "out" / "request_log.jsonl").read_text()
        self.assertEqual(len(log.splitlines()), 25)
        self.assertTrue(all(abs(d - 1.0) < 1e-9 for d in self.clock.sleeps))
        self.assertEqual(len(self.clock.sleeps), 24)
        res = (self.dir / "out" / "results_isa-20261206T070023Z.json").read_text()
        for text in (log, res):
            self.assertNotIn(UA, text)
            self.assertNotIn("example.org", text)
        self.assertEqual(json.loads(res)["packet_sha256"],
                         hashlib.sha256(self.packet.read_bytes()).hexdigest())
        self.assertTrue(all(h["User-Agent"] == UA for _, h in self.sec.calls))

    def test_404_and_missing_accession_do_not_resolve(self):
        routes = {u: [self.ok(u)] for u in LINKS}
        sample = link_check.draw_sample(
            sorted(LINKS), link_check.seed_from_sha(
                hashlib.sha256(self.packet.read_bytes()).hexdigest()), 25)
        del routes[sample[0]]                       # FakeSec answers 404
        routes[sample[1]] = [self.ok(sample[1], named=False)]
        client = self.client(routes)
        s = link_check.run(self.packet, client, self.dir / "out", k=25)
        self.assertEqual(s["resolved"], 23)
        by = {r["url"]: r for r in s["results"]}
        self.assertEqual(by[sample[0]]["status"], 404)
        self.assertFalse(by[sample[1]]["resolves"])

    def test_403_halts(self):
        client = self.client({u: [FakeResponse(403)] for u in LINKS})
        with self.assertRaises(ingest.HaltError):
            link_check.run(self.packet, client, self.dir / "out", k=25)

    def test_main_refuses_without_user_agent(self):
        self.assertEqual(link_check.main([str(self.packet)], env={}), 1)


if __name__ == "__main__":
    unittest.main()
