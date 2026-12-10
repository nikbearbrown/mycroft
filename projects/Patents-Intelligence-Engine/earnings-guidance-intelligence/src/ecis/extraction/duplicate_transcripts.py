"""Detect the same document arriving under two file paths.

EDGAR often serves one press release twice: e.g. as the 8-K exhibit and again
in an amended 8-K/A, or the same Exhibit 99.1 under two file names. Running
extraction on both would double-count signals in the Scorecard.

``check_and_register`` hashes the *normalised* text (so whitespace and HTML
differences don't matter) and records it in ``agents.transcript_hashes``
(UNIQUE on ticker + hash). Re-processing the *same* path is never a duplicate,
so ``--force-extract`` and multi-model runs (``--model both``) still work.
"""

from __future__ import annotations

import hashlib
import logging
import re

from ecis.db.init_db import get_connection

logger = logging.getLogger(__name__)

_WS = re.compile(r"\s+")


def transcript_hash(normalised_text: str) -> str:
    canonical = _WS.sub(" ", (normalised_text or "").strip().lower())
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def check_and_register(ticker: str, normalised_text: str, file_path: str) -> tuple[str, str | None]:
    """Register a document hash.

    Returns ``(hash, original_path)``. ``original_path`` is the first file seen
    with identical content for this ticker, or ``None`` if this file is new or
    is that same first file. Empty text is never treated as a duplicate.
    """
    digest = transcript_hash(normalised_text)
    if not (normalised_text or "").strip():
        return digest, None

    ticker = (ticker or "UNKNOWN").upper()
    conn = get_connection("agents")
    try:
        row = conn.execute(
            "SELECT file_path FROM transcript_hashes WHERE ticker = ? AND transcript_hash = ?",
            (ticker, digest),
        ).fetchone()
        if row is None:
            conn.execute(
                "INSERT OR IGNORE INTO transcript_hashes (ticker, transcript_hash, file_path) VALUES (?, ?, ?)",
                (ticker, digest, str(file_path)),
            )
            conn.commit()
            return digest, None
        original = str(row["file_path"])
        if original == str(file_path):
            return digest, None
        logger.info("Duplicate document for %s: %s == %s", ticker, file_path, original)
        return digest, original
    finally:
        conn.close()
