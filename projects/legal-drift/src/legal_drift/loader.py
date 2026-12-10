"""Read documents from disk into normalized text."""

from __future__ import annotations

import re
from pathlib import Path

SUPPORTED_SUFFIXES = {".txt", ".md", ".markdown", ".text"}


class DocumentError(Exception):
    """A document could not be read or is unusable."""


def load_document(path: str | Path) -> str:
    p = Path(path)
    if not p.is_file():
        raise DocumentError(f"File not found: {p}")
    if p.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise DocumentError(
            f"Unsupported file type '{p.suffix}' for {p.name}. "
            f"Supported: {', '.join(sorted(SUPPORTED_SUFFIXES))}."
        )
    try:
        raw = p.read_text(encoding="utf-8-sig")  # strips a BOM if present
    except UnicodeDecodeError as e:
        raise DocumentError(f"{p.name} is not valid UTF-8 text") from e
    text = normalize(raw)
    if not text.strip():
        raise DocumentError(f"{p.name} is empty")
    return text


def normalize(text: str) -> str:
    """Unify line endings and spacing so cosmetic differences don't register as changes."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace(" ", " ")  # non-breaking spaces
    text = re.sub(r"[“”]", '"', text)
    text = re.sub(r"[‘’]", "'", text)
    lines = [line.rstrip() for line in text.split("\n")]
    text = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
