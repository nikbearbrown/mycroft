# Gate test demonstration: n8n-risk-management-agent

Date: 2026-12-24. Scratch trees only; nothing under this repository's data, logs or reports is touched. ripgrep stand-in used for rg (see the script's header).

| Gate | Scratch tree | The recipe's own test | This script | Finding |
|---|---|---|---|---|
| 1 Source gate | no recipe file and no workflow at all | passes (exit 0) | fails | the recipe's test exits 0 although the gate's condition is broken: it cannot fail here |
| 2 Scope gate | a run envelope that declares live mode and approves live calls, with no approval record | passes (exit 0) | fails | the recipe's test exits 0 although the gate's condition is broken: it cannot fail here |
| 3 Data-shape gate | one raw JSON file that is not valid JSON, beside a valid one in each folder the test searches | passes (exit 0) | fails | the recipe's test exits 0 although the gate's condition is broken: it cannot fail here |
| 4 Script-readiness gate | no step script exists, and the recipe's step-level [TODO: DEV] markers are gone (only the gate's own test text still contains the string) | passes (exit 0) | fails | the recipe's test exits 0 although the gate's condition is broken: it cannot fail here |
| 5 Approval gate | a log that records a live call, no approval record, and no [TODO: APPROVE] marker left except inside the gate's own test text | passes (exit 0) | fails | the recipe's test exits 0 although the gate's condition is broken: it cannot fail here |
| 6 Report gate | every report and log present under the run's date (nothing is missing) | fails (exit 1) | passes | the recipe's test fails although every file the gate asks about is present: it cannot pass |

The recipe is not edited by this contribution, so these tests stay as written; this file records what they do.
