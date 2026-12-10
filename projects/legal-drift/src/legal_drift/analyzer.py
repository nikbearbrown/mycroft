"""Ask Claude to assess the legal risk of each clause change.

Only changed clauses are sent. Each request returns JSON validated against
`AnalysisResult` by the SDK's structured-output parser (`messages.parse`), so the
response is checked against the schema rather than scraped out of free text.
"""

from __future__ import annotations

from typing import Any

import anthropic

from legal_drift.config import Settings
from legal_drift.models import AnalysisInfo, AnalysisResult, ClauseChange, RiskAssessment
from legal_drift.prompts import SYSTEM_PROMPT, build_user_prompt

MAX_TOKENS = 16000
# Server-side fallback: if the model declines a request for policy reasons, the API
# re-runs it on the model's default fallback inside the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnalysisError(Exception):
    """The model's response could not be turned into a complete set of assessments."""


class MissingCredentialsError(AnalysisError):
    """No API key or sign-in profile was found."""

    def __init__(self) -> None:
        super().__init__(
            "No Anthropic credentials found. Set ANTHROPIC_API_KEY in .env "
            "(see .env.example) or run `ant auth login`. "
            "Use --diff-only to run without the API."
        )


class Analyzer:
    def __init__(self, settings: Settings, client: Any | None = None) -> None:
        self.settings = settings
        # The zero-argument client reads ANTHROPIC_API_KEY (loaded from .env by
        # config.load_settings) or an `ant auth login` profile.
        self.client = client if client is not None else anthropic.Anthropic()
        self.info = AnalysisInfo(model=settings.model, effort=settings.effort)

    def assess(self, changes: list[ClauseChange]) -> dict[str, RiskAssessment]:
        """Return one assessment per change, keyed by change_id."""
        results: dict[str, RiskAssessment] = {}
        size = self.settings.batch_size
        for start in range(0, len(changes), size):
            batch = changes[start : start + size]
            results.update(self._assess_batch(batch, retry_missing=True))
        return results

    # --------------------------------------------------------------- internals

    def _assess_batch(
        self, batch: list[ClauseChange], *, retry_missing: bool
    ) -> dict[str, RiskAssessment]:
        result = self._request(batch)
        if result is None:  # hit max_tokens: split and try the halves
            if len(batch) == 1:
                raise AnalysisError(
                    f"Response for {batch[0].change_id} exceeded {MAX_TOKENS} output tokens."
                )
            mid = len(batch) // 2
            return {
                **self._assess_batch(batch[:mid], retry_missing=retry_missing),
                **self._assess_batch(batch[mid:], retry_missing=retry_missing),
            }

        wanted = {c.change_id for c in batch}
        found: dict[str, RiskAssessment] = {}
        for a in result.assessments:
            if a.change_id in wanted and a.change_id not in found:
                found[a.change_id] = a  # ignore unknown ids and duplicates

        missing = [c for c in batch if c.change_id not in found]
        if missing and retry_missing:
            found.update(self._assess_batch(missing, retry_missing=False))
            missing = [c for c in batch if c.change_id not in found]
        if missing:
            ids = ", ".join(c.change_id for c in missing)
            raise AnalysisError(f"Model returned no assessment for: {ids}")
        return found

    def _request(self, batch: list[ClauseChange]) -> AnalysisResult | None:
        try:
            response = self.client.beta.messages.parse(
                model=self.settings.model,
                max_tokens=MAX_TOKENS,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": build_user_prompt(batch)}],
                output_format=AnalysisResult,
                output_config={"effort": self.settings.effort},
                thinking={"type": "adaptive"},
                betas=[FALLBACK_BETA],
                fallbacks="default",
            )
        except TypeError as e:
            # The SDK raises TypeError before sending anything when it finds no credentials.
            if "authentication method" in str(e):
                raise MissingCredentialsError() from e
            raise
        self._record_usage(response)

        if response.stop_reason == "refusal":
            details = getattr(response, "stop_details", None)
            reason = getattr(details, "explanation", None) or "no explanation given"
            raise AnalysisError(f"The model declined to analyse this batch: {reason}")
        if response.stop_reason == "max_tokens":
            return None
        if response.parsed_output is None:
            raise AnalysisError(
                f"Response did not contain valid JSON (stop_reason={response.stop_reason})."
            )
        return response.parsed_output

    def _record_usage(self, response: Any) -> None:
        info = self.info
        info.requests += 1
        usage = getattr(response, "usage", None)
        if usage is not None:
            info.input_tokens += getattr(usage, "input_tokens", 0) or 0
            info.output_tokens += getattr(usage, "output_tokens", 0) or 0
        served_by = getattr(response, "model", None)
        if served_by and served_by not in info.served_by:
            info.served_by.append(served_by)
