"""Keyword density: how much of a chunk is guidance-taxonomy language.

Density is a 0–1 score used by the triangulator to damp confidence for chunks
where guidance language is sparse (e.g. a single "outlook" mention buried in a
long paragraph of segment results).

Definition: taxonomy matches per ``WORDS_PER_FULL_MATCH`` words, capped at 1.0.
With the default of 100, one match in a 100-word passage (or three in a
300-word chunk) saturates at 1.0; one match in a 300-word chunk scores ~0.33.
"""

from __future__ import annotations

import re
from typing import Any

WORDS_PER_FULL_MATCH = 100

_WORD_RE = re.compile(r"\b[\w$%.,'-]+\b")


def word_count(text: str) -> int:
    return len(_WORD_RE.findall(text or ""))


def keyword_density(text: str, match_count: int) -> float:
    """Return taxonomy-match density in [0, 1]."""
    if match_count <= 0:
        return 0.0
    words = word_count(text)
    if words == 0:
        return 0.0
    density = match_count * WORDS_PER_FULL_MATCH / words
    return round(min(density, 1.0), 4)


def density_from_keyword_result(chunk: dict[str, Any], keyword_result: dict[str, Any] | None) -> float:
    """Compute density when the fast pass did not already attach one to the chunk."""
    if not keyword_result or not keyword_result.get("matched"):
        return 0.0
    count = keyword_result.get("match_count")
    if count is None:
        count = len(keyword_result.get("match_positions") or keyword_result.get("phrases") or [])
    return keyword_density(chunk.get("text", ""), int(count))


def density_multiplier(density: float, floor: float) -> float:
    """Map density to a confidence multiplier in [floor, 1].

    Zero density still keeps ``floor`` of the confidence: the LLM or FinBERT can
    find guidance the taxonomy misses, so sparse keywords damp rather than veto.
    """
    floor = min(max(floor, 0.0), 1.0)
    density = min(max(density, 0.0), 1.0)
    return round(floor + (1.0 - floor) * density, 4)
