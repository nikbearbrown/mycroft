"""Source-aware feature gating.

ECIS reads two document kinds:
  - ``edgar``: 8-K earnings releases (Exhibit 99.1 / CFO commentary) — scripted
    prose and tables; no speakers, no Q&A.
  - ``fmp``:   call transcripts — speaker turns and a Q&A session.

Features that only make sense for spoken calls are gated by
``TRANSCRIPT_FEATURES`` (``auto`` | ``on`` | ``off``, default ``auto``).
``auto`` disables them for confirmed ``edgar`` documents (files under
``raw/edgar/`` or with a matching raw EDGAR file), so earnings releases never
feed speaker/Q&A heuristics into signals or metrics; transcripts and
unclassified text keep them.
"""

from __future__ import annotations

import re
from pathlib import Path

from ecis.config.settings import settings

# Everything switched off for earnings releases (documented in docs/extraction.md).
TRANSCRIPT_ONLY_FEATURES: tuple[str, ...] = (
    "speaker_markers",      # preprocessing/normaliser.py  [SPEAKER: …] tagging
    "qa_section",           # preprocessing/normaliser.py  prepared-remarks vs Q&A split
    "speaker_roles",        # extraction/speaker_roles.py  CFO/CEO/analyst role + weight in triangulator
    "qa_pairs",             # guidance_models/qa_parser.py
    "dodge",                # guidance_models/dodge.py
    "question_types",       # guidance_models/question_types.py (via dodge)
    "analysts",             # timeseries/analysts.py
    "sarcasm",              # depth/sarcasm.py
    "call_quality",         # depth/call_quality.py
    "discourse",            # depth/discourse.py
    "speech_acts",          # depth/speech_acts.py
)

_FMP_STEM = re.compile(r"^\d{4}_Q[1-4]$")


def source_from_path(path: str | Path | None, ticker: str | None = None) -> str:
    """Classify a raw / cleaned / normalised / chunk file as ``edgar`` or ``fmp``."""
    if not path:
        return "unknown"
    p = Path(str(path))
    parts = {part.lower() for part in p.parts}
    if "fmp" in parts:
        return "fmp"
    if "edgar" in parts:
        return "edgar"
    stem = p.stem.removesuffix("_chunks")
    if ticker:
        if (settings.raw_fmp_dir / ticker.upper() / f"{stem}.json").exists():
            return "fmp"
        edgar_dir = settings.raw_edgar_dir / ticker.upper()
        if edgar_dir.exists() and any(edgar_dir.glob(f"{stem}.*")):
            return "edgar"
    if _FMP_STEM.match(stem) or p.suffix.lower() == ".json":
        return "fmp"
    return "unknown"


def transcript_features_enabled(source: str | None) -> bool:
    mode = (settings.transcript_features or "auto").strip().lower()
    if mode in ("on", "true", "1", "yes"):
        return True
    if mode in ("off", "false", "0", "no"):
        return False
    return source != "edgar"  # auto: off only for confirmed 8-K earnings releases


def enabled_sources() -> tuple[str, ...]:
    return tuple(s for s in ("edgar", "fmp", "unknown") if transcript_features_enabled(s))
