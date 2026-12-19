# SCOPING — Sprint 1 (Nov 9–15, 2026)

**Project:** Subledger-to-GL Reconciliation Triage recipe
**Author:** Amruta (AI Data Engineer, Humanitarians AI)
**Source checked:** `nikbearbrown/mycroft` main branch, snapshot dated 2026-11-18
**Purpose:** find a real gap in Mycroft, choose one recipe to build, and record why.

---

## 1. What I checked

| Area | What I looked for |
| --- | --- |
| `status.md`, `DOMAIN.md`, `README.md` | Current state of the repo and what the book promises |
| `recipes/` | Lifecycle status of every recipe; any finance-operations recipe |
| `chapters/06`–`15` | The ten finance recipes the book teaches |
| `projects/`, `case-study-workflows/`, `verification-layer/`, other contributor folders | Anyone already building one of those ten recipes |
| `logs/RUN_LOG.md`, `logs/log.csv` | Any logged work on reconciliation |
| `reports/generated/` | The repo's own research on missing finance recipes |

## 2. Findings

**Recipe status.** `recipes/` holds 97 recipes (plus `_shared.md`, which is not a recipe):

- 95 are `DRAFT`
- 2 are `RUNNABLE-SAMPLE` (`contradiction-detection-agent`, `market-sentiment-analysis-part-1`)
- 0 are `RUNNABLE-LIVE` or `VERIFIED`

**Domain mismatch.** Almost every recipe is market or company intelligence
(funding, patents, news, SEC filings, sentiment). The book itself is about
everyday corporate finance work.

**The ten book recipes have no code.** Chapters 6–15 each teach one recipe:

| Ch. | Recipe | Runnable recipe in `recipes/`? |
| --- | --- | --- |
| 6 | Monthly Variance Pack | No |
| 7 | Subledger-to-GL Reconciliation Triage | No |
| 8 | Daily Cash Position and Liquidity Watch | No |
| 9 | Close Flux Analysis and Balance-Sheet Review | No |
| 10 | Budget-Request Normalizer and Challenge Pack | No |
| 11 | Control-Evidence Completeness Checker | No |
| 12 | AP/AR Exception and Aging Workbench | No |
| 13 | Cash Forecast Variance Explainer | No |
| 14 | PBC Request Tracker and Audit-Evidence Binder | No |
| 15 | Revenue Contract and Billing Exception Triage | No |

They exist only as prose, figures and chapter exercises.

**The repo agrees there is a gap.**
`reports/generated/mycroft-finance-recipe-opportunities-attached-research.md`
says the problem is coverage: day-to-day finance work such as reconciliations
is missing, while existing recipes cluster in market research.

## 3. Candidates compared

| Recipe | Data-engineering fit | Real AI/ML need | Main risk |
| --- | --- | --- | --- |
| **Ch. 7 Reconciliation triage** | **High**: matching, control totals, dedup, aging | Medium-high: classifying unmatched items | Synthetic data only |
| Ch. 15 Revenue contract triage | Medium | High: extracting terms from contract text | Extraction accuracy is hard to measure |
| Ch. 13 Cash forecast variance | Medium | Medium | AI may invent plausible reasons |
| Ch. 8 Liquidity watch | High | Low | Weak AI angle |
| Ch. 12 AP/AR exceptions | High | Medium | Overlaps heavily with Ch. 7 |

## 4. Decision

**Build Chapter 7, Subledger-to-GL Reconciliation Triage.**

- It is the most data-engineering-heavy of the ten, which matches my production
  experience (pipelines, data-quality validation).
- Chapter 7 already specifies the logic: deterministic matching before fuzzy,
  five exception classes, and an aged exception queue that carries forward.
- It has a clear, testable AI question: can a model correctly suggest why an item
  did not match, and does an LLM beat simpler methods?
- It moves my work out of the over-covered market-intelligence area and into the
  book's core.

## 5. Overlap check

- No recipe, project or workflow in the snapshot implements subledger-to-GL
  reconciliation.
- `logs/log.csv` has one Chapter 7 entry (2026-06-14) — that is the chapter
  being written, not a recipe being built.
- **Possible overlap:** Om Mali is working through the book's chapter exercises
  on his own project (`data/raw/Hacker_News_AI_Buzz_Tracker/chapter_exercises/`,
  chapters 1–6 done as of 2026-11-18). His Chapter 7 exercise would be a small
  reconciliation script on his own data, not a recipe in `recipes/`, so it does
  not block this project.
- **Not checked:** open PRs, other forks and unpushed work.

## 6. Open questions (carried into Sprint 2)

1. Is seeded synthetic data acceptable for the first runnable version?
2. AR example (chapter text) or brokerage example (Exercise 4)? I propose AR.
3. Who can act as the human reviewer at the gate and for the answer key?
