"""Split a document into clauses.

A clause starts at a recognizable heading line:

* Markdown headings:            ``## 8. Limitation of Liability``
* Keyword headings:             ``Section 8.1: Limitation of Liability``, ``ARTICLE 4``
* Numbered lines:               ``8.1 Limitation of Liability``, ``8. LIABILITY``, ``3) Fees``

and runs until the next heading. Text before the first heading becomes a ``preamble``
clause. Documents with no recognizable headings fall back to one clause per paragraph.

Lettered sub-items such as ``(a)`` stay inside their parent clause on purpose: they are
usually read together, and splitting them makes alignment noisier.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from legal_drift.models import Clause

_NUMBER = r"\d+(?:\.\d+)*"

_MARKDOWN = re.compile(r"^#{1,6}\s+(?P<rest>\S.*)$")
_KEYWORD = re.compile(
    rf"^(?:section|article|clause)\s+(?P<num>{_NUMBER})\.?\s*[:.\-–—]?\s*(?P<rest>.*)$",
    re.IGNORECASE,
)
# Either a dotted number ("8.1", "8.1.") or a single number with "." / ")" ("8.", "3)").
# A bare "2026 was..." is deliberately not a heading.
_NUMBERED = re.compile(r"^(?P<num>\d+(?:\.\d+)+\.?|\d+[.)])\s+(?P<rest>\S.*)$")
_LEADING_NUMBER = re.compile(rf"^(?P<num>{_NUMBER})[.)]?\s+(?P<rest>\S.*)$")
# "Limitation of Liability. The total liability ..." -> inline heading + body
_INLINE_HEADING = re.compile(r"^(?P<head>[A-Z][^.;:]{0,80})\.\s+(?P<body>\S.*)$")

_MAX_HEADING_WORDS = 12
_MAX_INLINE_HEADING_WORDS = 8


@dataclass
class _Block:
    number: str | None
    heading: str | None
    lines: list[str] = field(default_factory=list)


def segment(text: str) -> list[Clause]:
    blocks = _split_on_headings(text)
    if not any(b.number or b.heading for b in blocks):
        return _paragraph_clauses(text)
    return _to_clauses(blocks)


# ------------------------------------------------------------------- internals


def _split_on_headings(text: str) -> list[_Block]:
    blocks: list[_Block] = [_Block(number=None, heading=None)]  # preamble
    for line in text.split("\n"):
        parsed = _parse_heading(line.strip())
        if parsed is None:
            blocks[-1].lines.append(line)
            continue
        number, heading, body = parsed
        block = _Block(number=number, heading=heading)
        if body:
            block.lines.append(body)
        blocks.append(block)
    return blocks


def _parse_heading(line: str) -> tuple[str | None, str | None, str] | None:
    """Return (number, heading, inline_body) if the line starts a clause."""
    if not line:
        return None

    m = _MARKDOWN.match(line)
    if m:
        rest = m.group("rest").strip()
        n = _LEADING_NUMBER.match(rest) or _KEYWORD.match(rest)
        if n:
            number, rest = _clean_number(n.group("num")), n.group("rest").strip()
            return number, rest or None, ""
        return None, rest, ""

    m = _KEYWORD.match(line) or _NUMBERED.match(line)
    if m:
        number = _clean_number(m.group("num"))
        heading, body = _split_heading_and_body(m.group("rest").strip())
        return number, heading, body

    return None


def _split_heading_and_body(rest: str) -> tuple[str | None, str]:
    if not rest:
        return None, ""
    words = rest.split()
    if len(words) <= _MAX_HEADING_WORDS and not rest.endswith((".", ";", ",", ":")):
        return rest, ""
    m = _INLINE_HEADING.match(rest)
    if m:
        head = m.group("head").strip()
        head_words = head.split()
        capitalized = sum(1 for w in head_words if w[0].isupper())
        if len(head_words) <= _MAX_INLINE_HEADING_WORDS and capitalized * 2 >= len(head_words):
            return head, m.group("body").strip()
    return None, rest


def _clean_number(raw: str) -> str:
    return raw.rstrip(".)")


def _collapse(lines: list[str]) -> str:
    return " ".join(" ".join(lines).split())


def _to_clauses(blocks: list[_Block]) -> list[Clause]:
    clauses: list[Clause] = []
    seen: dict[str, int] = {}
    for block in blocks:
        body = _collapse(block.lines)
        if block.number is None and block.heading is None:
            if not body:
                continue  # empty preamble
            key = "preamble"
        else:
            key = block.number or _normalize_heading(block.heading or "")
        text = body or (block.heading or "")
        if not text:
            continue

        # Keep keys unique so alignment is unambiguous (e.g. two "Definitions" headings).
        count = seen.get(key, 0) + 1
        seen[key] = count
        if count > 1:
            key = f"{key}#{count}"

        clauses.append(
            Clause(
                key=key,
                number=block.number,
                heading=block.heading,
                text=text,
                position=len(clauses),
            )
        )
    return clauses


def _paragraph_clauses(text: str) -> list[Clause]:
    paragraphs = [_collapse(p.split("\n")) for p in re.split(r"\n\s*\n", text)]
    paragraphs = [p for p in paragraphs if p]
    return [
        Clause(key=f"p{i + 1}", text=p, position=i) for i, p in enumerate(paragraphs)
    ]


def _normalize_heading(heading: str) -> str:
    return " ".join(heading.lower().split())
