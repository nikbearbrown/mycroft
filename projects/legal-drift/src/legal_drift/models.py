"""Data types shared across the pipeline.

Two groups live here:

* Diff types (`Clause`, `ClauseChange`) produced deterministically, without an LLM.
* Assessment types (`RiskAssessment`, `AnalysisResult`) that define the JSON schema
  Claude must return. These are passed to the SDK's structured-output parser, so keep
  them to plain fields (str, enum, list) that JSON Schema can express.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class ChangeType(str, Enum):
    ADDED = "added"
    REMOVED = "removed"
    MODIFIED = "modified"
    MOVED = "moved"  # identical text under a different section number or heading


class RiskLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    @property
    def rank(self) -> int:
        return {"low": 1, "medium": 2, "high": 3}[self.value]


class RiskCategory(str, Enum):
    LIABILITY = "liability"
    INDEMNIFICATION = "indemnification"
    TERMINATION = "termination"
    PAYMENT = "payment"
    INTELLECTUAL_PROPERTY = "intellectual_property"
    CONFIDENTIALITY = "confidentiality"
    DATA_PRIVACY = "data_privacy"
    WARRANTIES = "warranties"
    GOVERNING_LAW = "governing_law"
    DISPUTE_RESOLUTION = "dispute_resolution"
    SCOPE_OF_SERVICES = "scope_of_services"
    TERM_AND_RENEWAL = "term_and_renewal"
    ASSIGNMENT = "assignment"
    COMPLIANCE = "compliance"
    DEFINITIONS = "definitions"
    ADMINISTRATIVE = "administrative"
    OTHER = "other"


# --------------------------------------------------------------------------- diff


class Clause(BaseModel):
    """One segment of a document: a numbered section, a heading block, or a paragraph."""

    key: str = Field(description="Stable label, e.g. '8.1', 'Limitation of Liability' or 'p3'.")
    number: str | None = None
    heading: str | None = None
    text: str
    position: int = Field(description="0-based order within its document.")

    @property
    def label(self) -> str:
        parts = [p for p in (self.number, self.heading) if p]
        return " ".join(parts) if parts else self.key


class ClauseChange(BaseModel):
    """A difference between the two documents, before any risk assessment."""

    change_id: str
    change_type: ChangeType
    old_section: str | None = None
    new_section: str | None = None
    old_text: str | None = None
    new_text: str | None = None
    similarity: float | None = Field(
        default=None, description="Word-level similarity of old and new text, 0..1."
    )
    inline_diff: str | None = Field(
        default=None, description="Word diff: [-removed words-] {+added words+}."
    )
    # Ordering only; not serialized into the report.
    sort_key: float = Field(default=0.0, exclude=True)


# --------------------------------------------------------------------- assessment


class RiskAssessment(BaseModel):
    """Legal risk assessment of one clause change."""

    # Note: docstrings and Field descriptions on this class and AnalysisResult are sent
    # to Claude as part of the JSON schema, so they are written for the model.

    change_id: str = Field(description="The change_id exactly as given in the input.")
    risk_level: RiskLevel
    category: RiskCategory
    explanation: str = Field(
        description="2-4 sentences: what changed in legal effect and why it matters."
    )
    affected_party: str = Field(
        description="Which party is disadvantaged by the change, by role as named in the "
        "contract (e.g. 'Customer'), or 'both' / 'neither'."
    )
    recommendation: str = Field(
        description="One concrete next step for the reviewer, e.g. what to push back on."
    )


class AnalysisResult(BaseModel):
    """One assessment for every change in the request."""

    assessments: list[RiskAssessment]


# ------------------------------------------------------------------------ report


class ReportChange(BaseModel):
    change_id: str
    change_type: ChangeType
    old_section: str | None = None
    new_section: str | None = None
    old_text: str | None = None
    new_text: str | None = None
    similarity: float | None = None
    inline_diff: str | None = None
    risk_level: RiskLevel | None = None
    category: RiskCategory | None = None
    explanation: str | None = None
    affected_party: str | None = None
    recommendation: str | None = None


class Summary(BaseModel):
    total_changes: int
    by_type: dict[str, int]
    by_risk: dict[str, int] | None = Field(
        default=None, description="Counts per risk level; null when run with --diff-only."
    )


class AnalysisInfo(BaseModel):
    """How the risk analysis was run; useful for cost tracking and reproducibility."""

    model: str
    effort: str
    served_by: list[str] = Field(
        default_factory=list,
        description="Models that actually answered (differs from `model` only on fallback).",
    )
    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0


class DriftReport(BaseModel):
    tool_version: str
    generated_at: str
    old_document: str
    new_document: str
    clauses: dict[str, int] = Field(description="Clause counts: {'old': n, 'new': m}.")
    analysis: AnalysisInfo | None = Field(
        default=None, description="Null when run with --diff-only."
    )
    summary: Summary
    changes: list[ReportChange]
