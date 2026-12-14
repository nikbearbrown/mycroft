"""Sprint 16: the real-traffic comparison, and the censoring guard on it."""
import json
from pathlib import Path

import pytest

from gateway.bench.realtraffic import (break_even, ceiling_of, corrections,
                                       describe, served_rows, stats)

RESULTS = Path(__file__).resolve().parents[1] / "bench" / "results"


def row(file, tier, passed, reason, tokens, cost, latency=1000):
    return {"file": file, "tier": tier, "passed": passed, "reason": reason,
            "tokens_out": tokens, "cost_usd": cost, "latency_ms": latency,
            "text": ""}


def run(tier, rows, override=None):
    return {"run_id": "t", "forced_tier": tier, "mode": "measure",
            "max_tokens_override": override, "rows": rows}


# --- the budget a run actually used -----------------------------------------

def test_ceiling_comes_from_the_flag_when_it_was_passed():
    assert ceiling_of(run("cheap", [], override=2000), None) == 2000


def test_ceiling_is_inferred_from_truncated_rows_when_policy_set_it():
    r = run("cheap", [row("a", "cheap", False, "truncated", 1024, 0.0),
                      row("b", "cheap", True, "", 700, 0.0)])
    assert ceiling_of(r, None) == 1024


def test_ceiling_is_unknown_when_nothing_truncated_and_no_flag():
    r = run("cheap", [row("a", "cheap", True, "", 700, 0.0)])
    assert ceiling_of(r, None) is None


def test_an_explicit_budget_wins_over_both():
    r = run("cheap", [row("a", "cheap", False, "truncated", 1024, 0.0)], override=1024)
    assert ceiling_of(r, 2000) == 2000


def test_a_recorded_budget_is_preferred_over_inference():
    """Sprint 16: a run that records its budget does not have to have hit it."""
    r = run("cheap", [row("a", "cheap", True, "", 700, 0.0)])
    r["rows"][0]["budget"] = 2000
    r["budgets"] = [2000]
    assert ceiling_of(r, None) == 2000


def test_a_run_spanning_two_budgets_has_no_single_ceiling():
    r = run("cheap", [row("a", "cheap", True, "", 700, 0.0),
                      row("b", "cheap", True, "", 900, 0.0)])
    r["rows"][0]["budget"] = 1024
    r["rows"][1]["budget"] = 2000
    assert ceiling_of(r, None) is None


# --- the break-even rule ----------------------------------------------------

def test_break_even_prefers_cheap_when_the_retry_is_rare_enough():
    be = break_even(c_cheap=0.0001, p_cheap=0.9, c_mid=0.0010)
    assert be["winner"] == "cheap"


def test_break_even_prefers_mid_when_the_retry_is_likely():
    be = break_even(c_cheap=0.0005, p_cheap=0.2, c_mid=0.0010)
    assert be["winner"] == "mid"


def test_break_even_is_none_when_an_input_is_missing():
    assert break_even(None, 0.5, 0.001) is None
    assert break_even(0.001, None, 0.001) is None


# --- the four corrections ---------------------------------------------------

@pytest.fixture
def censored_pair():
    """Two tiers that truncate on different requests, as Sprint 14 did."""
    cheap = served_rows(run("cheap", [
        row("A", "cheap", True, "", 700, 0.00020),
        row("B", "cheap", False, "truncated", 1024, 0.00040),
        row("C", "cheap", False, "missing_keys", 600, 0.00018),
    ]))
    mid = served_rows(run("mid", [
        row("A", "mid", True, "", 720, 0.00050),
        row("B", "mid", True, "", 800, 0.00055),
        row("C", "mid", False, "truncated", 1024, 0.00070),
    ]))
    return cheap, mid


def test_paired_complete_cases_keeps_only_requests_clean_on_both_tiers(censored_pair):
    paired = [k for k in corrections(*censored_pair)
              if k["name"] == "paired complete cases"][0]
    assert paired["paired_files"] == ["A"]      # B truncated on cheap, C on mid
    assert paired["n_cheap"] == paired["n_mid"] == 1


def test_unpaired_exclusion_averages_the_tiers_over_different_requests(censored_pair):
    unpaired = [k for k in corrections(*censored_pair)
                if k["name"].startswith("excluded from both")][0]
    # cheap keeps A and C, mid keeps A and B -- same count, different work
    assert unpaired["n_cheap"] == unpaired["n_mid"] == 2


def test_sprint_14_correction_leaves_truncated_calls_in_the_cost(censored_pair):
    cheap, mid = censored_pair
    observed = [k for k in corrections(cheap, mid) if k["name"] == "as observed"][0]
    published = [k for k in corrections(cheap, mid)
                 if k["name"].startswith("pass rate only")][0]
    assert published["c_cheap"] == observed["c_cheap"]
    assert published["c_mid"] == observed["c_mid"]
    assert published["p_cheap"] != observed["p_cheap"]


def test_every_correction_reports_a_break_even(censored_pair):
    assert all(k["be"] for k in corrections(*censored_pair))


# --- the guard that matters -------------------------------------------------

def test_a_run_with_calls_at_the_ceiling_is_counted_as_censored():
    r = run("cheap", [row("a", "cheap", False, "truncated", 1024, 0.0),
                      row("b", "cheap", True, "", 700, 0.0)])
    assert describe(r, 1024)["at_ceiling"] == 1


def test_a_run_clear_of_the_ceiling_is_not_censored():
    r = run("cheap", [row("a", "cheap", True, "", 980, 0.0),
                      row("b", "cheap", True, "", 700, 0.0)])
    assert describe(r, 2000)["at_ceiling"] == 0


def test_unserved_requests_are_counted_but_not_averaged():
    r = run("cheap", [row("a", "cheap", True, "", 700, 0.0004),
                      {"file": "b", "reason": "rate_limited"}])
    d = describe(r, None)
    assert (d["requests"], d["served"]) == (2, 1)
    assert d["cost_mean"] == pytest.approx(0.0004)


# --- against the record ------------------------------------------------------

@pytest.mark.skipif(not (RESULTS / "2026-11-30-real-cheap.json").exists(),
                    reason="Sprint 14 result files not present")
def test_it_reproduces_the_numbers_sprint_14_published():
    """FINDINGS section 18: cheap 4/10, mid 7/11, and mid winning at the
    observed rates by the margin the report states."""
    load = lambda t: json.loads(
        (RESULTS / ("2026-11-30-real-%s.json" % t)).read_text(encoding="utf-8"))
    cheap, mid = describe(load("cheap"), 1024), describe(load("mid"), 1024)
    assert (cheap["passed"], cheap["served"]) == (4, 10)
    assert (mid["passed"], mid["served"]) == (7, 11)
    assert cheap["at_ceiling"] + mid["at_ceiling"] == 4

    corr = {k["name"]: k for k in corrections(served_rows(load("cheap")),
                                              served_rows(load("mid")))}
    observed = corr["as observed"]["be"]
    assert observed["winner"] == "mid"
    assert observed["start_cheap"] == pytest.approx(0.000597, abs=5e-7)
    assert observed["start_mid"] == pytest.approx(0.000548, abs=5e-7)

    published = corr["pass rate only (Sprint 14 as published)"]["be"]
    assert published["winner"] == "cheap"
    assert published["start_cheap"] == pytest.approx(0.000542, abs=5e-7)


@pytest.mark.skipif(not (RESULTS / "2026-11-30-real-cheap.json").exists(),
                    reason="Sprint 14 result files not present")
def test_the_corrections_disagree_on_sprint_14s_data():
    """The finding this sprint turns on: which correction you pick decides
    the answer, so the answer is not a result."""
    load = lambda t: json.loads(
        (RESULTS / ("2026-11-30-real-%s.json" % t)).read_text(encoding="utf-8"))
    winners = {k["be"]["winner"] for k in corrections(served_rows(load("cheap")),
                                                      served_rows(load("mid")))}
    assert winners == {"cheap", "mid"}
