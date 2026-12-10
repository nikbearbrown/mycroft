"""SEC EDGAR earnings-release fetcher.

Scope (2026-11 rescope): ECIS reads **earnings releases**, not call transcripts.
For each ticker we take only Form 8-K filings that report **Item 2.02**
("Results of Operations and Financial Condition") and download:

  - Exhibit 99.1 (the earnings press release), and
  - any other EX-99.x exhibit whose description or file name marks it as
    CFO / financial commentary.

The 8-K cover document itself and unrelated exhibits are skipped. Every
downloaded file is recorded in ``agents.file_metadata`` with its canonical SEC
URL, form, items, exhibit type and accession number so each signal can link
back to the filing.

SEC fair-access rules: <= 10 requests/second and a User-Agent with a real
contact (``EDGAR_USER_AGENT``).
"""

from __future__ import annotations

import logging
import re
import time
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup

from ecis.config.settings import settings
from ecis.db.init_db import get_connection

logger = logging.getLogger(__name__)

SUBMISSIONS_URL = "https://data.sec.gov/submissions"
CONCEPT_URL = "https://data.sec.gov/api/xbrl/companyconcept"
_NAMING_CONCEPTS = ("dei/EntityCommonStockSharesOutstanding", "dei/EntityPublicFloat")
ARCHIVES_URL = "https://www.sec.gov/Archives/edgar/data"
TICKER_MAP_URL = "https://www.sec.gov/files/company_tickers.json"

EARNINGS_ITEM = "2.02"
DEFAULT_MAX_QUARTERS = 8

_COMMENTARY_RE = re.compile(r"\bcfo\b|commentary", re.IGNORECASE)


class RateLimiter:
    def __init__(self, max_per_second: int = 10):
        self._interval = 1.0 / max_per_second
        self._last_call = 0.0

    def wait(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_call
        if elapsed < self._interval:
            time.sleep(self._interval - elapsed)
        self._last_call = time.monotonic()


_limiter = RateLimiter(settings.edgar_requests_per_second)


def _session() -> requests.Session:
    if not settings.edgar_user_agent or "FILL_ME" in settings.edgar_user_agent:
        raise RuntimeError(
            "EDGAR_USER_AGENT is not set. SEC requires 'Name <email>' — set it in src/ecis/.env"
        )
    s = requests.Session()
    s.headers.update({
        "User-Agent": settings.edgar_user_agent,
        "Accept-Encoding": "gzip, deflate",
    })
    return s


def _get(session: requests.Session, url: str) -> requests.Response:
    _limiter.wait()
    resp = session.get(url, timeout=30)
    resp.raise_for_status()
    return resp


_TICKER_CIK_CACHE: dict[str, str] = {}


def _load_ticker_map(session: requests.Session | None = None) -> dict[str, str]:
    if _TICKER_CIK_CACHE:
        return _TICKER_CIK_CACHE
    session = session or _session()
    try:
        data = _get(session, TICKER_MAP_URL).json()
        for entry in data.values():
            ticker = entry.get("ticker", "").upper()
            cik = str(entry.get("cik_str", ""))
            if ticker and cik:
                _TICKER_CIK_CACHE[ticker] = cik.zfill(10)
    except requests.RequestException as exc:
        logger.error("Failed to load ticker→CIK map: %s", exc)
    return _TICKER_CIK_CACHE


def ticker_to_cik(ticker: str, session: requests.Session | None = None) -> str | None:
    return _load_ticker_map(session).get(ticker.upper())


def _quarter_key(day: str) -> str:
    """'2025-04-24' -> '2025-Q2'."""
    year, month = int(day[:4]), int(day[5:7])
    return f"{year}-Q{(month - 1) // 3 + 1}"


def select_earnings_filings(recent: dict[str, list], *, max_quarters: int) -> list[dict[str, Any]]:
    """Pick Item 2.02 8-Ks from a submissions ``filings.recent`` block.

    Keeps every Item 2.02 8-K whose report period falls in the ``max_quarters``
    most recent distinct calendar quarters (a company occasionally files two in
    one quarter, e.g. preliminary results). Amendments (8-K/A) are skipped.
    """
    forms = recent.get("form", [])
    out: list[dict[str, Any]] = []
    quarters: list[str] = []
    for i, form in enumerate(forms):
        if form != "8-K":
            continue
        items = (recent.get("items", [""] * len(forms))[i] or "")
        if EARNINGS_ITEM not in [x.strip() for x in items.split(",")]:
            continue
        filing_date = recent["filingDate"][i]
        report_date = (recent.get("reportDate") or [""] * len(forms))[i] or filing_date
        q = _quarter_key(report_date)
        if q not in quarters:
            if len(quarters) >= max_quarters:
                break  # submissions are newest-first
            quarters.append(q)
        out.append({
            "filing_date": filing_date,
            "report_date": report_date,
            "quarter": q,
            "accession": recent["accessionNumber"][i],
            "primary_doc": (recent.get("primaryDocument") or [""] * len(forms))[i],
            "items": items,
            "form": form,
        })
    return out


def get_earnings_filings(ticker: str, *, max_quarters: int = DEFAULT_MAX_QUARTERS,
                         session: requests.Session | None = None) -> list[dict[str, Any]]:
    session = session or _session()
    cik = ticker_to_cik(ticker, session)
    if not cik:
        logger.error("Could not resolve CIK for ticker %s", ticker)
        return []
    try:
        data = _get(session, f"{SUBMISSIONS_URL}/CIK{cik}.json").json()
    except requests.RequestException as exc:
        logger.error("Submissions API failed for %s: %s", ticker, exc)
        return []
    fye = data.get("fiscalYearEnd")
    if fye:
        _record_fiscal_calendar(ticker, cik, fye, data.get("name"), session)
    filings = select_earnings_filings(data.get("filings", {}).get("recent", {}), max_quarters=max_quarters)
    for f in filings:
        f["ticker"] = ticker.upper()
        f["cik"] = cik.lstrip("0")
    return filings


def fiscal_year_naming(annual_facts: list[dict[str, Any]], fye: str) -> str | None:
    """'start' or 'end' from annual-report XBRL facts (T2).

    Each 10-K fact carries ``fy`` — the company's own fiscal-year label for that report
    (DocumentFiscalYearFocus) — and ``filed``. The fiscal year the report covers ended on
    the last year-end (month from ``fye``) before the filing date. If the label equals that
    end date's year the company names fiscal years after the year they end; one less, after
    the year they start. Conventions change (TJX relabelled its years in 2022), so only the
    three most recent annual reports vote; None if there is no usable fact.
    """
    from datetime import date

    from ecis.extraction.periods import fye_month_from_mmdd

    month = fye_month_from_mmdd(fye)
    if month is None:
        return None
    if month == 12:
        return "end"
    votes = {"start": 0, "end": 0}
    by_accn: dict[str, dict[str, Any]] = {}
    for f in annual_facts:
        if f.get("form") in ("10-K", "10-K/A") and f.get("fp") == "FY" and f.get("fy") and f.get("filed"):
            by_accn.setdefault(f.get("accn") or f["filed"], f)
    for f in sorted(by_accn.values(), key=lambda f: f["filed"], reverse=True)[:3]:
        filed = date.fromisoformat(f["filed"][:10])
        end_year = filed.year if filed.month > month else filed.year - 1
        if f["fy"] == end_year:
            votes["end"] += 1
        elif f["fy"] == end_year - 1:
            votes["start"] += 1
    if not any(votes.values()):
        return None
    return max(votes, key=votes.get)


def fetch_fiscal_year_naming(cik: str, fye: str, session: requests.Session) -> str | None:
    if fye_month_is_december(fye):
        return "end"
    for concept in _NAMING_CONCEPTS:
        try:
            data = _get(session, f"{CONCEPT_URL}/CIK{str(cik).zfill(10)}/{concept}.json").json()
        except requests.RequestException:
            continue
        facts = [f for unit in data.get("units", {}).values() for f in unit]
        naming = fiscal_year_naming(facts, fye)
        if naming:
            return naming
    return None


def fye_month_is_december(fye: str) -> bool:
    from ecis.extraction.periods import fye_month_from_mmdd

    return fye_month_from_mmdd(fye) == 12


def _record_fiscal_calendar(ticker: str, cik: str, fye: str, name: str | None, session: requests.Session) -> str | None:
    try:
        from ecis.db.ticker_registry import upsert_ticker

        naming = fetch_fiscal_year_naming(cik, fye, session)
        if naming is None:
            logger.warning("No fiscal-year naming found for %s; assuming the year it ends", ticker)
        code = f"FYE:{fye};NAME:{naming or 'end'}"
        upsert_ticker(ticker, company_name=name or None, fiscal_calendar=code)
        return code
    except Exception as exc:
        logger.warning("Could not record fiscal calendar for %s: %s", ticker, exc)
        return None


def refresh_fiscal_calendars(tickers: list[str]) -> dict[str, str | None]:
    """Re-derive year-end and naming for known tickers (no filings downloaded)."""
    session = _session()
    out = {}
    for t in tickers:
        cik = ticker_to_cik(t, session)
        if not cik:
            out[t] = None
            continue
        data = _get(session, f"{SUBMISSIONS_URL}/CIK{cik}.json").json()
        fye = data.get("fiscalYearEnd")
        out[t] = _record_fiscal_calendar(t, cik, fye, data.get("name"), session) if fye else None
    return out


def _filing_base_url(cik: str, accession: str) -> str:
    return f"{ARCHIVES_URL}/{cik}/{accession.replace('-', '')}"


def parse_exhibit_index(index_html: str) -> list[dict[str, str]]:
    """Parse an EDGAR ``*-index.htm`` page into rows of {type, description, document}."""
    soup = BeautifulSoup(index_html, "html.parser")
    rows: list[dict[str, str]] = []
    for table in soup.find_all("table", class_="tableFile"):
        for tr in table.find_all("tr"):
            cells = tr.find_all("td")
            if len(cells) < 4:
                continue
            link = cells[2].find("a", href=True)
            if not link:
                continue
            href = link["href"]
            if "ix?doc=" in href:
                href = href.split("ix?doc=", 1)[1]
            rows.append({
                "description": cells[1].get_text(" ", strip=True),
                "document": href.rsplit("/", 1)[-1],
                "type": cells[3].get_text(" ", strip=True).upper(),
            })
    return rows


def pick_earnings_exhibits(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """EX-99.1 plus any EX-99.x that is CFO / financial commentary."""
    picked = []
    for row in rows:
        etype = row["type"]
        if not etype.startswith("EX-99"):
            continue
        if not row["document"].lower().endswith((".htm", ".html", ".txt")):
            continue
        is_release = etype in ("EX-99.1", "EX-99.01", "EX-99")
        is_commentary = bool(_COMMENTARY_RE.search(row["description"]) or _COMMENTARY_RE.search(row["document"]))
        if is_release or is_commentary:
            picked.append(row)
    return picked


def _download_earnings_exhibits(filing: dict[str, Any], session: requests.Session) -> list[Path]:
    ticker = filing["ticker"]
    base_url = _filing_base_url(filing["cik"], filing["accession"])
    index_url = f"{base_url}/{filing['accession']}-index.htm"
    try:
        rows = parse_exhibit_index(_get(session, index_url).text)
    except requests.RequestException as exc:
        logger.error("Filing index failed for %s %s: %s", ticker, filing["accession"], exc)
        return []

    exhibits = pick_earnings_exhibits(rows)
    if not exhibits:
        logger.warning("No EX-99.1 / commentary exhibit in %s (%s)", filing["accession"], ticker)
        return []

    out_dir = settings.raw_edgar_dir / ticker
    out_dir.mkdir(parents=True, exist_ok=True)
    downloaded: list[Path] = []
    for ex in exhibits:
        url = f"{base_url}/{ex['document']}"
        path = out_dir / f"{filing['filing_date']}_{ex['document']}"
        if not path.exists():
            try:
                path.write_text(_get(session, url).text, encoding="utf-8")
                logger.info("Downloaded %s %s → %s", ex["type"], url, path)
            except requests.RequestException as exc:
                logger.error("Exhibit download failed %s: %s", url, exc)
                continue
        _record_metadata(
            ticker,
            filing["filing_date"],
            str(path),
            "edgar",
            period_of_report=filing.get("report_date"),
            source_url=url,
            form_type=filing.get("form"),
            items=filing.get("items"),
            exhibit_type=ex["type"],
            accession_number=filing["accession"],
        )
        downloaded.append(path)
    return downloaded


def _record_metadata(
    ticker: str,
    filing_date: str,
    file_path: str,
    source: str,
    period_of_report: str | None = None,
    *,
    source_url: str | None = None,
    form_type: str | None = None,
    items: str | None = None,
    exhibit_type: str | None = None,
    accession_number: str | None = None,
) -> None:
    try:
        conn = get_connection("agents")
        conn.execute(
            """INSERT INTO file_metadata (ticker, filing_date, source, file_path, period_of_report,
                                          source_url, form_type, items, exhibit_type, accession_number)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(file_path) DO UPDATE SET
                 period_of_report = COALESCE(excluded.period_of_report, file_metadata.period_of_report),
                 source_url       = COALESCE(excluded.source_url, file_metadata.source_url),
                 form_type        = COALESCE(excluded.form_type, file_metadata.form_type),
                 items            = COALESCE(excluded.items, file_metadata.items),
                 exhibit_type     = COALESCE(excluded.exhibit_type, file_metadata.exhibit_type),
                 accession_number = COALESCE(excluded.accession_number, file_metadata.accession_number)""",
            (ticker, filing_date, source, file_path, period_of_report,
             source_url, form_type, items, exhibit_type, accession_number),
        )
        conn.commit()
        conn.close()
    except Exception as exc:
        logger.warning("Metadata recording failed for %s: %s", file_path, exc)


def source_url_for(file_path: str) -> str | None:
    """Canonical SEC URL for a downloaded raw file, if known."""
    conn = get_connection("agents")
    try:
        row = conn.execute("SELECT source_url FROM file_metadata WHERE file_path = ?", (str(file_path),)).fetchone()
        return row["source_url"] if row else None
    finally:
        conn.close()


def fetch_transcripts(tickers: list[str], *, max_quarters: int = DEFAULT_MAX_QUARTERS) -> list[Path]:
    """Download earnings-release exhibits for the ``max_quarters`` most recent quarters.

    (Name kept for CLI compatibility; these are earnings releases, not transcripts.)
    """
    settings.ensure_dirs()
    session = _session()
    downloaded: list[Path] = []
    for ticker in tickers:
        filings = get_earnings_filings(ticker, max_quarters=max_quarters, session=session)
        logger.info("%s: %d Item 2.02 8-K filings in last %d quarters", ticker, len(filings), max_quarters)
        for filing in filings:
            downloaded.extend(_download_earnings_exhibits(filing, session))
    unique = list(dict.fromkeys(downloaded))
    logger.info("EDGAR total: %d earnings exhibits", len(unique))
    return unique
