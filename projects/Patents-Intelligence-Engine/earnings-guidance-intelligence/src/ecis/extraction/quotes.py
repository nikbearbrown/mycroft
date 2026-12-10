"""Supporting quotes that are always verbatim spans of the source text.

Every signal's ``supporting_quote`` must be copied from the document so a
finance user can find it in the SEC exhibit. Order of preference:

1. The LLM's quote, if it appears in the chunk (whitespace/case-insensitive);
   the returned text is the chunk's own characters, not the LLM's copy.
2. Otherwise, the sentence(s) the LLM quote overlaps most (paraphrased quotes).
3. Otherwise, the sentence(s) where the taxonomy keywords matched.
4. Otherwise, the first sentence of the chunk that mentions guidance language,
   else the first sentence.

Nothing here ever invents text: every return value is ``chunk_text[a:b]``.
"""

from __future__ import annotations

import re
from typing import Iterable

_WORD = re.compile(r"[a-z0-9$%.]+")
_GUIDANCE_HINT = re.compile(
    r"(?i)\b(?:guidance|outlook|expects?|expected|forecast|anticipat\w*|full[- ]year|fiscal\s+\d{4}|"
    r"raising|raised|lowering|lowered|reaffirm\w*|reiterat\w*|maintain\w*)\b"
)
_MAX_QUOTE_CHARS = 600
_MIN_OVERLAP = 0.6


def sentence_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) of sentences / lines (shared with the chunker), skipping [SECTION:] markers."""
    from ecis.preprocessing.units import unit_spans

    return [
        (a, b) for a, b in unit_spans(text)
        if not text[a:b].startswith("[SECTION:") and not text[a:b].startswith("[SPEAKER:")
    ]


def _find_verbatim(candidate: str, text: str) -> tuple[int, int] | None:
    """Locate ``candidate`` in ``text`` ignoring case and runs of whitespace."""
    words = candidate.strip().strip("\"'“”").split()
    if not words:
        return None
    pattern = r"\s+".join(re.escape(w) for w in words)
    m = re.search(pattern, text, re.IGNORECASE)
    return (m.start(), m.end()) if m else None


def _tokens(s: str) -> set[str]:
    return set(_WORD.findall(s.lower()))


def _join(text: str, spans: Iterable[tuple[int, int]]) -> str:
    spans = sorted(set(spans))
    if not spans:
        return ""
    start, end = spans[0][0], spans[-1][1]
    if end - start <= _MAX_QUOTE_CHARS:
        return text[start:end]
    return text[spans[0][0]:spans[0][1]][:_MAX_QUOTE_CHARS]


def _best_overlap(candidate: str, text: str, spans: list[tuple[int, int]]) -> tuple[int, int] | None:
    want = _tokens(candidate)
    if not want:
        return None
    best, best_score = None, 0.0
    for a, b in spans:
        score = len(want & _tokens(text[a:b])) / len(want)
        if score > best_score:
            best, best_score = (a, b), score
    return best if best_score >= _MIN_OVERLAP else None


def keyword_sentences(text: str, phrases: Iterable[str], spans: list[tuple[int, int]] | None = None) -> str:
    """Sentence(s) containing any of the matched keyword phrases."""
    spans = spans if spans is not None else sentence_spans(text)
    hits = []
    for phrase in dict.fromkeys(p for p in phrases if p):
        loc = _find_verbatim(phrase, text)
        if not loc:
            continue
        for a, b in spans:
            if a <= loc[0] < b:
                hits.append((a, b))
                break
    return _join(text, hits)


def ground_quote(chunk_text: str, llm_quote: str | None = None, keyword_phrases: Iterable[str] = ()) -> str:
    """Return a verbatim span of ``chunk_text`` to use as the supporting quote."""
    text = chunk_text or ""
    if not text.strip():
        return ""
    spans = sentence_spans(text)

    if llm_quote and llm_quote.strip():
        loc = _find_verbatim(llm_quote, text)
        if loc and loc[1] - loc[0] <= _MAX_QUOTE_CHARS:
            return text[loc[0]:loc[1]]
        best = _best_overlap(llm_quote, text, spans)
        if best:
            return text[best[0]:best[1]]

    kw = keyword_sentences(text, keyword_phrases, spans)
    if kw:
        return kw

    for a, b in spans:
        if _GUIDANCE_HINT.search(text[a:b]):
            return text[a:b][:_MAX_QUOTE_CHARS]
    a, b = spans[0] if spans else (0, len(text))
    return text[a:b][:_MAX_QUOTE_CHARS]
