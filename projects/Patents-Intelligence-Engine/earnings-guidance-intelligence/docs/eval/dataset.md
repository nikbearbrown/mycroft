# Evaluation dataset (gold set)

Built by `python -m ecis.eval.build_dataset` on 2026-11-18. Files:

| File | Contents |
| --- | --- |
| `data/gold/candidates.jsonl` | Every candidate company, pass / fail and why, with the evidence line and sentence |
| `data/gold/manifest.jsonl` | One row per document: `doc_id`, ticker, sector, **split**, filing date, period of report, accession, exhibit type, sec.gov URL, raw file path, SHA-256 of the cleaned text |
| `data/gold/reference_labels.jsonl` | **Reference labels** from a strong model (see below): every item with its checks, status and computed direction, plus one record per document (tokens, cost, model, prompt version) |
| `data/gold/verification_sample.jsonl` | The human-verification sample: 60 reference labels stratified by company + 2 unlabelled numeric sentences per sampled document |
| `data/gold/verification.jsonl` | Human answers (append-only), with seconds per item |
| `data/gold/labels.jsonl` | Optional hand labels (append-only events), if anyone hand-labels |

The extraction system is frozen at git tag **`v1-frozen`**. The dataset was assembled without running or changing the extractor (only the EDGAR fetcher and HTML cleaner are used). Any later change to extraction must be re-measured on it.

## Selection criteria

1. **Universe.** US large-cap companies that file quarterly earnings releases as Form 8-K, Item 2.02, with the release as Exhibit 99.1 (or 99). The candidate list was written down per sector, in a fixed order, *before* any document was checked (`CANDIDATES` in `src/ecis/eval/build_dataset.py`).
2. **Two consecutive quarters.** The two most recent Item 2.02 8-Ks per company, so that raised / lowered / maintained can be labelled against the earlier quarter. Their report dates must be 60–120 days apart (rejected: KMB and EMR, whose two latest Item 2.02 filings were 21–22 days apart).
3. **Guidance in the release.** Both quarters' EX-99.1 must contain a line naming "Outlook" or "Guidance" and at least one forward-looking sentence (expects / outlook / guidance / forecast / anticipates) with a `$` or `%` figure. This check is plain regex on the cleaned text, deliberately **independent of the extraction system** (it does not use the section detector or the LLM). It is necessary, not sufficient: the labeller still decides what is guidance, and a document with no guidance is labelled with zero items (e.g. APD's evidence sentence describes past results against guidance).
4. **Per sector.** The first 4 passing companies per sector, in list order (NVDA and CRM always included). Later candidates were not checked (`status: not_needed`).
5. **All earnings exhibits.** Every document the system reads is included: EX-99.1 / EX-99 press releases and, where filed, CFO-commentary EX-99.2 (NVDA).

## Result

| | Companies | Documents | Sectors |
| --- | --- | --- | --- |
| dev | 10 | 22 | 8 |
| test | 19 | 38 | 9 |
| **total** | **29** | **60** | **9** (IT, Health Care, Consumer Discretionary, Consumer Staples, Industrials, Financials, Utilities, Materials, Communication Services) |

Filing dates 2026-05-21 → 2026-11-18. Cleaned documents: median ≈ 43k characters, longest ≈ 110k.

Rejected after checking: BSX, SYK, LOW, DG, KO, PYPL, DUK, SO, NFLX (no Outlook/Guidance line with a forward figure in both quarters); KMB, EMR (two latest filings not consecutive quarters); FI (ticker not found in SEC's ticker map). Financials has only 2 companies (AXP, FIS).

## Split (by company, never by document)

- **dev (10):** NVDA, CRM (already used during development) + APD, CSCO, ETN, META, NEE, ROST, WMT, ZTS.
- **test (19):** ABT, AEP, AMD, AXP, CLX, ECL, FIS, GE, GIS, HD, HON, ITW, JNJ, LIN, LLY, LULU, SHW, TJX, TMUS.

The 8 extra dev companies were drawn with a fixed seed (`SEED = 20261118`), round-robin over a shuffled sector order, so dev spans most sectors. **Test companies are never used for tuning** prompts, thresholds, patterns or exemplars. Look at test-set errors only in aggregate, after a change is frozen.

## How the labels are made (and how far to trust them)

The labels are **not** expert hand labels. They are produced in two steps:

1. **Reference labels, model-generated.** `python -m ecis.eval.reference_labels --run` sends each full cleaned document, independently, to **`deepseek-ai/DeepSeek-V4-Pro`** on DeepInfra (a different model family from the Llama model the system uses), with the labelling-guide rules as the prompt (`PROMPT_VERSION = "ref-v1"`, temperature 0). It never sees the system's extractions. Every returned item goes through the same checks the pipeline applies: the quote must be a verbatim sentence or table row of the document, and its numbers must be written literally in it (one range expression, or its own "plus or minus"). Items that fail are kept with `status: rejected` and the reason, not silently dropped. Direction versus the earlier quarter is then computed in code from midpoints (same rule and tolerances as the system); without an earlier value it is `initiated`, or `unknown` when the text states a change.
2. **Human verification on a sample.** 60 accepted reference labels, stratified by company across dev and test, are shown one at a time with the sentence highlighted. The verifier answers three questions — *about the future?*, *numbers match the sentence?*, *period right?* (yes / no / not sure) — and, for 2 random unlabelled sentences with figures per sampled document, *is this guidance?*. Time per item is recorded. The verifier is not a finance specialist; the questions are chosen to be answerable from the text alone.

**Report with every result:**

- **Label agreement rate** = share of sampled labels with "yes" to all three questions (items with any "not sure" reported separately), with a 95% Wilson interval, overall and for dev / test — `python -m ecis.eval.verification --summary`.
- **Estimated miss rate** = share of sampled unlabelled numeric sentences judged to be guidance, with its interval.

| | Value |
| --- | --- |
| Reference model / prompt | deepseek-ai/DeepSeek-V4-Pro; **ref-v1 for 47 documents, ref-v2 for 13** (per re-run document, the version with more accepted items is kept); `prompt_version` is stored on every row |
| Reference labelling cost | **$1.40** total: $1.08 for ref-v1 on all 60 documents (719,811 input / 56,979 output tokens, 0 errors) + $0.31 for ref-v2 on 14 documents (2026-11-19) |
| Reference items | 461 found, **387 accepted**, 74 rejected by the checks (ref-v1 alone: 463 / 361 / 102) |
| Verification sample | 60 labels (29 companies; 22 dev / 38 test; 48 ref-v1, 12 ref-v2) + 82 unlabelled numeric sentences from 41 documents = **142 items** |
| Labels verified | **60 / 60** (all 142 sample items answered, 2026-11-19, one verifier, not a finance specialist) |
| Future? | 60 yes / 0 no / 0 not sure — agreement 1.000 (95% CI 0.940–1.000) |
| Numbers match? | 55 yes / 0 no / 5 not sure — agreement 1.000 (95% CI 0.935–1.000) |
| Period right? | 58 yes / 2 no / 0 not sure — agreement 0.967 (95% CI 0.886–0.991); "no": NEE L013, L042 (multi-year spans) |
| Label agreement (all 3 yes) | **55 / 55 decided = 1.000 (95% CI 0.935–1.000)**; 5 labels with a "not sure" (L002, L013, L020, L042, L059) are excluded and reported separately; dev 18/18, test 37/37 |
| Unlabelled numeric sentences judged guidance | 7 of 82: **6 duplicates** of an accepted label in the same filing (N081, N095, N102, N105, N136, N139 — table row vs sentence, or a sentence restating the label's midpoint) and **1 miss** (N065, AEP $37B transmission plan) → **miss rate 1/82 = 0.012 (95% CI 0.002–0.066)**; 0.085 if duplicates were counted as misses |
| Time per item | median 22.9 s; mean 111.6 s including 5 items over 10 minutes (breaks, 196 of 264 recorded minutes); mean 29.9 s without them (labels 136.5 s and unlabelled sentences 93.4 s mean with breaks) |

How to read these numbers: the questions check *future?*, *numbers?* and *period?* only. The high agreement says the accepted reference labels quote real forward-looking sentences with the right numbers and (mostly) the right period. It says nothing about metric, basis, scope or growth-vs-level, where the verifier found systematic problems (audit items V1–V5), and the "not sure" items are exactly those cases (growth rates and multi-year targets stored as levels). Duplicates are detected automatically: an accepted label from the same filing (same ticker and filing date, any exhibit) whose low/high are literal in the sentence, or whose midpoint the sentence restates next to the word "midpoint"; the metric must be compatible when the sentence names one (`classify_guidance_negative`).

**What the reference run showed (before human checking).**

- 361 accepted items across all 29 companies (dev 168, test 193). Computed directions: 201 initiated, 43 maintained, 41 raised, 23 lowered, 53 unknown (the text states a change but the earlier value is not in the set). No `delta` items were produced.
- The verbatim check mostly caught **stitched quotes**: 31 of the 63 non-verbatim rejections join an intro sentence and a table row with "…", 10 re-type a table row, the rest differ in characters or are not in the document.
- **Coverage gap: GE** has 1 accepted item out of 20 found — its guidance is in a table introduced by "…now expects:", and the model stitched every quote. ZTS (8/24), JNJ (10/19) and SHW (4/14) also lost many items to stitched or re-typed table quotes. Recall measured against the reference labels is not meaningful for these companies until this is fixed (e.g. ask the model for the table row only).
- `stated_direction` values outside the guide's vocabulary appear ("updated" 13, "narrowed" 2, "revised" 1); they are kept as written. Revenue is often labelled `gaap` although the guide says to use `unspecified` unless the text names a basis — basis is not covered by the human questions.

**ref-v2 re-run (documents with > 30% of items rejected).** ref-v1 often stitched an intro sentence and a table row with "…" or re-typed rows. ref-v2 asks for the table row only, copied exactly, with the lead-in / table header recorded separately as `context`, and never "…". The 14 documents with more than 30% rejected were re-labelled; the other 46 keep their ref-v1 rows. Accepted items before → after: GE Q2 0 → 5, GE Q3 1 → 6, JNJ Q2 3 → 7, WMT Q2 4 → 9, ZTS Q2 5 → 8, ZTS Q3 3 → 7; unchanged: AMD Q2 1, GIS 3 and 2, META Q3 4, NEE Q2 4, SHW Q2 2, TMUS Q2 4; **worse: SHW Q3 2 → 0** (its guidance table renders with broken headers — see audit item D30 — and the model copied header lines plus the row). **Version selection:** for each re-run document the version with more accepted items under the same code checks is kept (a tie keeps ref-v2); this restores SHW Q3's two ref-v1 items, and every other re-run document keeps ref-v2. The decision and both counts are stored on the document row (`version_selection`). Remaining ref-v2 rejections are mostly qualitative items without a number ("low 20s"), which are correctly excluded.

**Basis is now set in code, not by the model.** For every reference item (ref-v1 and ref-v2), GAAP / non-GAAP comes from the quote's own clause or table cell, then the recorded table context, using the pipeline's rule; the model's choice is kept as `basis_model`. That rule only recognises the words "GAAP" / "non-GAAP", so items described as *adjusted* or *pro forma* become `unspecified`: 281 of 385 accepted items changed (144 non_gaap → unspecified, 126 gaap → unspecified). In the sample, 53 of 60 labels are `unspecified`. This is consistent with the system but differs from the labelling guide's "adjusted → non-GAAP" rule, and basis is still not checked by the human questions. Extending the shared rule (adjusted, core, pro forma, excluding … → non-GAAP) is audit item D36, planned as a measured v1.1 change.

**Stated wording** now accepts "updated", "narrowed" and "revised" in addition to raised / lowered / maintained; without an earlier value in the set, any of these makes the computed direction `unknown`.

**Limitations of this approach.**

- The reference model can be wrong, and its mistakes become "ground truth" for everything not in the verified sample. Treat scores against reference labels as agreement with a strong model, bounded by the measured agreement rate, not as accuracy against truth.
- The checks guarantee quotes and numbers are *in* the document; they do not guarantee the item is guidance, or that metric, basis and period are right. The human questions cover future-ness, numbers and period, but **not metric or GAAP/non-GAAP basis** — those are unverified.
- A non-specialist verifier will miss subtle errors (e.g. reported vs constant currency, adjusted vs GAAP). "Not sure" answers are reported, not counted as agreement.
- Direction labels are computed, so they inherit any error in the underlying items and only see the earlier quarter in the set.
- The miss-rate estimate covers sentences that contain a figure; guidance phrased without a $ / % figure is outside it by design.
- Reference and system both use LLMs; correlated errors (both wrong the same way) are not detected by agreement.
- The miss-rate check samples unlabelled sentences only from documents that had sampled labels (41 of 60 documents), so documents with few or no reference labels — where misses are most likely — are under-represented.
- The verification questions do not cover metric correctness, GAAP/non-GAAP basis, segment vs consolidated scope, or growth rate vs level. The verifier found problems in all four (audit items V1–V5: e.g. organic vs adjusted growth under one metric, WMT operating-income *growth* stored as a level, NEE CAGRs, GE segment profit labelled as company operating income).

## Known biases and limits

- **Selection bias (main one): we only kept companies that publish guidance in their earnings release.** Companies that guide only on the call (or not at all) are excluded, as are quarters without a guidance section. Precision and recall measured here therefore **overstate** performance on an arbitrary 8-K universe, where many releases contain no guidance and the right output is "nothing". A separate negative sample (releases without guidance) is needed to measure false positives on that population.
- Large caps only, US only, one fiscal-year window (May–Nov 2026); sector mix is uneven (Financials 2, IT 4 + NVDA/CRM fixed).
- The regex check favours releases with a literal "Outlook"/"Guidance" line; companies that guide in running prose without such a line are under-represented.
- Two quarters per company: direction labels compare only with the earlier quarter in the set. Guidance whose prior value was given before that quarter is labelled against the text (e.g. "raises from $X to $Y") or marked `unknown`.
- NVDA and CRM were looked at closely during development; the other 8 dev companies were not.
- Raw exhibits live in the git-ignored `src/ecis/data/raw/edgar/`. The manifest pins accession numbers, URLs and text hashes; re-running `build_dataset` later would select *newer* quarters, so restore the set from the manifest's `source_url`s rather than rebuilding it.
