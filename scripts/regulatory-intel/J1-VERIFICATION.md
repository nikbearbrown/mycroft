# J1 — The daily HTML digest's own "High Priority" stat still gates on `urgency_score`, not `impact_level`

**Date:** 2026-12-15 · **Component:** `scripts/regulatory-intel/workflow.dev.json` (`Generate HTML Report` node) ·
**DB:** local `mycroft_intelligence` @ `localhost:5431`

## The bug

H1 (2026-12-02, commit `ea887d4`) established `impact_level IN ('Critical','High')` as the
authoritative definition of "high priority" for this pipeline — it's what actually gates alert
emails now. I1 (2026-12-07, commit `57f260c`) caught the Layer 2 LLM re-score node still using the
old `urgency_score > 6` gate and fixed it to match.

This node — `Generate HTML Report`, which builds the daily `mycroft-report-<date>.html` digest
(saved to disk via `Read/Write Files from Disk`, and returned as the pipeline's JSON summary) — was
never updated either, and D1 (2026-11-03) didn't touch it: D1 fixed a completely different
component (`Regulatory_QA/backend/app/crud.py`'s `get_stats()` API endpoint, the web dashboard),
not this n8n node's self-contained report generator. Two independent "high priority" counters in
this system, both diagnosed as the same stale-threshold bug at different times, in different files:

```js
const highPriority = items.filter(i => i.json.urgency_score > 6);
```

`highPriority` feeds five places in this one node: the "High Priority" stat card number, the "🔥
High Priority Items" section header count, the section's item list (first 10), and the
`high_priority` field in the JSON summary returned alongside the HTML file — all five inherit the
fix from this single filter definition, the same way the alert gate fix in H1 propagated.

## Why this matters

The digest an operator reads every day shows a "High Priority" count and item list that doesn't
match which items actually triggered (or will trigger) an alert email via `High Priority Filter` —
the exact inconsistency D1 flagged for the web dashboard, reproduced here independently in the
emailed/saved report. An item sitting at `impact_level: 'High'` but `urgency_score` 5 or 6 (exactly
the class of row H1 was written to rescue) is a real alert the operator receives by email, but it's
invisible in this report's "High Priority" section and undercounted in its stat card — the report
looks calmer than reality.

Live, on the real `mycroft_intelligence` DB (411 rows):

| | old gate (`urgency_score > 6`) | new gate (`impact_level IN ('Critical','High')`) |
|---|---|---|
| counted as "High Priority" | 119 | 131 |

12 rows move from "actually alerts, invisible in the report" to "actually alerts, shown in the
report" — a strict superset, **0 rows newly excluded**. Cross-checked by id: the 12 newly-covered
rows (112, 115, 153, 322, 326, 338, 347, 356, 364, 483, 555, 1008) are identical to H1's and I1's
own reported 12 rows — same underlying dataset, same discrepancy, third place it's been found.

## The fix

```diff
-const highPriority = items.filter(i => i.json.urgency_score > 6);
+const highPriority = items.filter(i => i.json.impact_level === 'Critical' || i.json.impact_level === 'High');
```

A single-line fix — `highPriority` is computed once and reused everywhere downstream in this node,
unlike I1 (two separate nodes, two separate copies of the condition). Confirmed by reading every
usage (`grep` for `highPriority` inside the node's code): the stat-card number, the section count,
the section's rendered item list, and the JSON summary's `high_priority` field all read from this
one array, so the one-line change is sufficient.

## Verification

Ran the comparison query directly against the live DB (`mycroft_intelligence` @ `localhost:5431`,
411 rows), same methodology as H1/I1/D1 — comparing the old and new gate definitions and confirming
the row-level overlap, not just the counts:

```sql
SELECT
  COUNT(*) FILTER (WHERE urgency_score > 6) AS old_highpriority_gate,
  COUNT(*) FILTER (WHERE impact_level IN ('Critical','High')) AS new_impact_gate,
  COUNT(*) FILTER (WHERE urgency_score > 6 AND impact_level NOT IN ('Critical','High')) AS old_only_false_positive,
  COUNT(*) FILTER (WHERE urgency_score <= 6 AND impact_level IN ('Critical','High')) AS new_only_missed_by_old
FROM regulatory_feeds;
```

Result: `119 | 131 | 0 | 12`. `old_only_false_positive = 0` confirms this is a strict superset, not
a reshuffle — nothing the old gate counted stops being counted. `python3 -c "json.load(...)"` on the
patched `workflow.dev.json` parses clean, 23 nodes (unchanged count), and a direct `grep` confirms
the diff touches exactly this one line.

## What's NOT touched

`critical` (already correctly reads `impact_level === 'Critical'`), `enforcement`, `crypto`,
`withDeadlines`, `categoryCount`/`topCategories`, `sourceStats`, and all HTML/CSS templating are
untouched — only `highPriority`'s filter condition changed. `High Priority Filter` (H1), `Layer 2 -
LLM Re-Score` (I1), and `Regulatory_QA/backend/app/crud.py`'s `get_stats()` (D1) are untouched —
this is a fourth, independent sibling of the same root inconsistency, not a re-fix of any of them.
