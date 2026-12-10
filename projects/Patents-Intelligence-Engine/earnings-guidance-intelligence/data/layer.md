# Data layer

Turns filings into labelled chunks with embeddings. Direction (raised / lowered / maintained) is the extraction layer, not this one.


| Module                            | Path                             |
| --------------------------------- | -------------------------------- |
| Ingest                            | `src/ecis/ingestion/`            |
| Clean, normalise, chunk, validate | `src/ecis/preprocessing/`        |
| Embeddings                        | `src/ecis/embedding/`            |
| Ticker registry                   | `src/ecis/db/ticker_registry.py` |
| Config                            | `src/ecis/config/settings.py`    |


- Fetch: [README.md](README.md). 
- Flow: [flow.md](flow.md). 
- Databases: [src/ecis/db/README.md](../src/ecis/db/README.md).
- Vectors: [src/ecis/embedding/README.md](../src/ecis/embedding/README.md).

---



## Ingestion:

1. **EDGAR** (`edgar_fetcher.py`) — ticker → CIK → submissions API → Form 8-K with **Item 2.02** only (8-K/A skipped) → filing index → **EX-99.1** plus CFO-commentary EX-99.x exhibits. `--max-quarters N` limits to the N most recent reporting quarters (default 8). Rate limit: 10 requests/second (`EDGAR_USER_AGENT` with a real email). HTML under `raw/edgar/{ticker}/{filing_date}_{exhibit}.htm`; `file_metadata` records `period_of_report`, `source_url` (sec.gov), `form_type`, `items`, `exhibit_type`, `accession_number`. The old EDGAR full-text search was removed: it matched other companies' filings that mention the ticker.
2. **FMP** (`fmp_fetcher.py`, optional) — JSON call transcripts under `raw/fmp/{ticker}/`. Transcripts are not on FMP's free tier; skipped when `FMP_API_KEY` is blank. Cached files are not re-downloaded.

---



## Cleaning (`cleaner.py`):

- **EDGAR:** block-aware HTML → text (inline tags never split a sentence; hidden inline-XBRL headers dropped). Tables are laid out on a column grid that honours `colspan`; header rows are stacked into a full header path, and each value becomes its own line with its row label and column path (`Operating margin | Full Year FY27 Guidance | GAAP: 20.1%`). `$` / `%` / `)` cells and range dashes are glued onto their numbers; tables without headers keep `Label: v1 | v2`. Layout tables holding prose become paragraphs. Boilerplate removal is paragraph-level: a paragraph is dropped only if it is a disclaimer heading or contains ≥3 distinct safe-harbor (or non-GAAP-explainer) markers, so outlook sentences that mention "forward-looking" survive.
- **FMP:** pull transcript text from JSON; fix encoding.
- Output: UTF-8 under `processed/cleaned/`.

---



## Normalisation (`normaliser.py`):

- Earnings releases (EDGAR): one `prepared_remarks` section, no speaker markers (`TRANSCRIPT_FEATURES=auto`).
- Call transcripts (FMP): label prepared remarks vs Q&A and canonicalise speaker strings.
- Markers such as `[SECTION: prepared_remarks]` and `[SPEAKER: …]` travel into chunking.

---



## Chunking (`chunker.py`):


| Setting     | Value                                      |
| ----------- | ------------------------------------------ |
| Target size | ~400 tokens                                |
| Overlap     | 50 tokens                                  |
| Tokenizer   | FinBERT (512-token context)                |
| Boundaries  | Do not cross section; prefer speaker turns |


Each chunk keeps source path, ticker, transcript date, section, speaker, chunk index, and character offsets.

---



## Validation (`chunk_validator.py`):

Chunks are dropped (and logged) when empty, below `min_chunk_tokens`, or above `max_boilerplate_ratio`. 

---



## Embeddings (`embedder.py`, `exemplar_store.py`):

- Model: `sentence-transformers/all-MiniLM-L6-v2` (384-d), cosine distance.
- `ecis_transcripts`: valid chunks; filter by ticker, date range, section.
- `ecis_exemplars`: few-shot extraction examples.

Used at extract time for similar exemplars and prior-quarter context, and on the dashboard RAG tab.

---



## Ticker registry (`ticker_registry.py`):

Source of truth for which companies are in the system.


| Field                                       | Role                                          |
| ------------------------------------------- | --------------------------------------------- |
| `ticker`                                    | Primary key                                   |
| `company_name`, `sector`, `fiscal_calendar` | Identity                                      |
| `transcript_source`                         | `edgar` / `fmp` / `both`                      |
| `total_transcripts`, `last_ingestion_date`  | Inventory                                     |
| `extraction_status`                         | `pending` / `complete` / `empty` / `no_files` |
| `outcome_resolution_status`                 | Whether outcomes have been graded             |


```bash
python -m ecis.main --migrate-tickers
python -m ecis.main --list-tickers
```

---



## Filing dates:

Some 8-K filenames use the *acceptance* date, not the earnings-call date. The pipeline prefers `period_of_report` / transcript date from `file_metadata` when available.

---



## Stores:


| Store                                        | Role                                |
| -------------------------------------------- | ----------------------------------- |
| `signals.db`                                 | Append-only extraction log          |
| `outcomes.db`                                | Horizon prices and correctness      |
| `agents.db`                                  | Registry, weights, thresholds, HITL |
| `checkpoints.db`                             | LangGraph crash recovery            |
| Chroma `ecis_transcripts` / `ecis_exemplars` | Chunk and few-shot vectors          |


