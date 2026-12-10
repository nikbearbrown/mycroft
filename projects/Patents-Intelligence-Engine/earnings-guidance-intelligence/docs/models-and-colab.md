# Models and Colab

ECIS compares **Llama 3.1 8B vs Mistral Nemo 12B** as peer extractors (`--model both`). Config, logs and the Scorecard call the second slot `model_b`; Qwen is optional.

## Hosted backend (default):

`LLM_BACKEND=openai_compat` sends every call to an OpenAI-compatible `/chat/completions` endpoint (`src/ecis/llm/client.py`). Default provider: **DeepInfra** (`LLM_API_BASE=https://api.deepinfra.com/v1/openai`).

| Role | Model ID (DeepInfra, checked 2026-11-18) | USD / 1M in / out |
| --- | --- | --- |
| `llama` (Llama 3.1 8B) | `meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo` (FP8) | 0.02 / 0.04 |
| `model_b` (Mistral Nemo 12B) | `mistralai/Mistral-Nemo-Instruct-2407` | 0.029 / 0.03 |

Mistral 7B Instruct is no longer offered by DeepInfra, Together or OpenRouter serverless APIs, so the second slot uses Mistral Nemo 12B. Comparisons are therefore Llama 3.1 8B vs Mistral Nemo 12B, not two 7–8B models. Amazon Bedrock remains a later option for the deployed app.

`--batch` and `--extract` run an LLM health check first (`--check-llm` runs it alone); a missing or rejected key, an unknown model ID or an unreachable endpoint stops the run before ingest.

Every call is logged to `agents.llm_calls` with tokens, cost (from `LLM_PRICES`) and latency; `python -m ecis.main --llm-usage` prints totals.

The QLoRA notebook is parked (`src/ecis/notebooks/parked/`), and `--export-qlora` prints "not available yet".

## Local / Colab (optional):

Set `LLM_BACKEND=ollama` to use the Ollama models below. The Colab notebooks below are legacy: they still pull Mistral 7B and pass `--model mistral` (now an alias for `model_b`); set `LLM_MODEL_B` to the Ollama tag you pulled.

---

## Local Ollama:

```bash
ollama serve
ollama pull llama3.1:8b-instruct-q8_0
ollama pull mistral:7b-instruct
ollama pull qwen2.5:14b-instruct-q4_K_M
```

Tags in `src/ecis/.env`:

```
OLLAMA_BASE_URL="http://localhost:11434"
LLM_MODEL="llama3.1:8b-instruct-q8_0"
LLM_LLAMA_MODEL="llama3.1:8b-instruct-q8_0"
LLM_MODEL_B="mistral:7b-instruct"   # or mistral-nemo:12b
LLM_QWEN_MODEL="qwen2.5:14b-instruct-q4_K_M"
```

```bash
python -m ecis.main --extract --ticker TICKER --model llama
python -m ecis.main --extract --ticker TICKER --model model_b
python -m ecis.main --extract --ticker TICKER --model qwen
python -m ecis.main --extract --ticker TICKER --model both
python -m ecis.main --extract --ticker TICKER --model all
```

`--model both` runs `llama` and `model_b`. `--model all` adds Qwen if configured. Each signal stores `llm_model`. The dashboard Model Comparison tab and `GET /scorecard` `by_model` split on that field.

The Python client uses `OLLAMA_BASE_URL`, so a Colab Cloudflare tunnel works from the CLI machine without code changes.

---



## Colab notebooks:


| Notebook                                      | Use                                                                         |
| --------------------------------------------- | --------------------------------------------------------------------------- |
| `src/ecis/notebooks/colab/ollama_colab.ipynb` | Unzip the repo on Colab, pull all three models, run extraction there        |
| `src/ecis/notebooks/ollama_server.ipynb`      | **Mode A**: pipeline on Colab. **Mode B**: tunnel Ollama to the CLI machine |


Setup: **Runtime → Change runtime type → GPU** (A100 preferred for Qwen 14B).

Both notebooks:

1. Install and start Ollama.
2. Pull Llama 8B, Mistral 7B, and Qwen2.5 14B (4-bit).
3. Refuse to continue if any of the three is missing.
4. Smoke-test one ticker on Llama, then Mistral, then Qwen.
5. Full run with `EXTRACT_MODEL = "all"` (or `llama` / `mistral` / `qwen` / `both`).
6. Print signal counts by `llm_model`.

---



### Mode A — everything on Colab:

```python
EXTRACT_MODEL = "all"   # or llama / mistral / qwen / both
```

---



### Mode B — Colab as remote GPU:

The notebook prints:

```
OLLAMA_BASE_URL="https://….trycloudflare.com"
```

Paste that into `src/ecis/.env` on the CLI machine. Keep the notebook running, then from the repo root:

```bash
python -m ecis.main --extract --ticker TICKER --model qwen
python -m ecis.main --extract --ticker TICKER --model all
```

Signals are written to the SQLite files on the CLI machine.

---



## Runtime notes:

Inference is Ollama (local or Colab). Qwen 14B 4-bit needs more VRAM than the 7B/8B models; A100 is the usual Colab target. Ollama loads one model at a time.