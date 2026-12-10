"""Canonical guidance periods using each company's fiscal calendar (D19).

Canonical forms:  ``FY2027``, ``Q3-FY2027``, ``H2-FY2027``.

A fiscal year is labelled the way the company labels it (T2). Most companies name it
after the calendar year in which it ends (NVIDIA's and Salesforce's FY2027 end in January
2027); some name it after the year in which it starts (Lululemon's and Home Depot's
"fiscal 2026" ends in early 2027). ``FiscalCalendar`` takes the fiscal year-end month
(SEC submissions ``fiscalYearEnd``, e.g. ``"0131"``) and the naming convention (derived
from the fiscal-year focus of the company's annual reports, see ``edgar_fetcher``).
A 52/53-week year that ends in the first days of a month (``"0103"``) ends the
previous month.

``parse_period(text, calendar, reference_date)`` accepts explicit forms
("Q3 FY27", "third quarter of fiscal 2027", "full year FY27", "fiscal 2027",
"second half of FY27", "three months ending October 31, 2026", "year ending
January 31, 2027") and, given the filing date, relative ones ("next quarter",
"the fourth quarter", "full year"). A bare year ("2026", "for 2026", "2026 guidance") is
a full fiscal year, unless the text names more than one bare year (comparison columns
such as "2026 | 2025") or the year is part of a date. Anything else returns ``None`` — callers
must reject the item rather than guess.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta

_ORD = {"first": 1, "second": 2, "third": 3, "fourth": 4, "1st": 1, "2nd": 2, "3rd": 3, "4th": 4}
_MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
     "november", "december"], 1)}
CANONICAL = re.compile(r"^(?:FY\d{4}|Q[1-4]-FY\d{4}|H[12]-FY\d{4})$")


NAMING_END, NAMING_START = "end", "start"


def fye_month_from_mmdd(mmdd: str) -> int | None:
    """'0131' → 1; '0103' (52/53-week year ending a few days into January) → 12."""
    digits = re.sub(r"\D", "", mmdd or "")[:4]
    if len(digits) < 4 or not 1 <= int(digits[:2]) <= 12:
        return None
    month, day = int(digits[:2]), int(digits[2:])
    if day <= 7:
        month = 12 if month == 1 else month - 1
    return month


@dataclass(frozen=True)
class FiscalCalendar:
    fye_month: int = 12  # month in which the fiscal year ends
    naming: str = NAMING_END  # fiscal year named after the calendar year it ends / starts in

    @classmethod
    def from_code(cls, code: str | None) -> "FiscalCalendar":
        """'FYE:0131' / '0131' → month 1; 'FYE:0131;NAME:start' → start-year naming;
        'FYE:0103' → December (52/53-week year); anything else → calendar year."""
        text = code or ""
        fye = re.search(r"(?i)(?:FYE:)?(\d{4})", text)
        month = fye_month_from_mmdd(fye.group(1)) if fye else None
        naming = re.search(r"(?i)\bNAME:(start|end)\b", text)
        return cls(month or 12, naming.group(1).lower() if naming and month and month != 12 else NAMING_END)

    def code(self, mmdd: str | None = None) -> str:
        return f"FYE:{mmdd or f'{self.fye_month:02d}28'};NAME:{self.naming}"

    def fiscal_year(self, d: date) -> int:
        fy = d.year if d.month <= self.fye_month else d.year + 1
        return fy - 1 if self.naming == NAMING_START and self.fye_month != 12 else fy

    def fiscal_quarter(self, d: date) -> tuple[int, int]:
        start = self.fye_month % 12 + 1
        q = ((d.month - start) % 12) // 3 + 1
        return q, self.fiscal_year(d)

    def reported_quarter(self, filing_date: date) -> tuple[int, int]:
        """The quarter an earnings release filed on ``filing_date`` reports (≈ 6 weeks earlier)."""
        return self.fiscal_quarter(filing_date - timedelta(days=45))


def _year(token: str) -> int:
    y = int(re.sub(r"\D", "", token))
    return 2000 + y if y < 100 else y


def _date(text: str) -> date | None:
    m = re.search(r"(?i)\b([a-z]+)\s+(\d{1,2}),?\s+(\d{4})\b", text)
    if not m or m.group(1).lower() not in _MONTHS:
        return None
    try:
        return date(int(m.group(3)), _MONTHS[m.group(1).lower()], int(m.group(2)))
    except ValueError:
        return None


_YR = r"(?:FY\s?|fiscal\s+(?:year\s+)?)?'?(\d{4}|\d{2})\b"
_P_QCODE = re.compile(r"(?i)\bQ([1-4])\s*[-’']?\s*(?:FY|fiscal(?:\s+year)?)\s?'?(\d{4}|\d{2})\b")
_P_QCODE_YEAR = re.compile(r"(?i)\bQ([1-4])\s*[-’']?\s*(20\d{2})\b")  # "Q2 2026"
_P_QCODE_REV = re.compile(r"(?i)\bFY\s?'?(\d{4}|\d{2})\s*[-\s]?\s*Q([1-4])\b")
_P_QWORD = re.compile(rf"(?i)\b(first|second|third|fourth|1st|2nd|3rd|4th)\s+(?:fiscal\s+)?quarter(?:\s+of)?\s+{_YR}")
_P_QWORD_REV = re.compile(r"(?i)\bfiscal\s+(?:year\s+)?(\d{4})\s+(first|second|third|fourth)\s+quarter\b")
_P_HALF = re.compile(rf"(?i)\b(first|second)\s+half\s+(?:of\s+)?{_YR}")
_P_HCODE = re.compile(r"(?i)\bH([12])\s*[-\s]?\s*(?:FY|fiscal\s+)?'?(\d{4}|\d{2})\b")
_P_QDATE = re.compile(r"(?i)\b(?:three|3)\s+months\s+end(?:ing|ed)\s+([a-z]+\s+\d{1,2},?\s+\d{4})|\bquarter\s+end(?:ing|ed)\s+([a-z]+\s+\d{1,2},?\s+\d{4})")
_P_YDATE = re.compile(r"(?i)\b(?:fiscal\s+)?year\s+end(?:ing|ed)\s+([a-z]+\s+\d{1,2},?\s+\d{4})|\btwelve\s+months\s+end(?:ing|ed)\s+([a-z]+\s+\d{1,2},?\s+\d{4})")
_P_FY = re.compile(r"(?i)\b(?:full[- ]year\s+)?(?:FY|fiscal\s+year|fiscal)\s?'?(\d{4}|\d{2})\b")
_P_FY_WORDS = re.compile(r"(?i)\bfull[- ]year\s+(?:fiscal\s+)?'?(\d{4})\b")
_P_NEXT_Q = re.compile(r"(?i)\b(?:next|coming|upcoming)\s+(?:fiscal\s+)?quarter\b")
_P_BARE_Q = re.compile(r"(?i)\b(?:the\s+)?(first|second|third|fourth)\s+(?:fiscal\s+)?quarter\b")
_P_BARE_QCODE = re.compile(r"\bQ([1-4])\b(?!\s*[-’']?\s*(?:FY|fiscal|\d))")
_P_BARE_FY = re.compile(r"(?i)\b(?:full[- ]year|fiscal\s+year|full\s+fiscal\s+year)\b")
_MONTH_WORDS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_P_BARE_YEAR = re.compile(r"(?<![\d/$-])(?<![\d][.,])\b(20\d{2})\b(?![\d/%-]|[.,]\d|\s*(?:%|percent))")
_P_DATED_YEAR = re.compile(rf"(?i)\b{_MONTH_WORDS}\s+(?:\d{{1,2}},?\s+)?(20\d{{2}})\b|\b\d{{1,2}}[./]\d{{1,2}}[./](20\d{{2}})\b")


def bare_year(text: str | None) -> int | None:
    """The single bare year in ``text`` ("2026", "for 2026", "2026 guidance"), else None.
    Years inside dates ("July 29, 2026", "October 2026") don't count; two different bare
    years ("2026 | 2025") are comparison columns, not a guided period (T1)."""
    t = text or ""
    dated = {m.start(g) for m in _P_DATED_YEAR.finditer(t) for g in (1, 2) if m.group(g)}
    years = {m.group(1) for m in _P_BARE_YEAR.finditer(t) if m.start(1) not in dated}
    return int(years.pop()) if len(years) == 1 else None


def parse_period(text: str | None, calendar: FiscalCalendar | None = None,
                 reference_date: date | str | None = None) -> str | None:
    """Return a canonical period or None if ``text`` has no parseable period."""
    if not text:
        return None
    t = str(text).strip()
    if CANONICAL.match(t):
        return t
    cal = calendar or FiscalCalendar()
    if isinstance(reference_date, str):
        try:
            reference_date = datetime.fromisoformat(reference_date[:10]).date()
        except ValueError:
            reference_date = None

    m = _P_QCODE.search(t)
    if m:
        return f"Q{m.group(1)}-FY{_year(m.group(2))}"
    m = _P_QCODE_YEAR.search(t)
    if m:
        return f"Q{m.group(1)}-FY{m.group(2)}"
    m = _P_QCODE_REV.search(t)
    if m:
        return f"Q{m.group(2)}-FY{_year(m.group(1))}"
    m = _P_QWORD.search(t)
    if m:
        return f"Q{_ORD[m.group(1).lower()]}-FY{_year(m.group(2))}"
    m = _P_QWORD_REV.search(t)
    if m:
        return f"Q{_ORD[m.group(2).lower()]}-FY{_year(m.group(1))}"
    m = _P_HALF.search(t)
    if m:
        return f"H{1 if m.group(1).lower() == 'first' else 2}-FY{_year(m.group(2))}"
    m = _P_HCODE.search(t)
    if m:
        return f"H{m.group(1)}-FY{_year(m.group(2))}"
    m = _P_QDATE.search(t)
    if m:
        d = _date(m.group(1) or m.group(2))
        if d:
            q, fy = cal.fiscal_quarter(d)
            return f"Q{q}-FY{fy}"
    m = _P_YDATE.search(t)
    if m:
        d = _date(m.group(1) or m.group(2))
        if d:
            return f"FY{cal.fiscal_year(d)}"
    m = _P_FY_WORDS.search(t) or _P_FY.search(t)
    if m:
        return f"FY{_year(m.group(1))}"
    y = bare_year(t)
    if y:
        return f"FY{y}"

    if reference_date is None:
        return None
    rq, ry = cal.reported_quarter(reference_date)
    if _P_NEXT_Q.search(t):
        return f"Q{rq % 4 + 1}-FY{ry + (1 if rq == 4 else 0)}"
    m = _P_BARE_Q.search(t)
    if m:
        q = _ORD[m.group(1).lower()]
        return f"Q{q}-FY{ry if q > rq else ry + 1}"
    m = _P_BARE_QCODE.search(t)
    if m:
        q = int(m.group(1))
        return f"Q{q}-FY{ry if q > rq else ry + 1}"
    if _P_BARE_FY.search(t):
        return f"FY{ry + 1 if rq == 4 else ry}"
    return None


def period_sort_key(period: str) -> tuple[int, int]:
    """(fiscal year, sub-period) for ordering canonical periods."""
    m = re.match(r"^(?:(Q|H)([1-4])-)?FY(\d{4})$", period or "")
    if not m:
        return (0, 0)
    kind, n, fy = m.groups()
    return int(fy), (int(n) * 3 if kind == "Q" else int(n) * 6 if kind == "H" else 12)
