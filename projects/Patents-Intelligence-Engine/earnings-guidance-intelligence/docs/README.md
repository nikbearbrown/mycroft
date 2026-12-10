# ECIS documentation

**ECIS** (Earnings Call Intelligence Signals) is a financial intelligence system that turns company earnings releases (SEC 8-K Item 2.02 exhibits) into structured, confidence-scored guidance and then grades every signal against what the market actually did.

The pages below are the map of that system. If this is your first time here, start with the workflow. Otherwise, feel free to open whichever section you need.


| #   | Document                                                        | Contents                                                                                                              |
| --- | --------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| 1   | [workflow.md](workflow.md)                                      | End-to-end workflow, data flow, and agent loops                                                                       |
| 2   | [running-the-pipeline.md](running-the-pipeline.md)              | Environment, CLI, and how to run every command                                                                        |
| 3   | [data/](../data/)                                               | Fetching, data flow, and data layer ([README](../data/README.md), [flow](../data/flow.md), [layer](../data/layer.md)) |
| 4   | [extraction.md](extraction.md)                                  | Signal schema, four readers, triangulation, deduplication                                                             |
| 5   | [orchestration.md](orchestration.md)                            | LangGraph pipeline, escalation A/B/C/D, conflict resolution                                                           |
| 6   | [scoring-and-feedback.md](scoring-and-feedback.md)              | Outcomes, Scorecard metrics, watchdog, learning graph, HITL                                                           |
| 7   | [interfaces.md](interfaces.md)                                  | Streamlit dashboard and FastAPI                                                                                       |
| 8   | [models-and-colab.md](models-and-colab.md)                      | Llama 3.1 8B vs Mistral Nemo 12B, hosted backend, Ollama/Colab                                                                            |
| 9   | [src/ecis/db/README.md](../src/ecis/db/README.md)               | SQLite databases and tables                                                                                           |
| 10   | [src/ecis/embedding/README.md](../src/ecis/embedding/README.md)| ChromaDB collections                                                                                                  |
| 11   | [audit/phase0-audit.md](audit/phase0-audit.md)                  | Open issues and Phase 0 audit list                                                                                    |
| 12   | [eval/dataset.md](eval/dataset.md)                              | Gold-set companies, selection criteria, dev/test split, biases                                                        |
| 13   | [eval/labelling-guide.md](eval/labelling-guide.md)              | Rules for labelling guidance items                                                                                    |




---

## Visuals:


| Folder                         | Contents                                                                                                                   |
| ------------------------------ | -------------------------------------------------------------------------------------------------------------------------- |
| [architecture/](architecture/) | [System](architecture/ecis_system_architecture.png) and [data flow](architecture/ecis_data_flow_architecture.png) diagrams |
| [artifacts/](artifacts/)       | Artifacts and other reference files                                                                       |




---

## Code map:


| Area      | Package                                                                                                                                          |
| --------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| CLI       | `src/ecis/main.py`                                                                                                                               |
| Config    | `src/ecis/config/`                                                                                                                               |
| Data      | `src/ecis/ingestion/`, `src/ecis/preprocessing/`, `src/ecis/embedding/` — [data/](../data/), [embedding README](../src/ecis/embedding/README.md) |
| Readers   | `src/ecis/readers/`                                                                                                                              |
| Combine   | `src/ecis/extraction/`                                                                                                                           |
| Graphs    | `src/ecis/graphs/`                                                                                                                               |
| Scorecard | `src/ecis/scoring/`                                                                                                                              |
| UI / API  | `src/ecis/dashboard/`, `src/ecis/api/`                                                                                                           |
| Storage   | `src/ecis/db/` — [db README](../src/ecis/db/README.md)                                                                                           |
| Tests     | `tests/`                                                                                                                                         |


