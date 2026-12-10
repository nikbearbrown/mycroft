"""Section regions of an 8-K earnings release, used for routing (P1).

``release_regions(text)`` tags spans of a cleaned release as one of:

  - ``lead``                 title and opening bullets before the first section heading
  - ``highlights``           "... Highlights" sections
  - ``outlook``              "Outlook" / "Guidance" sections and guidance tables,
                             incl. "Reconciliation of GAAP to non-GAAP outlook"
  - ``financial_statements`` statements of income / balance sheets / cash flows,
                             GAAP→non-GAAP reconciliations, supplemental tables
  - ``boilerplate``          about-the-company, webcast, contacts, safe harbor
  - ``body``                 everything else (segment commentary, product news)

A heading is a short line without terminal punctuation, bullets, table pipes or
dollar/percent figures. A heading ends the current region only if it is a known
section type or a multi-word title without digits, so sub-headings inside a
guidance section ("Q3 FY27 Guidance", "Fiscal 2027", "Plus") keep the region.
"""

from __future__ import annotations

import re

GUIDANCE_REGIONS = frozenset({"lead", "highlights", "outlook"})
SKIP_REGIONS = frozenset({"financial_statements", "boilerplate"})

_OUTLOOK = re.compile(r"(?i)\b(?:outlook|guidance|forecast|financial targets?)\b")
_HIGHLIGHTS = re.compile(r"(?i)\bhighlights?\b")
_FINANCIAL = re.compile(
    r"(?i)(?:condensed\s+consolidated|statements?\s+of\s+(?:income|operations|cash\s+flows|comprehensive)|"
    r"balance\s+sheets?|reconcil|supplemental|^(?:non-)?gaap$|non-gaap\s+(?:financial|results|income|operating|"
    r"diluted|basic|net)|gaap\s+results|computation\s+of|cash\s+flow\s+information|additional\s+metrics|"
    r"disaggregation|remaining\s+performance|unearned\s+revenue|constant\s+currency|revenue\s+by|"
    r"geographic|segment\s+information|^assets$|liabilities)"
)
_BOILERPLATE = re.compile(
    r"(?i)(?:forward[- ]looking|safe\s+harbo|^about\s+\w+|conference\s+call|webcast|investor\s+(?:relations|day)|"
    r"public\s+relations|media\s+contact|^contacts?$|environmental,\s+social|\besg\b|^#+$)"
)
_HEADING_BAD = re.compile(r"[.,;:]$|\||\$\s?\d|\d\s?%|^[•\-*(]")


def _is_heading(line: str) -> bool:
    s = line.strip()
    return bool(s) and len(s) <= 80 and len(s.split()) <= 10 and not _HEADING_BAD.search(s)


def _heading_kind(s: str) -> str | None:
    if _OUTLOOK.search(s):
        return "outlook"
    if _FINANCIAL.search(s):
        return "financial_statements"
    if _BOILERPLATE.search(s):
        return "boilerplate"
    if _HIGHLIGHTS.search(s):
        return "highlights"
    return None


# Headings that open full statements / reconciliations, which run until the next
# known section. Other financial headings ("GAAP", "Revenue by Reportable Segments",
# "Balance Sheet and Cash Flow" in CFO commentary) end at the next title.
_STICKY_FINANCIAL = re.compile(
    r"(?i)(?:condensed\s+consolidated|statements?\s+of\s+(?:income|operations|cash\s+flows|comprehensive)|"
    r"balance\s+sheets\b|reconcil|computation\s+of|disaggregation|supplemental\s+(?:revenue|cash))"
)


def _terminates(s: str, kind: str | None, sticky: bool) -> bool:
    if kind:
        return True
    if sticky:
        return False  # row labels inside statements ("Operating expenses") are not new sections
    return len(s.split()) >= 2 and not re.search(r"\d", s)


def release_regions(text: str) -> list[tuple[int, int, str]]:
    """Return [(start, end, region)] covering ``text`` in order."""
    regions: list[tuple[int, int, str]] = []
    current, start = "lead", 0
    pos = 0
    first_heading_seen = False
    sticky = False  # True inside full financial statements / reconciliations
    for line in text.split("\n"):
        s = line.strip()
        if _is_heading(line):
            kind = _heading_kind(s)
            if not first_heading_seen:
                first_heading_seen = True          # the release title stays in "lead"
                if kind:
                    current = kind
            elif _terminates(s, kind, sticky):
                new = kind or "body"
                sticky = new == "financial_statements" and bool(_STICKY_FINANCIAL.search(s))
                if new != current:
                    if pos > start:
                        regions.append((start, pos, current))
                    current, start = new, pos
        pos += len(line) + 1
    if len(text) > start:
        regions.append((start, len(text), current))
    return regions


def regions_for_span(regions: list[tuple[int, int, str]], a: int, b: int) -> list[str]:
    """Region names overlapping [a, b), in document order, without duplicates."""
    out: list[str] = []
    for ra, rb, name in regions:
        if ra < b and a < rb and name not in out:
            out.append(name)
    return out


GUIDANCE_HINT = re.compile(
    r"(?i)\b(?:guidance|outlook|forecast|expects?|expected\s+to|anticipat\w*|projects?|projected|targets?)\b"
)
