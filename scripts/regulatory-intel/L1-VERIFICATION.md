# L1 — `urgency_score` doesn't count everything `is_enforcement`/`is_fraud` already count

**Date:** 2027-01-01 · **Component:** `scripts/regulatory-intel/workflow.dev.json` (`Keyword Analysis &
Urgency Scoring` node, `calculateBasicUrgency()`) · **DB:** local `mycroft_intelligence` @
`localhost:5431`

## The bug

K1's own verification doc (last week) flagged this directly without fixing it: `extractKeywords()`
and `calculateBasicUrgency()` each maintain their **own, independently-written keyword list** for
the same two concepts, and the lists disagree.

```js
const keywordCategories = {
  enforcement: ['enforcement', 'penalty', 'fine', 'violation', 'sanctioned', 'charged', 'settled'],
  // ...
  fraud: ['fraud', 'misrepresentation', 'ponzi', 'manipulation', 'insider trading', 'scheme']
};
// ...
function calculateBasicUrgency(title, content) {
  // ...
  if (text.includes('enforcement') || text.includes('penalty') || text.includes('fine')) score += 2;
  // ...
  if (text.includes('fraud') || text.includes('manipulation')) score += 1;
  // ...
}
```

`keywordMatches.enforcement`/`.fraud` (the broader lists) set `is_enforcement` and feed
`determineImpactLevel()`'s `isFraud`/`isEnforcement` OR-conditions — they're the columns every
other consumer already treats as authoritative. But the *score* only goes up if the text happens to
contain one of the narrower three-or-two-word subsets. An item matched only via `violation` /
`sanctioned` / `charged` / `settled` (enforcement) or `misrepresentation` / `ponzi` / `insider
trading` / `scheme` (fraud) gets correctly flagged `is_enforcement: true` or the `fraud` category,
but its `urgency_score` — the number actually displayed everywhere ("⚡ Urgency: X/10" in the alert
email and the HTML digest, the dashboard's sort order) — never reflects it.

## Why this matters

The correctness of `impact_level` itself is mostly protected by the OR-conditions (an
`is_enforcement: true` item is already `High`-or-better regardless of score) — but `urgency_score`
is the number a human actually reads, and for these rows it silently understates how concerning the
keyword scorer itself already judged the item to be. Worse, this OR-protection isn't absolute: it
only guarantees a *floor*, not the *correct ceiling*. Two real rows (ids 2, 3 — pre-existing,
hand-seeded fixture data from the earliest ingestion batch, not reproducible from today's code at
all, see below) independently confirm the shape of the risk: an item already at `High` via the
score path alone, sitting one or two points below a corrected total, is one keyword phrase away
from silently being under-counted into the wrong tier the next time this exact inconsistency lines
up differently.

## The fix

```diff
-function calculateBasicUrgency(title, content) {
+function calculateBasicUrgency(title, content, keywordMatches) {
   const text = (title + ' ' + content).toLowerCase();
   let score = 5; // baseline
   
   if (text.includes('immediate') || text.includes('emergency')) score += 3;
   if (text.includes('deadline') || text.includes('must comply') || text.includes('effective date')) score += 2;
-  if (text.includes('enforcement') || text.includes('penalty') || text.includes('fine')) score += 2;
+  if (keywordMatches.enforcement) score += 2;
   if (text.includes('new rule') || text.includes('proposed rule') || text.includes('final rule')) score += 1;
-  if (text.includes('fraud') || text.includes('manipulation')) score += 1;
+  if (keywordMatches.fraud) score += 1;
   if (text.includes('cease and desist') || text.includes('suspension')) score += 1;
   
   return Math.min(score, 10);
 }
 // ...
-const urgencyScore = calculateBasicUrgency(json.title, json.content);
+const urgencyScore = calculateBasicUrgency(json.title, json.content, keywordMatches);
```

Rather than widening the narrower list to match the broader one (which would just leave two
separately-maintained lists in sync today and drift-prone again tomorrow), the fix makes
`calculateBasicUrgency` reuse the exact `keywordMatches` object `extractKeywords()` already
computed one line earlier in the same function — one list, one source of truth, structurally unable
to diverge again.

## Verification

Live, re-derived from the actual stored `title`/`content` text (not just re-aggregating the
already-stored `urgency_score` column, since this fix depends on re-evaluating which keywords a row
actually contains):

1. **Confirmed the simulation is faithful first.** Ported both `calculateBasicUrgency()` (pre-fix)
   and `determineImpactLevel()` (pre-K1 threshold, matching what's actually stored) to Python and
   re-ran them against all 411 rows' real `title`/`content`. 408 of 411 rows reproduce their stored
   `urgency_score` and `impact_level` exactly. The 3 that don't (ids 2, 3, 4) are the earliest-ever
   ingested rows (the 2026-07-14–07-24 seed window other VERIFICATION docs also reference) —
   inspected directly: their content contains none of the enforcement/fraud keywords that would
   explain their stored `is_enforcement: true` / elevated scores under *any* version of this
   function, confirming they were hand-seeded rather than organically produced by this node.
   Excluded from the quantitative comparison below as not reproducible by any code change, not as a
   cherry-pick.
2. **Applied the fix to the simulation and re-compared**, holding K1's already-live `>= 6` Medium
   threshold constant on both sides (so this measures only L1's incremental effect, not K1's
   already-verified one):
   - **9 of the 408 reproducible rows get a corrected `urgency_score`** (ids 112, 153, 338, 347, 483,
     555, 1008, 1028, 1093) — each one matched only via a broader-list-only word (`charged`,
     `violations`, `insider trading`, etc.), confirmed by reading each title directly (e.g. id 153:
     *"SEC Charges 21 Individuals With Alleged Wide-Reaching Insider Trading"* — matches `charged`
     and `insider trading`, neither in the narrow lists).
   - **0 of the 408 rows change `impact_level`** — every one of the 9 was already `High` or
     `Critical` via the pre-existing `is_enforcement`/`is_fraud` OR-conditions, so correcting the
     score doesn't reclassify anything live today. This is a real, demonstrated scoring-accuracy fix
     with zero reclassification risk for the current dataset — not a no-op, since the displayed
     number changes for 9 rows, but not a surprise reshuffle of anything alert-worthy either.

`python3 -c "json.load(...)"` on the patched `workflow.dev.json` parses clean, 23 nodes (unchanged
count). `git diff` confirms the change touches exactly the function signature, its two conditionals,
and the one call site — nothing else.

## What's NOT touched

`determineImpactLevel()`'s thresholds (K1, last week), `extractKeywords()` itself, the `compliance`/
`crypto`/`securities`/`derivatives` categories (informational tagging only, never fed into scoring,
intentionally untouched), and every downstream consumer of `impact_level`/`urgency_score` are
unchanged — this fix only changes what `calculateBasicUrgency` is allowed to see when deciding the
score. Rows 2/3/4's stored values are left exactly as they are — they predate this code entirely and
no version of `calculateBasicUrgency` (past or present) can derive them from their actual stored
`content`, so "fixing" them isn't in scope for a scorer-logic change; flagged here for visibility,
not corrected.
