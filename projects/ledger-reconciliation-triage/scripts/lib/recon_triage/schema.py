"""Typed records for the Subledger-to-GL Reconciliation Triage recipe.

Design rules (from Chapter 7 and SNICKERDOODLE.md):
- Money is Decimal with exactly two places. Floats are rejected, because binary
  floats cannot hold amounts like 0.10 exactly and reconciliation is about
  exact agreement.
- Records are frozen and reject unknown fields, so a typo in a column name
  fails loudly instead of being silently dropped (P2).
- An exception item starts UNREVIEWED. Only a named human with a written note
  can move it to CONFIRMED or RECLASSIFIED (P1, P4, P7).
- A model that abstains must say UNEXPLAINED; it may not abstain and guess.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Annotated, Optional

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, model_validator

SCHEMA_VERSION = "0.1.0"

PERIOD_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"  # accounting period, e.g. 2026-10
CURRENCY_PATTERN = r"^[A-Z]{3}$"  # ISO 4217 code, e.g. USD

NonEmptyId = Annotated[str, Field(min_length=1, max_length=64)]
Period = Annotated[str, Field(pattern=PERIOD_PATTERN)]
Currency = Annotated[str, Field(pattern=CURRENCY_PATTERN)]


def _reject_float(value):
    if isinstance(value, float):
        raise ValueError(
            "amount must be a string, int or Decimal, not a float "
            "(floats cannot represent money exactly)"
        )
    return value


Money = Annotated[Decimal, BeforeValidator(_reject_float), Field(max_digits=15, decimal_places=2)]


class _Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------


class SubledgerRow(_Record):
    """One line from the AR subledger extract."""

    txn_id: NonEmptyId
    customer_id: NonEmptyId
    invoice_id: Optional[NonEmptyId] = None
    posting_date: date
    period: Period
    amount: Money
    currency: Currency = "USD"
    description: str = Field(default="", max_length=500)
    source_system: NonEmptyId


class GLRow(_Record):
    """One line from the GL control-account extract."""

    entry_id: NonEmptyId
    account: NonEmptyId
    posting_date: date
    period: Period
    amount: Money
    currency: Currency = "USD"
    description: str = Field(default="", max_length=500)
    journal_ref: Optional[NonEmptyId] = None
    txn_id: Optional[NonEmptyId] = None  # subledger reference, when the interface carries it


# ---------------------------------------------------------------------------
# Exception queue
# ---------------------------------------------------------------------------


class ExceptionClass(str, Enum):
    """The five classes from Chapter 7, ordered by urgency."""

    TIMING_DIFFERENCE = "timing_difference"
    MAPPING_ERROR = "mapping_error"
    DUPLICATE = "duplicate"
    MISSING_SUPPORT = "missing_support"
    UNEXPLAINED = "unexplained"


class ReviewStatus(str, Enum):
    UNREVIEWED = "unreviewed"
    CONFIRMED = "confirmed"  # reviewer accepted one of the suggested classes
    RECLASSIFIED = "reclassified"  # reviewer chose a different class


class SuggestionSource(str, Enum):
    RULES = "rules"
    XGBOOST = "xgboost"
    LLM = "llm"


class Side(str, Enum):
    SUBLEDGER_ONLY = "subledger_only"
    GL_ONLY = "gl_only"
    BOTH_MISMATCH = "both_mismatch"  # a near-match exists but does not agree exactly


class Suggestion(_Record):
    """A hypothesis from one approach. Never a conclusion."""

    source: SuggestionSource
    suggested_class: ExceptionClass
    confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    abstained: bool = False
    evidence: str = Field(min_length=1, max_length=2000)

    @model_validator(mode="after")
    def _abstain_means_unexplained(self):
        if self.abstained and self.suggested_class is not ExceptionClass.UNEXPLAINED:
            raise ValueError("an abstaining suggestion must use class 'unexplained'")
        return self


class ExceptionItem(_Record):
    """One unmatched item in the queue the accountant reviews."""

    exception_id: NonEmptyId
    side: Side
    subledger_txn_id: Optional[NonEmptyId] = None
    gl_entry_id: Optional[NonEmptyId] = None
    amount_difference: Money
    period: Period
    first_seen_period: Period
    suggestions: tuple[Suggestion, ...] = ()
    status: ReviewStatus = ReviewStatus.UNREVIEWED
    final_class: Optional[ExceptionClass] = None
    reviewer: Optional[NonEmptyId] = None
    review_note: Optional[str] = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _side_matches_ids(self):
        has_sl = self.subledger_txn_id is not None
        has_gl = self.gl_entry_id is not None
        expected = {
            Side.SUBLEDGER_ONLY: (True, False),
            Side.GL_ONLY: (False, True),
            Side.BOTH_MISMATCH: (True, True),
        }[self.side]
        if (has_sl, has_gl) != expected:
            raise ValueError(
                f"side '{self.side.value}' needs subledger_txn_id={expected[0]} "
                f"and gl_entry_id={expected[1]}"
            )
        return self

    @model_validator(mode="after")
    def _periods_in_order(self):
        if self.first_seen_period > self.period:  # YYYY-MM sorts correctly as text
            raise ValueError("first_seen_period cannot be after period")
        return self

    @model_validator(mode="after")
    def _only_a_named_human_decides(self):
        if self.status is ReviewStatus.UNREVIEWED:
            if self.final_class or self.reviewer or self.review_note:
                raise ValueError(
                    "an unreviewed item cannot carry final_class, reviewer or review_note"
                )
            return self

        if not self.reviewer:
            raise ValueError("a reviewed item needs a named reviewer (P4)")
        if not self.review_note or not self.review_note.strip():
            raise ValueError("a reviewed item needs a written review note (P7)")
        if self.final_class is None:
            raise ValueError("a reviewed item needs a final_class")

        suggested = {s.suggested_class for s in self.suggestions}
        if self.status is ReviewStatus.CONFIRMED and self.final_class not in suggested:
            raise ValueError(
                "CONFIRMED means accepting a suggested class; use RECLASSIFIED otherwise"
            )
        if self.status is ReviewStatus.RECLASSIFIED and self.final_class in suggested:
            raise ValueError(
                "RECLASSIFIED means choosing a class nobody suggested; use CONFIRMED otherwise"
            )
        return self

    @property
    def periods_open(self) -> int:
        """Whole months between first_seen_period and period."""
        y1, m1 = map(int, self.first_seen_period.split("-"))
        y2, m2 = map(int, self.period.split("-"))
        return (y2 - y1) * 12 + (m2 - m1)
