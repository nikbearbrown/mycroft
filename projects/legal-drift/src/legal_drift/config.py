"""Runtime settings, read from the environment (and a local .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

DEFAULT_MODEL = "claude-opus-5-5"
# Risk classification is judgement-heavy, so default above the model's "medium".
DEFAULT_EFFORT = "high"
DEFAULT_BATCH_SIZE = 20
EFFORT_LEVELS = ("low", "medium", "high", "xhigh", "max")


@dataclass(frozen=True)
class Settings:
    model: str = DEFAULT_MODEL
    effort: str = DEFAULT_EFFORT
    batch_size: int = DEFAULT_BATCH_SIZE

    def __post_init__(self) -> None:
        if self.effort not in EFFORT_LEVELS:
            raise ValueError(f"effort must be one of {', '.join(EFFORT_LEVELS)}; got {self.effort!r}")
        if self.batch_size < 1:
            raise ValueError("batch_size must be at least 1")


def load_settings(model: str | None = None, effort: str | None = None) -> Settings:
    """Load .env (without overriding variables already set), then apply CLI overrides."""
    load_dotenv(override=False)
    return Settings(
        model=model or os.getenv("LEGAL_DRIFT_MODEL") or DEFAULT_MODEL,
        effort=effort or os.getenv("LEGAL_DRIFT_EFFORT") or DEFAULT_EFFORT,
        batch_size=int(os.getenv("LEGAL_DRIFT_BATCH_SIZE") or DEFAULT_BATCH_SIZE),
    )
