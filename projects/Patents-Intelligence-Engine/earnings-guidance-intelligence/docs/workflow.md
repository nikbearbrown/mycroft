# Overall workflow

ECIS is a pipeline plus three feedback loops. Earnings releases go in; scored, calibrated guidance signals come out; the system then updates its own thresholds, weights, and displayed confidence.

---

## Big picture:

<img src="architecture/ecis_system_architecture.png" alt="ECIS system architecture" width="100%"/>

---

## Stages in order:

### 1. Ingest

For each ticker, EDGAR's submissions API is filtered to Form 8-K filings reporting **Item 2.02** (results of operations); ECIS downloads **Exhibit 99.1** (the earnings press release) and any CFO-commentary exhibit for the last `--max-quarters` quarters (default 8). Each file is indexed in `file_metadata` with its sec.gov URL, accession number and exhibit type. FMP call transcripts are optional (`--source fmp|both`, needs a paid key). Files are cached under `src/ecis/data/raw/{edgar|fmp}/{ticker}/`. The **ticker registry** records company, source, document count, and extraction status.

### 2. Preprocess

HTML/JSON wrappers and encoding noise are stripped; the safe-harbor and non-GAAP-explainer paragraphs are dropped as whole paragraphs (outlook sentences that merely mention "forward-looking" are kept). Financial tables are kept intact, one row per line (`Revenue: Q4 FY25 $4.1–$4.3B | FY25 $16.0B`). For call transcripts only, speaker labels are canonicalised and prepared remarks vs Q&A are tagged; earnings releases are a single section with no speakers. Text is split into overlapping ~400-token chunks (50-token overlap, FinBERT tokenizer, section-aware). Chunks are embedded with MiniLM and stored in ChromaDB (`ecis_transcripts`). Few-shot exemplars live in a second collection (`ecis_exemplars`).

### 3. Fast pass

Every chunk is scored by:

- **Keyword reader** — regex taxonomy of raised / lowered / maintained phrases (microseconds).
- **FinBERT** — financial sentiment mapped to a guidance direction (batched).

### 4. Escalation (orchestration agent)


| Category | Meaning                                  | Next step         |
| -------- | ---------------------------------------- | ----------------- |
| **A**    | Both readers agree, FinBERT is confident | LLM confirmation  |
| **B**    | One reader fired, or confidence is low   | LLM deeper pass   |
| **C**    | Readers disagree on direction            | Conflict subgraph |
| **D**    | Neither reader found anything            | Skip LLM          |


The intended effect is to skip most non-guidance chunks. *Unverified:* the LLM-call reduction has not been measured on earnings releases (the first live run routed ~87% of chunks to the LLM). Thresholds live in SQLite and can be retuned by the learning graph.

### 5. LLM extraction

For A/B chunks the LLM reader runs:

1. Few-shot exemplar retrieval (similar labelled examples).
2. Prior-quarter chunks for the same ticker (implicit raises/cuts).
3. Chain-of-thought JSON extraction (`raised` / `lowered` / `maintained` / `none`).
4. Self-consistency at temperatures 0.1, 0.3, 0.5.
5. Multi-turn verification (CONFIRM / REVISE / REJECT).

The comparison is **Llama 3.1 8B vs Mistral Nemo 12B** (slots `llama` and `model_b`). Each signal is stamped with `llm_model` so the Scorecard can compare them.

### 6. Conflict, NER, triangulation, dedup

Category C chunks get a three-chunk context window and an LLM tie-break. The winner is recorded as a **vindication**. spaCy NER attaches companies, amounts, percentages, and dates (NER does not vote on direction). The triangulator combines keyword / FinBERT / LLM with dynamic weights. Quotes with cosine similarity ≥ 0.90 and the same direction are merged.

### 7. Pre-registration

Every validated signal is appended to `signals.db`. Schema: [db README](../src/ecis/db/README.md).

### 8. Outcomes and Scorecard

After 30 / 90 / 180 days, yfinance prices vs a sector benchmark produce excess return. Grading:

- `raised` is correct if excess return > 0
- `lowered` is correct if excess return < 0
- `maintained` is correct if |excess return| ≤ 2%

Metrics: Brier score, Brier skill vs keyword baseline, expected calibration error, Murphy decomposition (calibration vs resolution), information ratio.

### 9. Feedback loops


| Loop                    | Watches                | Action                                  |
| ----------------------- | ---------------------- | --------------------------------------- |
| Calibration watchdog    | Rolling ECE and skill  | Recalibrate, or propose a weight cut    |
| Learning graph          | Category D near-misses | Loosen or tighten escalation thresholds |
| Vindication aggregation | Who won conflicts      | Update triangulator weights             |


Routine changes apply automatically. Structural moves (large threshold jumps, weight cuts) pause as **pending approvals** for a human on the dashboard or CLI.

---



## What a “signal” is:

A signal is one guidance detection with provenance: ticker, direction, raw and calibrated confidence, supporting quote, section, speaker, transcript date, chunk index, character offsets, reasoning trace, NER entities, self-consistency votes, verification status, and which LLM produced it.

The contract is `src/ecis/schemas/signal.py` (`SignalRecord`). Invalid records never enter the log.

---



## Runtime paths:

Two ways to run the same workflow:

- **Local** — Ollama on the Mac, CLI in this repo.
- **Colab** — Ollama on a Colab GPU; either the whole pipeline runs in the notebook, or only inference is tunneled back to the Mac.

See [running-the-pipeline.md](running-the-pipeline.md) and [models-and-colab.md](models-and-colab.md).

---

