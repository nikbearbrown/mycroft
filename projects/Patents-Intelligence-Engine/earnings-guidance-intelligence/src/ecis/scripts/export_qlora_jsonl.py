"""QLoRA training-data export (stub, parked).

Planned: write ``{"instruction", "input", "output"}`` JSONL lines consumed by
``notebooks/colab/qlora_finetune.ipynb``. Parked while inference runs on hosted
base models (see docs/models-and-colab.md).
"""

from __future__ import annotations

from pathlib import Path

NOT_AVAILABLE = "QLoRA export is not available yet (fine-tuning is parked while ECIS uses hosted base models)."


def export_jsonl(path: Path, ticker: str | None = None) -> int:
    return 0
