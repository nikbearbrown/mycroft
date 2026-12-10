"""One chat() for every LLM backend, with per-call usage logging.

``LLM_BACKEND`` selects the transport:

  - ``openai_compat`` — any OpenAI-compatible ``/chat/completions`` endpoint
    (DeepInfra, Together, OpenRouter, Groq, vLLM, …). Configure
    ``LLM_API_BASE`` and ``LLM_API_KEY``.
  - ``ollama``        — local Ollama or a Colab tunnel at ``OLLAMA_BASE_URL``.

Every call is logged to ``agents.llm_calls`` with backend, model, purpose,
prompt/completion tokens, estimated cost (from ``LLM_PRICES``) and latency, so
cost per filing can be computed with a GROUP BY.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass, field
from typing import Any

import requests

from ecis.config.settings import settings

logger = logging.getLogger(__name__)

_RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


class LLMError(RuntimeError):
    pass


@dataclass
class ChatResult:
    content: str
    model: str
    backend: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    raw: dict[str, Any] = field(default_factory=dict, repr=False)


def _prices() -> dict[str, tuple[float, float]]:
    """USD per 1M tokens, {model: (input, output)} from the LLM_PRICES JSON env."""
    raw = settings.llm_prices_json or "{}"
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("LLM_PRICES is not valid JSON; cost will be logged as 0")
        return {}
    out: dict[str, tuple[float, float]] = {}
    for model, pair in data.items():
        try:
            out[model] = (float(pair[0]), float(pair[1]))
        except (TypeError, ValueError, IndexError):
            continue
    return out


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    price_in, price_out = _prices().get(model, (0.0, 0.0))
    return round((prompt_tokens * price_in + completion_tokens * price_out) / 1_000_000, 8)


_JSON_MODE_UNSUPPORTED: set[str] = set()


def _openai_compat(model: str, messages: list[dict], temperature: float, max_tokens: int | None,
                   json_mode: bool = False) -> ChatResult:
    base = (settings.llm_api_base or "").rstrip("/")
    if not base:
        raise LLMError("LLM_API_BASE is not set (required for LLM_BACKEND=openai_compat)")
    if not settings.llm_api_key:
        raise LLMError("LLM_API_KEY is not set (required for LLM_BACKEND=openai_compat)")
    payload: dict[str, Any] = {"model": model, "messages": messages, "temperature": temperature}
    if max_tokens:
        payload["max_tokens"] = max_tokens
    if json_mode and settings.llm_json_mode and model not in _JSON_MODE_UNSUPPORTED:
        payload["response_format"] = {"type": "json_object"}
    headers = {"Authorization": f"Bearer {settings.llm_api_key}", "Content-Type": "application/json"}

    attempts = max(settings.llm_http_retries, 0) + 1
    last_exc: Exception | None = None
    for attempt in range(attempts):
        try:
            resp = requests.post(
                f"{base}/chat/completions", json=payload, headers=headers, timeout=settings.llm_timeout_seconds
            )
            if resp.status_code in _RETRY_STATUS and attempt < attempts - 1:
                wait = float(resp.headers.get("Retry-After") or (2 ** attempt))
                logger.warning("LLM HTTP %s, retrying in %.1fs", resp.status_code, wait)
                time.sleep(min(wait, 30.0))
                continue
            if resp.status_code == 400 and "response_format" in payload and "response_format" in resp.text:
                logger.warning("Model %s rejects response_format; disabling JSON mode for it", model)
                _JSON_MODE_UNSUPPORTED.add(model)
                payload.pop("response_format", None)
                continue
            if resp.status_code >= 400:
                raise LLMError(f"HTTP {resp.status_code}: {resp.text[:300]}")
            data = resp.json()
            usage = data.get("usage") or {}
            choice = (data.get("choices") or [{}])[0]
            content = ((choice.get("message") or {}).get("content")) or ""
            return ChatResult(
                content=content,
                model=data.get("model") or model,
                backend="openai_compat",
                prompt_tokens=int(usage.get("prompt_tokens") or 0),
                completion_tokens=int(usage.get("completion_tokens") or 0),
                raw=data,
            )
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < attempts - 1:
                time.sleep(2 ** attempt)
                continue
    raise LLMError(f"LLM request failed: {last_exc}")


def _ollama(model: str, messages: list[dict], temperature: float, max_tokens: int | None,
            json_mode: bool = False) -> ChatResult:
    import ollama

    host = (settings.ollama_base_url or "http://localhost:11434").rstrip("/")
    options: dict[str, Any] = {"temperature": temperature}
    if max_tokens:
        options["num_predict"] = max_tokens
    extra = {"format": "json"} if (json_mode and settings.llm_json_mode) else {}
    resp = ollama.Client(host=host).chat(model=model, messages=messages, options=options, **extra)
    get = resp.get if hasattr(resp, "get") else (lambda k, d=None: getattr(resp, k, d))
    message = get("message") or {}
    content = message.get("content", "") if hasattr(message, "get") else getattr(message, "content", "")
    return ChatResult(
        content=content or "",
        model=model,
        backend="ollama",
        prompt_tokens=int(get("prompt_eval_count", 0) or 0),
        completion_tokens=int(get("eval_count", 0) or 0),
    )


_BACKENDS = {"openai_compat": _openai_compat, "ollama": _ollama}

_SEMAPHORE: threading.BoundedSemaphore | None = None
_SEMAPHORE_SIZE = 0
_SEMAPHORE_LOCK = threading.Lock()


def _inflight_limit() -> threading.BoundedSemaphore:
    """Global cap on concurrent LLM requests (LLM_MAX_CONCURRENCY)."""
    global _SEMAPHORE, _SEMAPHORE_SIZE
    size = max(1, int(settings.llm_max_concurrency))
    with _SEMAPHORE_LOCK:
        if _SEMAPHORE is None or _SEMAPHORE_SIZE != size:
            _SEMAPHORE, _SEMAPHORE_SIZE = threading.BoundedSemaphore(size), size
        return _SEMAPHORE


def _log_call(result: ChatResult | None, *, backend: str, model: str, purpose: str, ticker: str | None,
              latency_ms: float, error: str | None) -> None:
    try:
        from ecis.db.init_db import get_connection

        conn = get_connection("agents")
        conn.execute(
            """INSERT INTO llm_calls (backend, model, purpose, ticker, prompt_tokens, completion_tokens,
                                      cost_usd, latency_ms, status, error)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                backend,
                model,
                purpose,
                (ticker or "").upper() or None,
                result.prompt_tokens if result else 0,
                result.completion_tokens if result else 0,
                result.cost_usd if result else 0.0,
                round(latency_ms, 1),
                "ok" if error is None else "error",
                error,
            ),
        )
        conn.commit()
        conn.close()
    except Exception as exc:  # logging must never break extraction
        logger.debug("llm_calls logging failed: %s", exc)


def chat(
    messages: list[dict],
    *,
    model: str | None = None,
    temperature: float = 0.0,
    max_tokens: int | None = None,
    purpose: str = "extraction",
    ticker: str | None = None,
    json_mode: bool = False,
) -> ChatResult:
    """Send a chat request to the configured backend and log usage. Raises LLMError on failure."""
    backend = (settings.llm_backend or "ollama").strip().lower()
    fn = _BACKENDS.get(backend)
    if fn is None:
        raise LLMError(f"Unknown LLM_BACKEND {backend!r}; use one of {sorted(_BACKENDS)}")
    model_name = model or settings.llm_model
    max_tokens = max_tokens if max_tokens is not None else (settings.llm_max_tokens or None)
    start = time.perf_counter()
    try:
        with _inflight_limit():
            result = fn(model_name, messages, temperature, max_tokens, json_mode)
    except Exception as exc:
        latency = (time.perf_counter() - start) * 1000
        _log_call(None, backend=backend, model=model_name, purpose=purpose, ticker=ticker,
                  latency_ms=latency, error=str(exc)[:500])
        raise exc if isinstance(exc, LLMError) else LLMError(str(exc)) from exc
    result.latency_ms = (time.perf_counter() - start) * 1000
    result.cost_usd = estimate_cost(model_name, result.prompt_tokens, result.completion_tokens)
    logger.info(
        "LLM %s %s [%s] %d+%d tok $%.6f %.0fms",
        backend, model_name, purpose, result.prompt_tokens, result.completion_tokens,
        result.cost_usd, result.latency_ms,
    )
    _log_call(result, backend=backend, model=model_name, purpose=purpose, ticker=ticker,
              latency_ms=result.latency_ms, error=None)
    return result


def usage_summary(ticker: str | None = None) -> list[dict[str, Any]]:
    """Totals per backend/model/purpose from agents.llm_calls."""
    from ecis.db.init_db import get_connection

    conn = get_connection("agents")
    query = """SELECT backend, model, purpose, COUNT(*) AS calls,
                      SUM(prompt_tokens) AS prompt_tokens, SUM(completion_tokens) AS completion_tokens,
                      ROUND(SUM(cost_usd), 6) AS cost_usd, ROUND(AVG(latency_ms), 1) AS avg_latency_ms,
                      SUM(status = 'error') AS errors
               FROM llm_calls"""
    params: list[str] = []
    if ticker:
        query += " WHERE ticker = ?"
        params.append(ticker.upper())
    query += " GROUP BY backend, model, purpose ORDER BY backend, model, purpose"
    rows = [dict(r) for r in conn.execute(query, params).fetchall()]
    conn.close()
    return rows


@dataclass
class HealthResult:
    model: str
    label: str
    ok: bool
    message: str
    latency_ms: float = 0.0


def _explain(err: str) -> str:
    low = err.lower()
    if "llm_api_key is not set" in low:
        return "LLM_API_KEY is missing — set it in src/ecis/.env"
    if "llm_api_base is not set" in low:
        return "LLM_API_BASE is missing — set it in src/ecis/.env"
    if "http 401" in low or "http 403" in low or "unauthorized" in low or "invalid api key" in low:
        return "API key rejected (401/403) — check LLM_API_KEY"
    if "http 404" in low or "not found" in low or "model" in low and "exist" in low:
        return "model not served by this backend (404) — check the model ID"
    if "http 402" in low or "insufficient" in low or "balance" in low or "quota" in low:
        return "account has no credit / quota (402) — check billing on the provider"
    if "timed out" in low or "connection" in low or "max retries" in low:
        return "cannot reach the LLM endpoint — check LLM_API_BASE / network"
    return err[:200]


def health_check(models: list[str]) -> list[HealthResult]:
    """Send a 1-token-ish request to each model. Never raises."""
    results: list[HealthResult] = []
    for model in dict.fromkeys(m for m in models if m):
        label = settings.model_label(model)
        try:
            res = chat(
                [{"role": "user", "content": "Reply with the single word OK."}],
                model=model, temperature=0.0, max_tokens=5, purpose="health_check",
            )
            ok = bool(res.content.strip())
            results.append(HealthResult(model, label, ok, "ok" if ok else "empty response", res.latency_ms))
        except Exception as exc:
            results.append(HealthResult(model, label, False, _explain(str(exc))))
    return results


def require_healthy(models: list[str]) -> None:
    """Raise LLMError with one clear line per failing model."""
    failures = [r for r in health_check(models) if not r.ok]
    if failures:
        lines = [f"  {r.label} ({r.model}): {r.message}" for r in failures]
        raise LLMError("LLM health check failed:\n" + "\n".join(lines))
