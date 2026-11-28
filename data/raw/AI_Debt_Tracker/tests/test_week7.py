"""Week 7 on hand-made inputs (no network, no model): P59 in the grader, the opening-ledger reader's P62–P64, the
engine's P65 and older-filing exits, the investigators' older-filing search, the batch scheduler, and the signals
with their contract."""

import threading
import time

from ai_debt_tracker.documents.parse import Document, Table
from ai_debt_tracker.eval.grader import offering_amount
from ai_debt_tracker.graph import scheduler
from ai_debt_tracker.graph.nodes import investigator as inv
from ai_debt_tracker.graph.nodes import opening as op
from ai_debt_tracker.ledger import engine
from ai_debt_tracker.signals import compute as sig
from ai_debt_tracker.signals import contract

from test_ledger_engine import OPEN, ev


# ------------------------------------------------------------------------------------ P59
def test_p59_an_offering_whose_carrying_amount_is_a_translation_is_measured_by_its_own_face():
    euro = {"currency": "EUR", "carrying": 7.903e9, "carrying_uom": "USD", "face": 6.75e9, "face_uom": "EUR"}
    assert offering_amount(euro) == (6.75e9, "face (carrying is a translation, P59)", "EUR")
    usd = {"currency": "USD", "carrying": 7.93e9, "carrying_uom": "USD", "face": 19.8e9, "face_uom": "USD"}
    assert offering_amount(usd)[0] == 7.93e9                      # Microsoft's rule is unchanged


# ------------------------------------------------------------------------------------ opening reader
def _broadcom_like():
    head = [["October 31, 2024", "November 3, 2023"], ["(In millions)"]]
    t1 = Table(id="t60", section=None, caption="10. Borrowings", rows=head + [
        ["3.150% Senior Notes due November 2025", "900", "900"],
        ["4.110% Senior Notes due September 2028", "1,500", "1,500"],
        ["Total senior notes and term loans", "2,400", "2,400"]])
    t2 = Table(id="t61", section=None, caption="Table of Contents", rows=head + [
        ["4.750% Senior Notes due April 2029", "1,250", "1,250"],
        ["5.050% Senior Notes due July 2029", "1,000", "1,000"],
        ["4.150% Senior Notes due November 2030", "1,400", "1,400"],
        ["Total principal amount outstanding", "6,050", "6,050"]])
    return Document(key="k", tables=[t1, t2])


def test_p62_a_continued_table_the_model_skipped_is_read_by_code():
    def ask(tables, form, period, model, host):
        return ('{"instruments": [{"row": "t60.r2", "amount_column": 1, "kind": "notes"},'
                ' {"row": "t60.r3", "amount_column": 1, "kind": "notes"}],'
                ' "total_debt": {"row": "t61.r5", "amount_column": 1}}')
    r = op.read_opening(_broadcom_like(), "10-K", "2024-10-31", ask=ask)
    assert sorted(i["maturity_year"] for i in r["instruments"]) == [2025, 2028, 2029, 2029, 2030]
    assert r["added_by_code"] == 3 and r["totals"]["total_debt"] == 6.05e9          # a "principal" total is kept


def test_p63_snowflake_carrying_and_fair_value_table_reads_the_principal_column():
    t = Table(id="t38", section=None, caption="The following table presents the net carrying values and fair values "
              "of each series of Notes as of October 31, 2024 (in th", rows=[
                  ["Principal", "Unamortized Debt Issuance Costs", "Net Carrying Value", "Fair Value"],
                  ["Amount", "Leveling"],
                  ["2027 Notes", "$1,150,000", "$15,184", "$1,134,816", "$1,181,510", "Level 2"],
                  ["2029 Notes", "$1,150,000", "$15,357", "$1,134,643", "$1,170,206", "Level 2"]])
    units = Table(id="t2", section=None, caption="(in thousands)", rows=[["x", "1"]])
    assert not op.off_topic(t.caption) and op.off_topic("Fair value of our notes")
    r = op.read_rules(Document(key="k", tables=[units, t]), "2024-10-31")
    assert sorted((i["maturity_year"], i["principal"]) for i in r["instruments"]) == [(2027, 1.15e9), (2029, 1.15e9)]


def _balance_sheet():
    return Table(id="t6", section=None, caption="(in millions)", rows=[
        ["December 31, 2024", "December 31, 2023"], ["Total current assets", "100", "90"], ["Total assets", "500", "450"],
        ["Cash and cash equivalents", "40", "30"],
        ["Short-term debt", "1,000", "900"], ["Operating lease liabilities", "50", "50"],
        ["Debt", "46,000", "45,000"], ["Total liabilities", "60,000", "58,000"]])


def test_p64_total_debt_from_the_balance_sheet_when_no_total_debt_row_is_read():
    doc = Document(key="k", tables=[_balance_sheet()])
    total, rows = op.balance_sheet_total(doc, "2024-12-31")
    assert total == 47.0e9 and [r["label"] for r in rows] == ["Short-term debt", "Debt"]
    assert op.choose_total({"total_debt": 46e9}, "Total long-term debt", doc, "2024-12-31")[0] == {"total_debt": 47e9}
    assert op.choose_total({"total_debt": 46e9}, "Total debt", doc, "2024-12-31")[0] == {"total_debt": 46e9}
    assert op.balance_sheet_cash(doc, "2024-12-31")["usd"] == 4.0e7


# ------------------------------------------------------------------------------------ engine and investigators
def test_p65_denominations_and_a_deals_total_are_not_bonds():
    denom = ev("new_issue", "new", None, None, 2000.0, acc="p")
    total = ev("new_issue", "new", None, None, 3.9e9, acc="p")
    tranche = ev("new_issue", "new", 5.25, 2035, 1.5e9, acc="p")
    led = engine.closing_ledger(OPEN, {}, [denom, total, tranche], "2025-06-30")
    changes = [x["change"] for x in led["meta"]["log"]]
    assert "denomination, not a bond (P65)" in changes and "offering total, not a bond (P65)" in changes
    assert not led["meta"]["questions"]
    alone = engine.closing_ledger(OPEN, {}, [ev("new_issue", "new", None, None, 1.1e8, acc="q")], "2025-06-30")
    assert alone["meta"]["questions"][0]["type"] == "new_without_maturity"     # no tranche priced: still a question


def test_an_exit_found_in_an_older_filing_comes_off_total_debt():
    e = ev("redemption", "exit", 5.85, 2025, None)
    led = engine.closing_ledger(OPEN, {"total_debt": 3.5e9}, [e], "2025-06-30")
    q = led["meta"]["questions"][0]
    passage = ("Dell International L.L.C. is offering $1,000,000,000 aggregate principal amount of 5.850% Senior "
               "Notes due 2025.")
    older_doc = Document(key="k", sentences=[{"id": "s3", "text": passage, "section": None, "order": 0}])

    def older():
        yield {"accession": "0001193125-20-000001", "form": "424B5", "accepted": "2020-07-01T09:00:00"}, older_doc
    f = inv.investigate(q, led["instruments"], docs_for=lambda a: [], older=older)
    assert f["amendment"]["set"] == {"issued_before_opening": True, "principal": 1.0e9, "currency": "USD"}
    led2 = engine.closing_ledger(OPEN, {"total_debt": 3.5e9}, [e], "2025-06-30", [f["amendment"]])
    assert abs(led2["totals"]["total_debt"] - (3.5e9 - 5e8 - 1.0e9)) < 1                # 5e8: the 2024 bond swept
    assert not led2["meta"]["questions"]
    nothing = inv.investigate(q, led["instruments"], docs_for=lambda a: [], older=lambda: iter(()))
    assert nothing["amendment"] is None and "nor any older offering" in nothing["resolution"]


# ------------------------------------------------------------------------------------ scheduler
def test_scheduler_runs_companies_in_parallel_quarters_in_order_and_keeps_going_after_a_crash():
    eps = [{"episode_id": f"{c}-{q}", "cik": c, "quarter_end": q} for c in ("1", "2", "3")
           for q in ("2025-03-31", "2024-12-31", "2025-06-30")]
    seen, lock = [], threading.Lock()

    def run_one(e):
        time.sleep(0.02)
        with lock:
            seen.append(e["episode_id"])
        if e["episode_id"] == "2-2024-12-31":
            raise ValueError("boom")
        return {"ok": True}
    res = scheduler.run_batch(eps, run_one, workers=3)
    for c in ("1", "2", "3"):
        mine = [s for s in seen if s.startswith(c + "-")]
        assert mine == sorted(mine) and len(mine) == 3                 # in order, and the crash did not stop company 2
    assert [x["episode"] for x in res["crashes"]] == ["2-2024-12-31"] and len(res["episodes"]) == 8
    assert res["max_concurrent_companies"] >= 2


# ------------------------------------------------------------------------------------ signals and the contract
def _episode():
    led = engine.closing_ledger(OPEN, {"total_debt": 3.5e9},
                                [ev("new_issue", "new", 5.0, 2032, 1e9, acc="0000000001-25-000001")], "2025-06-30")
    return {"episode": "9-2025-06-30", "cik": 9, "company": "Example", "group": "hyperscaler",
            "quarter_end": "2025-06-30", "cutoff": "2025-08-01T16:00:00", "ledger": led,
            "opening_totals": {"total_debt": 3.5e9, "cash": 2e9}, "opening": {"adsh": "0000000001-25-000000"},
            "readings": [{"accession": "0000000001-25-000001"}]}


def test_signals_are_computed_from_the_ledger_and_conform_to_the_contract():
    s = sig.company_quarter(_episode())
    assert s["total_debt"]["usd"] == 3.5e9 - 5e8 + 1e9 and s["total_debt"]["bonds_usd"] == 4e9
    assert s["net_new_borrowing"]["usd"] == 1e9 - 5e8                           # added minus matured
    assert s["maturity_wall"]["next_12m_usd"] == 0 and s["maturity_wall"]["next_24m_usd"] == 1e9   # the 2027 bond
    assert abs(s["average_coupon_pct"] - (3.0 * 1 + 4.5 * 2 + 5.0 * 1) / 4) < 1e-9
    assert s["debt_due_vs_cash"] == 0.0 and s["debt_vs_capex"] is None
    assert contract.validate(s) == []
    assert contract.validate(s | {"model_judgment": False})                     # a record that breaks the contract
    sect = sig.sector([s])
    assert contract.validate(sect[0], "sector_quarter") == []
