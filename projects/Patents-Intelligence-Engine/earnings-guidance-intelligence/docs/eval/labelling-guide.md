# Gold labelling guide (draft for review)

> **How this guide is used now.** These rules are the instructions given to the reference model that produces the gold labels (`src/ecis/eval/reference_labels.py`, prompt `ref-v1`). Human work is verification of a sample in the tool's **Verify reference labels** mode (three yes/no questions per label). Hand-labelling with the rules below is optional (**Hand-label** mode). If you change a rule here, update the reference prompt and bump its version.

Label **what the document says**, not what the system would output. Open the tool with `python -m ecis.main --label` (see the end of this page). One document at a time; when a document is finished — including one with no guidance — press **Mark document done**.

## 1. What counts as a guidance item

A guidance item is a statement **by the company** of the **expected value of a financial metric** for a **future period** (one that has not ended at the filing date).

Include:
- Revenue, growth rates, margins, operating expenses, EPS, EBITDA, cash flow, capex, tax rate, other income, share repurchases or dividends *when stated as a plan with a value*, same-store sales, organic growth.
- Ranges, single values, "approximately X", "at least X", "X plus or minus Y".
- Values in tables headed Outlook / Guidance / Forecast, and in sentences ("expects", "anticipates", "now expects", "guidance of").
- Reaffirmed guidance ("reaffirms full-year EPS of $X–$Y") — it is still guidance for that period.

Do **not** include:
- Reported results for completed periods, including "exceeded our guidance".
- Bookings, backlog, RPO, pipeline, supply or purchase commitments, customer counts.
- Market-size or long-range aspirations with no period ("double revenue over time"), or multi-year CAGR targets — **unless** they state a specific fiscal period and value (then include, period = the end year, notes = "long-range").
- Definitions, methodology footnotes, reconciliation formulas, safe-harbor text.
- Analyst consensus or third-party estimates.
- Statements about a period that has already ended.

Rules applied during verification (2026-11-19):

- **Long-term targets with no specific period** ("22% margin target", "over time") → **not** guidance.
- **Quantified plans for a specific future period**, including non-standard metrics (cost savings, share repurchases, segment capex) → guidance.
- **Deal terms and announced actions** (Eaton's $1.1B transaction distribution, SHW's 8% price increase) → **not** guidance.
- **Amounts already recognized** that are only mentioned in the outlook (LULU's $0.86 tariff refund recognized in Q2) → **not** guidance.
- **Clinical, regulatory or operational metrics** (trial results, backlog signed) → **not** guidance.

When unsure, add the item and write the doubt in **Notes**.

## 2. Fields

| Field | Rule |
| --- | --- |
| **Quote** | The full sentence or table row that states the value, copied verbatim (pick it from the list, then trim only leading/trailing words if needed). The tool rejects text that is not an exact substring. For a table value, use the rendered row line (`Revenue \| Q3 FY27 Guidance \| GAAP: $11.42 - $11.5 billion`). |
| **Kind** | `level` for a guided value; `delta` for "raises / lowers … **by** $X" (see §5). |
| **Metric** | Closest entry in the list. Growth rates are separate metrics (`revenue_growth`, not `revenue`). Use `other` + Notes if nothing fits. |
| **Basis** | `gaap`, `non_gaap` (adjusted, pro forma, core, "excluding items"), `gaap_and_non_gaap` (one value stated for both), or `unspecified` (the text names neither). Decide from the text only, never from your knowledge of the company. |
| **Period** | `FY2027`, `Q3-FY2027`, `H2-FY2027` — the **company's fiscal** labels, as the document states them. Calendar-year companies: FY2026 = calendar 2026. If the text says only "the fourth quarter", use the filing to resolve the year. |
| **Low / High** | Numbers in the unit chosen. Range → both ends; single value → low = high. |
| **Unit** | `USD billion`, `USD million`, `USD`, `%`, `shares million`, `x`. Use the unit as written ("$11.42 billion" → 11.42 USD billion; "$1,850 million" → 1850 USD million). Percent-of-revenue values (capex 1.5% of revenue) → `%` + Notes. |
| **Plus or minus** | Copy it as written (`2%`, `50 basis points`). |
| **Direction vs prior** | See §6. |
| **Wording in the quote** | Only if the quote itself says raises / lowers / maintains (reaffirms, reiterates, "unchanged"). Otherwise `none`. |

## 3. Ranges, approximations, qualifiers

- "$45.9 billion to $46.2 billion", "$1.74 - $1.76", "between 16% and 18%" → low / high as written.
- "approximately $17 billion", "about 4%" → low = high = 17; Notes: "approximately".
- "at least $750 million" → low = high = 750, Notes: "at least". "up to X" → same with "up to".
- "low-double-digit growth", "mid-single digits" (no number) → **skip**; record only items with a number. Write "qualitative guidance skipped" in Notes on another item, or leave it.
- "slightly above 12%", "slightly under 12%" → low = high = 12, Notes: "slightly above/under".
- Two values for two measures in one row (reported vs constant currency: "11% - 12% | Approximately 11% CC") → **two items**; put "CC" in Notes for the constant-currency one.

## 4. Plus or minus

"Revenue is expected to be $130.0 billion, plus or minus 3%":
- Low = 126.1, High = 133.9 (computed: X·(1 − Y%), X·(1 + Y%)), Unit `USD billion`, Plus or minus `3%`.
- "74.0%, plus or minus 50 basis points" → 73.5 – 74.5 `%`, Plus or minus `50 basis points`.
- Round only as far as the arithmetic requires (no extra rounding).

## 5. Deltas ("raises … by $X")

"Raises FY27 revenue guidance by $200M, $300M in CC":
- Kind = `delta`, Low = High = **200**, Unit `USD million`, Period FY2027, Wording `raised`, Direction `raised`.
- A delta is **not** a level. If the same document also gives the new level ("$46.1 billion to $46.4 billion"), label that separately as a `level` item.
- For "lowers … by", enter a positive number and set Wording / Direction to `lowered`.
- "in CC" second number → a second delta item with Notes "CC", or skip it and note it.

## 6. Direction vs prior guidance

Compare with the **same metric, basis and period** guided earlier.

| Direction | When |
| --- | --- |
| `initiated` | First guidance for that metric + period: no earlier value in the earlier quarter's release, and the text does not refer to an earlier value (typical: next-quarter outlook). |
| `raised` / `lowered` | The midpoint moved up / down versus the earlier value — from the earlier quarter in the set (shown in the tool) **or** from the text ("from the prior range of $41.0–41.3B", "previous guidance: $19.0–19.2B"). |
| `maintained` | Same value as before ("reaffirms", or an unchanged range). |
| `unknown` | The text implies a change ("raises", "updates") but the earlier value is not in the set and not stated. |

- Use the **midpoint**: $45.9–46.2B → $46.1–46.4B is `raised` (midpoint 46.05 → 46.25).
- Narrowing a range around the same midpoint ("narrows to $10.30–10.40 from $10.20–10.50") is `maintained`.
- Wording and direction can disagree ("updates GAAP margin to 20.1%" after 20.6% → wording `none`, direction `lowered`). Label both as they are.

## 7. "Respectively"

"GAAP and non-GAAP operating expenses are expected to be approximately $11.0 billion and $10.7 billion, respectively" → **two items**: GAAP 11.0 and non-GAAP 10.7 (same quote, low = high each). If a trailing "plus or minus 50 basis points" follows, apply it to each value.

## 8. GAAP vs non-GAAP

- Words like *adjusted, non-GAAP, pro forma, core, excluding special items, organic* → `non_gaap`.
- "GAAP and non-GAAP gross margins are expected to be 74.0%" (one value) → `gaap_and_non_gaap`.
- Table column headers count: a value under a "Non-GAAP (1)" column is `non_gaap`.
- Revenue usually has no basis → `unspecified` unless the text labels it.
- **Note on the reference labels:** basis is set in code from the quote / table text with the pipeline's rule, which recognises only the words *GAAP* and *non-GAAP* (and "GAAP and non-GAAP"). Words like *adjusted* or *pro forma* alone give `unspecified` there, unlike the rule above. Keep this in mind when comparing hand labels with reference labels.

## 9. Duplicates

**Open decision for your review.** The same item often appears 2–3 times in one release (headline bullet, Outlook sentence, guidance-table row).

- **Proposed rule:** label each distinct item (same metric, basis, period, values) **once per document**, using the clearest quote — prefer the Outlook-section sentence, then the guidance-table row, then the headline. Paste the other locations into Notes. This matches the system, which merges same-date duplicates into one signal with several source quotes, so scoring compares distinct items.
- **Alternative:** label every occurrence, if you also want to score quote-level recall.

The press release and the CFO commentary are separate documents: label both.

## 10. Workflow

1. `python -m ecis.main --label` (or `streamlit run src/ecis/eval/label_app.py`), enter your initials in the sidebar.
2. Label all **dev** documents first; use them to refine this guide. Do the **test** documents only after the guide is final, and do not change the system based on what you see in them.
3. For each document: use **Filter lines** (e.g. "outlook", "guidance", "expect") to find guidance, pick the quote, fill the fields, **Save item**; repeat; **Mark document done**.
4. Earlier-quarter labels for the same company are shown at the bottom right to help with direction — label the earlier quarter first.
5. The tool never shows the system's extractions. Labels are saved to `data/gold/labels.jsonl` as you go; closing the browser loses nothing.
