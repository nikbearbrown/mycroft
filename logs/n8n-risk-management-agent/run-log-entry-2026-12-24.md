## 2026-12-24: n8n-risk-management-agent: steps 1 to 6 and a gate check that can fail (sample mode)

- **Recipe:** `recipes/n8n-risk-management-agent.md` (unedited; still DRAFT, `todos_open: 6`).
- **Inputs:** twelve frozen sample sets (five derived from this repository's Portfolio Dashboard and Portfolio Price Fetcher samples, seven invented odd hands), SHA-256 in `data/raw/n8n-risk-management-agent/sample/manifest.json`.
- **Outputs:** provenance record; ingest, validate and quality-check files per set; a risk output for each of the nine sets that reached step 5; `parity-check.json`; a report and an agent log for all twelve sets; the gate-test demonstration; self-test results.
- **Result:** the Python port equals the workflow's own JavaScript (Node) on 824 runs (672 identical, 152 both throwing the same message, 0 different); 45 positions scored, 3 sets stopped (two at step 3, one at step 4); the six gate checks hold on the run and fail on an empty tree; five of the recipe's six gate tests exit 0 when their condition is broken and the sixth exits 1 when everything is present; self-test 56 of 56 (34 deliberate breaks).
- **Open:** no live call and no approval record; the recipe's TODOs and status are for a maintainer to close; the model's reply is declined, so `ai_analysis` reads "Analysis pending". See `logs/n8n-risk-management-agent/README-steps-1-to-6-and-gate-check.md`.
