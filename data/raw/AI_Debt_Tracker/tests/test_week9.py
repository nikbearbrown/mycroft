"""Week 9 on hand-made inputs (no network, no model): the opening-ledger reader's P69, P70 and P72, and the engine's
P68 with its self-check."""

from ai_debt_tracker.documents.parse import Document, Table
from ai_debt_tracker.graph.nodes import opening as op
from ai_debt_tracker.ledger import checks as ck
from ai_debt_tracker.ledger import engine

from test_ledger_engine import bond, ev


def _ibm_table() -> Table:
    # the shape of IBM's 10-Q debt table (dev, 2024-06-30): the due year in its own column, dates in figures
    return Table(id="t43", section=None, caption="Pre-Swap Borrowing", rows=[
        ["Balance", "Balance"],
        ["(Dollars in millions)", "Maturities", "6/30/2024", "12/31/2023"],
        ["U.S. dollar debt (weighted-average interest rate at June 30, 2024)"],
        ["3.4%", "2024", "$1", "$5,003"],
        ["5.1%", "2025", "1,604", "1,601"],
        ["3.7%", "2026-2028", "5,800", "5,201"],
    ])


def test_p72_header_dates_in_figures_name_the_period_end_column():
    t = _ibm_table()
    assert op.period_columns(t, "2024-06-30") == (0, 2)
    assert op.code_column(t, t.rows[3], "2024-06-30") == 2          # $1 at 6/30/2024, not $5,003 at 12/31/2023
    assert op.code_column(t, t.rows[3], "2023-12-31") == 3


def test_p69_the_due_year_is_read_from_the_maturity_column():
    t = _ibm_table()
    p = op.parse_row(t.rows[4], 2, 1e6, "2024-06-30", table=t)
    assert p["maturity_year"] == 2025 and p["coupon_pct"] == 5.1 and p["amount_usd"] == 1604e6
    assert p["maturity_year_from"] == "maturity column c1 (P69)" and p["kind"] == "bond"
    assert op.parse_row(t.rows[4], 2, 1e6, "2024-06-30")["maturity_year"] is None      # no table: label only, as v1
    assert op.parse_row(t.rows[5], 2, 1e6, "2024-06-30", table=t)["maturity_year"] is None   # a range is a series


def test_p69_a_label_year_still_wins_and_a_year_before_the_period_is_not_a_maturity():
    t = Table(id="t1", section=None, caption="Debt", rows=[
        ["Notes", "Maturity", "June 30, 2025"],
        ["4.25% Senior Notes due 2031", "2029", "500"],
        ["Series notes", "2019", "300"],
    ])
    assert op.parse_row(t.rows[1], 2, 1e6, "2025-06-30", table=t)["maturity_year"] == 2031
    assert op.parse_row(t.rows[2], 2, 1e6, "2025-06-30", table=t)["maturity_year"] is None


def test_p70_a_total_under_half_of_the_bonds_read_is_replaced_by_their_sum():
    insts = [bond(4.0, 2030, 4e9) | {"kind": "bond"}, bond(5.0, 2033, 3.1e9) | {"kind": "bond"},
             {"kind": "facility", "amount_usd": 1e9, "coupon_pct": None, "maturity_year": None}]
    src = {"basis": "balance sheet debt lines (P64)"}
    tot, why = op.check_total({"total_debt": 499e6}, insts, src)
    assert tot["total_debt"] == 7.1e9 and why["replaced_total"] == 499e6 and why["replaced_source"] == src
    kept, same = op.check_total({"total_debt": 8.0e9}, insts, src)       # at or above half: the total stands
    assert kept["total_debt"] == 8.0e9 and same == src
    assert op.check_total({}, insts, None) == ({}, None)


def test_p70_in_the_rules_reader_on_a_balance_sheet_that_sums_a_small_line():
    debt = Table(id="t6", section=None, caption="Debt (in millions)", rows=[
        ["", "June 30, 2025"],
        ["4.00% Senior Notes due 2030", "4,000"],
        ["5.00% Senior Notes due 2033", "3,100"],
    ])
    bs = Table(id="t2", section=None, caption="Balance sheet (in millions)", rows=[
        ["", "June 30, 2025"],
        ["Total current assets", "9,000"], ["Total assets", "30,000"],
        ["Notes payable and overdrafts", "499"], ["Total liabilities", "20,000"],
    ])
    out = op.read_rules(Document(key="k", tables=[debt, bs]), "2025-06-30")
    assert out["totals"]["total_debt"] == 7.1e9
    assert out["totals_source"]["replaced_total"] == 499e6


def _loan(principal):
    e = ev("repayment", "exit", None, None, principal, accepted="2024-08-15T09:00:00")
    e["kind"] = "term_loan"
    return e


def test_p68_loan_repayments_are_capped_at_the_loans_held_and_the_rest_is_a_question():
    opening = [bond(2.75, 2030, 1e8), {"kind": "facility", "currency": "USD", "principal": 72.3e6,
                                       "amount_usd": 72.3e6, "coupon_pct": None, "maturity_year": 2027}]
    reps = [_loan(60e6) | {"accession": "a"}, _loan(70e6) | {"accession": "b"}, _loan(53.5e6) | {"accession": "c"}]
    led = engine.closing_ledger(opening, {"total_debt": 172.3e6}, reps, "2024-09-30")
    assert abs(led["totals"]["total_debt"] - 1e8) < 1                 # the term loan comes off once, not $183.5 m
    qs = [q for q in led["meta"]["questions"] if q["type"] == "repayment_above_loans_held"]
    assert len(qs) == 2 and qs[0]["applied_usd"] == 12.3e6 and qs[1]["applied_usd"] == 0.0
    assert led["meta"]["total_below_zero"] is None


def test_p68_a_total_below_zero_is_withheld_and_flagged():
    opening = [{"kind": "facility", "currency": "USD", "principal": 72.3e6, "amount_usd": 72.3e6,
                "coupon_pct": None, "maturity_year": 2027}]
    led = engine.closing_ledger(opening, {"total_debt": 40e6}, [_loan(72.3e6)], "2024-09-30")
    assert led["totals"]["total_debt"] is None and abs(led["meta"]["total_below_zero"] + 32.3e6) < 1
    res = ck.run_checks(led, "2024-09-30", 40e6)
    assert any(f["check"] == "no_negative_total" for f in res["flags"])
    ok = engine.closing_ledger(opening, {"total_debt": 100e6}, [_loan(72.3e6)], "2024-09-30")
    assert "no_negative_total" in ck.run_checks(ok, "2024-09-30", 100e6)["passed"]


def test_a_drawn_loan_can_be_repaid_in_the_same_window():
    draw = ev("draw", "new", None, None, 50e6, acc="d", accepted="2024-08-01T09:00:00")
    draw["kind"] = "term_loan"
    rep = _loan(50e6) | {"accession": "r", "accepted": "2024-09-01T09:00:00"}
    led = engine.closing_ledger([], {"total_debt": 10e6}, [draw, rep], "2024-09-30")
    assert abs(led["totals"]["total_debt"] - 10e6) < 1
    assert not [q for q in led["meta"]["questions"] if q["type"] == "repayment_above_loans_held"]


def test_p72_an_unlabelled_total_row_reads_its_period_end_amount():
    t = _ibm_table()
    t.rows.append(["$56,531", "$56,546"])                     # IBM prints the subtotal with no label cell
    row = t.rows[-1]
    col = op.code_column(t, row, "2024-06-30")
    assert col == 0 and op._total(t, row, col, 1e6) == 56531e6
    assert op.code_column(t, row, "2023-12-31") == 1
    assert not op._unlabelled(["2025", "1,000"])               # a year label is not an amount


# ------------------------------------------------------------------------------------ P73
def _bond(y, usd=1e9):
    return {"kind": "bond", "coupon_pct": 4.0, "maturity_year": y, "amount_usd": usd}


def test_p73_bonds_from_annual_when_quarterly_lists_few():
    from ai_debt_tracker.graph.nodes.opening import prefer_itemised
    latest = {"adsh": "q", "form": "10-Q", "instruments": [_bond(2030), {"kind": "loan", "amount_usd": 5e8}],
              "totals": {"total_debt": 9e9}}
    annual = {"adsh": "k", "form": "10-K", "period": "2024-12-31",
              "instruments": [_bond(2025 + k) for k in range(6)], "totals": {"total_debt": 7e9}}
    out = prefer_itemised(latest, annual)
    assert [i["kind"] for i in out["instruments"]] == ["bond"] * 6 + ["loan"]
    assert all(i["from_report"] == "k" for i in out["instruments"][:6])
    assert out["totals"] == {"total_debt": 9e9} and out["adsh"] == "q"           # the latest total is kept
    assert out["bonds_from"]["latest_bonds"] == 1 and out["bonds_from"]["annual_bonds"] == 6


def test_p73_annual_total_only_when_latest_has_none():
    from ai_debt_tracker.graph.nodes.opening import prefer_itemised
    latest = {"adsh": "q", "instruments": [], "totals": {}, "error": "no debt table"}
    annual = {"adsh": "k", "instruments": [_bond(2030), _bond(2031)], "totals": {"total_debt": 2e9}}
    out = prefer_itemised(latest, annual)
    assert out["totals"] == {"total_debt": 2e9} and out["error"] is None
    assert out["bonds_from"]["total_from"] == "annual report" and out["bonds_from"]["latest_error"] == "no debt table"


def test_p73_itemised_quarterly_is_kept():
    from ai_debt_tracker.graph.nodes.opening import prefer_itemised
    latest = {"adsh": "q", "instruments": [_bond(2026 + k) for k in range(3)], "totals": {"total_debt": 3e9}}
    annual = {"adsh": "k", "instruments": [_bond(2026 + k) for k in range(6)], "totals": {}}
    assert prefer_itemised(latest, annual) is latest                    # 3 of 6 is not under half
    assert prefer_itemised(latest, None) is latest
    assert prefer_itemised(latest, {"instruments": []}) is latest


def test_p73_bond_due_by_latest_report_not_subtracted_twice():
    from ai_debt_tracker.graph.nodes.opening import prefer_itemised
    latest = {"adsh": "q", "period": "2024-11-01", "instruments": [], "totals": {"total_debt": 2e10}}
    annual = {"adsh": "k", "instruments": [_bond(2024), _bond(2025), _bond(2030)], "totals": {}}
    out = prefer_itemised(latest, annual, "2025-01-31")
    assert [i["maturity_year"] for i in out["instruments"]] == [2025, 2030]     # 2024: already out of the total
    assert out["bonds_from"]["dropped_due_by_latest"] == 1
    # with the annual total, the sweep's subtraction is right: nothing dropped
    out2 = prefer_itemised(latest | {"totals": {}}, annual | {"totals": {"total_debt": 3e9}}, "2025-01-31")
    assert len(out2["instruments"]) == 3


def test_p73_latest_listing_offerings_is_kept():
    from ai_debt_tracker.graph.nodes.opening import prefer_itemised
    latest = {"adsh": "q", "instruments": [{"kind": "offering", "amount_usd": 1e10, "label": "August 2022 Notes:"}],
              "totals": {"total_debt": 2.9e10}}
    annual = {"adsh": "k", "instruments": [_bond(2027 + k) for k in range(9)], "totals": {}}
    assert prefer_itemised(latest, annual, "2024-12-31") is latest
