"""Split text into atomic units: sentences in prose, one unit per line elsewhere.

A unit is never split by chunking. Lines are units (table rows, bullets and
headings are one line each after cleaning); prose lines are further split into
sentences. A sentence break needs terminal punctuation followed by whitespace and
an upper-case letter, digit, '$' or quote, so decimals ("$108.0 billion"),
ranges ("71.0% and 72.0%") and abbreviations ("U.S.", "Inc.", "approx.") stay whole.
"""

from __future__ import annotations

import re

_BREAK = re.compile(r"(?<=[.!?])[\"')\]]*\s+(?=[A-Z0-9$(\"'“•])")
_ABBREV = re.compile(
    r"(?:\b[A-Z]\.|\b(?:Inc|Corp|Co|Ltd|LLC|No|Nos|vs|approx|est|e\.g|i\.e|U\.S|Jan|Feb|Mar|Apr|Jun|Jul|Aug|"
    r"Sep|Sept|Oct|Nov|Dec|Mr|Ms|Dr|St|Fig)\.)$"
)


def _sentence_spans(line: str, offset: int) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    start = 0
    for m in _BREAK.finditer(line):
        if _ABBREV.search(line[start:m.start()].rstrip("\"')]")):
            continue
        spans.append((offset + start, offset + m.start()))
        start = m.end()
    spans.append((offset + start, offset + len(line)))
    return spans


def unit_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) of every non-empty unit, whitespace-trimmed, in document order."""
    out: list[tuple[int, int]] = []
    pos = 0
    for line in text.split("\n"):
        for a, b in _sentence_spans(line, pos):
            while a < b and text[a].isspace():
                a += 1
            while b > a and text[b - 1].isspace():
                b -= 1
            if b > a:
                out.append((a, b))
        pos += len(line) + 1
    return out
