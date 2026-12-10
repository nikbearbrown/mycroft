"""Shared fixtures. Nothing here calls the real Anthropic API."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Callable

import pytest

from legal_drift.models import AnalysisResult, RiskAssessment

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


def make_assessment(change_id: str, level: str = "low", category: str = "other") -> RiskAssessment:
    return RiskAssessment(
        change_id=change_id,
        risk_level=level,
        category=category,
        explanation="Test explanation.",
        affected_party="Customer",
        recommendation="Test recommendation.",
    )


def make_response(
    assessments: list[RiskAssessment] | None,
    *,
    stop_reason: str = "end_turn",
    model: str = "claude-opus-5-5",
) -> SimpleNamespace:
    parsed = AnalysisResult(assessments=assessments) if assessments is not None else None
    return SimpleNamespace(
        stop_reason=stop_reason,
        stop_details=None,
        parsed_output=parsed,
        model=model,
        usage=SimpleNamespace(input_tokens=100, output_tokens=50),
    )


class FakeClient:
    """Mimics `anthropic.Anthropic().beta.messages.parse`.

    `responder` receives the request kwargs and returns a response object, so tests can
    answer based on which change_ids were asked about.
    """

    def __init__(self, responder: Callable[[dict], SimpleNamespace]) -> None:
        self.calls: list[dict] = []

        def parse(**kwargs):
            self.calls.append(kwargs)
            return responder(kwargs)

        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=parse))


@pytest.fixture
def examples() -> Path:
    return EXAMPLES


@pytest.fixture(autouse=True)
def _no_real_credentials(monkeypatch):
    """Make sure a stray key in the environment or .env can never reach the API in tests."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr("legal_drift.config.load_dotenv", lambda **_: False)
