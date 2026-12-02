# H1 — Alert filter gates on `urgency_score`, not `impact_level`: Critical items silently never alert

**Date:** 2026-12-02 · **Component:** `scripts/regulatory-intel/workflow.dev.json` (`High Priority Filter` node) ·
**DB:** local `mycroft_intelligence` @ `localhost:5431`

## The bug

The `High Priority Filter` IF node — the sole gate deciding whether a feed item reaches
`Generate Email` and gets an alert sent — checked only:

```json
"conditions": {
  "number": [
    { "value1": "={{$json.urgency_score}}", "operation": "larger", "value2": 6 }
  ],
  "boolean": [
    { "value1": "={{$json.llm_downgrade}}", "value2": false }
  ]
},
"combineOperation": "all"
```

It never looked at `impact_level`, the field D1/F1/G1 all treat as the authoritative severity
signal. The keyword scorer's `determineImpactLevel()` can independently mark an item
`impact_level: 'Critical'` off a broader fraud-keyword list ("ponzi", "insider trading",
"scheme", "manipulation") than the narrower list that bumps `urgency_score` ("fraud",
"manipulation"). So an item can be genuinely Critical while `urgency_score` sits at the scorer's
baseline of 5 or 6 — below the `> 6` gate — and never alerts, with no error anywhere.

## Why this matters

Live, on the real `mycroft_intelligence` DB (411 rows): comparing the old gate
(`urgency_score > 6`) to `impact_level IN ('Critical', 'High')`:

| | old gate passes | new gate passes | newly included | newly excluded |
|---|---|---|---|---|
| count | 119 | 131 | 12 | 0 |

All 12 newly-included rows are real SEC/FINRA/CFTC items that were previously silently dropped,
including 6 `Critical`-impact items at `urgency_score` 5–6:

- "SEC Charges 21 Individuals With Alleged Wide-Reaching Insider Trading Scheme" (id 153, score 5)
- "Illinois investment advisor indicted in $4M Ponzi fraud scheme" (id 322, score 6)
- "SEC charges unregistered advisor with fraud over fake credentials..." (id 326, score 6)
- "SEC Scorches New Mexico Investment Advisers for Allegedly Defrauding..." (id 356, score 6)
- "Requirement To Identify All Real Parties in Interest to a Third Party..." (id 364, score 6)
- "Request for Comment on the Extension of Standard Futures Contracts..." (id 115, score 6)

plus 6 `High`-impact items at score 5–6 (ids 1008, 338, 347, 483, 555, 112). Zero rows that
alerted under the old gate stop alerting under the new one (`newly_excluded = 0`) — this is a
strict widening, not a tradeoff. This is the exact "Critical item never alerts" failure mode the
alerting feature exists to prevent, reached via a different root cause than B6's off-by-one: not
a boundary bug in the score, but the gate checking the wrong field entirely.

## The fix

`workflow.dev.json`, `High Priority Filter` node — replace the `urgency_score > 6` numeric
condition with a string condition on `impact_level`, keeping the existing `llm_downgrade`
exclusion and `combineOperation: "all"`:

```diff
         "conditions": {
-          "number": [
-            {
-              "value1": "={{$json.urgency_score}}",
-              "operation": "larger",
-              "value2": 6
-            }
+          "string": [
+            {
+              "value1": "={{$json.impact_level}}",
+              "operation": "regex",
+              "value2": "^(Critical|High)$"
+            }
           ],
           "boolean": [
             {
               "value1": "={{$json.llm_downgrade}}",
               "value2": false
             }
           ]
         },
         "combineOperation": "all"
```

`combineOperation: "all"` is unchanged, so the `llm_downgrade` exclusion still applies exactly as
before — only the severity check it's ANDed with changed. The `n8n-nodes-base.if` v1 node's
`regex` string operation is already used elsewhere in this same workflow (`Filter Valid Content`
uses the `string` condition group with a different operation), confirming the schema is valid for
this node's `typeVersion`.

## Verification

Ran both the old and new gate predicates directly against the live DB (`regulatory_feeds`, 411
rows): old gate passes 119 rows, new gate passes 131, a strict superset (12 newly included, 0
newly excluded). Printed the 12 newly-included rows individually and confirmed they're real
SEC/FINRA/CFTC items, not fixture noise — matching the 6 Critical items flagged during
investigation exactly, plus 6 additional High-impact items the same root cause affects.
`python3 -c "json.load(...)"` on the patched `workflow.dev.json` — parses clean, 23 nodes
(unchanged count), and the node's single downstream connection (`Generate Email`) is untouched.

## What's NOT touched

`determineImpactLevel()` and the urgency-scoring keyword lists themselves (G1/D1/F1's domain —
out of scope here; this fix changes which field gates alerting, not how either field is
computed). The `llm_downgrade` exclusion, `Generate Email`, and every other node in the workflow
are untouched. The HTML report path (confirmed separately to already include these items) is
unaffected — this fix only changes the proactive-email gate.
