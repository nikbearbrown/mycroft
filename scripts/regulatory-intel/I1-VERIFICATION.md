# I1 — H1 unlocked 12 items for alerting, but the Layer 2 LLM re-score node still gates on the old field

**Date:** 2026-12-07 · **Component:** `scripts/regulatory-intel/workflow.dev.json` (`Layer 2 - LLM Re-Score` node) ·
**DB:** local `mycroft_intelligence` @ `localhost:5431`

## The bug

H1 (2026-12-02, commit `ea887d4`) changed `High Priority Filter` to gate alerting on
`impact_level IN ('Critical','High')` instead of `urgency_score > 6`, specifically so that 12
items sitting at baseline `urgency_score` (5–6) but genuinely `Critical`/`High` impact would start
alerting. Nobody updated the sibling `Layer 2 - LLM Re-Score` node to match — it still decides
which items get an Ollama-based false-positive review with the pre-H1 condition:

```js
// Only spend an LLM call on items that would actually trigger the alert
// path (High Priority Filter gates on urgency_score > 6) — no need to
// review items that were never going to alert in the first place.
if (json.urgency_score > 6) {
```

Net effect: the exact 12 items H1 unlocked now reach the alert path (correct, per H1) but are
never selected for LLM re-scoring — they fall through to the `llm_reviewed: false,
llm_downgrade: false` branch unconditionally. Since `High Priority Filter`'s `llm_downgrade`
exclusion can never fire for an item that was never reviewed, these items are now **structurally
guaranteed to always alert**, with zero chance of ever being caught as a keyword-scorer false
positive — unlike every other alerting item, which gets the full C2/C3 LLM safety check.

## Why this matters

C2/C3 exist specifically to stop keyword-misfire noise (an incidental "fraud"/"Ponzi"/"insider
trading" keyword match on an otherwise routine item) from spamming alert emails. This stale gate
silently carves out an exception for precisely the rows H1 just made alert-eligible — fraud/Ponzi/
insider-trading keyword hits at borderline urgency scores, the category *most* prone to keyword-
match false positives — removing their one safety net at the exact moment H1 made them newly
alert-eligible. A genuine false positive among those 12 rows would now alert with no possibility
of being downgraded, ever.

Live, on the real `mycroft_intelligence` DB (411 rows): the old gate (`urgency_score > 6`) selects
119 rows for LLM review; the rows that actually alert post-H1 (`impact_level IN
('Critical','High')`) number 131 — a 12-row gap, exactly H1's own "12 newly included" rows (6
Critical, 6 High, per `H1-VERIFICATION.md`), confirmed to be the same rows.

## The fix

`workflow.dev.json`, `Layer 2 - LLM Re-Score` node's `jsCode` — match the re-score gate to H1's
alert gate:

```diff
-  // Only spend an LLM call on items that would actually trigger the alert
-  // path (High Priority Filter gates on urgency_score > 6) — no need to
-  // review items that were never going to alert in the first place.
-  if (json.urgency_score > 6) {
+  // Only spend an LLM call on items that would actually trigger the alert
+  // path (High Priority Filter gates on impact_level Critical/High, see H1) —
+  // no need to review items that were never going to alert in the first place.
+  if (json.impact_level === 'Critical' || json.impact_level === 'High') {
```

Everything downstream of the condition (the Ollama call, fail-open error handling, the
`llm_reviewed`/`llm_downgrade` fields written back) is untouched — only which items enter the
branch changes.

## Verification

Ran the gate-comparison query directly against the live DB, before and after reasoning about the
fix (the fix is a pure code change in an n8n node, not something this session can execute without
a running n8n instance, so verification is against the real stored data the node would operate
over — the same approach H1 itself used):

| | old gate (`urgency_score > 6`) | new gate (`impact_level IN ('Critical','High')`) |
|---|---|---|
| rows selected for LLM review | 119 | 131 |

12 rows move from "alerts but never reviewed" to "alerts and reviewed" — a strict superset, **0
rows newly excluded** from review (nothing that was reviewed before stops being reviewed). The 12
newly-covered rows are confirmed identical to H1's own reported 12 newly-included rows (ids 153,
322, 326, 356, 364, 115, 1008, 338, 347, 483, 555, 112 — see `H1-VERIFICATION.md`). `python3 -c
"json.load(...)"` on the patched `workflow.dev.json` — parses clean, 23 nodes (unchanged count).

## What's NOT touched

The Ollama prompt template, `detectTriggers()`, the fail-open error handling, and the
`llm_reviewed`/`llm_verdict`/`llm_downgrade` output fields are all untouched — only the gate
condition deciding which items enter the review branch changed. `High Priority Filter` (H1's own
fix) and `determineImpactLevel()`/`calculateBasicUrgency()` (G1/D1's domain) are untouched. This
is purely a case of one node's gate not being updated when a sibling node's gate changed — the
same class of bug as C3 (a downstream node reading a stale field after an upstream node started
producing a corrected one), just discovered one layer earlier in the pipeline this time.
