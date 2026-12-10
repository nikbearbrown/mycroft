"""Pydantic signal schema — the data contract for the entire ECIS system."""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class GuidanceDirection(str, Enum):
    RAISED = "raised"
    LOWERED = "lowered"
    MAINTAINED = "maintained"
    INITIATED = "initiated"   # new-period guidance with no prior guidance for the same metric + period


class SourceMethod(str, Enum):
    KEYWORD = "keyword"
    FINBERT = "finbert"
    NER = "ner"
    LLM = "llm"
    TRIANGULATED = "triangulated"
    FINETUNED_LLM = "finetuned_llm"


class VerificationStatus(str, Enum):
    CONFIRMED = "confirmed"
    REVISED = "revised"
    REJECTED = "rejected"


class SectionLabel(str, Enum):
    PREPARED_REMARKS = "prepared_remarks"
    QA = "qa"


class SignalRecord(BaseModel):
    """A single extracted guidance signal with full provenance."""

    ticker: str = Field(..., min_length=1, max_length=10)
    direction: GuidanceDirection
    confidence_raw: float = Field(..., ge=0.0, le=1.0)
    confidence_calibrated: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    source_method: SourceMethod
    supporting_quote: str = Field(..., min_length=1)
    quote_embedding: Optional[list[float]] = None
    section_label: SectionLabel
    speaker: str = ""
    speaker_role: Optional[str] = None
    speaker_weight: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    chunk_quality: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    trend: Optional[str] = None
    decay_profile: Optional[str] = None
    keyword_density: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    negation_flag: bool = False
    transcript_date: date
    chunk_index: int = Field(..., ge=0)
    character_offsets: tuple[int, int]
    reasoning_trace: Optional[str] = None
    ner_entities: Optional[dict[str, list[str]]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    self_consistency_votes: Optional[list[dict]] = None
    verification_status: Optional[VerificationStatus] = None
    llm_model: Optional[str] = None
    content_hash: Optional[str] = None
    retry_count: int = 0
    provenance: Optional[str] = None
    lineage: Optional[str] = None
    raw_llm_output: Optional[str] = None
    low_confidence: bool = False
    source_type: Optional[str] = None   # "edgar" (8-K earnings release) | "fmp" (call transcript)
    source_file: Optional[str] = None   # local raw file
    source_url: Optional[str] = None    # canonical SEC URL of the exhibit the quote came from
    guidance_metric: Optional[str] = None   # e.g. revenue, gross_margin, eps
    guidance_period: Optional[str] = None   # e.g. "Q4 FY27", "FY27"
    value_low: Optional[float] = None
    value_high: Optional[float] = None
    value_unit: Optional[str] = None        # e.g. "USD billion", "%"
    release_region: Optional[str] = None    # lead / highlights / outlook / body / ...
    # guidance-item extraction (direction computed in code)
    guidance_basis: Optional[str] = None    # gaap / non_gaap / gaap_and_non_gaap
    stated_direction: Optional[str] = None  # explicit wording in the quote, if any
    direction_conflict: bool = False        # stated wording disagrees with the computed direction
    prior_signal_id: Optional[int] = None
    prior_value_low: Optional[float] = None
    prior_value_high: Optional[float] = None
    prior_transcript_date: Optional[str] = None
    midpoint_delta: Optional[float] = None      # in the item's unit
    midpoint_delta_pct: Optional[float] = None  # relative change of the midpoint, %
    extraction_version: Optional[str] = None
    item_index: Optional[int] = None
    period_source: Optional[str] = None     # quote / header / model
    period_conflict: bool = False           # model period disagreed with the period in the text
    prior_match: Optional[str] = None       # exact / unique_compatible / ambiguous / none
    metric_source: Optional[str] = None     # text / model
    metric_conflict: bool = False           # model metric disagreed with the metric in the text
    stated_delta: Optional[float] = None    # "raises ... by $200M" → +200 (in stated_delta_unit)
    stated_delta_unit: Optional[str] = None
    delta_check: Optional[str] = None       # consistent / inconsistent / no_prior / unit_mismatch

    @field_validator("character_offsets")
    @classmethod
    def offsets_must_be_valid_range(cls, v: tuple[int, int]) -> tuple[int, int]:
        start, end = v
        if start < 0 or end < 0:
            raise ValueError("Character offsets must be non-negative")
        if end <= start:
            raise ValueError("End offset must be greater than start offset")
        return v

    model_config = {"frozen": False, "extra": "forbid"}


class ChunkMeta(BaseModel):
    """Metadata attached to every transcript chunk."""

    source_file: str
    ticker: str
    transcript_date: date
    section_label: SectionLabel
    speaker: str = ""
    chunk_index: int = Field(..., ge=0)
    char_start: int = Field(..., ge=0)
    char_end: int = Field(..., ge=0)

    @field_validator("char_end")
    @classmethod
    def end_after_start(cls, v: int, info) -> int:
        if "char_start" in info.data and v <= info.data["char_start"]:
            raise ValueError("char_end must be greater than char_start")
        return v


class FastPassResult(BaseModel):
    """Combined output from keyword + FinBERT fast-pass readers."""

    chunk_index: int
    chunk_text: str

    keyword_matched: bool = False
    keyword_direction: Optional[GuidanceDirection] = None
    keyword_phrases: list[str] = Field(default_factory=list)
    keyword_confidence: float = 0.0

    finbert_positive: float = 0.0
    finbert_negative: float = 0.0
    finbert_neutral: float = 0.0
    finbert_dominant: Optional[str] = None
    finbert_confidence: float = 0.0
    finbert_direction: Optional[GuidanceDirection] = None
    negation_flag: bool = False
    keyword_density: float = 0.0
