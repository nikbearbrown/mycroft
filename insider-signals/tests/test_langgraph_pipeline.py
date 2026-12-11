"""
langgraph_pipeline.py (AGENT stage, gates G5/G6 groundwork).

Pinned here:
  - the conformance gate ends the run, writing nothing, on any failed upstream check: a wrong hash
    (G2, G3, Rule 12, G4 clusters.json), a failed or unpromoted G2/G3 summary, a G4 pre-registration
    mismatch, clusters.json built by another signals.py, or a return-like key in clusters.json;
  - a passing run stops at the attestation interrupt with a review packet marked
    "NOT ATTESTED — NOT A REPORT" and no report;
  - resuming without an attestation record, or with one that misses the run id, the self-attestation
    statement, the Tested rows or the Did not test list, writes no report; a complete record does;
  - the packet and report hold no return values; cluster_score copies only listed fields;
  - --no-llm: the research node never runs and there are no model notes; with notes, at most one per
    cluster, prefixed "Model judgment:", and any note with a digit is dropped;
  - the run log is append-only across nodes and across the resume;
  - TODO 10: in-memory checkpointer here; the SQLite checkpointer resumes a run from a new process.

Skipped (with a message) if LangGraph is not installed: run with the venv in ~/.venvs/insider-signals.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import langgraph  # noqa: F401
    import langgraph_pipeline as lp
    import signals
    HAVE_LG = True
except ImportError:                      # pragma: no cover
    HAVE_LG = False

RETURN_NAMES = ["abnormal_return", "stock_return", "spy_return", "entry_price", "exit_price", "window_status"]
RUN_DATE = "2026-12-05"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def cluster(cid, label, issuer="0000012345", name="Alpha Corp"):
    return {
        "cluster_id": cid, "label": label, "issuer_cik": issuer, "issuer_name": name, "signal_date": "2025-03-10",
        "anchor_date": "2025-03-03", "window_end": "2025-04-02", "period": "2024q3-2026q3", "score": "13",
        "n_insiders": 2, "has_ceo_or_cfo": True, "n_plan_or_unknown_buys": 0, "completing_accession": "0000012345-25-000002",
        "signal_date_accessions": ["0000012345-25-000002"], "source_quarter": "2025q1",
        "insiders": [{"owner_ciks": ["0001"], "accessions": ["0000012345-25-000001"], "role_weight": "3", "is_ceo": True,
                      "is_cfo": False, "value_usd": "2000000", "size_factor": 3, "contribution": "9"},
                     {"owner_ciks": ["0002"], "accessions": ["0000012345-25-000002"], "role_weight": "2", "is_ceo": False,
                      "is_cfo": False, "value_usd": "200000", "size_factor": 2, "contribution": "4"}],
        "members_at_signal": [{"accession": "0000012345-25-000001", "filing_date": "2025-03-03", "owner_ciks": ["0001"], "buys": ["a#1"]},
                              {"accession": "0000012345-25-000002", "filing_date": "2025-03-10", "owner_ciks": ["0002"], "buys": ["b#1"]}],
        "members_after_signal": [{"accession": "0000012345-25-000003", "filing_date": "2025-03-20", "owner_ciks": ["0003"], "buys": ["c#1"]}],
        "n_buys_at_signal": 2, "n_buys_after_signal": 1,
    }


def period_summary(**kw):
    s = {"eligible_buys": 10, "verified_buys": 20, "clusters": 2, "STRONG": 1, "WATCH": 1, "SKIP_buys": 6,
         "buys_in_clusters": 4, "skip_rate_of_eligible": 0.6, "skip_rate_of_verified": 0.3}
    s.update(kw)
    return s


GOOD_ATTESTATION = """## Attestation
- Recipe: insider-signal-agent v0.1.0
- By: Gomathy S. · 2026-12-05
- Run: {run_id}
- This is a self-attestation by the G6 reviewer during development; external review pending.

### Tested
| Ran | Saw | Expected |
|---|---|---|
| python langgraph_pipeline.py --no-llm | packet written, run paused | packet, no report |
| resumed without a record (deliberate break) | no report | no report |

### Did not test
- The research node with a live model.

### Broke during testing, fixed
- Nothing.
"""


@unittest.skipUnless(HAVE_LG, "LangGraph not installed (use ~/.venvs/insider-signals)")
class Pipeline(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.t)
        self.ver = self.t / "verified"
        self.ver.mkdir()
        self.build()

    # ------------------------------------------------------------- fixture
    def build(self, clusters_doc_edit=None, conf_edit=None):
        v = self.ver
        (v / "insider_buys.csv").write_text("buys\n")
        (v / "enriched_buys.csv").write_text("enriched\n")
        (v / "fund_lookup.csv").write_text("issuer_cik,is_fund\n")
        conf = {"insider_buys_sha256": sha(v / "insider_buys.csv"), "promoted": True, "failed_checks": []}
        if conf_edit:
            conf.update(conf_edit)
        (v / "conformance_summary.json").write_text(json.dumps(conf))
        (v / "enrich_summary.json").write_text(json.dumps({"enriched_buys_sha256": sha(v / "enriched_buys.csv"),
                                                           "promoted": True, "failed_checks": []}))
        (v / "fund_lookup_summary.json").write_text(json.dumps({"csv_sha256": sha(v / "fund_lookup.csv")}))
        doc = {"inputs": {"enriched_buys.csv": sha(v / "enriched_buys.csv"), "fund_lookup.csv": sha(v / "fund_lookup.csv"),
                          "PRE_REGISTRATION.md": "x" * 64},
               "script_sha256": signals.sha256_file(Path(signals.__file__)), "returns_read": False,
               "t_strong": "12", "t_strong_limitation": "uses scores from the whole period",
               "summary": {"combined": period_summary(), "2023q2-2024q2": period_summary(), "2024q3-2026q3": period_summary()},
               "funnel": {"total": {"verified_buys": 20, "eligible": 10}, "rule12_unknown_issuers": 0},
               "clusters": [cluster("C00001", "STRONG"), cluster("C00002", "WATCH", "0000067890", "Beta | Inc")]}
        if clusters_doc_edit:
            clusters_doc_edit(doc)
        (v / "clusters.json").write_text(json.dumps(doc))
        self.paths = lp.Paths(verified=v, reports=self.t / "reports", logs=self.t / "logs",
                              hashes={n: sha(v / n) for n in lp.GATE_HASHES})

    def graph(self, note_fn=None, checkpointer=None):
        return lp.build_graph(self.paths, checkpointer or lp.make_checkpointer("memory"), note_fn)

    def att(self, text):
        self.paths.attestations.mkdir(parents=True, exist_ok=True)
        (self.paths.attestations / "insider-signal-agent-isa-test.md").write_text(text)

    def assert_stopped_at_gate(self, failed_check):
        out = lp.start(self.graph(), "isa-test", RUN_DATE, True)
        self.assertFalse(out["gate_passed"])
        self.assertIn(failed_check, [c["check"] for c in out["gate_checks"] if not c["passed"]])
        self.assertNotIn("__interrupt__", out)
        self.assertFalse((self.t / "reports").exists())
        self.assertFalse((self.t / "logs").exists())

    # ------------------------------------------------------------- gates
    def test_passing_run_stops_at_attestation_with_packet_only(self):
        out = lp.start(self.graph(), "isa-test", RUN_DATE, True)
        self.assertTrue(out["gate_passed"], [c for c in out["gate_checks"] if not c["passed"]])
        self.assertIn("__interrupt__", out)
        packet = Path(out["packet_path"]).read_text()
        self.assertTrue(packet.startswith(f"# {lp.PACKET_MARK}"))
        self.assertTrue(packet.rstrip().endswith(f"# {lp.PACKET_MARK}"))
        self.assertIn("C00001 | STRONG", packet)
        self.assertIn("https://www.sec.gov/Archives/edgar/data/12345/000001234525000002/", packet)
        self.assertIn("(after signal) 2025-03-20", packet)
        self.assertIn("Beta / Inc", packet)                                   # table-safe issuer name
        self.assertIn("logs/attestations/insider-signal-agent-isa-test.md", packet)   # named by run id
        self.assertEqual(out["__interrupt__"][0].value["attestation_required"],
                         str(self.paths.attestations / "insider-signal-agent-isa-test.md"))
        self.assertEqual(list((self.t / "reports").glob("signal_report_*")), [])
        self.assertTrue((self.t / "logs" / "run_isa-test.json").exists())

    def test_wrong_hashes_stop_the_run(self):
        for name, check in (("insider_buys.csv", "G2: insider_buys.csv hash"), ("enriched_buys.csv", "G3: enriched_buys.csv hash"),
                            ("fund_lookup.csv", "Rule 12: fund_lookup.csv hash"), ("clusters.json", "G4: clusters.json hash")):
            with self.subTest(name):
                self.build()
                with open(self.ver / name, "a") as fh:
                    fh.write(" ")
                self.assert_stopped_at_gate(check)

    def test_failed_upstream_checks_stop_the_run(self):
        self.build(conf_edit={"failed_checks": ["keys"]})
        self.assert_stopped_at_gate("G2: conformance promoted, no failed check")
        self.build(clusters_doc_edit=lambda d: d.update(script_sha256="0" * 64))
        self.assert_stopped_at_gate("G4: clusters.json built by the current signals.py")
        self.build(clusters_doc_edit=lambda d: d.update(returns_read=True))
        self.assert_stopped_at_gate("G4: clusters.json holds no return")
        self.build(clusters_doc_edit=lambda d: d["clusters"][0].update(abnormal_return_21d="0.1"))
        self.assert_stopped_at_gate("G4: clusters.json holds no return")
        self.build(clusters_doc_edit=lambda d: d["inputs"].update({"fund_lookup.csv": "0" * 64}))
        self.assert_stopped_at_gate("G4: clusters.json built from the cleared inputs")

    def test_preregistration_mismatch_stops_the_run(self):
        self.build()
        text = lp.Paths().prereg.read_text(encoding="utf-8").replace("| Director | relationship includes director | 2 |",
                                                                      "| Director | relationship includes director | 2.5 |")
        self.paths.prereg = self.t / "PRE_REGISTRATION.md"
        self.paths.prereg.write_text(text, encoding="utf-8")
        self.assert_stopped_at_gate("G4: signals.py --check-prereg")

    # ------------------------------------------------------------- attestation
    def test_no_report_without_attestation(self):
        g = self.graph()
        lp.start(g, "isa-test", RUN_DATE, True)
        out = lp.resume(g, "isa-test")
        self.assertFalse(out["attested"])
        self.assertIn("no attestation record", out["attestation_problems"][0])
        self.assertNotIn("report_path", out)
        self.assertEqual(list((self.t / "reports").glob("signal_report_*")), [])

    def test_incomplete_attestations_refused(self):
        good = GOOD_ATTESTATION.format(run_id="isa-test")
        bad = {"wrong run id": GOOD_ATTESTATION.format(run_id="isa-other"),
               "no self-attestation": good.replace("This is a self-attestation by the G6 reviewer during development; external review pending.", "Reviewed."),
               "empty Did not test": good.replace("- The research node with a live model.\n", ""),
               "no Tested rows": good.replace("| python langgraph_pipeline.py --no-llm | packet written, run paused | packet, no report |\n", "")
                                     .replace("| resumed without a record (deliberate break) | no report | no report |\n", ""),
               "no By line": good.replace("- By: Gomathy S. · 2026-12-05\n", "")}
        for why, text in bad.items():
            with self.subTest(why):
                g = self.graph()
                lp.start(g, "isa-test", RUN_DATE, True)
                self.att(text)
                out = lp.resume(g, "isa-test")
                self.assertFalse(out["attested"], why)
                gate = [e for e in out["run_log"] if e["node"] == "attestation_gate"]
                self.assertEqual([e["attested"] for e in gate], [False], why)       # the gate itself refuses
                self.assertNotIn("report", [e["node"] for e in out["run_log"]], why)
                self.assertEqual(list((self.t / "reports").glob("signal_report_*")), [])

    def test_complete_attestation_writes_report_without_returns(self):
        g = self.graph()
        lp.start(g, "isa-test", RUN_DATE, True)
        self.att(GOOD_ATTESTATION.format(run_id="isa-test"))
        out = lp.resume(g, "isa-test")
        self.assertTrue(out["attested"], out.get("attestation_problems"))
        rep = Path(out["report_path"]).read_text()
        self.assertIn("Self-attested", rep)
        self.assertIn("The research node with a live model.", rep)            # limits copied from Did not test
        for n in RETURN_NAMES:
            self.assertNotIn(n, rep)

    def test_report_node_rechecks_the_record(self):
        state = {"run_id": "isa-test", "attestation_path": str(self.t / "missing.md"), "run_log": []}
        out = lp.report(state, self.paths)
        self.assertFalse(out["attested"])
        self.assertNotIn("report_path", out)

    # ------------------------------------------------------------- no returns
    def test_packet_has_no_return_values_and_cluster_score_copies_listed_fields(self):
        out = lp.start(self.graph(), "isa-test", RUN_DATE, True)
        packet = Path(out["packet_path"]).read_text()
        for n in RETURN_NAMES:
            self.assertNotIn(n, packet)
        self.build(clusters_doc_edit=lambda d: d["clusters"][0].update(abnormal_return_21d="0.123", price_status="priced"))
        st = lp.cluster_score({}, self.paths)                     # called directly, past the gate
        self.assertNotIn("abnormal_return_21d", json.dumps(st["clusters"]))
        self.assertNotIn("0.123", json.dumps(st["clusters"]))

    # ------------------------------------------------------------- notes
    def test_no_llm_produces_no_notes(self):
        def boom(_):
            raise AssertionError("research ran under --no-llm")
        out = lp.start(self.graph(note_fn=boom), "isa-test", RUN_DATE, True)
        self.assertFalse(out.get("notes"))
        self.assertNotIn("research", [e["node"] for e in out["run_log"]])
        self.assertNotIn(lp.NOTE_PREFIX, Path(out["packet_path"]).read_text())

    def test_notes_labeled_one_per_cluster_no_digits(self):
        replies = {"STRONG": "Two insiders bought, including the chief executive.", "WATCH": "Score of 13 from two insiders."}
        seen = []

        def fake(fields):
            seen.append(fields)
            return replies[fields["label"]]
        out = lp.start(self.graph(note_fn=fake), "isa-test", RUN_DATE, False)
        self.assertEqual(out["notes"], {"C00001": lp.NOTE_PREFIX + replies["STRONG"]})   # WATCH note had digits
        self.assertEqual(len(seen), 2)                                                     # one call per cluster
        self.assertEqual(set(seen[0]), {"label", "issuer_name", "signal_date", "n_insiders", "has_ceo_or_cfo",
                                        "n_plan_or_unknown_buys", "insiders", "period"})
        self.assertIn("*Model judgment: Two insiders bought", Path(out["packet_path"]).read_text())

    def test_valid_note(self):
        self.assertEqual(lp.valid_note("Model judgment: Broad buying."), "Model judgment: Broad buying.")
        self.assertIsNone(lp.valid_note("Up 5%"))
        self.assertIsNone(lp.valid_note(""))
        self.assertIsNone(lp.valid_note("x" * 500))

    # ------------------------------------------------------------- run log, checkpointer
    def test_run_log_append_only_across_resume(self):
        g = self.graph()
        first = lp.start(g, "isa-test", RUN_DATE, True)["run_log"]
        self.att(GOOD_ATTESTATION.format(run_id="isa-test"))
        second = lp.resume(g, "isa-test")["run_log"]
        self.assertEqual(second[:len(first)], first)
        self.assertEqual([e["node"] for e in second],
                         ["conformance_gate", "cluster_score", "review_packet", "attestation_gate", "report"])

    def test_sqlite_checkpointer_resumes_in_a_new_graph(self):
        db = self.t / "ck" / "agent.sqlite"
        ck1, ck2 = lp.make_checkpointer("sqlite", db), None
        try:
            lp.start(self.graph(checkpointer=ck1), "isa-test", RUN_DATE, True)
            ck1.conn.close()
            self.att(GOOD_ATTESTATION.format(run_id="isa-test"))
            ck2 = lp.make_checkpointer("sqlite", db)                                   # fresh connection
            out = lp.resume(self.graph(checkpointer=ck2), "isa-test")
        finally:
            for ck in (ck1, ck2):
                if ck is not None:
                    ck.conn.close()
        self.assertTrue(out["attested"])
        self.assertTrue(Path(out["report_path"]).exists())


if __name__ == "__main__":
    unittest.main()
