"""Clean raw EDGAR HTML and FMP JSON files into plain text."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString

from ecis.config.settings import settings
from ecis.preprocessing.boilerplate import strip_boilerplate

logger = logging.getLogger(__name__)


_BLOCK_TAGS = ["p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "center", "pre"]
_PROSE_CELL_CHARS = 200
_PREFIX_SYMBOLS = {"$", "(", "($", "€", "£", "¥"}
_SUFFIX_SYMBOLS = {"%", ")", "%)", "x", "bps", "pts"}
_DIGIT = re.compile(r"\d")
_NUM = r"[(\$€£¥]*\s*-?\d[\d,]*(?:\.\d+)?\s*(?:%|x|bps|[BMK]\b|bn|billion|million)?\)?"
_VALUE = re.compile(rf"^{_NUM}(?:\s*[–—-]\s*{_NUM})?$", re.IGNORECASE)
_DASH_ONLY = re.compile(r"^[–—-]+$")


def _merge_symbol_cells(cells: list[str]) -> list[str]:
    """Glue '$' / '%' / ')' cells and range dashes onto their neighbours.

    EDGAR financial tables put '$', the number and '%' or ')' in separate
    cells, and ranges as '4.1' '—' '4.3'.
    """
    out: list[str] = []
    pending_prefix = ""
    i = 0
    while i < len(cells):
        cell = cells[i]
        if cell in _PREFIX_SYMBOLS:
            pending_prefix += cell
        elif cell.lower() in _SUFFIX_SYMBOLS and out:
            out[-1] += cell
        elif _DASH_ONLY.match(cell) and out and i + 1 < len(cells):
            nxt = cells[i + 1]
            if nxt in _PREFIX_SYMBOLS and i + 2 < len(cells):
                nxt = nxt + cells[i + 2]
                i += 1
            out[-1] = f"{out[-1]}–{nxt}"
            i += 1
        else:
            out.append(pending_prefix + cell)
            pending_prefix = ""
        i += 1
    return out


_FIGURE = re.compile(
    r"\$\s?\(?\d|\d\s?%|\b\d+\.\d+\b|\b\d{1,3}(?:,\d{3})+\b|^\(?\d[\d,]*(?:\.\d+)?\)?$|\bN/A\b",
    re.IGNORECASE,
)
_UNIT_NOTE = re.compile(r"(?i)^\(?\$?\s*in\s+(?:thousands|millions|billions)")


def _is_value_cell(text: str) -> bool:
    return bool(_FIGURE.search(text))


def _row_cells(tr) -> list[tuple[str, int, int]]:
    """[(text, start_col, end_col)] for a row, expanding colspan."""
    out, col = [], 0
    for c in tr.find_all(["td", "th"], recursive=False) or tr.find_all(["td", "th"]):
        try:
            span = max(1, int(c.get("colspan") or 1))
        except ValueError:
            span = 1
        text = re.sub(r"\s+", " ", c.get_text(" ", strip=True)).strip()
        out.append((text, col, col + span))
        col += span
    return out


def _merge_value_cells(cells: list[tuple[str, int, int]]) -> list[tuple[str, int, int]]:
    """Glue '$' / '%' / ')' cells and range dashes onto the adjacent number cell, keeping its columns."""
    cells = [c for c in cells if c[0]]
    out: list[tuple[str, int, int]] = []
    pending: tuple[str, int] | None = None
    i = 0
    while i < len(cells):
        text, a, b = cells[i]
        if text in _PREFIX_SYMBOLS:
            pending = (text, a) if pending is None else (pending[0] + text, pending[1])
        elif text.lower() in _SUFFIX_SYMBOLS and out:
            t0, a0, _ = out[-1]
            out[-1] = (t0 + text, a0, b)
        elif _DASH_ONLY.match(text) and out and i + 1 < len(cells):
            nxt, _, nb = cells[i + 1]
            j = i + 1
            if nxt in _PREFIX_SYMBOLS and i + 2 < len(cells):
                nxt, nb = nxt + cells[i + 2][0], cells[i + 2][2]
                j = i + 2
            t0, a0, _ = out[-1]
            out[-1] = (f"{t0}–{nxt}", a0, nb)
            i = j
        else:
            if pending:
                text, a = pending[0] + text, pending[1]
                pending = None
            out.append((text, a, b))
        i += 1
    return out


def table_to_lines(table) -> list[str]:
    """Render an HTML table as text lines (D26).

    Columns are laid out on a grid that honours ``colspan``. Header rows (rows
    before the first data row that contain no figures) are stacked into a full
    header path per column. With headers, every value becomes its own line
    carrying its row label and column header path:

        "Operating margin | Full Year FY27 Guidance | GAAP: 20.1%"

    Without headers, a data row becomes "Label: v1 | v2". Rows with a single long
    text cell (notes, titles) are emitted as plain lines.
    """
    lines: list[str] = []
    header_rows: list[list[tuple[str, int, int]]] = []
    label_unit = ""
    seen_data = False
    for tr in table.find_all("tr"):
        raw = _row_cells(tr)
        nonempty = [c for c in raw if c[0]]
        if not nonempty:
            continue
        if any(len(t) > _PROSE_CELL_CHARS for t, _, _ in nonempty):
            lines.extend(["", *[t for t, _, _ in nonempty], ""])
            continue
        values = [c for c in nonempty if _is_value_cell(c[0])]
        if not values:
            if len(nonempty) == 1 and not seen_data and nonempty[0][1] == 0 and _UNIT_NOTE.match(nonempty[0][0]):
                label_unit = nonempty[0][0]
                continue
            if len(nonempty) == 1 and (nonempty[0][1] == 0 or seen_data):
                lines.append(nonempty[0][0])          # title or note row
                if seen_data:
                    header_rows = []                  # a note/sub-title ends the previous header block
                    seen_data = False
                continue
            if seen_data:                             # a new header block inside the same table
                header_rows, seen_data = [], False
            header_rows.append(nonempty)
            first = nonempty[0]
            if first[1] == 0 and _UNIT_NOTE.match(first[0]):
                label_unit = first[0]
            lines.append(" | ".join(t for t, _, _ in nonempty))
            continue

        seen_data = True
        merged = _merge_value_cells(raw)
        first_value_col = min(a for t, a, b in merged if _is_value_cell(t)) if any(_is_value_cell(t) for t, _, _ in merged) else 0
        label_parts = [t for t, a, b in merged if a < first_value_col and not _is_value_cell(t)]
        label = " ".join(label_parts).strip()
        value_cells = [(t, a, b) for t, a, b in merged if a >= first_value_col]
        if not header_rows:
            vals = [t for t, _, _ in value_cells]
            lines.append(f"{label}: " + " | ".join(vals) if label else " | ".join(vals))
            continue
        last_hdr = [h for h in header_rows[-1] if h[1] > 0]
        ambiguous = any(sum(1 for ht, ha, hb in last_hdr if ha < b and a < hb) != 1 for _, a, b in value_cells)
        positional = ambiguous and len(last_hdr) == len(value_cells)  # tables without colspan
        for k, (text, a, b) in enumerate(value_cells):
            if re.fullmatch(r"(?i)n/?a", text):
                continue
            path = []
            if positional:
                path.append(last_hdr[k][0])
            else:
                for hr in header_rows:
                    for ht, ha, hb in hr:
                        if ha < b and a < hb and ha > 0 and ht not in path:
                            path.append(ht)
            if label_unit and label_unit not in path:
                path.append(label_unit)
            prefix = " | ".join(x for x in (label, *path) if x)
            lines.append(f"{prefix}: {text}" if prefix else text)
    return lines


_SEC_HEADER_LINE = re.compile(
    r"(?i)^(?:EX-\d+(?:\.\d+)?|exhibit\s+\d+(?:\.\d+)?|\d{1,3}|[\w.-]+\.(?:htm|html|txt)|document)$"
)


def strip_sec_header(text: str) -> str:
    """Drop the EDGAR document header at the top of an exhibit (D12).

    EDGAR exhibit files begin with lines such as ``EX-99.2`` / ``3`` /
    ``q2fy27cfocommentary.htm`` / ``EX-99.2`` (type, sequence, file name,
    description) before the real content.
    """
    lines = text.split("\n")
    i = 0
    while i < len(lines) and (not lines[i].strip() or _SEC_HEADER_LINE.match(lines[i].strip())):
        i += 1
    return "\n".join(lines[i:])


def clean_edgar_html(html_text: str) -> str:
    soup = BeautifulSoup(html_text, "html.parser")

    for tag in soup.find_all(["script", "style", "meta", "link", "head"]):
        tag.decompose()
    for tag in soup.find_all(style=re.compile(r"display\s*:\s*none", re.IGNORECASE)):
        tag.decompose()  # hidden inline-XBRL header blocks

    # Innermost tables first so nested layout tables collapse cleanly.
    for table in reversed(soup.find_all("table")):
        lines = table_to_lines(table)
        table.replace_with(NavigableString("\n\n" + "\n".join(lines) + "\n\n"))

    for br in soup.find_all("br"):
        br.replace_with(NavigableString("\n"))
    for tag in soup.find_all(_BLOCK_TAGS):
        tag.insert_after(NavigableString("\n\n"))

    # Inline tags (<span>, <font>, <b>) must not break a sentence across lines.
    text = soup.get_text(separator="")
    text = text.replace("\xa0", " ")
    text = _normalise_whitespace(text)
    text = strip_sec_header(text)
    text = strip_boilerplate(text)
    text = _normalise_whitespace(text)
    return text.strip()


def clean_fmp_json(json_text: str) -> str:
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError:
        logger.error("Invalid JSON in FMP file")
        return ""

    if isinstance(data, list):
        parts = []
        for item in data:
            content = item.get("content", "")
            if content:
                parts.append(content)
        text = "\n\n".join(parts)
    elif isinstance(data, dict):
        text = data.get("content", "") or data.get("transcript", "")
    text = _normalise_whitespace(text)
    return strip_boilerplate(text).strip()


def _normalise_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    lines = [line.strip() for line in text.split("\n")]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text)


def clean_file(raw_path: Path) -> str:
    content = raw_path.read_text(encoding="utf-8", errors="replace")
    if raw_path.suffix in (".html", ".htm"):
        return clean_edgar_html(content)
    elif raw_path.suffix == ".json":
        return clean_fmp_json(content)
    else:
        logger.warning("Unknown file type: %s", raw_path.suffix)
        return _normalise_whitespace(content)


def clean_all(ticker: str) -> list[Path]:
    settings.ensure_dirs()
    output_paths: list[Path] = []

    for source_dir in (settings.raw_edgar_dir / ticker, settings.raw_fmp_dir / ticker):
        if not source_dir.exists():
            continue
        for raw_path in sorted(source_dir.iterdir()):
            if raw_path.is_dir():
                continue

            cleaned_text = clean_file(raw_path)
            if not cleaned_text:
                logger.warning("Empty output for %s", raw_path)
                continue

            out_dir = settings.cleaned_dir / ticker
            out_dir.mkdir(parents=True, exist_ok=True)
            out_path = out_dir / f"{raw_path.stem}.txt"
            out_path.write_text(cleaned_text, encoding="utf-8")
            output_paths.append(out_path)
            logger.info("Cleaned %s → %s", raw_path, out_path)

    return output_paths
