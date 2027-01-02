"""The opening-ledger reader (DESIGN.md §7.3, agent-start mode; week 6): the debt the company owed at the start of
the episode, read from the debt table of its last report — not borrowed from the answer key.

DESIGN.md §7.1 rule 1 holds here as in the event reader: the model points, code reads.

1. **Tables (code).** The report's main document is opened through the `docs` store (so the point-in-time rule
   holds). Every table is scored as a debt table: rows whose label names a coupon, a maturity year or a debt word
   *and* carry an amount; a caption about debt or borrowings scores more, fair-value and lease tables less; the
   cover page's list of registered notes and the exhibit index carry no amounts and drop out. The best few are kept.
2. **Pointing (model).** `qwen3:4b` sees the candidate tables, every row with its id and every cell with its
   column number, and the report's period end. It names the rows that are one debt instrument outstanding at the
   period end, the column that holds the period-end amount, each instrument's kind, and the row that states total
   debt. It types no number. Output is forced to a JSON schema. Which rows are instruments, and their kinds, are
   **model judgments** (P8), flagged.
3. **Reading (code).** Each named row is parsed with the answer key's own label parser (`ledger/parsers.py`):
   coupon, maturity year, currency, offering ranges ("2015 issuance of $23.8 billion, 2025–2055"). The amount is
   the named cell, parsed and scaled by the units the table states ("In millions"); a dash is zero, and a row at
   zero is a bond repaid before the period end, so it is left out. A foreign-currency bond printed in dollars keeps
   its dollar amount as `amount_usd` and no own-currency principal, unless the label states one ("€500 million").

Week 7 (P62–P64, found on Week 6's dev readings): a debt table continued on the next page is read by code when the model
skipped it (P62); a table of carrying values beside fair values is not off-topic, and a header that starts its columns
with "Principal" names the amount (P63, Snowflake); total debt comes from a row labelled total debt or principal, else
from the balance sheet's debt lines summed by code (P64). Cash and cash equivalents are read from the balance sheet for
the signals.

Week 9 (found on dev; v2): a due year printed in its own column under a header that names the maturity is read by code
when the label states none (P69; IBM: "3.4% | 2024 | $1"); header dates in figures ("6/30/2024") name the period-end
column like dates in words (P72; IBM's amounts had been read from the prior year-end column); and the chosen total is
checked against the bonds read — under half of them, it is replaced by their sum, with both recorded (P70).

`rules` is the same reader without the model: the best-scoring table, every row whose label has a coupon or a
maturity, and the first amount cell. It is the comparison that says what the model's pointing adds.

The result is a ledger in the grader's format, with `source` citing the table row and cell of every instrument.
"""

from __future__ import annotations

import json
import re
import time

from ...ledger import parsers as P
from ...ledger import values as V
from . import reader as rd

DEBT_LABEL = re.compile(r"\bnotes?\b|debentures?|\bbonds?\b|term loan|credit (?:facility|agreement)|revolv|"
                        r"commercial paper|convertible|\bloans?\b|borrowings?|issuance of|senior|facility", re.I)
TOTAL_LABEL = re.compile(r"^\s*total|\bnet\b.*\bdebt\b|less:|unamortiz|discount|premium|issuance costs|"
                         r"fair value|hedg|current portion|current maturities|long-term debt$|^long-term debt, net", re.I)
CAPTION_DEBT = re.compile(r"\bdebt\b|borrowings|\bnotes\b|indebtedness|credit facilit", re.I)
CAPTION_OFF = re.compile(r"fair value|lease|interest expense|amortization|derivative|swap|hedg|maturit(?:y|ies) of|"
                         r"future principal|schedule|available borrowings|unused|availability", re.I)
RATE_HEAD = re.compile(r"\brate\b|%|interest terms", re.I)
CARRYING = re.compile(r"carrying (?:value|amount)s?\b", re.I)
PRINCIPAL_HEAD = re.compile(r"^\s*(?:outstanding\s+)?principal(?:\s+amount)?\s*$", re.I)
# P64 (Week 7): debt lines of a balance sheet — current and non-current — summed by code when no total-debt row is read
BS_DEBT = re.compile(r"\bdebt\b|borrowings|notes payable|commercial paper|convertible (?:senior )?notes|senior notes|"
                     r"term loans?\b|loans? payable", re.I)
BS_OFF = re.compile(r"lease|interest|total|deferred|tax|accrued|investment|receivable|securities|marketable|equity|"
                    r"stock|liabilities\b|other", re.I)
TRUSTED_TOTAL = re.compile(r"total debt|principal", re.I)
TOTAL_ROW = re.compile(r"^\s*(?:total|net)\b(?!.*(?:principal|face|long-term debt, less|lease)).*\b(?:debt|borrowings|"
                       r"carrying amount|notes)\b", re.I)
UNITS = re.compile(r"in\s+(thousands|millions|billions)", re.I)
SCALE = {"thousands": 1e3, "millions": 1e6, "billions": 1e9}
NUMBER = re.compile(r"^\(?\s*[$€£]?\s*\(?\s*(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)\s*\)?$")
DASH = re.compile(r"^\s*[$€£]?\s*[—–-]+\s*$")
DATE_HEAD = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2},?\s+(20\d\d)", re.I)
NUM_DATE = re.compile(r"(?<![\d/])(\d{1,2})/\d{1,2}/(20\d\d)(?![\d/])")     # P72 (Week 9): "6/30/2024" (IBM)
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov",
                                      "dec"), 1)}
# P69 (Week 9): a column whose header names the maturity ("Maturities", "Maturity Date", "Due") holds each row's due year
MATURITY_HEAD = re.compile(r"^\s*(?:year\s+of\s+)?(?:maturit(?:y|ies)|due)(?:\s+(?:date|dates|year))?\s*$", re.I)
P70_SHARE = 0.5          # P70 (Week 9): a chosen total under half of the bonds read is not the total
MAX_TABLES, MAX_ROWS = 4, 120
KINDS = ["notes", "convertible_notes", "term_loan", "revolving_facility", "commercial_paper", "finance_lease", "other"]


def cell_amount(cell: str) -> float | None:
    """A table cell as a number in the table's units: '1,750' -> 1750, '$—' -> 0, '(31)' -> None (an adjustment)."""
    c = cell.strip()
    if DASH.match(c):
        return 0.0
    if c.startswith("(") or c.endswith(")"):
        return None
    m = NUMBER.match(c.replace(" ", ""))
    if not m or "%" in c:
        return None
    return float(m.group(1).replace(",", ""))


def _is_year(cell: str) -> bool:
    return bool(re.fullmatch(r"\s*(19|20)\d\d\s*", cell))


def amount_cells(row: list[str]) -> list[int]:
    """Indices of the cells that hold an amount (not a rate, not a bare year, not the label)."""
    return [k for k, c in enumerate(row) if k > 0 and not _is_year(c) and cell_amount(c) is not None]


def table_units(table, doc) -> float:
    for text in [table.caption or ""] + [" ".join(r) for r in table.rows[:3]]:
        m = UNITS.search(text)
        if m:
            return SCALE[m.group(1).lower()]
    # the parser keeps 160 characters of a caption, so "(in thousands)" can be cut off: the document votes, captions
    # included (P61; Super Micro's loan table)
    votes = {}
    for t in doc.tables:
        for text in [t.caption or ""] + [" ".join(r) for r in t.rows[:3]]:
            m = UNITS.search(text)
            if m:
                votes[m.group(1).lower()] = votes.get(m.group(1).lower(), 0) + 1
    return SCALE[max(votes, key=votes.get)] if votes else 1e6


def instrument_row(row: list[str]) -> bool:
    label = row[0] if row else ""
    return bool(amount_cells(row)) and not TOTAL_LABEL.search(label) and bool(
        DEBT_LABEL.search(label) or V.RATE.search(label) or P.DUE_YEAR.search(label))


def score_table(table) -> int:
    rows = table.rows[:MAX_ROWS]
    n = sum(instrument_row(r) for r in rows)
    keyed = sum(instrument_row(r) and bool(V.RATE.search(" ".join(r[:3]))) for r in rows)
    if n < 1:
        return 0
    cap = " ".join([table.caption or ""] + [" ".join(r) for r in rows[:2]])
    return n + keyed + 4 * bool(CAPTION_DEBT.search(cap)) - 6 * off_topic(table.caption or "")


def off_topic(caption: str) -> bool:
    """A caption about fair values, leases, schedules… — except a table of *carrying* values and fair values side by
    side, which is where a convertible-only filer prints its notes (P63, Week 7; Snowflake: "net carrying values and
    fair values of each series of Notes")."""
    return bool(CAPTION_OFF.search(caption)) and not CARRYING.search(caption)


def candidate_tables(doc, k: int = MAX_TABLES) -> list:
    scored = sorted(((score_table(t), i, t) for i, t in enumerate(doc.tables)), key=lambda x: (-x[0], x[1]))
    return [t for s, _, t in scored[:k] if s >= 2]


def _dates(cell: str) -> list[tuple[int, int]]:
    """(year, month) of every date a header cell names, in words ('June 30, 2024') or in figures ('6/30/2024', P72)."""
    out = [(int(m.group(2)), MONTHS[m.group(1).lower()[:3]]) for m in DATE_HEAD.finditer(cell)]
    out += [(int(m.group(2)), int(m.group(1))) for m in NUM_DATE.finditer(cell) if 1 <= int(m.group(1)) <= 12]
    return out


def period_columns(table, period_end: str) -> tuple[int, int] | None:
    """(position of the period-end date among the header's dates, number of dates), when the header names dates
    ("Apr 27, 2025 | Jan 26, 2025") or, in a 10-K, bare years ("2025 | 2024"). The amount for the period end is then
    that position among the row's last n amount cells — columns before them (a remaining term, a rate) do not
    shift it."""
    y, mo = int(period_end[:4]), int(period_end[5:7])
    for r in table.rows[:4]:
        dates = [d for c in r for d in _dates(c)]
        if not dates:
            years = [int(c.strip()) for c in r if _is_year(c)]
            dates = [(yy, mo) for yy in years] if len(years) >= 2 else []
        if dates:
            for i, (dy, dm) in enumerate(dates):
                if (dy == y and abs(dm - mo) <= 1) or (dy == y + 1 and mo == 12 and dm == 1):
                    return i, len(dates)
            return None
    return None


def _dated(cell: str, period_end: str) -> bool:
    """A header cell that names the period end ('Principal Outstanding as of January 31, 2025')."""
    y, mo = int(period_end[:4]), int(period_end[5:7])
    return any(dy == y and abs(dm - mo) <= 1 for dy, dm in _dates(cell))


def maturity_column(table, row: list[str]) -> int | None:
    """P69 (Week 9): the cell of a data row that sits under a header naming the maturity (IBM: Maturities | 6/30/2024
    | 12/31/2023 above 3.4% | 2024 | $1 | $5,003). The header must have one cell per data cell, so the column is
    settled by code, not guessed. None when no such header exists."""
    if table is None:
        return None
    for h in table.rows[:5]:
        if h is row or len(h) != len(row):
            continue
        k = next((k for k, c in enumerate(h) if k > 0 and MATURITY_HEAD.match(c)), None)
        if k is not None:
            return k
    return None


def year_in_cell(cell: str) -> int | None:
    """One due year from a maturity cell: '2024', 'May 2029', '5/15/2029'. A range ('2025-2030') is a series, not
    one maturity, so it gives None, as the label parser treats it (P43)."""
    if re.search(r"(19|20)\d\d\s*(?:[–-]|to|through)\s*(19|20)\d\d", cell):
        return None
    years = {int(y) for y in re.findall(r"(?<!\d)((?:19|20)\d\d)(?!\d)", cell)}
    return years.pop() if len(years) == 1 else None


# v3 (week 12, DESIGN.md §11.1; chosen by Om Mali, 2026-12-25). The label parser is shared with the answer key, so
# these fixes sit here, on the agent's side only; the key and the grader are unchanged.
#   - A label's second number that is not a second bond — an effective rate ("3.550% Senior Notes due 2026, effective
#     interest rate of 3.636%", O'Reilly) or a note in brackets ("(€4.0 million par value as of June 30, 2024)", AMC) —
#     made the parser read the row as several bonds (an offering). Both are set aside before the coupon, due year and
#     kind are read; the currency is still read from the whole label.
#   - A due date with a day ("5.25% due September 15, 2024", Devon; "due 11/15/2029") left the due year unread.
#   - P75: securitisation and asset-backed series (Hertz's "HVF III Series 2021-A") are not corporate bonds; the answer
#     key leaves them out, so the reader keeps them as "other", wherever the opening is read (not only under P73).
EFFECTIVE_RATE = re.compile(r",?\s*\(?\s*(?:with\s+an?\s+|at\s+an?\s+)?effective\s+(?:interest\s+)?(?:rates?|yields?)\b"
                            r"[^,;)]*?\d+(?:\.\d+)?\s*%\)?", re.I)
BRACKETS = re.compile(r"\([^()]*\)")
DUE_DATE = re.compile(r"\b(?:due|matur\w*)\b\s*(?:on\s+|in\s+)?(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
                      r"\s+\d{1,2},?\s+|\d{1,2}/\d{1,2}/)((?:19|20)\d\d)\b", re.I)
SECURITISATION = re.compile(r"\bHVF\b|\bseries\s+20\d\d-\w|asset[- ]backed|securiti[sz]|\bABS\b|"
                            r"vehicle\s+(?:debt|financing|funding)|fleet\s+(?:debt|financing)", re.I)


# a row naming a loan, a financing, a facility or a lease is not a bond, whatever its columns say (dev: Core
# Scientific's "Bremer loan" and "ACM financing" sit under the same maturity header as its notes)
NOT_A_BOND = re.compile(r"\bloans?\b|financ|facilit|\blease|borrowing|\bcredit\b|^\s*other\b", re.I)


def label_text(label: str) -> str:
    """The label without an effective rate or a bracketed note (a bracket that names the due date is kept)."""
    t = EFFECTIVE_RATE.sub(" ", label)
    return BRACKETS.sub(lambda m: m.group(0) if re.search(r"\bdue\b|matur", m.group(0), re.I) else " ", t)


def parse_row(row: list[str], amount_cell: int, units: float, period_end: str, table=None) -> dict | None:
    """One instrument from one table row: code reads every value from the row's own words. With `table`, a due year
    the label does not state is read from the row's maturity column (P69)."""
    if amount_cell is None or amount_cell >= len(row) or amount_cell < 1:
        return None
    amt = cell_amount(row[amount_cell])
    if amt is None or amt == 0:
        return None                       # an adjustment, or a bond repaid before the period end
    # the label, then the columns before the amount that name a maturity year or — when the label states no coupon —
    # the first rate (a "Stated Interest Rate" column precedes an "Effective Interest Rate" one)
    extra = [c for c in row[1:amount_cell] if _is_year(c) or re.search(r"(19|20)\d\d\s*[–-]\s*(19|20)\d\d", c)]
    if not V.RATE.search(row[0]):
        extra += [c for c in row[1:amount_cell] if V.RATE.search(c)][:1]
    text = " ".join([label_text(row[0])] + extra)
    year, month = int(period_end[:4]), int(period_end[:4] + period_end[5:7])
    pm = P._parse_text(text, year, month)
    pm.currency = P._parse_text(" ".join([row[0]] + extra), year, month).currency
    year_from = None
    if pm.maturity_year is None and not pm.offering:
        m = DUE_DATE.search(row[0])
        if m and int(m.group(1)) >= year:
            pm.maturity_year, year_from = int(m.group(1)), "due date in the label (v3)"
    if pm.maturity_year is None and not pm.offering:
        k = maturity_column(table, row)
        y = year_in_cell(row[k]) if k is not None and k != amount_cell else None
        if y and y >= year:                      # a bond outstanding at the period end is not due before its year
            pm.maturity_year, year_from = y, f"maturity column c{k} (P69)"
    if pm.maturity_year is None and not pm.offering and table is not None and pm.rate is not None \
            and not NOT_A_BOND.search(row[0]):
        # v3: a header names the maturity but has fewer cells than the data rows, so P69 cannot line it up (HF
        # Sinclair: "Maturity Date" over "5.875% Senior Notes | April 2026 | $154"; Optimum: "Date Issued | Maturity
        # Date" over "May 23, 2014 | June 1, 2024 | 5.250%"). With such a header, a row with a coupon whose cells before
        # the amount hold exactly one date in or after the report's year takes that year as its due year.
        if any(MATURITY_HEAD.match(c) for h in table.rows[:5] if h is not row for c in h):
            ys = [(k, year_in_cell(row[k])) for k in range(1, amount_cell)]
            ys = [(k, y) for k, y in ys if y and y >= year and not V.RATE.search(row[k]) and "$" not in row[k]]
            if len(ys) == 1:
                pm.maturity_year, year_from = ys[0][1], f"maturity date in column c{ys[0][0]}, header unaligned (v3)"
    usd = amt * units
    cur = pm.currency or "USD"
    principal = usd if cur == "USD" else None
    if cur != "USD":
        own = V.parse_amount(row[0], cur)          # "€500 million 3.25% notes due 2029": the label states it
        principal = own[0] if own and own[1] == cur else None
    kind = "offering" if pm.offering else "bond" if (pm.maturity_year and pm.kind in (None, "notes", "convertible")) \
        else "facility" if pm.kind in ("revolver", "term_loan", "delayed_draw", "credit_facility", "commercial_paper") \
        else "other"
    out = {"kind": kind, "currency": cur, "principal": principal, "coupon_pct": pm.rate,
           "maturity_year": pm.maturity_year, "floating": pm.floating, "issued": None, "amount_usd": usd,
           "label": row[0], "parsed_kind": pm.kind}
    if year_from:
        out["maturity_year_from"] = year_from
    if SECURITISATION.search(row[0]):
        out["kind"], out["securitisation"] = "other", True
    return out


def _kind(parsed: dict, said: str | None) -> str:
    if parsed.get("securitisation"):
        return "other"                    # P75 (v3): not a corporate bond; the key leaves it out
    if parsed["kind"] == "offering":
        return "offering"
    if parsed.get("parsed_kind") in ("notes", "convertible") and parsed["maturity_year"] and parsed["coupon_pct"] is not None:
        return "bond"                     # v3: the label names a note, its coupon and due year; it outweighs the model's kind
    if said in ("term_loan", "revolving_facility", "commercial_paper") or parsed["kind"] == "facility":
        return "facility"
    if said == "finance_lease":
        return "other"
    if parsed["maturity_year"] and (said in (None, "notes", "convertible_notes") or parsed["coupon_pct"] is not None):
        return "bond"
    return "other"


def render(tables: list) -> str:
    out = []
    for t in tables:
        out.append(f"TABLE {t.id} — {(t.caption or '')[:160]}")
        for i, r in enumerate(t.rows[:MAX_ROWS]):
            cells = " | ".join(f"c{k}: {c[:90]}" for k, c in enumerate(r))
            out.append(f"[{t.id}.r{i}] {cells}")
        out.append("")
    return "\n".join(out)


SCHEMA = {"type": "object", "properties": {
    "instruments": {"type": "array", "items": {"type": "object", "properties": {
        "row": {"type": "string"}, "amount_column": {"type": "integer"},
        "kind": {"type": "string", "enum": KINDS}}, "required": ["row", "amount_column", "kind"]}},
    "total_debt": {"type": "object", "properties": {"row": {"type": ["string", "null"]},
                                                    "amount_column": {"type": ["integer", "null"]}},
                   "required": ["row", "amount_column"]}},
    "required": ["instruments", "total_debt"]}

PROMPT = (
    "You are reading the debt note of a company's {form} for the period ended {period}. Below are tables from it; "
    "each row has an id in brackets and each cell a column number (c0 is the row label).\n\n"
    "List every row that is ONE debt instrument the company owed at {period}: a bond or note, a convertible note, a "
    "term loan, a drawn revolving facility, commercial paper. For each give the row id, the column number holding its "
    "amount at {period} (not the earlier date, not a rate, not a year), and its kind. Header rows have fewer cells than "
    "data rows, so count a data row's own cells. If the table splits each date into Current, Long-Term and Total, use "
    "the Total column for {period}. A row whose amount at {period} is a dash was repaid: leave it out. Do NOT list totals, subtotals, "
    "discounts, issuance costs, premiums, hedge adjustments, current-portion lines, rows from fair-value tables, or the "
    "same instrument twice. A table may continue on the next page as another table: list the rows of every table. Also give the row and column stating TOTAL debt at {period} (prefer the "
    "row for total debt including the current portion, net of discounts), or null.\n"
    "Point only; never type a number.\n\nTABLES:\n{tables}")


def ask_model(tables: list, form: str, period_end: str, model: str = "qwen3:4b", host: str | None = None) -> str:
    content, _ = rd.call_model(PROMPT.format(form=form, period=period_end, tables=render(tables)), SCHEMA, model,
                               host, num_predict=3_072, num_ctx=16_384)
    return content


def _rows(tables: list) -> dict:
    return {f"{t.id}.r{i}": (t, r) for t in tables for i, r in enumerate(t.rows[:MAX_ROWS])}


def _dedupe(insts: list[dict]) -> list[dict]:
    """The same bond read from two tables (a debt table and a maturity table) is one bond."""
    out, seen = [], set()
    for i in insts:
        k = (i["kind"], i["currency"], i["coupon_pct"], i["maturity_year"], round(i["amount_usd"] or 0, -5)) \
            if i["coupon_pct"] is not None or i["maturity_year"] else None
        if k and k in seen:
            continue
        if k:
            seen.add(k)
        out.append(i)
    return out


def _unlabelled(r: list[str]) -> bool:
    """A subtotal row printed without a label: its first cell is an amount (P72; IBM: '$56,531 | $56,546')."""
    return bool(r) and not _is_year(r[0]) and cell_amount(r[0]) is not None


def _first(*cols):
    """The first column that is an answer: 0 is one (an unlabelled row's first cell, P72), None is not."""
    return next((c for c in cols if c is not None), None)


def _total(t, r, col, units) -> float | None:
    if col is None or col >= len(r) or col < (0 if _unlabelled(r) else 1):
        return None
    a = cell_amount(r[col])
    return a * units if a else None


def code_column(table, row: list[str], period_end: str) -> int | None:
    """The period-end amount's cell in a data row, when the header settles it (code, not the model): a header row
    one cell shorter than the row that names Total columns (Micron: Current | Long-Term | Total per date) gives the
    Total column of the period-end date; otherwise header dates give the position among the row's last amounts.
    None when the header says neither."""
    cells = sorted(set(amount_cells(row) + [k for k, c in enumerate(row) if k > 0 and c.strip().startswith("(")]
                       + ([0] if _unlabelled(row) else [])))
    pc = period_columns(table, period_end)
    for h in table.rows[:5]:
        tot = [k + 1 for k, c in enumerate(h) if c.strip().lower() == "total"]
        if len(h) == len(row) - 1 and tot:
            return tot[pc[0] if pc and pc[0] < len(tot) else 0]
    # a header with one cell per data cell (P61; Salesforce: Instrument | Maturity Date | Principal Outstanding as of
    # January 31, 2025 | Interest Terms | Contractual Interest Rate): the one column dated the period end is the
    # amount; columns headed as a rate never are
    for h in table.rows[:4]:
        if len(h) != len(row) or h is row:
            continue
        dated = [k for k, c in enumerate(h) if k > 0 and _dated(c, period_end)]
        if len(dated) == 1 and dated[0] in cells:
            return dated[0]
        rates = {k for k, c in enumerate(h) if k > 0 and RATE_HEAD.search(c)}
        if rates:
            cells = [k for k in cells if k not in rates]
    if pc and len(cells) >= pc[1]:
        return cells[len(cells) - pc[1] + pc[0]]
    # P63 (Week 7): a header with no label cell that starts its columns with "Principal" (Snowflake: Principal |
    # Unamortized Debt Issuance Costs | Net Carrying Value | Fair Value) — the principal is that amount cell
    if not pc:
        for h in table.rows[:3]:
            if h is row or len(h) >= len(row):
                continue
            k = next((k for k, c in enumerate(h) if PRINCIPAL_HEAD.match(c)), None)
            if k is not None and k < len(cells):
                return cells[k]
    return None


def balance_sheet_total(doc, period_end: str) -> tuple[float, list[dict]] | None:
    """P64 (Week 7): total debt from the balance sheet — the table with both total assets and total liabilities —
    as the sum of its debt lines (short-term, current portion, long-term, convertible notes), each read from the
    period-end column by code. Leases, interest and totals are not debt lines. Returns (total, the rows cited)."""
    for t in doc.tables:
        labels = [r[0].lower() for r in t.rows if r]
        if not (any("total liabilities" in x for x in labels)
                and any("total assets" in x or "total current assets" in x for x in labels)):
            continue
        units = table_units(t, doc)
        found = []
        for i, r in enumerate(t.rows):
            if len(r) < 2 or not BS_DEBT.search(r[0]):
                continue
            if BS_OFF.search(re.sub(r"long-term debt", "", r[0], flags=re.I)):
                continue
            cells = amount_cells(r)
            if not cells:
                continue
            col = code_column(t, r, period_end) or cells[0]
            v = cell_amount(r[col]) if col < len(r) else None
            if v:
                found.append({"row": f"{t.id}.r{i}", "cell": col, "label": r[0][:80], "amount_usd": v * units})
        return (sum(f["amount_usd"] for f in found), found) if found else None
    return None


def balance_sheet_cash(doc, period_end: str) -> dict | None:
    """Week 7, for the signals (debt due vs cash): cash and cash equivalents at the period end, from the balance
    sheet's own row, read by code. None when no such row is found."""
    for t in doc.tables:
        labels = [r[0].lower() for r in t.rows if r]
        if not any("total assets" in x or "total current assets" in x for x in labels):
            continue
        for i, r in enumerate(t.rows):
            if r and re.match(r"\s*cash and cash equivalents\s*$", r[0], re.I) and amount_cells(r):
                col = code_column(t, r, period_end) or amount_cells(r)[0]
                v = cell_amount(r[col]) if col < len(r) else None
                if v:
                    return {"usd": v * table_units(t, doc), "row": f"{t.id}.r{i}", "cell": col}
        return None
    return None


def choose_total(read: dict | None, label: str | None, doc, period_end: str) -> tuple[dict, dict | None]:
    """Which total debt the opening ledger starts from. A row the reader found that is labelled total debt or
    principal is kept; otherwise the balance sheet's debt lines (P64); otherwise whatever row was read."""
    if read and label and TRUSTED_TOTAL.search(label):
        return read, None
    bs = balance_sheet_total(doc, period_end)
    if bs:
        return ({"total_debt": bs[0]}, {"basis": "balance sheet debt lines (P64)", "rows": bs[1]})
    return (read or {}), None


def check_total(totals: dict, insts: list[dict], source) -> tuple[dict, dict | None]:
    """P70 (Week 9): the chosen total checked against the bonds read. When it is under half of the bonds read with a
    coupon and a due year (Week 8: Goodyear's balance-sheet sum, $499 m, against $7.1 bn of bonds), it is not the
    company's total debt: the bonds' sum is used instead, and the record says so with both numbers. A total at or
    above that share stands (the bonds are a floor, not the whole debt). Returns (totals, totals_source)."""
    t = (totals or {}).get("total_debt")
    keyed = sum(i["amount_usd"] or 0.0 for i in insts
                if i["kind"] == "bond" and i.get("coupon_pct") is not None and i.get("maturity_year"))
    if t is None or not keyed or t >= P70_SHARE * keyed:
        return totals, source
    return ({**totals, "total_debt": keyed},
            {"basis": "bonds read (P70): the chosen total was under half of the bonds read with a coupon and a due "
                      "year", "replaced_total": t, "replaced_source": source})


P73_SHARE = 0.5          # P73 (Week 9): a quarterly report listing under half the annual report's bonds is not itemised


def prefer_itemised(latest: dict, annual: dict | None, quarter_end: str | None = None) -> dict:
    """P73 (Week 9): some companies list their bonds one by one only in the annual report (Oracle, Intel, Cipher
    Mining); their quarterly report gives a total and a few lines. When the latest report's reading holds under half
    the bonds of the last annual report before it, the opening ledger takes its bonds from the annual report (the
    engine's maturity sweep then drops those due before the quarter end, as B0 does) and keeps the latest report's
    loans and total — the most recent figure — or the annual report's total when the latest has none. Bonds issued
    between the two reports are not recovered here. The reading records both reports and the counts.

    When the total is the latest report's, an annual-report bond due by the latest report's year that the engine's
    sweep would remove at `quarter_end` is dropped here instead: the latest total already left it out (dev: Dell's
    and Oracle's 2024 notes were swept and subtracted a second time). A bond due late in that year and still owed at
    the latest report is then wrongly kept in the total — the due year alone cannot tell the two apart.

    A latest report that lists offerings is left as it is: its offerings hold the annual report's notes (dev: Meta
    2024-12-31 listed $18.5 bn twice before this rule; Om Mali checked Meta's 10-K, 2026-12-10)."""
    if not annual:
        return latest
    bonds = lambda r: [i for i in r.get("instruments") or [] if i.get("kind") == "bond"]  # noqa: E731
    lb, ab = bonds(latest), bonds(annual)
    if not ab or len(lb) >= P73_SHARE * len(ab):
        return latest
    if any(i.get("kind") == "offering" for i in latest.get("instruments") or []):
        # the latest report lists its debt by offering (Meta: August 2022, May 2023, August 2024 notes): it is
        # itemised already, and the annual report's single notes are the same debt — taking them would list it twice
        return latest
    use_latest_total = (latest.get("totals") or {}).get("total_debt") is not None
    others = [i for i in latest.get("instruments") or [] if i.get("kind") != "bond"]
    dropped = []
    if use_latest_total and quarter_end and latest.get("period"):
        ly, qy = int(latest["period"][:4]), int(quarter_end[:4])
        dropped = [i for i in ab if i.get("maturity_year") and i["maturity_year"] <= ly and i["maturity_year"] < qy]
        ab = [i for i in ab if i not in dropped]
    return latest | {
        "instruments": [i | {"from_report": annual.get("adsh")} for i in ab] + others,
        "totals": latest.get("totals") if use_latest_total else (annual.get("totals") or {}),
        "error": None,
        "bonds_from": {"adsh": annual.get("adsh"), "form": annual.get("form"), "period": annual.get("period"),
                       "latest_bonds": len(lb), "annual_bonds": len(ab), "latest_error": latest.get("error"),
                       "total_from": "latest report" if use_latest_total else "annual report",
                       "dropped_due_by_latest": len(dropped),
                       "why": "P73: the latest report lists under half the annual report's bonds"}}


def read_rules(doc, period_end: str) -> dict:
    """The comparison: no model. Best table; rows with a coupon or a maturity; the period-end date column if the
    header names dates, else the first amount cell; total debt from the first row labelled 'total debt'."""
    cands = candidate_tables(doc, 1)
    if not cands:
        tot, basis = choose_total(None, None, doc, period_end)
        return {"instruments": [], "totals": tot, "tables": [], "error": "no debt table",
                "cash": balance_sheet_cash(doc, period_end)} | ({"totals_source": basis} if basis else {})
    t = cands[0]
    units = table_units(t, doc)
    insts, totals = [], []
    for i, r in enumerate(t.rows[:MAX_ROWS]):
        cells = amount_cells(r) + [k for k, c in enumerate(r) if k > 0 and c.strip().startswith("(")]
        cells = sorted(set(cells))
        if not cells:
            continue
        col = code_column(t, r, period_end) or cells[0]
        if TOTAL_ROW.search(r[0]):
            v = _total(t, r, col, units)
            if v:
                totals.append((bool(re.search(r"\bnet\b|carrying", r[0], re.I)), r[0], v))
            continue
        if instrument_row(r) and (V.RATE.search(r[0]) or P.DUE_YEAR.search(r[0]) or P.YEAR.search(r[0])
                                  or any(_is_year(c) for c in r[1:col])):
            p = parse_row(r, col, units, period_end, table=t)
            if p:
                p["kind"] = _kind(p, None)
                p["source"] = {"table": t.id, "row": f"{t.id}.r{i}", "cell": col}
                insts.append(p)
    # total debt: a row labelled net or carrying first (the key's total is the balance sheet's), else the first
    pick = next(((lab, v) for net, lab, v in totals if net), None) or ((totals[0][1], totals[0][2]) if totals else None)
    tot, basis = choose_total({"total_debt": pick[1]} if pick else None, pick[0] if pick else None, doc, period_end)
    insts = _dedupe(insts)
    tot, basis = check_total(tot, insts, basis)
    out = {"instruments": insts, "totals": tot, "tables": [t.id], "model_judgment": False,
           "cash": balance_sheet_cash(doc, period_end)}
    if basis:
        out["totals_source"] = basis
    return out


def keyed_rows(table, period_end: str, units: float) -> list[dict]:
    """Rows a table states as one bond beyond doubt — a coupon and a year in the label, and an amount."""
    out = []
    for i, r in enumerate(table.rows[:MAX_ROWS]):
        if not (instrument_row(r) and V.RATE.search(r[0]) and (P.DUE_YEAR.search(r[0]) or P.YEAR.search(r[0]))):
            continue
        cells = amount_cells(r)
        p = parse_row(r, code_column(table, r, period_end) or cells[0], units, period_end, table=table)
        if p and p["coupon_pct"] is not None and p["maturity_year"]:
            p["kind"] = _kind(p, None)
            p["source"] = {"table": table.id, "row": f"{table.id}.r{i}", "cell": code_column(table, r, period_end)
                           or cells[0], "added_by": "code: a debt table the model skipped (P62)"}
            p["model_judgment"] = False
            out.append(p)
    return out


def read_opening(doc, form: str, period_end: str, model: str = "qwen3:4b", host: str | None = None,
                 ask=ask_model) -> dict:
    """The opening ledger from one report's main document (agent start). Falls back to `read_rules` when no table
    qualifies or the model's answer does not parse; the result says which."""
    t0 = time.time()
    tables = candidate_tables(doc)
    if not tables:
        return read_rules(doc, period_end) | {"seconds": 0.0, "error": "no debt table"}
    raw = None
    try:
        raw = ask(tables, form, period_end, model, host)
        ans = json.loads(raw)
    except (json.JSONDecodeError, OSError) as ex:
        return read_rules(doc, period_end) | {"seconds": round(time.time() - t0, 2), "error": f"model: {ex!s:.80}",
                                              "fallback": "rules"}
    rows = _rows(tables)
    insts, refused = [], []
    for a in ans.get("instruments", []):
        hit = rows.get(a.get("row"))
        if hit is None:
            refused.append({"row": a.get("row"), "why": "no such row"})
            continue
        t, r = hit
        col = code_column(t, r, period_end) or a.get("amount_column")     # the header settles it when it can
        p = parse_row(r, col, table_units(t, doc), period_end, table=t)
        if p is None:
            refused.append({"row": a.get("row"), "why": "no amount in that column (or zero)"})
            continue
        p["kind"] = _kind(p, a.get("kind"))
        p["said_kind"] = a.get("kind")
        p["source"] = {"table": t.id, "row": a["row"], "cell": col, "model_column": a.get("amount_column")}
        p["model_judgment"] = True
        insts.append(p)
    # P62 (Week 7): a debt table continued on the next page is a second table, and the model does not always list
    # its rows (Broadcom: 23 of about 40 notes on one run, all of them on another). A candidate table the model named
    # no row from, holding at least three rows that state a coupon and a year, is read by code; a bond already read
    # (same currency, coupon and year) is not read twice.
    named = {i["source"]["table"] for i in insts}
    have = {(i["currency"], i["coupon_pct"], i["maturity_year"]) for i in insts}
    added = []
    if named:
        for t in tables:
            if t.id in named:
                continue
            extra = [p for p in keyed_rows(t, period_end, table_units(t, doc))
                     if (p["currency"], p["coupon_pct"], p["maturity_year"]) not in have]
            if len(extra) >= 3:
                added += extra
                have |= {(p["currency"], p["coupon_pct"], p["maturity_year"]) for p in extra}
    insts += added
    read_total, label, totals_source = None, None, None
    td = ans.get("total_debt") or {}
    if td.get("row") in rows:
        t, r = rows[td["row"]]
        v = _total(t, r, _first(code_column(t, r, period_end), td.get("amount_column")), table_units(t, doc))
        if v:
            read_total, label = {"total_debt": v}, r[0]
            totals_source = {"row": td["row"], "cell": td.get("amount_column"), "label": r[0][:80]}
    totals, bs = choose_total(read_total, label, doc, period_end)
    insts = _dedupe(insts)
    totals, bs = check_total(totals, insts, bs or totals_source)
    out = {"instruments": insts, "totals": totals, "tables": [t.id for t in tables], "refused": refused,
           "added_by_code": len(added), "model_judgment": True, "seconds": round(time.time() - t0, 2),
           "cash": balance_sheet_cash(doc, period_end), "raw": (raw or "")[:40000]}
    if bs or totals_source:
        out["totals_source"] = bs or totals_source
    return out
