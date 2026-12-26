# portfolio-intelligence-agent-complete-with-rag: steps 1 to 6 (sample mode)

Run everything: `python3 scripts/tools/portfolio-intelligence-agent-complete-with-rag-run-sample.py`
Tests: `python3 scripts/tools/portfolio-intelligence-agent-complete-with-rag-self-test.py`
Parity and self-test need `node`. No step makes a live call, sends an email or appends to a data file.

## What the run shows about the committed workflow export
| Loaded input | Reaches the email | Reaches the model request |
|---|---|---|
| price quotes | yes | no |
| portfolio history | no | no |
| daily summaries | no | no |
| knowledge notes | no | no |

- **Daily return.** `Parse Summaries CSV` computes it; `Calculate Daily Return` computes it again from
  `Calculate Portfolio Metrics` and receives no file, so the email shows 0.00.
- **History.** `Build Portfolio Analysis` looks for a file, but its input is the parsed rows.
- **Model request.** The body is a fixed string.
- **Notes.** Seven are retrieved; `rag_used` is read from an item that does not carry it.
- **Failed price fetch.** The holding leaves the total with no flag.
- **Knowledge updates.** `kb_update_csv` is built; no node writes it.

## Limits
n8n was not run. The wiring results assume a file-read node keeps the incoming JSON and a code node
passes on only what it returns. The live workflow may differ from the export. All sample data is
invented. Nothing here is investment advice. The recipe is unedited and still DRAFT.
