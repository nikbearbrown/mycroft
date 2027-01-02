"""v3's opening-reader fixes (week 12): labels that name a bond are kept as bonds; securitisation series are not bonds.

The labels are real ones from v2's non-AI practice run (docs/gen_dev.md)."""

from ai_debt_tracker.graph.nodes import opening as op
from ai_debt_tracker.ledger import parsers as P

PERIOD = "2024-06-30"


def read(label, said="notes"):
    p = op.parse_row([label, "1,000"], 1, 1e6, PERIOD)
    return op._kind(p, said), p


def test_due_date_with_a_day_is_read():
    kind, p = read("5.25% due September 15, 2024")                       # Devon
    assert (kind, p["maturity_year"], p["coupon_pct"]) == ("bond", 2024, 5.25)
    assert read("0.2% senior unsecured notes due 3/18/2026")[1]["maturity_year"] == 2026


def test_effective_rate_is_not_a_second_bond():
    kind, p = read("3.550% Senior Notes due 2026, effective interest rate of 3.636%")   # O'Reilly
    assert (kind, p["maturity_year"], p["coupon_pct"]) == ("bond", 2026, 3.55)


def test_bracketed_note_is_set_aside_but_currency_kept():
    kind, p = read("6.375% Senior Subordinated Notes due 2024 (€4.0 million par value as of June 30, 2024)")  # AMC
    assert (kind, p["maturity_year"]) == ("bond", 2024)
    assert p["currency"] == "EUR"                                       # read from the whole label, as in v2
    assert read("Senior Notes (due 2029)")[1]["maturity_year"] == 2029    # a bracket naming the due date is kept


def test_label_note_outweighs_model_loan_kind():
    assert read("$500,000, 3.250% senior notes due 2025", said="term_loan")[0] == "bond"   # Cencora
    assert read("3 Month SOFR plus 1.225% term loan due 2025", said="term_loan")[0] == "facility"


def test_securitisation_series_are_not_bonds():
    kind, p = read("HVF III Series 2021-A Class A(2)")                  # Hertz (P75)
    assert kind == "other" and p["securitisation"]
    assert read("Asset-backed notes due 2027")[0] == "other"
    assert read("4.75% Senior Notes due 2029")[0] == "bond"


class _Table:
    def __init__(self, rows):
        self.rows = rows


def test_due_date_under_an_unaligned_maturity_header():
    hf = _Table([["Carrying Amount (1)"], ["Maturity Date", "March 31, 2025", "December 31, 2024"], ["(In millions)"],
                 ["5.875% Senior Notes", "April 2026", "$154", "$797"]])                            # HF Sinclair
    p = op.parse_row(hf.rows[3], 2, 1e6, "2025-03-31", table=hf)
    assert (op._kind(p, "notes"), p["maturity_year"]) == ("bond", 2026)
    opt = _Table([["Interest Rate at December 31", "December 31, 2023", "December 31, 2022"],
                  ["Date Issued", "Maturity Date", "Principal Amount", "Carrying Amount (a)"],
                  ["May 23, 2014", "June 1, 2024", "5.250%", "$750,000", "$742,746"]])            # Optimum
    p = op.parse_row(opt.rows[2], 3, 1e3, "2023-12-31", table=opt)
    assert (op._kind(p, "other"), p["maturity_year"], p["coupon_pct"]) == ("bond", 2024, 5.25)
    loan = _Table([["Maturity Date", "x"], ["Bremer loan", "10.0%", "October 2026", "$5"]])       # Core Scientific
    assert op.parse_row(loan.rows[1], 3, 1e6, "2024-12-31", table=loan)["maturity_year"] is None
    none = _Table([["x", "y"], ["5.875% Senior Notes", "April 2026", "$154"]])                    # no maturity header
    assert op.parse_row(none.rows[1], 2, 1e6, "2025-03-31", table=none)["maturity_year"] is None


def test_offerings_unchanged():
    assert read("2019 USD Notes")[0] == "offering"                      # Mastercard's issue-year groups: not fixed here


def test_answer_key_parser_unchanged():
    # the shared parser still reads these as v2 did: the fixes are on the agent's side only
    assert P._parse_text("5.25% due September 15, 2024", 2024, 202406).maturity_year is None
    assert P._parse_text("3.550% Senior Notes due 2026, effective interest rate of 3.636%", 2024, 202406).offering
