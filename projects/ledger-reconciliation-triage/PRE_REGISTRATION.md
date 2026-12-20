# PRE-REGISTRATION — Ledger Reconciliation Triage (suggestion step)

**Status: TEMPLATE — not yet signed.** Amruta fills in every `____`, signs below, and
commits this file together with `data/fixtures/answer-keys/ANSWER-KEY.lock.json`
**before any model (rules, XGBoost or LLM) is graded.** After signing, this file is
read-only: changing a threshold after seeing results is not allowed.

## Question
For classifying reconciliation exceptions, does an LLM beat a classic ML model (XGBoost)
and simple hand-written rules, and which exception classes does each get wrong?

## Data
| Set | Seed | Noise | Planted breaks | Use |
|---|---|---|---|---|
| dev | 42 | 0.15 | 40 (8 per class) | May be inspected while building rules and models |
| test | 1337 | 0.30 | 40 (8 per class) | Held out. Graded once, in Sprint 7 |

Both sets are synthetic. Results describe performance on this generator only, not on
real ledgers.

## Approaches compared
1. Rules baseline (hand-written, Sprint 5)
2. XGBoost classifier with MAPIE calibration (Sprint 6), trained on dev only
3. LLM (LangChain + Groq, Sprint 6), no training; prompt fixed before grading

## Metrics (fixed now)
- Per-class precision and recall, and macro-F1, on the **test** set
- Confusion matrix (5 × 5)
- Abstain rate: share of items labelled `unexplained` when the true class is not `unexplained`
- Cost and time per item (LLM only)

## Pass thresholds (Amruta to set before freezing)
- An approach "works" if test macro-F1 ≥ ____
- No class may have recall below ____ (a class the approach effectively never finds)
- The LLM "earns its place" only if its test macro-F1 beats XGBoost by ≥ ____ points
- Maximum acceptable abstain rate on items that are NOT truly unexplained: ____

## Rules I commit to
- The answer keys are never opened by any step script or model (enforced by a test).
- The test set is not used for training, prompt tuning or rule tuning.
- If the LLM does not beat XGBoost, that is reported as the finding.
- Every result states that the data is synthetic.

## Sign-off
Reviewed the answer keys (`answer-key-dev.json`, `answer-key-test.json`): yes / no
Second reviewer of the keys (name, or "none yet"): ____
Signed: ____ Date: ____
