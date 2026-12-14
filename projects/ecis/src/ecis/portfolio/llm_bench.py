"""LLM benchmarking setup and Scorecard comparison."""

from __future__ import annotations

from typing import Any

from ecis.config.settings import settings
from ecis.scoring.scorer import score_by_llm_model

BENCH_ALIASES = ("llama", "mistral", "qwen", "phi", "gemma", "mixtral")

INFERENCE = {
    "temperature": 0.2,
    "top_p": 0.9,
    "max_tokens": 512,
    "self_consistency": settings.self_consistency_temps,
}


def bench_models() -> list[dict[str, str]]:
    return [
        {"alias": "llama", "ollama": settings.llm_llama_model, "family": "llama"},
        {"alias": "mistral", "ollama": settings.llm_mistral_model, "family": "mistral"},
        {"alias": "qwen", "ollama": settings.llm_qwen_model, "family": "qwen"},
        {"alias": "phi", "ollama": settings.llm_phi_model, "family": "phi"},
        {"alias": "gemma", "ollama": settings.llm_gemma_model, "family": "gemma"},
        {"alias": "mixtral", "ollama": settings.llm_mixtral_model, "family": "mixtral"},
    ]


def compare_llms(ticker: str | None = None) -> list[dict[str, Any]]:
    try:
        scored = {r["llm_model"]: r for r in score_by_llm_model(ticker=ticker)}
    except Exception:
        scored = {}
    out = []
    for spec in bench_models():
        row = scored.get(spec["alias"]) or {}
        n = int(row.get("n_samples") or 0)
        murphy = row.get("murphy") or {}
        murphy_unc = murphy.get("uncertainty") if isinstance(murphy, dict) else None
        out.append({
            "llm_model": spec["alias"],
            "ollama_tag": spec["ollama"],
            "n_samples": n,
            "brier": row.get("brier"),
            "skill_score": row.get("skill_score"),
            "ece": row.get("ece"),
            "murphy_uncertainty": murphy_unc,
            "skipped": int(n == 0),
            "temperature": INFERENCE["temperature"],
            "top_p": INFERENCE["top_p"],
            "max_tokens": INFERENCE["max_tokens"],
            "note": "No extractions yet" if n == 0 else "scored from logged signals",
            "method": "scorecard-bench",
        })
    return out
