"""Sprint 5 tests: dbt exact matching, the exception queue, Splink candidates, rules baseline.

The pipeline runs once (dbt build included) on freshly generated seeded data.
These tests check structure and invariants. They never read the answer key:
grading is Sprint 7, after the key is frozen.
"""

from decimal import Decimal

import pytest

from recon_triage.generate import CONTROL_ACCOUNT, generate, write
from recon_triage.match import deterministic_match
from recon_triage.steps import ingest, load_manifest, validate_shape, verify_provenance
from recon_triage.suggest import run_suggestions


@pytest.fixture(scope="module")
def run(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("pipeline")
    d = tmp / "dev"
    write(generate(seed=42), d, tmp / "key-not-used.json", 42, {})
    verify_provenance(d)
    verified = validate_shape(ingest(d), load_manifest(d))
    exc = deterministic_match(verified, tmp / "recon.duckdb")
    sug = run_suggestions(exc)
    return verified, exc, sug


def test_every_row_is_either_matched_or_queued(run):
    verified, exc, _ = run
    sl_queued = sum(1 for e in exc["exceptions"] if e["subledger_txn_id"])
    gl_ctrl_queued = sum(1 for e in exc["exceptions"] if e["side"] == "gl_only")
    gl_ctrl_total = sum(1 for r in verified["gl"] if r["account"] == CONTROL_ACCOUNT)
    assert exc["matched_count"] + sl_queued == len(verified["subledger"])
    assert exc["matched_count"] + gl_ctrl_queued == gl_ctrl_total


def test_queue_explains_the_whole_reconciling_difference(run):
    verified, exc, _ = run
    sl_total = sum(Decimal(r["amount"]) for r in verified["subledger"])
    gl_ctrl = sum(Decimal(r["amount"]) for r in verified["gl"] if r["account"] == CONTROL_ACCOUNT)
    explained = sum(Decimal(e["amount_difference"]) for e in exc["exceptions"])
    assert explained == sl_total - gl_ctrl


def test_matching_is_one_to_one_so_a_second_gl_posting_stays_in_the_queue(run):
    _, exc, _ = run
    # 4 GL-side duplicates + 4 manual adjustments + 4 orphan references are planted on the GL side.
    assert exc["exceptions_by_side"]["gl_only"] == 12


def test_wrong_account_with_same_id_and_amount_is_paired_deterministically(run):
    _, exc, _ = run
    for e in exc["exceptions"]:
        if e["side"] == "both_mismatch":
            assert e["subledger_txn_id"] and e["gl_entry_id"]


def test_exception_ids_are_unique(run):
    _, exc, _ = run
    ids = [e["exception_id"] for e in exc["exceptions"]]
    assert len(ids) == len(set(ids))


def test_splink_candidates_point_only_at_unmatched_gl_entries(run):
    _, exc, sug = run
    sl_only = {e["subledger_txn_id"] for e in exc["exceptions"] if e["side"] == "subledger_only"}
    for c in sug["near_match_candidates"]:
        assert c["subledger_txn_id"] in sl_only
        assert c["match_probability"] >= sug["near_match_threshold"]


def test_splink_recovers_wrong_account_postings_that_lost_their_reference(run):
    _, _, sug = run
    wrong = [c for c in sug["near_match_candidates"] if not c["gl_is_control"]]
    assert len(wrong) >= 1 and all(c["gl_account"] != CONTROL_ACCOUNT for c in wrong)


def test_every_item_gets_exactly_one_rules_suggestion_with_evidence(run):
    _, _, sug = run
    for e in sug["exceptions"]:
        assert len(e["suggestions"]) == 1
        s = e["suggestions"][0]
        assert s["source"] == "rules" and s["evidence"].strip()


def test_rules_abstain_only_as_unexplained(run):
    _, _, sug = run
    for e in sug["exceptions"]:
        s = e["suggestions"][0]
        if s["abstained"]:
            assert s["suggested_class"] == "unexplained"


def test_both_mismatch_items_are_suggested_as_mapping_errors(run):
    _, _, sug = run
    for e in sug["exceptions"]:
        if e["side"] == "both_mismatch":
            assert e["suggestions"][0]["suggested_class"] == "mapping_error"


def test_nothing_is_ever_resolved(run):
    _, _, sug = run
    assert sug["all_unreviewed"]
    assert all(e["status"] == "unreviewed" and e["reviewer"] is None and e["final_class"] is None
               for e in sug["exceptions"])
