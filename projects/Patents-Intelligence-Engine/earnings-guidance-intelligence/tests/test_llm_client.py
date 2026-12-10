"""LLM adapter: backend switch, OpenAI-compatible transport, usage/cost logging."""

import pytest

from ecis.config.settings import settings
from ecis.db.init_db import get_connection, init_all
from ecis.llm import client as llm_client


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_dir", tmp_path)
    init_all()
    monkeypatch.setattr(settings, "llm_backend", "openai_compat")
    monkeypatch.setattr(settings, "llm_api_base", "https://api.example.test/v1/openai")
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(settings, "llm_http_retries", 1)
    monkeypatch.setattr(settings, "llm_prices_json", '{"m-llama": [0.02, 0.04]}')
    monkeypatch.setattr(llm_client.time, "sleep", lambda *_: None)


class _Resp:
    def __init__(self, status=200, data=None, headers=None):
        self.status_code = status
        self._data = data or {}
        self.headers = headers or {}
        self.text = str(self._data)

    def json(self):
        return self._data


def _ok(content='{"direction": "raised"}', p=1000, c=200):
    return _Resp(200, {
        "model": "m-llama",
        "choices": [{"message": {"content": content}}],
        "usage": {"prompt_tokens": p, "completion_tokens": c},
    })


def test_openai_compat_request_and_cost(monkeypatch):
    seen = {}

    def fake_post(url, json, headers, timeout):
        seen.update(url=url, json=json, headers=headers)
        return _ok()

    monkeypatch.setattr(llm_client.requests, "post", fake_post)
    result = llm_client.chat([{"role": "user", "content": "hi"}], model="m-llama", temperature=0.3,
                             purpose="extraction", ticker="acme")
    assert seen["url"] == "https://api.example.test/v1/openai/chat/completions"
    assert seen["headers"]["Authorization"] == "Bearer test-key"
    assert seen["json"]["model"] == "m-llama" and seen["json"]["temperature"] == 0.3
    assert result.content == '{"direction": "raised"}'
    assert (result.prompt_tokens, result.completion_tokens) == (1000, 200)
    # 1000 * 0.02/1M + 200 * 0.04/1M
    assert result.cost_usd == pytest.approx(0.000028)
    assert result.latency_ms >= 0

    conn = get_connection("agents")
    row = dict(conn.execute("SELECT * FROM llm_calls").fetchone())
    conn.close()
    assert row["backend"] == "openai_compat" and row["model"] == "m-llama"
    assert row["ticker"] == "ACME" and row["purpose"] == "extraction" and row["status"] == "ok"
    assert row["prompt_tokens"] == 1000 and row["cost_usd"] == pytest.approx(0.000028)


def test_retries_on_429_then_succeeds(monkeypatch):
    calls = iter([_Resp(429, headers={"Retry-After": "0"}), _ok()])
    monkeypatch.setattr(llm_client.requests, "post", lambda *a, **k: next(calls))
    assert llm_client.chat([{"role": "user", "content": "x"}], model="m-llama").content


def test_http_error_raises_and_is_logged(monkeypatch):
    monkeypatch.setattr(llm_client.requests, "post", lambda *a, **k: _Resp(401, {"error": "bad key"}))
    with pytest.raises(llm_client.LLMError):
        llm_client.chat([{"role": "user", "content": "x"}], model="m-llama")
    conn = get_connection("agents")
    row = dict(conn.execute("SELECT status, error FROM llm_calls").fetchone())
    conn.close()
    assert row["status"] == "error" and "401" in row["error"]


def test_missing_key_is_clear_error(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "")
    with pytest.raises(llm_client.LLMError, match="LLM_API_KEY"):
        llm_client.chat([{"role": "user", "content": "x"}], model="m-llama")


def test_unknown_backend(monkeypatch):
    monkeypatch.setattr(settings, "llm_backend", "carrier-pigeon")
    with pytest.raises(llm_client.LLMError, match="Unknown LLM_BACKEND"):
        llm_client.chat([{"role": "user", "content": "x"}])


def test_unpriced_model_costs_zero(monkeypatch):
    monkeypatch.setattr(llm_client.requests, "post", lambda *a, **k: _ok())
    assert llm_client.chat([{"role": "user", "content": "x"}], model="unpriced").cost_usd == 0.0


def test_ollama_backend_maps_usage(monkeypatch):
    import ollama

    class FakeClient:
        def __init__(self, host):
            self.host = host

        def chat(self, model, messages, options):
            return {"message": {"content": "{}"}, "prompt_eval_count": 50, "eval_count": 7}

    monkeypatch.setattr(settings, "llm_backend", "ollama")
    monkeypatch.setattr(ollama, "Client", FakeClient)
    result = llm_client.chat([{"role": "user", "content": "x"}], model="llama3.1:8b")
    assert result.backend == "ollama" and (result.prompt_tokens, result.completion_tokens) == (50, 7)


def test_usage_summary_groups(monkeypatch):
    monkeypatch.setattr(llm_client.requests, "post", lambda *a, **k: _ok())
    for _ in range(3):
        llm_client.chat([{"role": "user", "content": "x"}], model="m-llama", ticker="ACME")
    rows = llm_client.usage_summary("ACME")
    assert rows[0]["calls"] == 3 and rows[0]["prompt_tokens"] == 3000


def test_llm_reader_uses_adapter(monkeypatch):
    from ecis.readers import llm_reader

    monkeypatch.setattr(llm_client.requests, "post",
                        lambda *a, **k: _ok('{"direction": "raised", "confidence": 0.9}'))
    raw, retries = llm_reader._call_llm([{"role": "user", "content": "x"}], model="m-llama", ticker="ACME")
    assert '"raised"' in raw and retries == 0


class TestHealthCheck:
    def test_missing_key_fails_with_clear_message(self, monkeypatch):
        monkeypatch.setattr(settings, "llm_api_key", "")
        [r] = llm_client.health_check(["m-llama"])
        assert not r.ok and "LLM_API_KEY is missing" in r.message

    def test_bad_key_is_explained(self, monkeypatch):
        monkeypatch.setattr(llm_client.requests, "post", lambda *a, **k: _Resp(401, {"error": "Unauthorized"}))
        [r] = llm_client.health_check(["m-llama"])
        assert not r.ok and "API key rejected" in r.message

    def test_unknown_model_is_explained(self, monkeypatch):
        monkeypatch.setattr(llm_client.requests, "post", lambda *a, **k: _Resp(404, {"error": "model not found"}))
        [r] = llm_client.health_check(["nope"])
        assert not r.ok and "model not served" in r.message

    def test_healthy(self, monkeypatch):
        monkeypatch.setattr(llm_client.requests, "post", lambda *a, **k: _ok("OK", 10, 1))
        [r] = llm_client.health_check(["m-llama"])
        assert r.ok

    def test_batch_stops_before_ingest(self, monkeypatch):
        import ecis.main as cli

        monkeypatch.setattr(settings, "llm_api_key", "")
        monkeypatch.setattr(settings, "edgar_user_agent", "Test User <t@example.com>")
        called = []
        monkeypatch.setattr(cli, "cmd_ingest", lambda *a, **k: called.append("ingest"))
        with pytest.raises(SystemExit) as exc:
            cli.cmd_batch(["ACME"], llm_models=["m-llama"])
        assert exc.value.code == 2 and called == []


# NOTE: the autouse fixture above stubs time.sleep (for retry back-off), so these tests
# wait with threading.Event().wait instead.
class TestParallelism:
    def test_self_consistency_passes_run_concurrently_and_keep_order(self, monkeypatch):
        import threading
        import time

        from ecis.readers import llm_reader

        monkeypatch.setattr(settings, "llm_parallel_self_consistency", True)
        monkeypatch.setattr(llm_reader, "_build_context", lambda *a, **k: ("", ""))
        active, peak, lock = [0], [0], threading.Lock()

        def fake(chunk_text, ticker, temp, model=None, transcript_date=None, context=None):
            with lock:
                active[0] += 1
                peak[0] = max(peak[0], active[0])
            threading.Event().wait(0.2)
            with lock:
                active[0] -= 1
            return {"direction": "raised", "confidence": temp, "llm_model": "m"}

        monkeypatch.setattr(llm_reader, "_single_extraction", fake)
        start = time.perf_counter()
        out = llm_reader._self_consistency_decode("x", "ACME", model="m")
        assert time.perf_counter() - start < 0.5          # 3 × 0.2s ran in parallel
        assert peak[0] == len(settings.self_consistency_temps)
        assert [v["confidence"] for v in out["self_consistency_votes"]] == settings.self_consistency_temps

    def test_chunks_run_concurrently_with_limit_and_order(self, monkeypatch):
        import threading
        import time

        from ecis.readers import llm_reader

        monkeypatch.setattr(settings, "llm_chunk_concurrency", 3)
        active, peak, lock = [0], [0], threading.Lock()

        def fake_read(text, ticker, **kw):
            with lock:
                active[0] += 1
                peak[0] = max(peak[0], active[0])
            threading.Event().wait(0.1)
            with lock:
                active[0] -= 1
            return {"direction": "none", "text_seen": text}

        monkeypatch.setattr(llm_reader, "read_chunk", fake_read)
        chunks = [{"chunk_index": i, "text": f"c{i}"} for i in range(9)]
        out = llm_reader.read_chunks(chunks, "ACME", model="m")
        assert [r["chunk_index"] for r in out] == list(range(9))
        assert [r["text_seen"] for r in out] == [f"c{i}" for i in range(9)]
        assert peak[0] == 3

    def test_global_inflight_cap(self, monkeypatch):
        import threading
        import time
        from concurrent.futures import ThreadPoolExecutor

        monkeypatch.setattr(settings, "llm_max_concurrency", 2)
        active, peak, lock = [0], [0], threading.Lock()

        def slow_post(*a, **k):
            with lock:
                active[0] += 1
                peak[0] = max(peak[0], active[0])
            threading.Event().wait(0.1)
            with lock:
                active[0] -= 1
            return _ok()

        monkeypatch.setattr(llm_client.requests, "post", slow_post)
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(lambda _: llm_client.chat([{"role": "user", "content": "x"}], model="m-llama"), range(6)))
        assert peak[0] == 2
