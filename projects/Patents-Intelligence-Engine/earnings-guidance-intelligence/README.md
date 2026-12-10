# Earnings Call Intelligence Signals

#### Every quarter, 500 companies tell the market where they're headed. The signal hides in plain sight. ECIS reads what others skim.

---

## What is ECIS?

ECIS (Earnings Call Intelligence Signals) is a financial intelligence system that transforms company **earnings releases** — the 8-K Item 2.02 press release (Exhibit 99.1) and CFO commentary filed with the SEC — into structured, confidence-scored guidance signals, and then holds itself accountable by grading every prediction against real market outcomes.

> Built to extract. Designed to doubt. Engineered to improve.

---

## The Vision:

> **Scope:** ECIS reads earnings *releases* from SEC EDGAR, not call transcripts. Releases are the official source, available minutes after filing, and every signal links back to its exhibit on sec.gov. Call transcripts (FMP) remain an optional input; speaker- and Q&A-based features run only on those.

Earnings releases and calls are the richest public source of corporate intent. Executives disclose revenue targets, margin expectations, and strategic direction. Analysts probe for weakness. The language is deliberate, the stakes are real, and every transcript is public record.

ECIS turns that language into structured intelligence, not by trusting a single model, but by orchestrating multiple readers that challenge each other, catch each other's blind spots, and build trust through validated outcomes.

---

## How It Thinks:

ECIS doesn't just extract. It reasons, verifies, and learns.

**Four Readers, One Signal**

Every document chunk runs through four independent lenses:

1. **Keyword Reader** — Fast, interpretable pattern matching against a curated financial taxonomy. The permanent baseline that every other reader must beat to justify its existence.
2. **FinBERT Reader** — Financial sentiment analysis via a domain-specific transformer. Catches tone and framing that keywords miss.
3. **NER Reader** — Extracts the specifics: company names, dollar amounts, percentages, dates. Attaches the numbers to the narrative.
4. **LLM Reader** — Deep reasoning powered by chain-of-thought prompting, dynamic few-shot retrieval, cross-quarter temporal context, self-consistency decoding, and multi-turn verification. The heavy hitter that earns its compute cost.

**Intelligent Routing:**

Not every chunk deserves an LLM call. The orchestration agent classifies each chunk and routes intelligently:

| Category | What it means | Where it goes |
| --- | --- | --- |
| **A** | Both readers agree with confidence | LLM confirms |
| **B** | Ambiguous, one reader flagged | LLM reasons deeply |
| **C** | Readers disagree | Conflict resolution |
| **D** | Nothing detected | Skip entirely |

Goal: send only guidance-bearing chunks to the LLM. *Unverified:* the earlier "60–80% fewer LLM calls" claim has not been measured on earnings releases; the first live run (Nov 2026) routed ~87% of release chunks to the LLM. See [docs/audit/phase0-audit.md](docs/audit/phase0-audit.md).

**Self-Consistency Verification:**

The same extraction runs at three temperatures. If the answer holds across all three, the signal is robust. If it drifts, the evidence isn't strong enough. When passes diverge completely, the system exercises disciplined restraint; it withholds the signal rather than committing noise to the decision log.

**Multi-Turn Verification:**

After self-consistency approves a signal, the model argues against its own answer. "You said guidance was raised. Are you sure? Could this be maintenance with optimistic framing?" Only signals that survive self-critique enter the decision log.

---

## How It Learns:

This is what makes ECIS genuinely different. It doesn't just extract; it grades itself and adapts.

**The Decision Scorecard:**

Every signal is pre-registered in an append-only, immutable log before outcomes are known. No retroactive adjustments. No cherry-picking. After 30, 90, and 180 days, the Scorecard checks what actually happened:

- Brier Score — How accurate were the predictions?
- Skill Score — Did the LLM actually beat keyword matching?
- Calibration Error — When we said 80% confident, were we right 80% of the time?
- Murphy Decomposition — Is the error fixable (calibration) or fundamental (resolution)?
- Information Ratio — Would acting on these signals have made money?

**Three Feedback Loops:**

1. Confidence Calibration — The watchdog detects when stated confidence drifts from observed accuracy and recalibrates automatically. Future signals display earned trust, not raw model confidence.
2. Extraction Routing — The learning graph analyzes missed signals and adjusts which chunks get sent to the LLM. Too aggressive? Loosen thresholds. Too conservative? Tighten them.
3. Reader Trust — The vindication aggregator tracks which readers win in conflicts and shifts triangulator weights accordingly. Proven readers gain influence. Unreliable ones lose it.

Every cycle, the system gets a little more honest, a little more efficient, and a little harder to fool.

---

## Results:

Guidance extraction (Llama 3.1 8B) scored against a gold set of 60 documents from 29 companies, split by company: 38 test documents (19 companies) and 22 dev documents (10 companies). Full tables, error analysis and definitions: [docs/results.md](docs/results.md). Reproduce with `make eval` (runs the pipeline), or `make score` (scoring only, no LLM calls).

Headline match = same metric, same period, values within ±0.5%. 95% intervals come from 2,000 company-level bootstrap resamples.

| Run | Sys / Ref / Matched | Precision | Recall | F1 |
| --- | --- | --- | --- | --- |
| **Test, v1 — clean held-out** | 105 / 205 / 48 | 0.457 (0.35–0.60) | 0.234 (0.14–0.34) | **0.310** (0.21–0.41) |
| Test, v1.1 — after error diagnosis | 165 / 205 / 63 | 0.382 (0.29–0.49) | 0.307 (0.23–0.40) | 0.341 (0.26–0.43) |
| Dev, v1 — tuned on | 128 / 170 / 65 | 0.508 (0.32–0.66) | 0.382 (0.24–0.53) | 0.436 (0.29–0.54) |
| Dev, v1.1 — tuned on | 137 / 170 / 74 | 0.540 (0.38–0.67) | 0.435 (0.33–0.55) | 0.482 (0.36–0.57) |

- **v1 test (F1 0.310) is the only held-out estimate.** The test set was not used for anything before this run.
- **v1.1 test is not held out.** The v1.1 fixes came from diagnosing why 9 test documents produced no items. They are general rules (bare-year periods, fiscal-year naming, table headers, mixed-scale values) and were measured on dev before the single v1.1 test run. On test, v1.1 raised recall but lowered precision.
- **Dev numbers are optimistic.** Earlier fix rounds used dev documents (NVDA and CRM). Excluding those two companies, dev F1 is 0.385 for v1 and 0.411 for v1.1.
- On the lenient level (period and values only), v1 test F1 is 0.439. Strict (adding GAAP / non-GAAP basis) equals headline on test.
- Cost on test is about $0.0008 per filing, with 26 LLM calls per filing. v1.1 latency is p50 61 s and p95 159 s per filing.

**Reference labels.** The reference labels were produced by a larger LLM (DeepSeek-V4-Pro), and a human checked a sample of 60 of them. The checks covered whether the guidance is forward-looking, the numbers, and the period:

- **55 of 60 labels were confirmed fully correct (0.917, 95% CI 0.819–0.964).** The 5 labels that got a "not sure" answer count as not confirmed. Counting only the 55 decided labels, 55 of 55 were correct.
- **Miss rate: 1.2% (1 of 82 sampled unlabelled numeric sentences, 95% CI 0.2–6.6%).**
- Adjusting for reference error, v1 test recall is at most 0.255 and precision at most 0.571. Both are upper bounds.

Details are in [docs/eval/dataset.md](docs/eval/dataset.md).

## Known limitations:

The open issues are logged in [docs/audit/phase0-audit.md](docs/audit/phase0-audit.md). The main ones:

- **Period errors introduced in v1.1 (T4):**
  - Quarter forms like "3Q 2026" are read as full-year periods.
  - Full-year guidance can pick up a quarter period from a multi-column header.
  - This is the main cause of the precision drop on test. It is not fixed, and any fix will be measured on dev.
- **Guidance with no stated period is dropped.** The pipeline does not guess a period, so one test document still produces nothing.
- **Count metrics can get the wrong unit.** A count stated in "million" (for example, subscribers) is stored as USD million.
- **Verification covered only some fields.** The human check covered future, numbers and period. Metric, basis, segment-vs-consolidated scope and growth-vs-level were not checked (V1–V5), so the headline and strict scores partly depend on reference fields nobody verified.
- **Small sample.** With 19 test companies, the confidence intervals are wide and overlap between v1 and v1.1.
- **Routing's recall cost is unmeasured.** Section-aware routing cut the chunks sent to the LLM from 126 to 38 (about 70%). That was measured on the 6 development filings of the second live run (audit P1). How many guidance items are lost in skipped chunks has not been measured on held-out filings.

---

## Repository:

| Path | Role |
| --- | --- |
| [`src/ecis/`](src/ecis/) | Installable package. CLI: `python -m ecis.main`. See the [package README](src/ecis/README.md). |
| [`docs/`](docs/) | System documentation. Start at [docs/README.md](docs/README.md). |
| [`docs/architecture/`](docs/architecture/) | Architecture and pipeline diagrams. |
| [`docs/artifacts/`](docs/artifacts/) | Artifacts and other reference files. |
| [`data/`](data/) | How earnings releases are fetched, stored, and transformed. |
| [`tests/`](tests/) | Unit tests (`pytest`). |
| [`pyproject.toml`](pyproject.toml) | Package metadata and pytest `pythonpath`. |
| [`requirements.txt`](requirements.txt) | Runtime and test dependencies. |

## Package (`src/ecis/`):

| Path | Role | Docs |
| --- | --- | --- |
| [`ingestion/`](src/ecis/ingestion/) | EDGAR and FMP fetchers | [data/README.md](data/README.md) |
| [`preprocessing/`](src/ecis/preprocessing/) | Clean, normalise, chunk, validate | [data/layer.md](data/layer.md) |
| [`embedding/`](src/ecis/embedding/) | MiniLM embeddings; ChromaDB stores | [embedding/README.md](src/ecis/embedding/README.md) |
| [`config/`](src/ecis/config/) | Settings and keyword taxonomy | [running-the-pipeline.md](docs/running-the-pipeline.md) |
| [`schemas/`](src/ecis/schemas/) | Signal and graph state | [extraction.md](docs/extraction.md) |
| [`readers/`](src/ecis/readers/) | Keyword, FinBERT, NER, LLM | [extraction.md](docs/extraction.md) |
| [`extraction/`](src/ecis/extraction/) | Triangulate, dedup, vindicate | [extraction.md](docs/extraction.md) |
| [`graphs/`](src/ecis/graphs/) | Pipeline, conflict, watchdog, learning | [orchestration.md](docs/orchestration.md) |
| [`scoring/`](src/ecis/scoring/) | Outcomes and Scorecard | [scoring-and-feedback.md](docs/scoring-and-feedback.md) |
| [`db/`](src/ecis/db/) | SQLite, ticker registry, HITL | [db/README.md](src/ecis/db/README.md) |
| [`dashboard/`](src/ecis/dashboard/) | Streamlit | [interfaces.md](docs/interfaces.md) |
| [`api/`](src/ecis/api/) | FastAPI | [interfaces.md](docs/interfaces.md) |
| [`notebooks/`](src/ecis/notebooks/) | Colab / Ollama | [models-and-colab.md](docs/models-and-colab.md) |
| [`scripts/`](src/ecis/scripts/) | Align signals; sample outcomes | [running-the-pipeline.md](docs/running-the-pipeline.md) |
| [`main.py`](src/ecis/main.py) | CLI | [running-the-pipeline.md](docs/running-the-pipeline.md) |

End-to-end flow: [docs/workflow.md](docs/workflow.md).
