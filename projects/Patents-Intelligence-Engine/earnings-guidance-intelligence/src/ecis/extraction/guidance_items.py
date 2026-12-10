"""Guidance items: normalisation, quote grounding, consensus, and code-computed direction.

The LLM extracts *items* (quote, metric, basis, period text, low, high, unit,
stated_direction). Everything that decides what an item means is done here, in
code:

- ``normalize_item``   canonical metric / basis / unit / period (fiscal calendar);
                       numbers must be backed by the quote; the quote is widened to
                       the full sentence or table row that contains the value, and
                       may never be a heading or a definition (D17). Items that fail
                       any check are rejected with a reason.
- ``consensus``        self-consistency across extraction passes, per item.
- ``compute_direction`` midpoint change vs the most recent prior item with the same
                       ticker, metric, basis, period and unit → raised / lowered /
                       maintained within a tolerance; no prior → initiated (D16, D20).
- ``stated_direction`` explicit wording in the quote; disagreement with the computed
                       direction is flagged, never silently resolved.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable

from ecis.config.settings import settings
from ecis.extraction.guidance_numbers import parse_metric, parse_values
from ecis.extraction.periods import FiscalCalendar, bare_year, parse_period, period_sort_key
from ecis.preprocessing.units import unit_spans

EXTRACTION_VERSION = "items-v4"

# ---------------------------------------------------------------- normalisation

_METRIC_ALIASES = {
    "sales": "revenue", "revenues": "revenue", "total_revenue": "revenue", "net_revenue": "revenue",
    "gross_margins": "gross_margin", "opex": "operating_expenses", "operating_expense": "operating_expenses",
    "diluted_eps": "eps", "earnings_per_share": "eps", "fcf": "free_cash_flow",
}


def normalize_metric(metric: str | None, quote: str = "") -> str | None:
    raw = re.sub(r"[^a-z0-9]+", "_", (metric or "").strip().lower()).strip("_")
    if raw in ("", "null", "none", "other"):
        raw = ""
    raw = _METRIC_ALIASES.get(raw, raw)
    if raw and "growth" in raw and "revenue" in raw and "subscription" not in raw:
        return "revenue_growth"
    if raw in {"revenue", "gross_margin", "operating_margin", "operating_expenses", "eps", "free_cash_flow",
               "operating_cash_flow", "tax_rate", "other_income", "capex", "subscription_and_support_revenue",
               "subscription_and_support_revenue_growth", "revenue_growth", "crpo", "crpo_growth"}:
        return raw
    return parse_metric(raw.replace("_", " ")) or parse_metric(quote) or (raw or None)


def normalize_basis(basis: str | None, quote: str = "") -> str | None:
    b = re.sub(r"[^a-z]+", "_", (basis or "").lower()).strip("_")
    if b in ("gaap", "non_gaap", "gaap_and_non_gaap"):
        return b
    q = quote.lower()
    if re.search(r"\bgaap\s+and\s+non-gaap\b", q):
        return "gaap_and_non_gaap"
    if "non-gaap" in q:
        return "non_gaap"
    if re.search(r"\bgaap\b", q):
        return "gaap"
    return None


_UNIT_SCALE = {"USD trillion": 1e12, "USD billion": 1e9, "USD million": 1e6, "USD thousand": 1e3, "USD": 1.0}


def normalize_unit(unit: str | None) -> str | None:
    u = (unit or "").strip().lower()
    if not u or u in ("null", "none"):
        return None
    if "%" in u or "percent" in u or "pp" == u:
        return "%"
    if "basis" in u or u == "bps":
        return "bps"
    usd = "$" in u or "usd" in u or "dollar" in u or u in ("billion", "million", "thousand", "trillion")
    for word, canon in (("trillion", "USD trillion"), ("billion", "USD billion"), ("bn", "USD billion"),
                        ("million", "USD million"), ("mm", "USD million"), ("thousand", "USD thousand")):
        if word in u:
            return canon
    if usd:
        return "USD"
    return u


def unit_kind(unit: str | None) -> str:
    """Comparable family: all USD scales compare with each other."""
    return "USD" if (unit or "").startswith("USD") else (unit or "")


def to_base(value: float, unit: str | None) -> float:
    return value * _UNIT_SCALE.get(unit or "", 1.0)


# ---------------------------------------------------------------- quotes (D17)

_NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
_DEFINITION = re.compile(
    r"(?i)\b(?:is|are)\s+(?:defined\s+as|calculated\s+as|the\s+(?:proportion|ratio|percentage|sum|amount))\b|"
    r"\bmeans\b|\bwe\s+define\b|\brefers\s+to\b|\bis\s+a\s+(?:non-gaap\s+)?(?:measure|metric)\b"
)
_PM_CLAUSE = re.compile(
    r"(?P<center>\$?\s?\d[\d,]*(?:\.\d+)?)\s*(?:%|percent)?\s*(?:billion|million)?\s*,?\s*"
    r"(?:plus\s+or\s+minus|\+/-|±)\s*(?P<pm>\d+(?:\.\d+)?)\s*(?P<kind>%|percent|basis\s+points?|bps|points?)",
    re.IGNORECASE,
)
_PM_TRAILING = re.compile(  # "74.8% and 75.0%, respectively, plus or minus 50 basis points"
    r"(?:plus\s+or\s+minus|\+/-|±)\s*(?P<pm>\d+(?:\.\d+)?)\s*(?P<kind>%|percent|basis\s+points?|bps|points?)",
    re.IGNORECASE,
)


def is_heading(unit_text: str) -> bool:
    """Short title-like line: no terminal punctuation, no table separator, no figures."""
    s = unit_text.strip()
    if not s:
        return True
    if re.search(r"[.!?:;]$", s) or "|" in s or ": " in s:
        return False
    return len(s.split()) <= 10 and not re.search(r"\$\s?\d|\d\s?%|\d+\.\d+", s)


def is_definition(unit_text: str) -> bool:
    return bool(_DEFINITION.search(unit_text))


_FOOTNOTE = re.compile(r"[\(\[]\d{1,2}[\)\]]|(?<=[A-Za-z%\)\]])\d{1,2}\b|[¹²³⁴⁵⁶⁷⁸⁹⁰]+")


def mask_footnotes(text: str) -> str:
    """Blank out footnote markers — "(1)", "[2]", superscripts, a digit glued to a word
    ("margin1", "Q2") — keeping character positions (D29)."""
    return _FOOTNOTE.sub(lambda m: " " * len(m.group(0)), text or "")


_NUMTOK = r"\$?\s?\d[\d,]*(?:\.\d+)?\s*(?:%|percent|billion|million|thousand|bn|[BM]\b)?"
_RANGE_DASH = re.compile(rf"(?P<a>{_NUMTOK})\s*(?:-|–|—|to)\s*(?P<b>{_NUMTOK})", re.IGNORECASE)
_RANGE_BETWEEN = re.compile(rf"\bbetween\s+(?P<a>{_NUMTOK})\s*and\s*(?P<b>{_NUMTOK})", re.IGNORECASE)


def _tok_value(tok: str) -> float:
    return float(re.search(r"\d[\d,]*(?:\.\d+)?", tok).group(0).replace(",", ""))


def range_expressions(text: str) -> list[tuple[float, float, int]]:
    """(low, high, position) for every range written as one expression (D28):
    "X - Y", "X to Y", "between X and Y". Footnote markers are ignored."""
    t = mask_footnotes(text)
    out = []
    for pat in (_RANGE_BETWEEN, _RANGE_DASH):
        for m in pat.finditer(t):
            a, b = _tok_value(m.group("a")), _tok_value(m.group("b"))
            out.append((min(a, b), max(a, b), m.start("a")))
    return out


def literal_numbers(text: str) -> list[tuple[float, int, int]]:
    """(value, start, end) for every number literally written in ``text`` (footnotes ignored)."""
    out = []
    for m in _NUM_RE.finditer(mask_footnotes(text)):
        try:
            out.append((float(m.group(0).replace(",", "")), m.start(), m.end()))
        except ValueError:
            continue
    return out


def numbers_in(text: str) -> list[float]:
    return [v for v, _, _ in literal_numbers(text)]


def _eq(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def _pm_bounds(center: float, pm: float, kind: str, is_percent_value: bool) -> tuple[float, float]:
    kind = kind.lower()
    if kind.startswith(("basis", "bps")):
        delta = pm / 100.0
    elif kind in ("%", "percent") and not is_percent_value:
        delta = center * pm / 100.0
    else:
        delta = pm
    return round(center - delta, 6), round(center + delta, 6)


_SCALE_WORD = r"(?:(?i:trillion|billion|million|thousand|bn|mm)\b|[BMK]\b)"
_SCALED_TOK = re.compile(rf"\$?\s?(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<scale>{_SCALE_WORD})?")
_SCALED_RANGE = re.compile(
    rf"(?P<a>\$?\s?\d[\d,]*(?:\.\d+)?\s*{_SCALE_WORD}?)\s*(?:-|–|—|(?i:to))\s*(?P<b>\$?\s?\d[\d,]*(?:\.\d+)?\s*{_SCALE_WORD}?)"
    rf"|(?i:\bbetween)\s+(?P<a2>\$?\s?\d[\d,]*(?:\.\d+)?\s*{_SCALE_WORD}?)\s*(?i:and)\s*(?P<b2>\$?\s?\d[\d,]*(?:\.\d+)?\s*{_SCALE_WORD}?)")
_SCALE_OF = {"trillion": 1e12, "billion": 1e9, "bn": 1e9, "b": 1e9, "million": 1e6, "mm": 1e6, "m": 1e6,
             "thousand": 1e3, "k": 1e3}
_COMMON_SCALES = (1.0, 1e3, 1e6, 1e9, 1e12)


def _scaled(tok: str) -> tuple[float, float | None, int]:
    m = _SCALED_TOK.search(tok)
    v = float(m.group("num").replace(",", ""))
    sc = m.group("scale")
    return v, (_SCALE_OF[sc.lower()] if sc else None), m.start("num")


def scaled_values(text: str, low: float, high: float) -> tuple[float, float, int] | None:
    """T3: match (low, high) when the quote writes the ends with scale words or compact
    suffixes the model didn't copy — "between 950 thousand and 1.05 million" (model 950 /
    1,050 thousand or 0.95 / 1.05 million), "$10.55B" (model 10,550 million). The ends
    must agree with the model's numbers at one common scale. Returns the values as
    written at the scale of the high end (whose position is returned, so the unit is
    read from it)."""
    t = mask_footnotes(text)
    for m in _SCALED_RANGE.finditer(t):
        ga, gb = ("a", "b") if m.group("a") else ("a2", "b2")
        (a, sa, _), (b, sb, _) = _scaled(m.group(ga)), _scaled(m.group(gb))
        if sa is None and sb is None:
            continue
        sa, sb = sa or sb, sb or sa
        lo_base, hi_base = sorted((a * sa, b * sb))
        if any(_eq(low * k, lo_base) and _eq(high * k, hi_base) for k in _COMMON_SCALES):
            top = max(sa, sb)
            return round(lo_base / top, 6), round(hi_base / top, 6), m.start(gb)
    if _eq(low, high):
        for m in _SCALED_TOK.finditer(t):
            if not m.group("scale"):
                continue
            v, sc, _ = _scaled(m.group(0))
            if any(_eq(low * k, v * sc) for k in _COMMON_SCALES):
                return v, v, m.start("num")
    return None


def quote_values(text: str, low: float | None, high: float | None, scaled: bool = False) -> tuple[float, float, int] | None:
    """Validate (low, high) against numbers literally in ``text`` (D24).

    Accepts low/high that both appear literally, or that equal X ± Y from a
    "plus or minus" clause in the same text (the model may give X as low = high, or
    the derived bounds). With ``scaled`` (the pipeline; reference checks stay as they
    were), also ranges whose ends use different scale words and compact forms (T3).
    Returns (low, high, position of the value) or None.
    """
    if low is None or high is None:
        return None
    lits = literal_numbers(text)
    for m in _PM_CLAUSE.finditer(text or ""):
        center = float(re.sub(r"[^\d.]", "", m.group("center")))
        is_pct = "%" in text[m.start("center"):m.start("pm")].split("plus")[0] or "percent" in m.group(0).lower()[:20]
        lo2, hi2 = _pm_bounds(center, float(m.group("pm")), m.group("kind"), is_pct)
        if (_eq(low, center) and _eq(high, center)) or (abs(low - lo2) < 1e-6 and abs(high - hi2) < 1e-6):
            return lo2, hi2, m.start("center")
    if _eq(low, high):
        hits = [pos for v, pos, _ in lits if _eq(v, low)]
        if hits:
            return low, high, hits[0]
        return scaled_values(text, low, high) if scaled else None
    # D28: two different numbers form a range only if one range expression says so
    for a, b, pos in range_expressions(text):
        if _eq(a, low) and _eq(b, high):
            return low, high, pos
    return scaled_values(text, low, high) if scaled else None


def value_backed_by(text: str, low: float | None, high: float | None) -> bool:
    return quote_values(text, low, high) is not None


def _find(text: str, needle: str) -> tuple[int, int] | None:
    words = (needle or "").strip().strip("\"'“”•").split()
    if not words:
        return None
    m = re.search(r"\s+".join(re.escape(w) for w in words), text, re.IGNORECASE)
    return (m.start(), m.end()) if m else None


def _quote_units(chunk_text: str) -> list[tuple[int, int]]:
    return [(a, b) for a, b in unit_spans(chunk_text)
            if not chunk_text[a:b].startswith("[") and not is_heading(chunk_text[a:b])
            and not is_definition(chunk_text[a:b])]


def ground_item_quote(chunk_text: str, llm_quote: str | None, low: float | None, high: float | None,
                      metric: str | None = None) -> tuple[str, int, int] | None:
    """Full sentence / table row of ``chunk_text`` whose literal numbers back (low, high).

    Prefers the unit overlapping the model's quote locator; otherwise any unit that
    literally contains the value (preferring one that names the metric). Headings and
    definitions are never returned.
    """
    units = _quote_units(chunk_text)
    if not units:
        return None
    loc = _find(chunk_text, llm_quote or "")
    if loc:
        for a, b in units:
            if a < loc[1] and loc[0] < b and quote_values(chunk_text[a:b], low, high, scaled=True):
                return chunk_text[a:b], a, b
    candidates = [(a, b) for a, b in units if quote_values(chunk_text[a:b], low, high, scaled=True)]
    if not candidates:
        return None
    if metric:
        with_metric = [(a, b) for a, b in candidates if parse_metric(chunk_text[a:b]) == metric]
        candidates = with_metric or candidates
    a, b = candidates[0]
    return chunk_text[a:b], a, b


# ---------------------------------------------------------------- value-local context

def _value_window(quote: str, pos: int) -> str:
    """Text that belongs to the value at ``pos``: from the previous number group, table
    separator or clause start up to the value."""
    prefix = quote[:pos]
    cut = 0
    for m in re.finditer(r"\||;|\$?\d[\d,]*(?:\.\d+)?\s*(?:%|billion|million)?(?:,|\s+and\b)", prefix):
        cut = m.end()
    return prefix[cut:]


def _segments_right_to_left(prefix: str) -> list[str]:
    parts = [p for p in re.split(r"\||;|,|\band\b", prefix) if p.strip()]
    return list(reversed(parts))


def period_from_text(quote: str, pos: int, ctx: "ItemContext", header: str | None = None) -> tuple[str | None, str | None]:
    """Period for the value at ``pos``: nearest mention before it in the quote, then the
    whole quote, then the preceding table/section header. Returns (period, source)."""
    for seg in [_value_window(quote, pos), *_segments_right_to_left(quote[:pos])]:
        got = parse_period(seg, ctx.calendar, ctx.reference_date)
        if got:
            return got, "quote"
    got = parse_period(quote, ctx.calendar, ctx.reference_date)
    if got:
        return got, "quote"
    if header:
        got = parse_period(header, ctx.calendar, ctx.reference_date)
        if got:
            return got, "header"
    return None, None


def basis_from_text(window: str, quote: str) -> str:
    """GAAP / non-GAAP from the value's own clause or cell, else the whole quote (D22)."""
    for text in (window, quote):
        t = text.lower()
        if re.search(r"\bgaap\s+and\s+non-gaap\b", t):
            return "gaap_and_non_gaap"
        if "non-gaap" in t:
            return "non_gaap"
        if re.search(r"\bgaap\b", t):
            return "gaap"
    return "unspecified"


_HEADER_PROBE_DATE = date(2000, 1, 1)


def _preceding_header(chunk_text: str, quote_start: int) -> str | None:
    """Line above the quote that heads it: a section/table title, a table header row, or a
    lead-in sentence ending with ':' ("Outlook for the fourth quarter of fiscal 2027 is as
    follows:"). The nearest header that names a period wins; guidance-vintage column rows
    ("Previous | Current | Change (mid-point)") name none, so the search continues up to the
    table or section title (T1). With no period-bearing header, the nearest header."""
    nearest = None
    for a, b in reversed([u for u in unit_spans(chunk_text) if u[1] <= quote_start]):
        line = chunk_text[a:b].strip()
        if (is_heading(line) or line.endswith(":")
                or (" | " in line and not re.search(r"\$\s?\d|\d\s?%", line))):
            if parse_period(line, None, _HEADER_PROBE_DATE):
                return line
            nearest = nearest or line
    return nearest


_FORWARD_WORDS = re.compile(
    r"(?i)\b(?:expect(?:s|ed|ing)?|guid(?:e|ance)|outlook|forecast(?:s|ed)?|anticipat(?:e|es|ed|ing)|"
    r"project(?:s|ed|ing)?|target(?:s|ed)?|plan(?:s|ned)?|now\s+sees|estimate[sd]?|reaffirm(?:s|ed)?|reiterat(?:e|es|ed))\b")


def model_period_of(raw: dict[str, Any], quote: str, header: str | None, ctx: "ItemContext") -> str | None:
    """The model's period, parsed. A bare year from the model alone ("2026") counts only
    when the quote or its header is forward-looking; otherwise historical rows in a
    "2026 | 2025" results table would become full-year guidance (T1)."""
    text = raw.get("period_text") or raw.get("period")
    got = parse_period(text, ctx.calendar, ctx.reference_date)
    explicit = re.search(r"(?i)fiscal|\bFY|full|year|quarter|half|\b[QH][1-4]\b", str(text or ""))
    if got and bare_year(str(text)) and not explicit:
        if not _FORWARD_WORDS.search(f"{header or ''} {quote}"):
            return None
    return got


# ---------------------------------------------------------------- stated direction

_STATED = [
    ("raised", re.compile(r"(?i)\b(?:rais(?:e|es|ed|ing)|increas(?:e|es|ed|ing)|lift(?:s|ed|ing)?|boost(?:s|ed|ing)?|"
                          r"upgrad(?:e|es|ed|ing)|revis(?:e|es|ed|ing)\s+up(?:ward)?)\b")),
    ("lowered", re.compile(r"(?i)\b(?:lower(?:s|ed|ing)?|reduc(?:e|es|ed|ing)|cut(?:s|ting)?|trim(?:s|med|ming)?|"
                           r"downgrad(?:e|es|ed|ing)|revis(?:e|es|ed|ing)\s+down(?:ward)?)\b")),
    ("maintained", re.compile(r"(?i)\b(?:maintain(?:s|ed|ing)?|reaffirm(?:s|ed|ing)?|reiterat(?:e|es|ed|ing)|"
                              r"unchanged|confirm(?:s|ed|ing)?)\b")),
]


def stated_direction(quote: str, llm_stated: str | None = None) -> str | None:
    """Explicit direction wording in ``quote`` (pass the value's own clause for precision).
    One verb family → that direction; several → the model's pick if present; none → None."""
    llm = (llm_stated or "").strip().lower()
    llm = {"reaffirmed": "maintained", "reiterated": "maintained", "increased": "raised", "reduced": "lowered"}.get(llm, llm)
    present = [name for name, pat in _STATED if pat.search(quote or "")]
    if llm in present:
        return llm
    return present[0] if len(present) == 1 else None


# ---------------------------------------------------------------- normalise items

@dataclass
class ItemContext:
    chunk_text: str
    calendar: FiscalCalendar
    reference_date: date | str | None


def _num(v: Any) -> float | None:
    try:
        return None if v in (None, "", "null") else float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def apply_plus_minus(center: float, plus_minus: Any, unit: str | None) -> tuple[float, float] | None:
    """'X plus or minus 2%' → X·(1 ± 0.02); '50 basis points' → X ± 0.5 (for % values)."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*(%|percent|basis\s+points?|bps|points?)?", str(plus_minus or ""), re.IGNORECASE)
    if not m:
        return None
    return _pm_bounds(center, float(m.group(1)), m.group(2) or "points", unit == "%")


def period_is_future(period: str, calendar: FiscalCalendar, reference_date: date | str | None) -> bool:
    """Guidance must be for a period that has not ended when the release is filed."""
    if reference_date is None:
        return True
    if isinstance(reference_date, str):
        try:
            reference_date = date.fromisoformat(reference_date[:10])
        except ValueError:
            return True
    rq, ry = calendar.reported_quarter(reference_date)
    return period_sort_key(period) > (ry, rq * 3)


def unit_from_text(quote: str, pos: int, fallback: str | None) -> str | None:
    """Unit from the characters around the value at ``pos`` (text beats the model)."""
    end = quote.find("|", pos)
    after = quote[pos:(end if end != -1 else pos + 45)].lower()
    before = quote[max(0, pos - 3):pos]
    m = re.match(r"\$?\s?\d[\d,]*(?:\.\d+)?\s*(%|percent|billion|million|thousand|bn|b\b|m\b|k\b)?", after.lstrip("$ "))
    word = (m.group(1) if m else "") or ""
    if not word:  # range: "$11.42 - $11.5 billion" / "$10.55 - $10.75B" — scale follows the second number
        rng = re.match(r"\$?\s?\d[\d,]*(?:\.\d+)?\s*(?:-|–|—|to)\s*\$?\s?\d[\d,]*(?:\.\d+)?\s*"
                       r"(%|percent|billion|million|thousand|bn|b\b|m\b|k\b)?", after.lstrip("$ "))
        word = (rng.group(1) if rng else "") or ""
    word = {"b": "billion", "m": "million", "k": "thousand"}.get(word, word)
    if word in ("%", "percent"):
        return "%"
    usd = "$" in before or after.startswith("$")
    if word:
        return {"billion": "USD billion", "bn": "USD billion", "million": "USD million", "thousand": "USD thousand"}[word]
    if usd:
        scale = re.search(r"(?i)\bin\s+(billions|millions|thousands)\b", quote)
        if scale:
            return {"billions": "USD billion", "millions": "USD million", "thousands": "USD thousand"}[scale.group(1).lower()]
        return "USD"
    return fallback


def split_respectively(quote: str) -> list[dict[str, Any]] | None:
    """'GAAP and non-GAAP X are expected to be A and B, respectively[, plus or minus Y]'
    → [{'basis': 'gaap', 'value': A, 'pos': ..}, {'basis': 'non_gaap', 'value': B, ..}] (D25)."""
    if "respectively" not in (quote or "").lower():
        return None
    verb = re.search(r"(?i)\b(?:expected\s+to\s+be|expects?|to\s+be|of|at)\b", quote)
    if not verb:
        return None
    subject, rest = quote[:verb.start()], quote[verb.end():]
    bases = [("non_gaap" if b.lower().startswith("non") else "gaap") for b in re.findall(r"(?i)\bnon-gaap\b|\bgaap\b", subject)]
    tail = rest.lower().split("respectively")[0]
    vals = [(float(v.replace(",", "")), verb.end() + m.start(1))
            for m in re.finditer(r"(\$?\s?\d[\d,]*(?:\.\d+)?)\s*(?:%|billion|million)?", rest[:len(tail)])
            for v in [re.sub(r"[^\d.,]", "", m.group(1))] if v]
    if len(bases) < 2 or len(bases) != len(vals):
        return None
    pm = _PM_TRAILING.search(rest[len(tail):])
    return [{"basis": b, "value": v, "pos": p, "pm": (pm.group("pm"), pm.group("kind")) if pm else None}
            for b, (v, p) in zip(bases, vals)]


_DELTA_RE = re.compile(
    r"(?i)\b(?P<verb>rais(?:e|es|ed|ing)|increas(?:e|es|ed|ing)|lift(?:s|ed|ing)?|boost(?:s|ed|ing)?|"
    r"lower(?:s|ed|ing)?|reduc(?:e|es|ed|ing)|cut(?:s|ting)?|trim(?:s|med|ming)?)\b"
    r"[^.;|]{0,100}?\bby\s+(?:approximately\s+|about\s+|roughly\s+)?(?P<val>\$?\s?\d[\d,]*(?:\.\d+)?\s*(?:%|billion|million|bn|[BM]\b)?)"
)


def find_deltas(quote: str) -> list[dict[str, Any]]:
    """'Raises FY27 revenue guidance by $200M' → [{'value': 200, 'sign': +1, 'pos': ..}] (D31)."""
    out = []
    for m in _DELTA_RE.finditer(quote or ""):
        sign = 1 if m.group("verb").lower().startswith(("rais", "increas", "lift", "boost")) else -1
        out.append({"value": _tok_value(m.group("val")), "sign": sign, "pos": m.start("val"), "verb": m.group("verb")})
    return out


def metric_from_text(quote: str, pos: int) -> str | None:
    """Metric from the table row label, else the noun phrase nearest before the value (D32)."""
    label = None
    if re.match(r"^[^:|]{2,120}(?: \| [^:]*)?: ", quote) or " | " in quote[:pos]:
        label = re.split(r" \| |: ", quote, maxsplit=1)[0]
    for text in ([label] if label else []) + [_value_window(quote, pos), *_segments_right_to_left(quote[:pos])]:
        got = parse_metric(text or "")
        if got:
            return got
    return None


def normalize_raw(raw: dict[str, Any], ctx: ItemContext) -> tuple[list[dict[str, Any]], str | None]:
    """Model item → zero or more validated items (a 'respectively' sentence yields several).

    Source text beats the model: values must be literal in the quote (D24); period comes
    from the quote or its header before the model's period (D23, flagged on mismatch);
    basis comes from the quote / table row (D22); unit from the characters by the value.
    """
    llm_quote = str(raw.get("quote") or raw.get("supporting_quote") or "")
    low, high = _num(raw.get("low")), _num(raw.get("high"))
    if low is not None and high is None:
        high = low
    if high is not None and low is None:
        low = high
    if low is not None and high is not None and low > high:
        low, high = high, low
    model_unit = normalize_unit(raw.get("unit"))

    model_metric = normalize_metric(raw.get("metric"), "")

    # D31: "raises/lowers ... by $X" is a change, not a level — never a guidance item.
    loc = _find(ctx.chunk_text, llm_quote)
    if loc:
        for a, b in _quote_units(ctx.chunk_text):
            if a < loc[1] and loc[0] < b:
                unit_text = ctx.chunk_text[a:b]
                for d in find_deltas(unit_text):
                    if any(v is not None and _eq(v, d["value"]) for v in (low, high)):
                        metric = metric_from_text(unit_text, d["pos"]) or model_metric
                        period, _ = period_from_text(unit_text, d["pos"], ctx, _preceding_header(ctx.chunk_text, a))
                        if not (metric and period):
                            return [], "delta_unresolved"
                        return [{
                            "kind": "delta", "quote": unit_text, "quote_start": a, "quote_end": b,
                            "metric": metric, "basis": basis_from_text(_value_window(unit_text, d["pos"]), unit_text),
                            "period": period, "delta": d["sign"] * d["value"],
                            "unit": unit_from_text(unit_text, d["pos"], normalize_unit(raw.get("unit"))),
                            "low": d["sign"] * d["value"], "high": d["sign"] * d["value"],
                            "stated_direction": "raised" if d["sign"] > 0 else "lowered",
                            "confidence": max(0.0, min(1.0, _num(raw.get("confidence")) or 0.6)),
                        }], None

    grounded = None
    if loc:  # D25: a located "A and B, respectively" sentence is split, whatever range the model gave
        for a, b in _quote_units(ctx.chunk_text):
            if a < loc[1] and loc[0] < b and split_respectively(ctx.chunk_text[a:b]):
                vals = {p["value"] for p in split_respectively(ctx.chunk_text[a:b])}
                if any(v is not None and any(_eq(v, x) for x in vals) for v in (low, high)):
                    grounded = (ctx.chunk_text[a:b], a, b)
                    break
    if grounded is None:
        grounded = ground_item_quote(ctx.chunk_text, llm_quote, low, high, model_metric)
    if grounded is None:
        return [], ("value_not_in_quote" if low is not None else "no_value")
    quote, qa, qb = grounded
    header = _preceding_header(ctx.chunk_text, qa)
    model_period = model_period_of(raw, quote, header, ctx)

    split = split_respectively(quote)
    if split:
        values = []
        for part in split:
            lo = hi = part["value"]
            if part["pm"]:
                lo, hi = _pm_bounds(part["value"], float(part["pm"][0]), part["pm"][1],
                                    unit_from_text(quote, part["pos"], model_unit) == "%")
            values.append((lo, hi, part["pos"], part["basis"]))
    else:
        qv = quote_values(quote, low, high, scaled=True)
        if qv is None:
            return [], "value_not_in_quote"
        lo, hi, pos = qv
        values = [(lo, hi, pos, None)]

    items = []
    for lo, hi, pos, basis in values:
        window = _value_window(quote, pos)
        text_metric = metric_from_text(quote, pos)
        metric = text_metric or model_metric
        if not metric:
            return [], "no_metric"
        if any(d["pos"] == pos for d in find_deltas(quote)):
            return [], "delta_as_level"
        period, source = period_from_text(quote, pos, ctx, header)
        if period is None and model_period:
            period, source = model_period, "model"
        if not period:
            return [], "unparsed_period"
        if not period_is_future(period, ctx.calendar, ctx.reference_date):
            return [], "period_not_future"
        items.append({
            "quote": quote, "quote_start": qa, "quote_end": qb,
            "kind": "level",
            "metric": metric,
            "metric_source": "text" if text_metric else "model",
            "metric_conflict": bool(text_metric and model_metric and text_metric != model_metric),
            "basis": basis or basis_from_text(window, quote),
            "period": period,
            "period_source": source,
            "period_conflict": bool(model_period and source != "model" and model_period != period),
            "low": lo, "high": hi,
            "unit": ("shares million" if "million" in quote.lower() else "shares") if metric == "diluted_shares"
            else unit_from_text(quote, pos, model_unit),
            "stated_direction": stated_direction(window or quote, raw.get("stated_direction")) if window.strip()
            else stated_direction(quote, raw.get("stated_direction")),
            "confidence": max(0.0, min(1.0, _num(raw.get("confidence")) or 0.6)),
        })
    return items, None


def normalize_item(raw: dict[str, Any], ctx: ItemContext) -> tuple[dict[str, Any] | None, str | None]:
    """Single-item convenience wrapper around ``normalize_raw``."""
    items, reason = normalize_raw(raw, ctx)
    return (items[0] if items else None), reason


def item_key(item: dict[str, Any]) -> tuple:
    lo, hi = to_base(item["low"], item["unit"]), to_base(item["high"], item["unit"])
    return (item.get("kind", "level"), item["metric"], item.get("basis"), item["period"], unit_kind(item["unit"]),
            round(lo, 6), round(hi, 6))


# ---------------------------------------------------------------- self-consistency

def consensus(passes: list[list[dict[str, Any]]], min_votes: int | None = None) -> list[dict[str, Any]]:
    """Keep items found (same key) in at least ``min_votes`` passes. Confidence =
    mean pass confidence × share of passes that found it."""
    n = len(passes)
    min_votes = min_votes or settings.self_consistency_min_votes
    groups: dict[tuple, list[dict[str, Any]]] = {}
    order: list[tuple] = []
    for items in passes:
        seen: set[tuple] = set()
        for it in items:
            k = item_key(it)
            if k in seen:
                continue
            seen.add(k)
            if k not in groups:
                groups[k] = []
                order.append(k)
            groups[k].append(it)
    out = []
    for k in order:
        members = groups[k]
        if len(members) < min(min_votes, n):
            continue
        best = dict(max(members, key=lambda m: m["confidence"]))
        best["votes"] = len(members)
        best["confidence"] = round(sum(m["confidence"] for m in members) / len(members) * len(members) / n, 4)
        out.append(best)
    return out


# ---------------------------------------------------------------- direction (code)

def midpoint(low: float, high: float) -> float:
    return (low + high) / 2.0


def compute_direction(prior_low: float | None, prior_high: float | None, low: float, high: float,
                      unit: str | None, prior_unit: str | None = None) -> dict[str, Any]:
    """Direction from midpoint change vs the prior item.

    Currency / counts: |Δmid| / |prior mid| <= DIRECTION_TOLERANCE_REL → maintained.
    Percent values:    |Δmid| <= DIRECTION_TOLERANCE_PP percentage points → maintained.
    No prior → initiated.
    """
    if prior_low is None or prior_high is None:
        return {"direction": "initiated", "midpoint_delta": None, "midpoint_delta_pct": None}
    pu = prior_unit or unit
    new_mid = midpoint(to_base(low, unit), to_base(high, unit))
    old_mid = midpoint(to_base(prior_low, pu), to_base(prior_high, pu))
    delta = new_mid - old_mid
    pct = (delta / abs(old_mid) * 100.0) if old_mid else None
    if unit == "%":
        within = abs(delta) <= settings.direction_tolerance_pp
    else:
        within = old_mid != 0 and abs(delta) / abs(old_mid) <= settings.direction_tolerance_rel
    direction = "maintained" if within else ("raised" if delta > 0 else "lowered")
    scale = _UNIT_SCALE.get(unit or "", 1.0)
    return {"direction": direction, "midpoint_delta": round(delta / scale, 6),
            "midpoint_delta_pct": round(pct, 4) if pct is not None else None}


def _basis_compatible(a: str | None, b: str | None) -> bool:
    a, b = a or "unspecified", b or "unspecified"
    return a == b or "unspecified" in (a, b) or "gaap_and_non_gaap" in (a, b)


def find_prior(ticker: str, item: dict[str, Any], before_date: str,
               fetch: Callable[[str, str, str, str], list[dict[str, Any]]] | None = None) -> tuple[dict[str, Any] | None, str]:
    """Most recent earlier item with the same ticker, metric, period and unit family.

    Basis must match exactly; failing that, a compatible basis (unspecified, or
    "GAAP and non-GAAP") may link only if exactly one such candidate exists (D22).
    Returns (prior row or None, how): how ∈ exact / unique_compatible / ambiguous / none.
    """
    rows = (fetch or _fetch_candidates)(ticker.upper(), item["metric"], item["period"], before_date)
    kind = unit_kind(item["unit"])
    rows = [r for r in rows if unit_kind(r.get("value_unit")) == kind and r.get("value_low") is not None]
    basis = item.get("basis") or "unspecified"
    exact = [r for r in rows if (r.get("guidance_basis") or "unspecified") == basis]
    if exact:
        return exact[0], "exact"
    latest_per_basis: dict[str, dict[str, Any]] = {}
    for r in rows:
        b = r.get("guidance_basis") or "unspecified"
        if _basis_compatible(basis, b) and b not in latest_per_basis:
            latest_per_basis[b] = r
    if len(latest_per_basis) == 1:
        return next(iter(latest_per_basis.values())), "unique_compatible"
    return None, ("ambiguous" if latest_per_basis else "none")


def _fetch_candidates(ticker: str, metric: str, period: str, before_date: str) -> list[dict[str, Any]]:
    from ecis.db.init_db import get_connection

    conn = get_connection("signals")
    try:
        rows = conn.execute(
            """SELECT signal_id, transcript_date, value_low, value_high, value_unit, guidance_basis,
                      supporting_quote, source_url
               FROM signals
               WHERE ticker = ? AND guidance_metric = ? AND guidance_period = ?
                 AND extraction_version = ? AND transcript_date < ?
               ORDER BY transcript_date DESC, signal_id DESC""",
            (ticker, metric, period, EXTRACTION_VERSION, before_date),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def resolve_direction(ticker: str, item: dict[str, Any], filing_date: str, fetch=None) -> dict[str, Any]:
    """Link to the prior item and compute direction, deltas and the stated/computed flag."""
    prior, how = find_prior(ticker, item, filing_date, fetch)
    res = compute_direction(prior and prior["value_low"], prior and prior["value_high"],
                            item["low"], item["high"], item["unit"], prior and prior.get("value_unit"))
    stated = item.get("stated_direction")
    conflict = bool(stated) and stated != res["direction"]
    return {
        **res,
        "prior_signal_id": prior and prior["signal_id"],
        "prior_value_low": prior and prior["value_low"],
        "prior_value_high": prior and prior["value_high"],
        "prior_transcript_date": prior and prior["transcript_date"],
        "stated_direction": stated,
        "direction_conflict": conflict,
        "prior_match": how,
    }


def delta_check(stated_delta: float, stated_unit: str | None, computed_delta: float | None,
                computed_unit: str | None) -> str:
    """Compare a stated change ("raises ... by $200M") with the computed midpoint change.

    consistent: same sign and within DELTA_CHECK_TOLERANCE_REL; inconsistent otherwise;
    no_prior when there is nothing to compare against.
    """
    if computed_delta is None:
        return "no_prior"
    if unit_kind(stated_unit) != unit_kind(computed_unit):
        return "unit_mismatch"
    s_base, c_base = to_base(stated_delta, stated_unit), to_base(computed_delta, computed_unit)
    if s_base == 0 or (s_base > 0) != (c_base > 0):
        return "inconsistent"
    return "consistent" if abs(s_base - c_base) <= settings.delta_check_tolerance_rel * abs(s_base) else "inconsistent"
