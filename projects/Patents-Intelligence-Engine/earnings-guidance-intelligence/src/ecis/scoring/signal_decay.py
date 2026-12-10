"""Signal decay profiling (stub).

Planned: label each signal's ``decay_profile`` (e.g. persistent / fading /
delayed) from its resolved 30/90/180-day outcomes, mirroring
``ecis.extraction.temporal_linking.link_trends``. Not implemented yet because
it needs resolved outcome horizons that don't exist until signals age.
"""

from __future__ import annotations

from typing import Any

NOT_AVAILABLE = "Signal decay profiling is not available yet (needs resolved 30/90/180-day outcomes)."


def link_decay(ticker: str | None = None) -> dict[str, Any]:
    return {"labelled": 0, "by_profile": {}, "available": False, "message": NOT_AVAILABLE}
