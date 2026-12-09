"""
server.py: read-only MCP tools over committed outputs.

What is pinned here:
  - every source is checked against its SHA-256 pin; a changed or missing file is refused;
  - the signal report must state self-attestation and "no returns", have exactly the expected
    Signals columns, and agree with the run log (same run, attested, same cluster / STRONG / WATCH
    counts); otherwise every tool refuses;
  - get_cluster: id format checked; fields, members, after-signal flags and SEC links parsed as
    printed; issuer names with parentheses; unknown id refused;
  - list_strong_clusters: STRONG only, report order, paging, inclusive signal-date range, bounds;
  - get_backtest_summary: results copied exactly from the backtest output (never recomputed), with
    all four caveats on every answer; window filter; bad window refused;
  - no cluster answer carries a return-like field;
  - server.py imports nothing that computes prices or returns and never reads data/verified/;
  - the MCP wiring: four tools, all read-only, errors reach the client as tool errors;
  - the real committed outputs: pins match the hashes in RUN_LOG.md, the files are committed and
    unchanged, 4,341 clusters / 518 STRONG, and C02794 is the cluster checked by hand at G6.

No network. Synthetic files except in RealOutputs.
"""

from __future__ import annotations

import ast
import asyncio
import copy
import json
import logging
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import server  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RUN = "isa-TEST"


def member(d, ciks, acc, after=False, cik="1111"):
    url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/"
    return f"{'(after signal) ' if after else ''}{d} · {', '.join(ciks)} · [{acc}]({url})"


ROWS = [
    ("C00001", "STRONG", "ALPHA CORP (0000001111)", "2024-01-05", "12", "2", "yes", "0",
     [member("2024-01-04", ["0000000101"], "0000000001-24-000001"),
      member("2024-01-05", ["0000000102", "0000000103"], "0000000001-24-000002"),
      member("2024-01-09", ["0000000104"], "0000000001-24-000003", after=True)]),
    ("C00002", "WATCH", "Beta (Holdings) Inc. (0000002222)", "2024-02-01", "3.5", "2", "no", "1",
     [member("2024-02-01", ["0000000201"], "0000000002-24-000001"),
      member("2024-02-01", ["0000000202"], "0000000002-24-000002")]),
    ("C00003", "STRONG", "GAMMA / DELTA LLC (0000003333)", "2024-03-10", "13.5", "3", "no", "0",
     [member("2024-03-10", ["0000000301"], "0000000003-24-000001"),
      member("2024-03-10", ["0000000302"], "0000000003-24-000002"),
      member("2024-03-10", ["0000000303"], "0000000003-24-000003")]),
    ("C00004", "STRONG", "EPSILON INC (0000004444)", "2024-04-20", "20", "4", "yes", "0",
     [member("2024-04-19", ["0000000401"], "0000000004-24-000001"),
      member("2024-04-20", ["0000000402"], "0000000004-24-000002")]),
]


def report_text(rows=ROWS, header=server.SIGNALS_HEADER, attested=True, no_returns=True, run=RUN):
    lines = ["# Signal report — insider-signal-agent v0.1.0", "", f"- Run `{run}` · 2024-05-01"]
    if attested:
        lines.append("- **Self-attested** by the G6 reviewer during development (external review pending): `x.md`")
    if no_returns:
        lines.append("- This report contains no returns; the Rule 14 backtest reports them separately.")
    lines += ["", "## Funnel", "", "## Signals", "", header, "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append("| " + " | ".join(list(r[:8]) + ["<br>".join(r[8])]) + " |")
    lines += ["", "## Model notes", "", "None.", ""]
    return "\n".join(lines)


def run_log(strong=3, watch=1, attested=True, run=RUN):
    return {"run_id": run, "run_date": "2024-05-01", "attested": attested,
            "attestation_path": f"/somewhere/logs/attestations/insider-signal-agent-{run}.md",
            "counts": {"combined": {"clusters": strong + watch, "STRONG": strong, "WATCH": watch}},
            "t_strong": "12", "t_strong_limitation": "uses the whole period", "inputs": {"a.csv": "ab" * 32}}


CELL = {"mean": 0.0123, "median": -0.001, "n": 10, "n_not_closed": 0, "n_units": 12, "n_unpriced": 2,
        "p_holm": 0.9, "share_positive": 0.4,
        "tests": {k: {"df": 5, "mean": 0.0123, "n": 10, "n_clusters": 6, "p": 0.3, "se": 0.01, "t": 1.23}
                  for k in ("entry_date", "entry_month", "issuer")}}


def backtest_json():
    res = {w: {p: {g: copy.deepcopy(CELL) for g in ("STRONG", "WATCH", "all_eligible_buys")}
               for p in ("combined", "2023q2-2024q2", "2024q3-2026q3")} for w in ("21d", "63d")}
    res["63d"]["combined"]["STRONG"]["mean"] = -0.0042
    return {"caveats": {"survivorship": "S", "coverage": "C", "t_strong": "T", "price_exposure": "P"},
            "eligible_buys": 100, "gate_checks": [], "generated_at": "2024-05-02T00:00:00Z",
            "inputs": {"clusters.json": "cd" * 32}, "results": res, "rule14_checks": [],
            "script": "backtest.py", "script_sha256": "ef" * 32, "t_strong": "12"}


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.write()

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def write(self, report=None, log=None, bt=None):
        files = {"signal_report": ("reports/report.md", report if report is not None else report_text()),
                 "run_log": ("logs/run.json", json.dumps(log if log is not None else run_log())),
                 "backtest": ("logs/bt.json", json.dumps(bt if bt is not None else backtest_json()))}
        self.sources = {}
        for name, (rel, text) in files.items():
            p = self.tmp / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
            self.sources[name] = (rel, server.sha256_bytes(p.read_bytes()))
        self.store = server.Store(self.tmp, self.sources)

    def refused(self, fn, *a, contains=""):
        with self.assertRaises(server.ServerError) as cm:
            fn(*a)
        self.assertIn(contains, str(cm.exception))


# ----------------------------------------------------------------------- source checks

class SourceChecks(Fixture):
    def test_changed_file_is_refused_by_every_tool(self):
        p = self.tmp / "reports/report.md"
        p.write_text(p.read_text() + "\n", encoding="utf-8")
        store = server.Store(self.tmp, self.sources)
        self.refused(server.get_cluster, store, "C00001", contains="pinned")
        self.refused(server.list_strong_clusters, store, contains="pinned")
        self.refused(server.get_run_summary, store, contains="pinned")
        bt = self.tmp / "logs/bt.json"
        bt.write_text(bt.read_text().replace("0.0123", "0.0124", 1), encoding="utf-8")
        self.refused(server.get_backtest_summary, server.Store(self.tmp, self.sources), contains="pinned")

    def test_missing_file_is_refused(self):
        (self.tmp / "logs/run.json").unlink()
        self.refused(server.get_cluster, server.Store(self.tmp, self.sources), "C00001", contains="not found")

    def test_report_must_state_attestation_and_no_returns(self):
        self.write(report=report_text(attested=False))
        self.refused(server.get_cluster, self.store, "C00001", contains="Self-attested")
        self.write(report=report_text(no_returns=False))
        self.refused(server.get_cluster, self.store, "C00001", contains="no returns")

    def test_unexpected_columns_are_refused(self):
        hdr = server.SIGNALS_HEADER.replace("| Score |", "| Abnormal return |")
        self.write(report=report_text(header=hdr))
        self.refused(server.list_strong_clusters, self.store, contains="columns")

    def test_counts_must_agree_with_the_run_log(self):
        self.write(log=run_log(strong=2, watch=2))
        self.refused(server.get_cluster, self.store, "C00001", contains="STRONG")
        self.write(log=run_log(run="isa-OTHER"))
        self.refused(server.get_cluster, self.store, "C00001", contains="different runs")
        self.write(log=run_log(attested=False))
        self.refused(server.get_run_summary, self.store, contains="not attested")

    def test_malformed_member_is_refused(self):
        rows = copy.deepcopy(ROWS)
        rows[0] = rows[0][:8] + (["2024-01-04 · 0000000101 · [bad](http://example.com/)"],)
        self.write(report=report_text(rows=rows))
        self.refused(server.get_cluster, self.store, "C00001", contains="bad member")


# ----------------------------------------------------------------------- tools

class GetCluster(Fixture):
    def test_fields_and_members_as_printed(self):
        c = server.get_cluster(self.store, "C00001")
        self.assertEqual((c["label"], c["issuer_name"], c["issuer_cik"], c["signal_date"], c["score"]),
                         ("STRONG", "ALPHA CORP", "0000001111", "2024-01-05", "12"))
        self.assertEqual((c["n_insiders"], c["has_ceo_or_cfo"], c["n_plan_or_unknown_buys"]), (2, True, 0))
        self.assertEqual([m["after_signal"] for m in c["members"]], [False, False, True])
        self.assertEqual(c["members"][1]["owner_ciks"], ["0000000102", "0000000103"])
        self.assertEqual(c["members"][2]["filing_url"],
                         "https://www.sec.gov/Archives/edgar/data/1111/000000000124000003/")
        self.assertEqual(c["run_id"], RUN)
        self.assertEqual(c["source"], [{"file": "reports/report.md", "sha256": self.sources["signal_report"][1]}])
        self.assertIn("self-attestation", c["note"])

    def test_issuer_name_with_parentheses_and_lowercase_id(self):
        c = server.get_cluster(self.store, " c00002 ")
        self.assertEqual((c["issuer_name"], c["issuer_cik"], c["score"]), ("Beta (Holdings) Inc.", "0000002222", "3.5"))

    def test_bad_and_unknown_ids(self):
        for bad in ("", "C1", "C000011", "X00001", "C0000a", None):
            self.refused(server.get_cluster, self.store, bad, contains="must look like")
        self.refused(server.get_cluster, self.store, "C09999", contains="no such cluster")

    def test_answers_are_copies(self):
        c = server.get_cluster(self.store, "C00001")
        c["members"].clear()
        self.assertEqual(len(server.get_cluster(self.store, "C00001")["members"]), 3)

    def test_return_like_field_is_refused(self):
        self.refused(server._no_return_keys, {"a": [{"abnormal_return_21d": 1}]}, "x", contains="looks like a return")
        self.refused(server._no_return_keys, {"entry_price": 1}, "x", contains="looks like a return")


class ListStrong(Fixture):
    def test_strong_only_in_report_order(self):
        out = server.list_strong_clusters(self.store)
        self.assertEqual([c["cluster_id"] for c in out["clusters"]], ["C00001", "C00003", "C00004"])
        self.assertEqual(out["total"], 3)
        first = out["clusters"][0]
        self.assertEqual((first["n_members"], first["n_members_after_signal"]), (3, 1))
        self.assertNotIn("members", first)

    def test_paging(self):
        out = server.list_strong_clusters(self.store, limit=1, offset=1)
        self.assertEqual(([c["cluster_id"] for c in out["clusters"]], out["total"]), (["C00003"], 3))
        self.assertEqual(server.list_strong_clusters(self.store, limit=5, offset=3)["clusters"], [])

    def test_inclusive_date_range(self):
        out = server.list_strong_clusters(self.store, signal_date_from="2024-01-05", signal_date_to="2024-03-10")
        self.assertEqual([c["cluster_id"] for c in out["clusters"]], ["C00001", "C00003"])
        out = server.list_strong_clusters(self.store, signal_date_from="2024-01-06")
        self.assertEqual([c["cluster_id"] for c in out["clusters"]], ["C00003", "C00004"])

    def test_bounds(self):
        for kw in ({"limit": 0}, {"limit": server.MAX_LIMIT + 1}, {"offset": -1}, {"limit": "5"},
                   {"signal_date_from": "2024-13-01"}, {"signal_date_to": "yesterday"}):
            with self.subTest(**{k: str(v) for k, v in kw.items()}), self.assertRaises(server.ServerError):
                server.list_strong_clusters(self.store, **kw)


class BacktestSummary(Fixture):
    def test_results_are_copied_exactly(self):
        src = backtest_json()
        out = server.get_backtest_summary(self.store)
        for w in ("21d", "63d"):
            self.assertEqual(out["windows"][w]["results"], src["results"][w])
        self.assertEqual((out["windows"]["21d"]["role"], out["windows"]["63d"]["role"]), ("primary", "secondary"))
        self.assertEqual(out["windows"]["63d"]["results"]["combined"]["STRONG"]["mean"], -0.0042)
        for k in ("generated_at", "script_sha256", "inputs", "t_strong", "eligible_buys"):
            self.assertEqual(out[k], src[k], k)

    def test_every_answer_carries_all_four_caveats(self):
        for w in (None, "21d", "63d"):
            out = server.get_backtest_summary(self.store, w)
            self.assertEqual(out["caveats"], backtest_json()["caveats"])
            self.assertEqual(set(out["caveats"]), {"survivorship", "coverage", "t_strong", "price_exposure"})

    def test_window_filter_and_bad_window(self):
        self.assertEqual(list(server.get_backtest_summary(self.store, "63d")["windows"]), ["63d"])
        self.assertEqual(list(server.get_backtest_summary(self.store)["windows"]), ["21d", "63d"])
        self.refused(server.get_backtest_summary, self.store, "5d", contains="window")

    def test_answers_are_copies(self):
        out = server.get_backtest_summary(self.store, "21d")
        out["windows"]["21d"]["results"]["combined"]["STRONG"]["mean"] = 99
        out["caveats"].clear()
        again = server.get_backtest_summary(self.store, "21d")
        self.assertEqual(again["windows"]["21d"]["results"]["combined"]["STRONG"]["mean"], 0.0123)
        self.assertEqual(len(again["caveats"]), 4)


class RunSummary(Fixture):
    def test_fields(self):
        out = server.get_run_summary(self.store)
        self.assertEqual((out["run_id"], out["attested"], out["self_attestation"]), (RUN, True, True))
        self.assertEqual(out["attestation_record"], f"insider-signal-agent-{RUN}.md")   # no local path
        self.assertNotIn("/somewhere", json.dumps(out))
        self.assertEqual(out["counts"], run_log()["counts"])


# ----------------------------------------------------------------------- nothing computed, nothing else read

class ReadOnly(Fixture):
    ALLOWED_IMPORTS = {"__future__", "argparse", "copy", "hashlib", "json", "re", "sys", "datetime", "pathlib",
                       "typing", "fastmcp", "fastmcp.exceptions"}

    def test_imports_nothing_that_computes(self):
        tree = ast.parse((ROOT / "server.py").read_text(encoding="utf-8"))
        mods = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                mods |= {a.name for a in n.names}
            elif isinstance(n, ast.ImportFrom):
                mods.add(n.module)
        self.assertLessEqual(mods, self.ALLOWED_IMPORTS, mods - self.ALLOWED_IMPORTS)
        src = (ROOT / "server.py").read_text(encoding="utf-8")
        for word in ("data/verified", "enriched_buys", "clusters.json", "import enrich", "import backtest",
                     "import signals", "requests", "urllib", "open(", "write_"):
            self.assertNotIn(word, src.split('"""', 2)[2], word)

    def test_reads_only_the_pinned_files(self):
        seen = []
        real = Path.read_bytes

        def spy(p):
            seen.append(Path(p).resolve())
            return real(p)
        with mock.patch.object(Path, "read_bytes", spy):
            server.get_cluster(self.store, "C00001")
            server.list_strong_clusters(self.store)
            server.get_backtest_summary(self.store)
            server.get_run_summary(self.store)
        allowed = {(self.tmp / rel).resolve() for rel, _ in self.sources.values()}
        self.assertEqual(set(seen), allowed)
        self.assertEqual(len(seen), 3)                      # each file read once

    def test_no_return_field_in_any_cluster_answer(self):
        for cid in ("C00001", "C00002", "C00003", "C00004"):
            server._no_return_keys(server.get_cluster(self.store, cid), cid)


# ----------------------------------------------------------------------- MCP wiring

class McpWiring(Fixture):
    def call(self, coro_fn):
        from fastmcp import Client

        async def go():
            async with Client(server.build_server(self.store)) as c:
                return await coro_fn(c)
        return asyncio.run(go())

    def test_four_read_only_tools(self):
        tools = self.call(lambda c: c.list_tools())
        self.assertEqual(sorted(t.name for t in tools),
                         ["get_backtest_summary", "get_cluster", "get_run_summary", "list_strong_clusters"])
        for t in tools:
            a = t.annotations
            with self.subTest(tool=t.name):
                self.assertEqual((a.readOnlyHint, a.destructiveHint, a.idempotentHint, a.openWorldHint),
                                 (True, False, True, False))

    def test_calls_return_the_plain_function_answers(self):
        r = self.call(lambda c: c.call_tool("get_cluster", {"cluster_id": "C00003"}))
        self.assertEqual(r.data, server.get_cluster(self.store, "C00003"))
        r = self.call(lambda c: c.call_tool("list_strong_clusters", {"limit": 2}))
        self.assertEqual([x["cluster_id"] for x in r.data["clusters"]], ["C00001", "C00003"])
        r = self.call(lambda c: c.call_tool("get_backtest_summary", {"window": "21d"}))
        self.assertEqual(r.data["caveats"]["price_exposure"], "P")

    def test_errors_reach_the_client(self):
        from fastmcp.exceptions import ToolError
        logging.disable(logging.CRITICAL)                  # fastmcp logs the server-side error
        self.addCleanup(logging.disable, logging.NOTSET)
        with self.assertRaises(ToolError) as cm:
            self.call(lambda c: c.call_tool("get_cluster", {"cluster_id": "C09999"}))
        self.assertIn("no such cluster", str(cm.exception))


# ----------------------------------------------------------------------- the real committed outputs

class RealOutputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = server.Store()

    def test_pins_match_the_run_log(self):
        log = (ROOT / "logs/RUN_LOG.md").read_text(encoding="utf-8")
        for name, (rel, pin) in server.SOURCES.items():
            with self.subTest(file=rel):
                self.assertTrue(pin in log or f"{pin[:8]}…{pin[-5:]}" in log, rel)

    def test_files_are_committed_and_unchanged(self):
        if shutil.which("git") is None or subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=ROOT,
                                                         capture_output=True).returncode != 0:
            self.skipTest("not in a git work tree")
        for rel, _ in server.SOURCES.values():
            with self.subTest(file=rel):
                r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT, capture_output=True)
                self.assertEqual(r.returncode, 0, f"{rel} is not tracked")
                r = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], cwd=ROOT)
                self.assertEqual(r.returncode, 0, f"{rel} differs from HEAD")

    def test_counts(self):
        cl = self.store.clusters()
        self.assertEqual((len(cl), sum(c["label"] == "STRONG" for c in cl)), (4341, 518))
        self.assertEqual(server.list_strong_clusters(self.store)["total"], 518)

    def test_c02794_is_the_cluster_checked_at_g6(self):
        c = server.get_cluster(self.store, "C02794")
        self.assertEqual((c["label"], c["issuer_cik"], c["score"], len(c["members"])), ("STRONG", "0001770450", "14", 4))
        self.assertIn("0000950170-25-077397", [m["accession"] for m in c["members"]])

    def test_backtest_summary_matches_the_committed_report(self):
        out = server.get_backtest_summary(self.store, "21d")
        s = out["windows"]["21d"]["results"]["combined"]["STRONG"]
        self.assertEqual((s["n_units"], s["n"], s["n_unpriced"]), (518, 444, 74))
        self.assertEqual(f"{s['tests']['entry_date']['p']:.4f}", "0.2486")
        self.assertIn("8,808", out["caveats"]["survivorship"])

    def test_no_return_field_in_any_real_cluster(self):
        for c in self.store.clusters():
            server._no_return_keys(c, c["cluster_id"])


if __name__ == "__main__":
    unittest.main()
