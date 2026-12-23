# K1 — The scorer defines four severity tiers; its own baseline makes "Low" mathematically unreachable

**Date:** 2026-12-23 · **Component:** `scripts/regulatory-intel/workflow.dev.json` (`Keyword Analysis &
Urgency Scoring` node, `determineImpactLevel()`) · **DB:** local `mycroft_intelligence` @ `localhost:5431`

## The bug

`impact_level` has four documented values — `Critical`/`High`/`Medium`/`Low` — enforced by a DB
check constraint, read throughout the system (alert gating since H1, the dashboard's severity
breakdown since D1, the daily digest since J1, the alert email itself). Live, across the whole
table (411 rows), the real distribution is:

| Critical | High | Medium | Low |
|---|---|---|---|
| 33 | 98 | 280 | **0** |

Zero. Not "rare" — structurally impossible. `calculateBasicUrgency()` starts every item at a
baseline score of 5 and only ever adds points; it never subtracts, so **5 is the minimum possible
`urgency_score` for any item, no matter how little signal it contains**. `determineImpactLevel()`
then buckets `Medium` as `urgencyScore >= 5`. The floor and the threshold are the same number: an
item that trips zero urgency keywords — the exact case the "Low" tier exists to describe — is
*already* at the score that qualifies it for "Medium" the instant it's computed. There is no score
value a genuinely low-signal item could ever land on that isn't already `>= 5`.

```js
function determineImpactLevel(urgencyScore, isEnforcement, isFraud) {
  if (urgencyScore >= 9 || isFraud) return 'Critical';
  if (urgencyScore >= 7 || isEnforcement) return 'High';
  if (urgencyScore >= 5) return 'Medium';   // <- baseline score already satisfies this
  return 'Low';                              // <- dead code, unreachable
}
```

## Why this matters

Every consumer of `impact_level` built since — D1's dashboard breakdown, H1/I1/J1's alert gating,
the daily digest's stat cards, the alert email's summary counts — implicitly assumes `Low` is a
real, populated tier representing genuinely routine items. It never has been. Every item with no
real urgency signal at all gets the same `Medium` label and the same visual/alerting weight as an
item that tripped one or two real keyword triggers, which defeats the purpose of having four tiers
instead of three: a "Low" filter anywhere in the system (dashboard, email client-side filter, a
future report section) silently returns nothing, not because there's nothing low-priority, but
because the label can never be assigned.

## The fix

```diff
 function determineImpactLevel(urgencyScore, isEnforcement, isFraud) {
   if (urgencyScore >= 9 || isFraud) return 'Critical';
   if (urgencyScore >= 7 || isEnforcement) return 'High';
-  if (urgencyScore >= 5) return 'Medium';
+  if (urgencyScore >= 6) return 'Medium';
   return 'Low';
 }
```

A one-character change. Baseline-score items (no urgency keyword fired) now correctly fall through
to `Low`; anything with even one real urgency signal (score 6+, i.e. at least the smallest
available boost, +1) still qualifies as `Medium`; the `High`/`Critical` thresholds and their
`isEnforcement`/`isFraud` OR-conditions are completely untouched.

## Verification

Checked for a subtle trap before trusting a simple "count rows at score 5" query: `isEnforcement`
and `isFraud` are computed from a *broader* keyword list (`extractKeywords`'s `enforcement`
category includes `violation`/`sanctioned`/`charged`/`settled`; `fraud` includes
`misrepresentation`/`ponzi`/`insider trading`/`scheme`) than the *narrower* list
`calculateBasicUrgency` checks for its own score boosts (`enforcement`/`penalty`/`fine` only;
`fraud`/`manipulation` only). That asymmetry means a handful of score-5 rows DO have
`isEnforcement`/`isFraud` true (matched on a word outside the score-boost list) — confirmed live:

```sql
SELECT
  COUNT(*) FILTER (WHERE urgency_score = 5 AND is_enforcement = false AND keyword_matches->>'fraud' != 'true') AS would_become_low,
  COUNT(*) FILTER (WHERE urgency_score = 5 AND (is_enforcement = true OR keyword_matches->>'fraud' = 'true')) AS stays_elevated_via_or_condition,
  COUNT(*) FILTER (WHERE urgency_score >= 6) AS unaffected_rows
FROM regulatory_feeds;
```

Result: `234 | 6 | 171` (sums to 411, the full table). The fix only changes the `Medium` branch's
own threshold — it doesn't touch, and runs strictly after, the `isEnforcement`/`isFraud` OR-checks
in the `if`/`else if` chain, so those 6 rows are resolved to `High`/`Critical` before the `Medium`
line is ever reached, exactly as before. **234 rows move from `Medium` to `Low`, 6 rows are
unaffected (already correctly elevated via the OR-conditions), 171 rows (score >= 6) are untouched
— a clean partition, 0 rows change in any way other than the intended one.**

`python3 -c "json.load(...)"` on the patched `workflow.dev.json` — parses clean, 23 nodes (unchanged
count). `git diff` confirms the change touches exactly this one line.

## What's NOT touched

`calculateBasicUrgency()`'s scoring logic, the `High`/`Critical` thresholds, the
`isEnforcement`/`isFraud` OR-conditions, `extractKeywords()`, and every downstream consumer
(`High Priority Filter`, `Layer 2 - LLM Re-Score`, `Generate Email`, `Generate HTML Report`,
`Regulatory_QA/backend/app/crud.py`'s `get_stats()`) are all untouched — they already correctly read
whatever `impact_level` says; this fix only corrects what `impact_level` is allowed to say in the
first place. The keyword-list asymmetry noted above (narrower score-boost lists vs. broader
category lists) is a separate, smaller inconsistency, not fixed here — it affects which of the 6
edge-case rows get flagged `isEnforcement`/`isFraud`, not whether `Low` is reachable, and changing
it would require reconciling two independently-tuned keyword lists, a different and more invasive
change than this week's scope.
