# Extraction layer

Extraction turns chunks into `SignalRecord` objects. Four readers run; only some of them vote on direction.

---

## Signal contract:

Defined in `src/ecis/schemas/signal.py`. Important fields:


| Field                                                 | Meaning                                        |
| ----------------------------------------------------- | ---------------------------------------------- |
| `ticker`                                              | Company                                        |
| `direction`                                           | `raised` / `lowered` / `maintained` / `initiated` |
| `guidance_metric`, `guidance_period`, `value_low`, `value_high`, `value_unit` | Structured guidance numbers, e.g. revenue, Q4 FY27, 126.1–133.9 USD billion |
| `release_region`                                      | lead / highlights / outlook / body / …         |
| `confidence_raw`                                      | Model confidence in 0, 1                       |
| `confidence_calibrated`                               | After Platt / isotonic                         |
| `source_method`                                       | `keyword`, `finbert`, `llm`, `triangulated`, … |
| `supporting_quote`                                    | Exact span                                     |
| `section_label`                                       | `prepared_remarks` or `qa`                     |
| `speaker`                                             | Normalised identity                            |
| `transcript_date`, `chunk_index`, `character_offsets` | Provenance                                     |
| `reasoning_trace`                                     | LLM chain-of-thought                           |
| `ner_entities`                                        | Structured extras                              |
| `self_consistency_votes`                              | Three temperature passes                       |
| `verification_status`                                 | `confirmed` / `revised` / `rejected`           |
| `llm_model`                                           | Model ID that produced the LLM vote            |
| `source_type`, `source_file`, `source_url`            | `edgar`/`fmp`, local raw file, sec.gov exhibit URL |
| `keyword_density`, `negation_flag`                    | Taxonomy density (0–1) and negated/withdrawn guidance flag |


Invalid records raise; they are not written to the decision log.

---

## Guidance items and directions (computed in code):

The LLM (`readers/llm_reader.py::read_chunk_items`) returns a **list of items** per chunk, each with a quote locator, `metric`, `basis` (gaap / non_gaap / gaap_and_non_gaap), `period_text`, plain-number `low` / `high` (+ `plus_minus` as written), `unit`, and `stated_direction` — only explicit wording (raises / lowers / maintains / reaffirms). It never chooses raised / lowered / maintained / initiated.

`extraction/guidance_items.py` then, in code:

1. **Normalises** metric, basis and unit; applies "X plus or minus Y" (`apply_plus_minus`); parses the period into `FY2027` / `Q3-FY2027` / `H2-FY2027` with the company's fiscal calendar (`extraction/periods.py`; fiscal year end from SEC submissions → `tickers.fiscal_calendar`). Items are **rejected** if the period doesn't parse, if the period already ended when the release was filed (results are not guidance), or if no full sentence / table row in the chunk contains the value.
2. **Quotes** are the full sentence or table row that contains the guided value; headings and definitions are never used.
3. **Self-consistency**: an item must appear in ≥ `SELF_CONSISTENCY_MIN_VOTES` (2) of the 3 passes; a neutral verification pass checks each item against the passage (keep / fix / drop).
4. **Direction** = link to the most recent earlier item with the same ticker, metric, basis, period and unit family; compare midpoints. Currency: within `DIRECTION_TOLERANCE_REL` (0.1%) → maintained; percentages: within `DIRECTION_TOLERANCE_PP` (0.05 pp) → maintained; otherwise raised / lowered. No prior item → `initiated`. Stored: `prior_signal_id`, `prior_value_low/high`, `prior_transcript_date`, `midpoint_delta` (item unit), `midpoint_delta_pct`.
5. If `stated_direction` disagrees with the computed direction, `direction_conflict = 1` — flagged for review, not resolved. A common cause is missing history ("raises" with no earlier item in the database → computed `initiated`).

Example: CRM FY2027 revenue $45.9–46.2B (May) → $46.1–46.4B (Aug): midpoint 46.05 → 46.25, Δ +$0.20B (+0.43%) → `raised`.

### The source text beats the model

- **Values** (`quote_values`): `low` / `high` must be numbers written literally in the quote, or `X ± Y` from a "plus or minus" clause in the same quote. A near miss (1.73–1.75 for "$1.74 - $1.76") is rejected. A `pm` from the model without such a clause in the quote is ignored.
- **Periods** (`period_from_text`): the period mentioned nearest *before* the value in the quote (table cells and clauses are split on `|`, `;`, `,`), then the whole quote, then the line that heads it (section/table title or a lead-in ending in `:` such as "Outlook for the third quarter of fiscal 2027 is as follows:"), and only then the model's `period_text`. `period_source` records which; `period_conflict` = 1 when the model's period disagrees.
- **Basis** (`basis_from_text`): GAAP / non-GAAP / "GAAP and non-GAAP" from the value's own clause or table cell, else the quote; otherwise `unspecified`. The model's basis is not used. Linking: an exact basis match wins; otherwise a compatible basis (unspecified, or "GAAP and non-GAAP") links only when exactly one candidate exists (`prior_match` = exact / unique_compatible / ambiguous / none).
- **"Respectively"** (`split_respectively`): "GAAP and non-GAAP operating expenses are expected to be approximately $11.0 billion and $10.7 billion, respectively" → two items (GAAP 11.0, non-GAAP 10.7); a trailing "plus or minus" applies to each.
- **Units** come from the characters by the value ("%", "$…billion", "($ in millions)"), not the model.
- **Stated direction** is read from the value's own clause, so "Updates … GAAP margin to 20.1%, and maintains non-GAAP margin of 34.3%" gives `maintained` only to the 34.3% item.

### Duplicates

Items with the same ticker, metric, basis, period, values and unit from the same filing date (press release vs CFO commentary, sentence vs table row) are one signal; every occurrence is kept in `signals.signal_sources` (quote, file, sec.gov URL, offsets). The decision log stays append-only.

### LLM output

Compact JSON with short keys (`q m p lo hi u pm sd`), JSON mode (`response_format: json_object`, dropped automatically for models that reject it), `LLM_MAX_TOKENS` 2048, and chunks with more than `LLM_MAX_TABLE_ROWS_PER_CALL` (10) table rows are split into several calls, each repeating the table header.


## Evidence gate (D11):

A chunk becomes a signal only if the LLM found guidance in it (direction ≠ `none` and not rejected by verification), or — without an LLM vote — keyword and FinBERT agree with FinBERT confidence ≥ `SIGNAL_FASTPASS_MIN_CONF` (0.8). An LLM `none` always wins.

## Few-shot exemplars:

`config/exemplars_seed.json` is loaded by `--init-db` and `--batch` (idempotent): three negatives that are *not* guidance (supply commitments, bookings / RPO, historical results) and two positives (`initiated` next-quarter outlook, `raised` full-year range).

## Earnings releases vs call transcripts:

ECIS's default input is the 8-K earnings release. Features that only make sense for a spoken call are gated by `TRANSCRIPT_FEATURES` (`auto` | `on` | `off`, `src/ecis/config/features.py`). In `auto`, they are **off for EDGAR documents** and on for FMP transcripts:

| Feature | Module | Effect when off |
| --- | --- | --- |
| Speaker markers | `preprocessing/normaliser.py` | No `[SPEAKER: …]` tags |
| Prepared remarks vs Q&A split | `preprocessing/normaliser.py` | Whole release is `prepared_remarks` |
| Speaker roles and weights | `extraction/speaker_roles.py` via triangulator | `speaker_role = NULL`, `speaker_weight = 1.0` |
| Q&A pairs | `guidance_models/qa_parser.py` | EDGAR files skipped |
| Dodge scores | `guidance_models/dodge.py` | (uses Q&A pairs) |
| Question types | `guidance_models/question_types.py` | (uses Q&A pairs) |
| Analyst profiles | `timeseries/analysts.py` | (uses Q&A pairs) |
| Sarcasm | `depth/sarcasm.py` | (uses Q&A pairs) |
| Call quality | `depth/call_quality.py` | EDGAR files skipped |
| Discourse trajectory | `depth/discourse.py` | EDGAR signals skipped |
| Speech acts | `depth/speech_acts.py` | EDGAR signals skipped |

## Negation and keyword density:

- `extraction/negation.py` — `has_negation(text)` flags negated or withdrawn guidance ("not raising", "no longer expect", "withdrawing our outlook", "will not provide guidance"). Affirmations ("reaffirm", "reiterate", "maintain") are not flagged. Stored as `negation_flag`; it does not flip direction.
- `extraction/keyword_density.py` — taxonomy matches per 100 words, capped at 1.0. The triangulator multiplies confidence by `floor + (1 − floor) × density` with `KEYWORD_DENSITY_FLOOR` = 0.70, so keyword-sparse chunks are damped, not vetoed.
- `extraction/duplicate_transcripts.py` — hashes normalised text per ticker (`agents.transcript_hashes`); the same release filed under two paths is extracted once. Re-running the same file (other model, `--force-extract`) is not a duplicate.

---

## Keyword reader:

`src/ecis/readers/keyword_reader.py` + `src/ecis/config/taxonomy.yaml`.

- 30–50 phrases per direction (`raising guidance`, `revised downward`, `reaffirming guidance`, …).
- Word-boundary regex to avoid substring false positives.
- Output: matched phrases, direction, binary confidence.
- Baseline for **Brier skill score** of every other reader.



---

## FinBERT reader:

`src/ecis/readers/finbert_reader.py` — `ProsusAI/finbert`.

- Batched inference (16–32), eval mode, CUDA / MPS / CPU.
- Three-way sentiment (positive / negative / neutral) mapped to guidance direction with thresholds. Positive sentiment is **not** automatically “raised”.
- Chunks near 512 tokens are validated so batch padding does not silently truncate.



---

## NER reader:

`src/ecis/readers/ner_reader.py` — spaCy.

Extracts ORG names, dollar amounts, percentages, dates/periods, and financial metrics. Attached as metadata. **Does not vote** on direction.

---

## LLM reader:

`src/ecis/readers/llm_reader.py` — Ollama client at `OLLAMA_BASE_URL`.

### Models


| Slot      | Setting           | Default model                                   | Label            |
| --------- | ----------------- | ----------------------------------------------- | ---------------- |
| `llama`   | `LLM_LLAMA_MODEL` | `meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo`   | Llama 3.1 8B     |
| `model_b` | `LLM_MODEL_B`     | `mistralai/Mistral-Nemo-Instruct-2407`          | Mistral Nemo 12B |
| `qwen`    | `LLM_QWEN_MODEL`  | blank on the hosted backend (optional)          | Qwen2.5 14B      |


The comparison is **Llama 3.1 8B vs Mistral Nemo 12B** (`--model both`). The second slot is deliberately named `model_b`, not `mistral`, so results never imply Mistral 7B; `--model mistral` still works but logs a deprecation warning. `--model all` adds Qwen only if `LLM_QWEN_MODEL` is set. Each signal is stamped with the exact `llm_model` ID; Scorecard and dashboard show the label. Mistral-family and Qwen prompts add an explicit "close every brace" reminder and retry if `{` / `}` counts do not match.

### Supporting quotes

`supporting_quote` is always a verbatim span of the chunk (`extraction/quotes.py`): the LLM's quote if it appears in the text (matched ignoring case and whitespace, but returned as the document's own characters), else the sentence the LLM quote overlaps most, else the sentence(s) where taxonomy keywords matched, else the first guidance-language sentence. A keyword list is never used as a quote, and an invented LLM quote is replaced by a real sentence.

### Negation scope

`negation_flag` is computed per signal, not per chunk (`negation_for_quote`): it is set only if a negated sentence overlaps the quote, or negates the same metric (revenue, EPS, gross/operating margin, opex, capex, cash flow, tax rate, dividend, buyback, headcount). "We are not raising our capex plan" next to "raising full-year revenue guidance" does not flag the revenue signal.

### Technique stack

1. **Few-shot retrieval** — 3 similar exemplars from `ecis_exemplars`.
2. **Temporal retrieval** — 2–3 prior-quarter chunks for the same ticker (soft-fail if ChromaDB is empty).
3. **Chain-of-thought** — forward vs backward looking; change vs reaffirmation; lexical evidence; direction; confidence.
4. **Self-consistency** — temperatures 0.1 / 0.3 / 0.5. Unanimous → keep; 2-of-3 → keep with a confidence penalty; 3-way split → `none`.
5. **Verification** — second call at temperature 0: CONFIRM, REVISE, or REJECT.

`none` means “no guidance signal in this chunk”, which is distinct from `maintained` (guidance explicitly reaffirmed). That boundary is a known error cluster; the CoT prompt was tightened for it.

---

## Triangulator:

`src/ecis/extraction/triangulator.py`.

Initial weights (updated later by vindication):


| Reader          | Weight |
| --------------- | ------ |
| Keyword         | 0.15   |
| FinBERT         | 0.20   |
| LLM             | 0.50   |
| Agreement bonus | 0.15   |


Highest weighted direction wins. Adapters normalise binary flags, probability distributions, entity lists, and JSON extractions into one schema. Partial outputs are allowed.

---

## Deduplicator:

`src/ecis/extraction/deduplicator.py`.

- Cosine similarity on quote embeddings.
- ≥ 0.90 and same direction → merge (keep higher confidence, note both chunks).
- ≥ 0.90 and opposite direction → flag for review.

Stops the same sentence in prepared remarks and Q&A from counting twice.

---

## Logging:

`log_signal` appends to `signals.db`. Pre-registration: no updates, no deletes. `llm_model` is stored so each model slot (Llama 3.1 8B, Mistral Nemo 12B, optional Qwen) can be scored separately.
