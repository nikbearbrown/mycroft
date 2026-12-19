"""Sprint 2 tests for recon_triage.schema.

Each test either proves a valid record is accepted or deliberately tries to
break a rule and expects the schema to refuse.
"""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from recon_triage import (
    ExceptionClass,
    ExceptionItem,
    GLRow,
    ReviewStatus,
    Side,
    SubledgerRow,
    Suggestion,
    SuggestionSource,
)


def subledger(**overrides):
    row = dict(
        txn_id="AR-1001",
        customer_id="C-042",
        invoice_id="INV-7781",
        posting_date="2026-10-30",
        period="2026-10",
        amount="1250.00",
        currency="USD",
        description="Payment received",
        source_system="billing",
    )
    row.update(overrides)
    return SubledgerRow(**row)


def gl(**overrides):
    row = dict(
        entry_id="GL-55001",
        account="1200-AR-CONTROL",
        posting_date="2026-10-31",
        period="2026-10",
        amount="1250.00",
        txn_id="AR-1001",
    )
    row.update(overrides)
    return GLRow(**row)


def suggestion(cls=ExceptionClass.TIMING_DIFFERENCE, **overrides):
    s = dict(source=SuggestionSource.RULES, suggested_class=cls, evidence="Posted 1 day apart")
    s.update(overrides)
    return Suggestion(**s)


def item(**overrides):
    i = dict(
        exception_id="EX-0001",
        side=Side.SUBLEDGER_ONLY,
        subledger_txn_id="AR-1001",
        amount_difference="1250.00",
        period="2026-10",
        first_seen_period="2026-10",
        suggestions=(suggestion(),),
    )
    i.update(overrides)
    return ExceptionItem(**i)


# --- inputs ----------------------------------------------------------------


def test_valid_rows_are_accepted_and_amounts_are_exact_decimals():
    assert subledger().amount == Decimal("1250.00")
    assert gl().amount == Decimal("1250.00")


def test_float_amount_is_rejected():
    with pytest.raises(ValidationError, match="not a float"):
        subledger(amount=1250.10)


def test_more_than_two_decimal_places_is_rejected():
    with pytest.raises(ValidationError):
        gl(amount="10.005")


@pytest.mark.parametrize("bad", ["2026-13", "2026-1", "26-10", "October"])
def test_bad_period_is_rejected(bad):
    with pytest.raises(ValidationError):
        subledger(period=bad)


def test_blank_id_is_rejected_even_if_only_spaces():
    with pytest.raises(ValidationError):
        subledger(txn_id="   ")


def test_unknown_column_is_rejected_not_silently_dropped():
    with pytest.raises(ValidationError):
        subledger(amout="5.00")  # typo of "amount"


def test_records_are_frozen():
    row = subledger()
    with pytest.raises(ValidationError):
        row.amount = Decimal("1.00")


# --- suggestions -----------------------------------------------------------


def test_abstaining_suggestion_must_be_unexplained():
    with pytest.raises(ValidationError, match="unexplained"):
        suggestion(abstained=True, cls=ExceptionClass.DUPLICATE)
    assert suggestion(abstained=True, cls=ExceptionClass.UNEXPLAINED).abstained


def test_suggestion_needs_evidence():
    with pytest.raises(ValidationError):
        suggestion(evidence="")


# --- exception items -------------------------------------------------------


def test_new_item_starts_unreviewed():
    assert item().status is ReviewStatus.UNREVIEWED


def test_unreviewed_item_cannot_carry_a_decision():
    with pytest.raises(ValidationError):
        item(final_class=ExceptionClass.TIMING_DIFFERENCE)


def test_review_needs_a_named_reviewer():
    with pytest.raises(ValidationError, match="named reviewer"):
        item(status=ReviewStatus.CONFIRMED, final_class=ExceptionClass.TIMING_DIFFERENCE,
             review_note="Cleared on Nov 2 bank statement")


def test_review_needs_a_written_note():
    with pytest.raises(ValidationError, match="review note"):
        item(status=ReviewStatus.CONFIRMED, final_class=ExceptionClass.TIMING_DIFFERENCE,
             reviewer="reviewer-1", review_note="   ")


def test_confirmed_must_match_a_suggestion():
    with pytest.raises(ValidationError, match="RECLASSIFIED"):
        item(status=ReviewStatus.CONFIRMED, final_class=ExceptionClass.DUPLICATE,
             reviewer="reviewer-1", review_note="Same payment posted twice")


def test_reclassified_with_reviewer_and_note_is_accepted():
    done = item(status=ReviewStatus.RECLASSIFIED, final_class=ExceptionClass.DUPLICATE,
                reviewer="reviewer-1", review_note="Same payment posted twice")
    assert done.final_class is ExceptionClass.DUPLICATE


@pytest.mark.parametrize(
    "side, sl, gl_id",
    [
        (Side.SUBLEDGER_ONLY, None, None),
        (Side.GL_ONLY, "AR-1001", "GL-55001"),
        (Side.BOTH_MISMATCH, "AR-1001", None),
    ],
)
def test_side_must_match_which_ids_are_present(side, sl, gl_id):
    with pytest.raises(ValidationError, match="side"):
        item(side=side, subledger_txn_id=sl, gl_entry_id=gl_id)


def test_periods_open_counts_months_across_a_year_end():
    aged = item(first_seen_period="2026-11", period="2027-02")
    assert aged.periods_open == 3


def test_first_seen_cannot_be_after_current_period():
    with pytest.raises(ValidationError):
        item(first_seen_period="2026-11", period="2026-10")
