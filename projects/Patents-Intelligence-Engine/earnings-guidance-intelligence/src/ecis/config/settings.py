"""Centralised configuration loaded from environment variables."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

_PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(_PROJECT_ROOT / ".env")

logger = logging.getLogger(__name__)

# Human-readable names for known model IDs; override/extend with LLM_MODEL_LABELS (JSON).
_KNOWN_MODEL_LABELS = {
    "meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo": "Llama 3.1 8B",
    "meta-llama/Meta-Llama-3.1-8B-Instruct": "Llama 3.1 8B",
    "llama3.1:8b-instruct-q8_0": "Llama 3.1 8B",
    "mistralai/Mistral-Nemo-Instruct-2407": "Mistral Nemo 12B",
    "qwen2.5:14b-instruct-q4_K_M": "Qwen2.5 14B",
}


class _Settings:
    edgar_user_agent: str = os.getenv("EDGAR_USER_AGENT")
    fmp_api_key: str = os.getenv("FMP_API_KEY", "")

    # LLM transport: "openai_compat" (hosted, e.g. DeepInfra) or "ollama" (local / Colab tunnel)
    llm_backend: str = os.getenv("LLM_BACKEND", "ollama")
    llm_api_base: str = os.getenv("LLM_API_BASE", "")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_timeout_seconds: float = float(os.getenv("LLM_TIMEOUT_SECONDS", "180"))
    llm_http_retries: int = int(os.getenv("LLM_HTTP_RETRIES", "3"))
    llm_max_tokens: int = int(os.getenv("LLM_MAX_TOKENS", "2048"))
    # gold-set reference labelling (reasoning model, whole documents)
    reference_max_tokens: int = int(os.getenv("REFERENCE_MAX_TOKENS", "32000"))
    # Ask the backend for a JSON object (OpenAI response_format / Ollama format=json)
    llm_json_mode: bool = os.getenv("LLM_JSON_MODE", "true").lower() in ("1", "true", "yes")
    # Item extraction: split chunks with more table rows than this into separate LLM calls
    llm_max_table_rows_per_call: int = int(os.getenv("LLM_MAX_TABLE_ROWS_PER_CALL", "10"))
    # P3 parallelism: chunks processed at once, self-consistency passes in parallel,
    # and a global cap on in-flight LLM requests (respect provider rate limits).
    llm_chunk_concurrency: int = int(os.getenv("LLM_CHUNK_CONCURRENCY", "4"))
    llm_parallel_self_consistency: bool = os.getenv("LLM_PARALLEL_SELF_CONSISTENCY", "true").lower() in ("1", "true", "yes")
    llm_max_concurrency: int = int(os.getenv("LLM_MAX_CONCURRENCY", "8"))
    # JSON {model_id: [usd_per_1M_input, usd_per_1M_output]} for cost logging
    llm_prices_json: str = os.getenv("LLM_PRICES", "{}")

    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    llm_llama_model: str = os.getenv("LLM_LLAMA_MODEL", "llama3.1:8b-instruct-q8_0")
    # Second comparison model ("model_b"). Neutral slot name: today it is Mistral Nemo 12B.
    llm_model_b: str = os.getenv("LLM_MODEL_B", "mistralai/Mistral-Nemo-Instruct-2407")
    llm_qwen_model: str = os.getenv("LLM_QWEN_MODEL", "qwen2.5:14b-instruct-q4_K_M")
    llm_finetuned_model: str = os.getenv("LLM_FINETUNED_MODEL", "llama3.1-ecis-ft:latest")
    llm_model: str = os.getenv("LLM_MODEL", os.getenv("LLM_LLAMA_MODEL", "llama3.1:8b-instruct-q8_0"))

    project_root: Path = _PROJECT_ROOT
    data_dir: Path = _PROJECT_ROOT / os.getenv("DATA_DIR", "data")
    db_dir: Path = _PROJECT_ROOT / os.getenv("DB_DIR", "data/db")

    raw_edgar_dir: Path = data_dir / "raw" / "edgar"
    raw_fmp_dir: Path = data_dir / "raw" / "fmp"
    cleaned_dir: Path = data_dir / "processed" / "cleaned"
    normalised_dir: Path = data_dir / "processed" / "normalised"
    chunks_dir: Path = data_dir / "processed" / "chunks"

    # Persistent by default: an in-memory store lost every embedding and few-shot
    # exemplar between --preprocess and --extract runs. Set CHROMA_PERSIST_DIR=":memory:" to opt out.
    chroma_persist_dir: str = os.getenv("CHROMA_PERSIST_DIR") or str(data_dir / "chroma")
    database_url: str = os.getenv("DATABASE_URL", "")
    db_backend: str = os.getenv("DB_BACKEND", "sqlite")

    # auto = speaker/Q&A features only for call transcripts (fmp), never for 8-K releases
    transcript_features: str = os.getenv("TRANSCRIPT_FEATURES", "auto")

    chunk_size_tokens: int = 400
    chunk_overlap_tokens: int = 50

    self_consistency_temps: list[float] = [0.1, 0.3, 0.5]
    # guidance items: an item must appear in at least this many passes
    # "items": LLM lists guidance items, direction computed in code; "legacy": one direction per chunk
    llm_extraction_mode: str = os.getenv("LLM_EXTRACTION_MODE", "items")
    self_consistency_min_votes: int = int(os.getenv("SELF_CONSISTENCY_MIN_VOTES", "2"))
    # direction from midpoint change vs prior guidance: relative tolerance for currency
    # values (0.001 = 0.1%), absolute tolerance in percentage points for % values
    direction_tolerance_rel: float = float(os.getenv("DIRECTION_TOLERANCE_REL", "0.001"))
    direction_tolerance_pp: float = float(os.getenv("DIRECTION_TOLERANCE_PP", "0.05"))
    # stated change ("raises ... by $200M") vs computed midpoint change: relative tolerance
    delta_check_tolerance_rel: float = float(os.getenv("DELTA_CHECK_TOLERANCE_REL", "0.10"))
    confidence_agreement_threshold: float = 0.15
    dedup_similarity_threshold: float = 0.90

    weight_keyword: float = 0.15
    weight_finbert: float = 0.20
    weight_llm: float = 0.50
    weight_llm_llama: float = float(os.getenv("WEIGHT_LLM_LLAMA", "0.50"))
    weight_llm_model_b: float = float(os.getenv("WEIGHT_LLM_MODEL_B", "0.50"))
    weight_llm_qwen: float = float(os.getenv("WEIGHT_LLM_QWEN", "0.52"))
    weight_llm_finetuned: float = float(os.getenv("WEIGHT_LLM_FINETUNED", "0.55"))
    weight_agreement: float = 0.15
    section_weight_prepared: float = float(os.getenv("SECTION_WEIGHT_PREPARED", "1.0"))
    section_weight_qa: float = float(os.getenv("SECTION_WEIGHT_QA", "0.8"))
    keyword_density_floor: float = float(os.getenv("KEYWORD_DENSITY_FLOOR", "0.70"))

    min_chunk_tokens: int = int(os.getenv("MIN_CHUNK_TOKENS", "20"))
    max_boilerplate_ratio: float = float(os.getenv("MAX_BOILERPLATE_RATIO", "0.8"))
    min_scorecard_confidence: float = float(os.getenv("MIN_SCORECARD_CONFIDENCE", "0.35"))
    # D11: without an LLM vote, keyword + FinBERT must agree with at least this FinBERT confidence
    signal_fastpass_min_conf: float = float(os.getenv("SIGNAL_FASTPASS_MIN_CONF", "0.8"))
    speaker_role_weights: dict[str, float] = {
        "cfo": float(os.getenv("SPEAKER_WEIGHT_CFO", "1.0")),
        "ceo": float(os.getenv("SPEAKER_WEIGHT_CEO", "0.8")),
        "coo": float(os.getenv("SPEAKER_WEIGHT_COO", "0.7")),
        "ir": float(os.getenv("SPEAKER_WEIGHT_IR", "0.6")),
        "analyst": float(os.getenv("SPEAKER_WEIGHT_ANALYST", "0.3")),
        "operator": float(os.getenv("SPEAKER_WEIGHT_OPERATOR", "0.0")),
        "unknown": float(os.getenv("SPEAKER_WEIGHT_UNKNOWN", "0.8")),
    }
    chunk_quality_weights: dict[str, float] = {
        "boilerplate": 0.40,
        "token_count": 0.20,
        "completeness": 0.20,
        "speaker_transitions": 0.20,
    }
    llm_json_max_retries: int = int(os.getenv("LLM_JSON_MAX_RETRIES", "3"))
    llm_json_retry_base_delay: float = float(os.getenv("LLM_JSON_RETRY_BASE_DELAY", "0.5"))

    edgar_requests_per_second: int = 10
    fmp_daily_limit: int = 250

    finbert_model_name: str = "ProsusAI/finbert"
    finbert_batch_size: int = 16

    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384
    hnsw_m: int = int(os.getenv("HNSW_M", "16"))
    hnsw_ef_construction: int = int(os.getenv("HNSW_EF_CONSTRUCTION", "200"))
    hnsw_ef_search: int = int(os.getenv("HNSW_EF_SEARCH", "64"))
    pg_pool_min: int = int(os.getenv("PG_POOL_MIN", "1"))
    pg_pool_max: int = int(os.getenv("PG_POOL_MAX", "8"))
    pg_pool_idle_seconds: int = int(os.getenv("PG_POOL_IDLE_SECONDS", "300"))
    slow_query_ms: float = float(os.getenv("SLOW_QUERY_MS", "100"))

    def resolve_llm_models(self, spec: str | None = None) -> list[str]:
        raw = (spec or "llama").strip()
        key = raw.lower()
        if key in ("llama", "llama3", "llama3.1"):
            return [self.llm_llama_model]
        if key in ("model_b", "b", "nemo", "mistral-nemo"):
            return [self.llm_model_b]
        if key in ("mistral", "mistral-7b"):
            logger.warning("--model %s is deprecated; use --model model_b (%s)", raw, self.model_label(self.llm_model_b))
            return [self.llm_model_b]
        if key in ("qwen", "qwen2.5", "qwen2.5-14b"):
            return [self.llm_qwen_model]
        if key in ("finetuned", "ft", "qlora", "llama-ft"):
            return [self.llm_finetuned_model]
        if key == "both":
            return [self.llm_llama_model, self.llm_model_b]
        if key == "all":
            return [m for m in (self.llm_llama_model, self.llm_model_b, self.llm_qwen_model) if m]
        return [raw]

    def model_label(self, model_name: str | None) -> str:
        """Display name for a model ID, e.g. 'Mistral Nemo 12B'. Falls back to the ID."""
        if not model_name:
            return "unknown"
        try:
            extra = json.loads(os.getenv("LLM_MODEL_LABELS", "{}") or "{}")
        except json.JSONDecodeError:
            extra = {}
        return extra.get(model_name) or _KNOWN_MODEL_LABELS.get(model_name) or model_name

    def alias_label(self, alias: str) -> str:
        """Display name for a slot alias ('llama', 'model_b', ...)."""
        slot = {"llama": self.llm_llama_model, "model_b": self.llm_model_b,
                "qwen": self.llm_qwen_model, "finetuned": self.llm_finetuned_model}.get(alias)
        return self.model_label(slot) if slot else alias

    def comparison_label(self) -> str:
        return f"{self.model_label(self.llm_llama_model)} vs {self.model_label(self.llm_model_b)}"

    def model_alias(self, model_name: str) -> str:
        name = (model_name or "").lower()
        if model_name and model_name == self.llm_model_b:
            return "model_b"
        if model_name and model_name == self.llm_llama_model:
            return "llama"
        if "finetuned" in name or "ecis-ft" in name or name.endswith("-ft"):
            return "finetuned"
        if "qwen" in name:
            return "qwen"
        if "mistral" in name:
            return "model_b"
        if "llama" in name:
            return "llama"
        return model_name or "unknown"

    def llm_weight_for(self, model_name: str | None, weights: dict[str, float] | None = None) -> float:
        table = weights or {}
        alias = self.model_alias(model_name or "")
        keyed = table.get(f"llm_{alias}")
        if keyed is not None:
            return keyed
        defaults = {
            "llama": self.weight_llm_llama,
            "model_b": self.weight_llm_model_b,
            "qwen": self.weight_llm_qwen,
            "finetuned": self.weight_llm_finetuned,
        }
        return table.get("llm", defaults.get(alias, self.weight_llm))

    def ensure_dirs(self) -> None:
        for d in (
            self.raw_edgar_dir,
            self.raw_fmp_dir,
            self.cleaned_dir,
            self.normalised_dir,
            self.chunks_dir,
            self.db_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)


settings = _Settings()
