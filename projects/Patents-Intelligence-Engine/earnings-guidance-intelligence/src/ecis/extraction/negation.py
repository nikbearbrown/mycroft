"""Negated / withdrawn guidance detection.

``has_negation`` flags chunks where guidance language is negated or cancelled,
so a keyword hit like "raising guidance" inside "we are not raising guidance"
is not taken at face value. The flag is stored on the signal
(``negation_flag``) for review and metrics; it does not flip direction itself.

Flags (True):
  - negator + guidance verb:   "not raising", "won't lower", "did not change",
                               "are not updating", "never reaffirmed"
  - "no longer" + verb:        "no longer expect", "no longer anticipate"
  - withdrawal / suspension:   "withdraw guidance", "suspending our outlook",
                               "will not provide guidance"
Does not flag:
  - affirmations:              "reaffirm", "reiterate", "maintain", "confirm"
  - unrelated negations:       "not a one-time item", "no impact from FX"
"""

from __future__ import annotations

import re

_GUIDANCE_VERBS = (
    r"rais(?:e|es|ed|ing)|lower(?:s|ed|ing)?|increas(?:e|es|ed|ing)|"
    r"decreas(?:e|es|ed|ing)|reduc(?:e|es|ed|ing)|cut(?:s|ting)?|"
    r"chang(?:e|es|ed|ing)|updat(?:e|es|ed|ing)|revis(?:e|es|ed|ing)|"
    r"adjust(?:s|ed|ing)?|lift(?:s|ed|ing)?|narrow(?:s|ed|ing)?|"
    r"reaffirm(?:s|ed|ing)?|reiterat(?:e|es|ed|ing)|maintain(?:s|ed|ing)?|"
    r"confirm(?:s|ed|ing)?|provid(?:e|es|ed|ing)|issu(?:e|es|ed|ing)|"
    r"expect(?:s|ed|ing)?|anticipat(?:e|es|ed|ing)|see|seeing|"
    r"forecast(?:s|ed|ing)?|project(?:s|ed|ing)?|guid(?:e|es|ed|ing)"
)

_NEGATORS = (
    r"not|n't|never|neither|nor|no|cannot|can't|won't|didn't|don't|doesn't|"
    r"isn't|aren't|wasn't|weren't|haven't|hasn't|unable\s+to|declin(?:e|ed|ing)\s+to"
)

# negator, up to two filler words ("we are not yet raising", "did not formally update"), verb
_NEGATED_VERB = re.compile(
    rf"\b(?:{_NEGATORS})\b(?:\s+\w+){{0,2}}?\s+(?:be\s+)?\b(?:{_GUIDANCE_VERBS})\b",
    re.IGNORECASE,
)
# contractions glue the negator to the auxiliary: "won't raise", "isn't changing"
_CONTRACTION_VERB = re.compile(
    rf"\b\w+n't\b(?:\s+\w+){{0,2}}?\s+\b(?:{_GUIDANCE_VERBS})\b",
    re.IGNORECASE,
)
_NO_LONGER = re.compile(rf"\bno\s+longer\s+(?:\w+\s+)?\b(?:{_GUIDANCE_VERBS})\b", re.IGNORECASE)
_WITHDRAW = re.compile(
    r"\b(?:withdr(?:aw|aws|awing|awn|ew)|suspend(?:s|ed|ing)?|rescind(?:s|ed|ing)?|"
    r"retract(?:s|ed|ing)?|pull(?:s|ed|ing)?\s+(?:its|our|the))\b"
    r"(?:\s+[\w-]+){0,4}?\s+\b(?:guidance|outlook|forecast|targets?|expectations)\b",
    re.IGNORECASE,
)
_NO_GUIDANCE = re.compile(
    r"\b(?:no|not\s+(?:be\s+)?(?:providing|issuing|giving))\s+"
    r"(?:[\w-]+\s+){0,2}?(?:guidance|outlook|forecast)\b",
    re.IGNORECASE,
)

_PATTERNS = (_NO_LONGER, _WITHDRAW, _NO_GUIDANCE, _NEGATED_VERB, _CONTRACTION_VERB)


def find_negations(text: str) -> list[str]:
    """Return the matched negation phrases (useful for debugging and provenance)."""
    hits: list[str] = []
    for pattern in _PATTERNS:
        hits.extend(m.group(0) for m in pattern.finditer(text or ""))
    return hits


def has_negation(text: str) -> bool:
    """True if guidance language in ``text`` is negated, withdrawn or suspended."""
    if not text:
        return False
    return any(p.search(text) for p in _PATTERNS)


# --- Sentence- and metric-level scoping -------------------------------------------
#
# A chunk often mixes metrics: "We are raising revenue guidance. We are not raising
# our capex plan." The negation is about capex, so it must not flag the revenue
# signal. ``negation_for_quote`` flags a signal only when a negated sentence
# (a) overlaps the signal's supporting quote, or (b) negates a metric the quote
# is about. A negated sentence that names no metric ("we are not raising
# guidance") applies only through rule (a).

METRICS: dict[str, re.Pattern] = {
    name: re.compile(pattern, re.IGNORECASE)
    for name, pattern in {
        "revenue": r"\b(?:revenues?|sales|top[- ]line|bookings)\b",
        "eps": r"\b(?:eps|earnings\s+per\s+share|net\s+income|earnings)\b",
        "gross_margin": r"\bgross\s+margins?\b",
        "operating_margin": r"\b(?:operating|ebit(?:da)?)\s+margins?\b|\bebitda\b",
        "margin": r"\bmargins?\b",
        "opex": r"\b(?:opex|operating\s+expenses?|operating\s+costs?)\b",
        "capex": r"\b(?:capex|capital\s+(?:expenditures?|spending|investments?|plan))\b",
        "cash_flow": r"\b(?:free\s+cash\s+flow|cash\s+flow|fcf)\b",
        "tax_rate": r"\btax\s+rate\b",
        "dividend": r"\bdividends?\b",
        "buyback": r"\b(?:buybacks?|repurchases?|share\s+repurchase)\b",
        "headcount": r"\b(?:headcount|hiring|workforce)\b",
    }.items()
}


def metrics_in(text: str) -> set[str]:
    found = {name for name, pat in METRICS.items() if pat.search(text or "")}
    if found & {"gross_margin", "operating_margin"}:
        found.discard("margin")
    return found


def negated_sentences(text: str) -> list[tuple[int, int, set[str]]]:
    """(start, end, metrics) for each sentence that contains a negation."""
    from ecis.extraction.quotes import sentence_spans

    out = []
    for a, b in sentence_spans(text or ""):
        sentence = text[a:b]
        if has_negation(sentence):
            out.append((a, b, metrics_in(sentence)))
    return out


def negation_for_quote(chunk_text: str, quote: str) -> bool:
    """True if a negation in ``chunk_text`` applies to the signal behind ``quote``."""
    if not chunk_text or not quote:
        return False
    negs = negated_sentences(chunk_text)
    if not negs:
        return False
    from ecis.extraction.quotes import _find_verbatim

    loc = _find_verbatim(quote, chunk_text)
    quote_metrics = metrics_in(quote)
    for a, b, sent_metrics in negs:
        if loc and a < loc[1] and loc[0] < b:
            return True
        if sent_metrics and quote_metrics and sent_metrics & quote_metrics:
            return True
    return False
