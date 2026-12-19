# Sprint 1 — Scoping and gap analysis (Nov 9–15, 2026)

## Built
- `SCOPING.md`: gap analysis of the Mycroft repo and the choice of recipe.

## What I actually checked
- Lifecycle status of all 97 recipes in `recipes/`: 95 DRAFT, 2 RUNNABLE-SAMPLE, 0 VERIFIED.
- Chapters 6–15: ten finance recipes taught in the book, none implemented in `recipes/`.
- Contributor folders and logs: no one building subledger-to-GL reconciliation.
- One possible overlap (Chapter 7 exercises on another fellow's project); it is an exercise, not a recipe, so it does not block this work.

## Decision
Build Chapter 7, Subledger-to-GL Reconciliation Triage.

## Not done yet
- No code. Sprint 1 is research and a decision only.
- Open PRs and forks not checked.

## Video notes
- **Sprint video:** "Why Mycroft needs a reconciliation recipe."
  Show the 95/2/0 status count, the ten-chapter table with no code, and the
  candidate comparison that led to Chapter 7.
- **Concept video:** "The fluency trap: AI made doing cheap, not deciding."
  Mycroft's core claim, using reconciliation as the example: the machine can
  match records fast; deciding what an unmatched item means is still a human job.

## Next (Sprint 2, Nov 16–22)
Repo scaffold, recipe file with lifecycle frontmatter, pydantic schemas and tests.
