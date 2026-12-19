"""Week 10 on hand-made inputs (no network, no model): the frozen signal contract 1.0 and live mode's quarter rules."""

import json
from pathlib import Path

import live
from ai_debt_tracker.signals import compute as sig
from ai_debt_tracker.signals import contract

from test_week7 import _episode

CONTRACTS = Path(__file__).resolve().parents[1] / "contracts"


def _rules(path: Path) -> dict:
    d = json.loads(path.read_text(encoding="utf-8"))
    d.pop("$id")
    d.pop("description")
    for kind in ("company_quarter", "sector_quarter"):
        d["$defs"][kind]["properties"].pop("schema_version")
    return d


def test_contract_1_0_has_the_drafts_rules_and_only_a_new_version():
    one = json.loads((CONTRACTS / "signals_1.0.schema.json").read_text(encoding="utf-8"))
    assert one["$id"].endswith("/1.0")
    for kind in ("company_quarter", "sector_quarter"):
        assert one["$defs"][kind]["properties"]["schema_version"] == {"const": "1.0"}
    assert _rules(CONTRACTS / "signals_1.0.schema.json") == _rules(CONTRACTS / "signals_v1.schema.json")


def test_a_v2_record_is_published_under_1_0_and_a_broken_one_is_refused():
    draft = sig.company_quarter(_episode())
    assert draft["schema_version"] == "1.0-draft" and contract.validate(draft) == []
    s, problems = live.publish(draft)
    assert s["schema_version"] == "1.0" and problems == []
    assert draft["schema_version"] == "1.0-draft"                                # the v2 record itself is not changed
    _, problems = live.publish(draft | {"model_judgment": False})
    assert problems
    sect, problems = live.publish(sig.sector([draft])[0])
    assert sect["schema_version"] == "1.0" and problems == []


def test_quarter_rules():
    assert live.quarter_of("2026-10-25") == "2026-09-30"                         # Nvidia's fiscal quarter
    assert live.quarter_of("20260628") == "2026-06-30"
    assert [live.next_quarter(q) for q in ("2026-03-31", "2026-06-30", "2026-09-30", "2026-12-31")] == [
        "2026-06-30", "2026-09-30", "2026-12-31", "2027-03-31"]
    assert live.window_open("2026-09-30") == "2026-08-31"                        # 30 days before, as build_splits
