"""Shared boilerplate detection used by cleaning, normalisation, and chunk validation.

``strip_boilerplate`` removes whole *disclaimer paragraphs* — the safe-harbor /
forward-looking-statements paragraph and the "use of non-GAAP measures"
explainer — plus SEC cover-page and copyright lines. It deliberately does NOT
remove individual sentences that merely mention "forward-looking" or
"non-GAAP", because earnings-release outlook sentences often do
("...our forward-looking non-GAAP EPS outlook of $2.10 to $2.20").

A paragraph is a disclaimer when it contains at least ``_MIN_MARKERS``
distinct legal markers; real safe-harbor paragraphs typically hit 4–6.
"""

from __future__ import annotations

import re

_MIN_MARKERS = 3

_SAFE_HARBOR_MARKERS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"safe\s+harbo(?:u)?r",
        r"forward[- ]looking\s+statements?",
        r"private\s+securities\s+litigation\s+reform\s+act",
        r"risks?\s+and\s+uncertaint(?:y|ies)",
        r"(?:differ|vary)\s+materially|materially\s+differ",
        r"undertakes?\s+no\s+(?:obligation|duty)|no\s+obligation\s+to\s+(?:update|revise)",
        r"cautionary\s+(?:statement|note|language)",
        r"risk\s+factors",
        r"(?:annual|quarterly)\s+report\s+on\s+form\s+10-[kq]",
        r"speak(?:s)?\s+only\s+as\s+of",
    )
]

_NON_GAAP_MARKERS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"non[- ]gaap",
        r"should\s+not\s+be\s+considered",
        r"in\s+isolation",
        r"(?:a\s+)?substitute\s+for",
        r"(?:prepared|presented)\s+in\s+accordance\s+with\s+(?:u\.?s\.?\s+)?gaap",
        r"may\s+not\s+be\s+comparable",
        r"supplemental\s+(?:measures?|information)",
    )
]

_DISCLAIMER_HEADING = re.compile(
    r"(?i)^\s*(?:cautionary\s+(?:statement|note)s?(?:\s+regarding)?\s*)?"
    r"(?:(?:safe\s+harbo(?:u)?r|forward[- ]looking)\s+statements?|"
    r"(?:use\s+of\s+|about\s+)?non[- ]gaap\s+(?:financial\s+)?(?:measures|information))\s*[:.]?\s*$"
)

_LINE_PATTERNS = [
    re.compile(r"(?i)©\s*\d{4}.*?all\s+rights\s+reserved[^.!\n]*[.!]?", re.MULTILINE),
    re.compile(r"(?i)UNITED\s+STATES\s+SECURITIES\s+AND\s+EXCHANGE\s+COMMISSION.*?(?:FORM\s+8-K)", re.DOTALL),
]

_PARA_SPLIT = re.compile(r"\n[ \t]*\n")

_BOILERPLATE_TOKEN_RE = re.compile(
    r"(?i)\b("
    r"forward[- ]looking|safe\s+harbo(?:u)?r|sec\s+filing|form\s+8-k|"
    r"materially\s+differ|no\s+obligation\s+to\s+update|"
    r"non[- ]gaap|reconciliation|cautionary\s+statement|"
    r"risk\s+factors|private\s+securities\s+litigation|"
    r"ladies\s+and\s+gentlemen|this\s+call\s+is\s+being\s+recorded|"
    r"please\s+stand\s+by|turn\s+the\s+call\s+over"
    r")\b"
)


def _marker_count(text: str, markers: list[re.Pattern]) -> int:
    return sum(1 for m in markers if m.search(text))


def is_disclaimer_paragraph(paragraph: str) -> bool:
    if _DISCLAIMER_HEADING.match(paragraph):
        return True
    return (
        _marker_count(paragraph, _SAFE_HARBOR_MARKERS) >= _MIN_MARKERS
        or _marker_count(paragraph, _NON_GAAP_MARKERS) >= _MIN_MARKERS
    )


def strip_boilerplate(text: str) -> str:
    cleaned = text or ""
    for pattern in _LINE_PATTERNS:
        cleaned = pattern.sub(" ", cleaned)
    paragraphs = _PARA_SPLIT.split(cleaned)
    kept = [p for p in paragraphs if p.strip() and not is_disclaimer_paragraph(p)]
    return "\n\n".join(kept)


def boilerplate_token_ratio(text: str) -> float:
    tokens = re.findall(r"\b\w+\b", text)
    if not tokens:
        return 1.0
    hits = _BOILERPLATE_TOKEN_RE.findall(text)
    return min(1.0, len(hits) / max(len(tokens) / 8.0, 1.0))
