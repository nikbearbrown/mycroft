"""Parse guidance numbers from a quote: metric, period, low, high, unit.

Deterministic fallback/validator for the LLM's structured output. Handles the
forms that appear in earnings releases:

  "$45.9 billion to $46.2 billion"                → 45.9 – 46.2  USD billion
  "$108.0 billion, plus or minus 2%"              → 105.84 – 110.16 USD billion
  "74.0%, plus or minus 50 basis points"          → 73.5 – 74.5  %
  "between 71.0% and 72.0%"                       → 71.0 – 72.0  %
  "approximately $9.2 billion"                    → 9.2 – 9.2    USD billion
  "$2.10 to $2.20" (EPS)                          → 2.10 – 2.20  USD
  "up 10% - 11% Y/Y"                              → 10 – 11      % y/y
"""

from __future__ import annotations

import re
from typing import Any

_SCALE = r"(?:billion|million|thousand|bn|mm|[bmk])\b"
_NUM = r"\(?-?\d[\d,]*(?:\.\d+)?\)?"
_MONEY = rf"\$\s?{_NUM}(?:\s*{_SCALE})?"
_PCT = rf"{_NUM}\s?%"

_PLUS_MINUS = re.compile(
    rf"(?P<center>{_MONEY}|{_PCT})\s*,?\s*plus\s+or\s+minus\s+(?P<pm>{_NUM})\s*(?P<pmu>%|basis\s+points|bps)",
    re.IGNORECASE,
)
_VAL = rf"{_MONEY}|{_PCT}|{_NUM}\s*(?:{_SCALE}|%)?"
# "X to Y" / "X - Y", or "between X and Y". A bare "X and Y" is NOT a range: it is
# usually two measures ("$11.0 billion and $10.7 billion, respectively" = GAAP / non-GAAP).
_RANGE = re.compile(
    rf"(?:between\s+(?P<blo>{_VAL})\s*and\s*(?P<bhi>{_VAL}))|(?:(?P<lo>{_VAL})\s*(?:to|-|–|—)\s*(?P<hi>{_VAL}))",
    re.IGNORECASE,
)
_SINGLE = re.compile(
    rf"(?:approximately|about|around|roughly|slightly\s+(?:under|over|above|below)|of|be|at)\s+(?P<v>{_MONEY}|{_PCT})",
    re.IGNORECASE,
)

_METRICS = [
    ("diluted_shares", r"shares\s+used|diluted\s+shares|share\s+count|weighted[- ]average\s+(?:diluted\s+)?shares"),
    ("subscription_and_support_revenue_growth", r"subscription\s*(?:&|and)\s*support\s+revenue\s+growth"),
    ("subscription_and_support_revenue", r"subscription\s*(?:&|and)\s*support\s+revenue"),
    ("operating_cash_flow_growth", r"operating\s+cash\s+flow\s+growth"),
    ("operating_cash_flow", r"operating\s+cash\s+flow"),
    ("free_cash_flow_growth", r"free\s+cash\s+flow\s+growth"),
    ("free_cash_flow", r"free\s+cash\s+flow"),
    ("crpo_growth", r"(?:\bc?rpo\b|remaining\s+performance\s+obligation)\s+growth"),
    ("gross_margin", r"gross\s+margins?"),
    ("operating_margin", r"operating\s+margins?"),
    ("operating_expenses", r"operating\s+expenses|opex"),
    ("eps", r"\beps\b|earnings\s+per\s+share|net\s+income\s+per\s+share"),
    ("tax_rate", r"tax\s+rate"),
    ("other_income", r"other\s+income"),
    ("capex", r"capex|capital\s+expenditures?"),
    ("crpo", r"\bc?rpo\b|remaining\s+performance\s+obligation"),
    ("revenue_growth", r"\brevenues?\s+growth|\bsales\s+growth"),
    ("revenue", r"\brevenues?\b|\bsales\b"),
]

_PERIOD = re.compile(
    r"(?i)\b(?:(?P<q>first|second|third|fourth)\s+quarter(?:\s+of)?\s+(?:fiscal\s+(?:year\s+)?)?(?P<qy>(?:FY)?\s?\d{2,4})"
    r"|(?P<q2>Q[1-4])\s*(?:FY|fiscal\s+)?(?P<q2y>\d{2,4})"
    r"|(?:full[- ]year|fiscal\s+year|fiscal)\s+(?:FY\s?)?(?P<fy>\d{2,4})"
    r"|full[- ]year\s+FY\s?(?P<fy2>\d{2,4})"
    r"|FY\s?(?P<fy3>\d{2,4})\s+(?:full[- ]year)?)"
)
_QMAP = {"first": "Q1", "second": "Q2", "third": "Q3", "fourth": "Q4"}


def _year(y: str) -> str:
    y = re.sub(r"\D", "", y or "")
    return f"FY{y[-2:]}" if y else ""


def parse_period(text: str) -> str | None:
    m = _PERIOD.search(text or "")
    if not m:
        return None
    if m.group("q"):
        return f"{_QMAP[m.group('q').lower()]} {_year(m.group('qy'))}".strip()
    if m.group("q2"):
        return f"{m.group('q2').upper()} {_year(m.group('q2y'))}".strip()
    fy = m.group("fy") or m.group("fy2") or m.group("fy3")
    return _year(fy) if fy else None


def parse_metric(text: str) -> str | None:
    low = (text or "").lower()
    for name, pattern in _METRICS:
        if re.search(pattern, low):
            return name
    return None


def _value(token: str) -> tuple[float, str]:
    t = token.strip().lower()
    neg = t.startswith("(") and t.endswith(")")
    num = float(re.sub(r"[^\d.\-]", "", re.search(_NUM, t).group(0)) or 0)
    num = -num if neg else num
    if "%" in t:
        return num, "%"
    scale = re.search(_SCALE, t)
    word = {"b": "billion", "bn": "billion", "m": "million", "mm": "million", "k": "thousand"}.get(
        scale.group(0) if scale else "", scale.group(0) if scale else "")
    cur = "USD" if "$" in t else ""
    return num, " ".join(x for x in (cur, word) if x)


def parse_values(text: str) -> dict[str, Any] | None:
    """Return {"low", "high", "unit"} for the first guidance number pattern in ``text``."""
    t = text or ""
    m = _PLUS_MINUS.search(t)
    if m:
        center, unit = _value(m.group("center"))
        pm = float(m.group("pm").replace(",", ""))
        pmu = m.group("pmu").lower()
        if pmu == "%" and unit != "%":
            delta = center * pm / 100
        elif pmu.startswith(("basis", "bps")):
            delta = pm / 100
        else:
            delta = pm
        return {"low": round(center - delta, 4), "high": round(center + delta, 4), "unit": unit}
    m = _RANGE.search(t)
    if m and "respectively" not in t[m.end():m.end() + 20]:
        lo, lo_u = _value(m.group("blo") or m.group("lo"))
        hi, hi_u = _value(m.group("bhi") or m.group("hi"))
        unit = hi_u or lo_u
        if ("%" in (lo_u, hi_u)) or unit:
            return {"low": min(lo, hi), "high": max(lo, hi), "unit": unit}
    m = _SINGLE.search(t)
    if m:
        v, unit = _value(m.group("v"))
        return {"low": v, "high": v, "unit": unit}
    return None


def parse_guidance(text: str) -> dict[str, Any]:
    """Best-effort {metric, period, low, high, unit} (missing parts are None)."""
    out: dict[str, Any] = {"metric": parse_metric(text), "period": parse_period(text),
                           "low": None, "high": None, "unit": None}
    vals = parse_values(text)
    if vals:
        out.update(vals)
    return out
