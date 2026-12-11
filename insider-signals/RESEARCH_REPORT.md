# Research report: do clusters of insider purchases predict market-adjusted returns?

- **Module:** `insider-signals/`; recipe `recipes/insider-signal-agent.md` v0.1.0 (status **DRAFT**)
- **Author:** Gomathy S. (Fellow, Humanitarians AI). Drafted with Claude; every number below comes from a logged file, which is named.
- **Date:** 2026-12-09
- **Results source:** `reports/backtest_rule14.md` (SHA-256 `9078d148…77c43e`) and `logs/backtest_rule14.json` (`b87ee1ae…a3bd`), produced by `backtest.py` (`c39a44bd…`) in a single run on 2026-12-08T19:37:42Z (commit `0d6024d`).
- **Review status:** G6 was a **self-attestation** (external review pending). This is research, not financial advice.

---

## 1. The question

Do **open-market purchases** of a company's stock by its insiders, and especially **several insiders buying within a short window** (a "cluster"), come before positive **market-adjusted** returns? A related question: how much insider buying is noise that should be skipped?

The pipeline labels each cluster **STRONG** or **WATCH** and every other eligible buy **SKIP**, using rules fixed before any return was looked at. The backtest asks whether STRONG clusters, WATCH clusters, or eligible buys in general have a mean abnormal return different from zero over the next 21 trading days (primary) and 63 trading days (secondary).

## 2. Data and study period

| Item | Value | Source |
|---|---|---|
| Filings | SEC Insider Transactions Data Sets (Forms 3/4/5 as filed, quarterly bulk files) | recipe, Source Inventory |
| Study period | **2023 Q2 – 2026 Q3** (14 quarters). 2023 Q1 was downloaded but left out, because SEC's 10b5-1 flag is blank on most of its buys (4,934 of 6,074) | recipe; RUN_LOG 2026-11-04 |
| Verified buys | **78,495** open-market purchases (`insider_buys.csv` `a7ec5529…db75b16`) | G2, 2026-11-05 |
| Prices | Yahoo Finance via `yfinance`: daily adjusted closes for each stock and for SPY, through 2026-11-06 | status.md; G3 |
| In scope (Rule 10, common-equivalent shares) | 75,638 | Rule 10 |
| In scope and eligible (Rules 1–6, 10) | 63,046 | Rule 12 |
| After the fund exclusion (Rule 12) | **50,446** eligible buys (2023 Q2 – 2024 Q2: 20,034; 2024 Q3 – 2026 Q3: 30,412) | Rule 12; G4 |
| Clusters | **4,341**: STRONG **518**, WATCH **3,823**; T_strong = 12 | G4 |
| SKIP | 23,303 buys (46.19% of eligible; 29.69% of all verified) | G4 |
| Price coverage (Rule 10, both figures) | over in-scope buys **81.96%** (61,993 / 75,638); over all buys **78.98%** | G3 |
| Coverage by Rule 11 period | in scope: 76.20% (2023 Q2 – 2024 Q2), 85.66% (2024 Q3 – 2026 Q3); all buys: 73.62%, 82.41% | `backtest_rule14.md` caveats |

## 3. Pipeline and gates

The stages are INGEST → PARSE → GIGO (conformance) → ENRICH → SIGNALS → AGENT → REPORT, followed by the separate Rule 14 backtest. Only INGEST and ENRICH use the network. Each gate was cleared by a named human, Gomathy S., and logged.

| Gate | What it checks | Cleared | RUN_LOG entry |
|---|---|---|---|
| **G1 Ingest** | every quarter's file present, with SHA-256, source URL and time; rate limit respected | 2026-11-04 (2023 Q1 – 2026 Q3; 15 requests, all HTTP 200) | [Gate decision: G1 cleared](logs/RUN_LOG.md#2026-11-04--gate-decision-g1-cleared) |
| **G2 Parse + conformance** | all halting checks pass; audit read before promotion | 2026-11-04 (2026 Q3), then 2026-11-05 for the study period: 98 of 98 checks pass, 78,495 buys, spot-check 25 of 25 consistent | [G2 (2026 Q3)](logs/RUN_LOG.md#2026-11-04--gate-decision-g2-cleared) · [G2 (study period)](logs/RUN_LOG.md#2026-11-05--gate-decision-g2-cleared-study-period) |
| **G3 Enrich** | price coverage over in-scope buys ≥ 80% (Rules 8, 10); every unpriced buy has a reason | 2026-11-20: 81.96%; 11 of 11 halting checks pass | [Gate G3](logs/RUN_LOG.md#2026-11-20--gate-g3-enrich--price-coverage-cleared-by-gomathy-s) |
| **G4 Signals** | the code matches `PRE_REGISTRATION.md`; counts logged; no returns read | 2026-12-05: `--check-prereg` 28 of 28 pass | [Gate G4](logs/RUN_LOG.md#2026-12-05--gate-g4-signals--pre-registration-check-cleared-by-gomathy-s) |
| **G5 Agent / review packet** | run reaches the attestation gate; every cluster has ≥ 2 filing links; 25 sampled links resolve on sec.gov | 2026-12-06: 25 of 25 resolve | [Gate G5](logs/RUN_LOG.md#2026-12-06--gate-g5-agent--review-packet-cleared-by-gomathy-s) · [link check](logs/RUN_LOG.md#2026-12-06--g5-link-check-25-of-25-filing-links-resolve-on-secgov) |
| **G6 Attestation** | attestation record exists for this run; only then is the report written | 2026-12-07: self-attestation for run `isa-20261206T070023Z` (external review pending); record `logs/attestations/insider-signal-agent-isa-20261206T070023Z.md` | [Gate G6](logs/RUN_LOG.md#2026-12-07--gate-g6-attestation-cleared-by-gomathy-s-signal-report-written) |

**Backtest (after G6):**
- [Choices confirmed before any return was seen](logs/RUN_LOG.md#2026-12-08--rule-14-backtest-built-backtestpy-implementation-choices-confirmed-before-any-return-was-seen)
- [Run once](logs/RUN_LOG.md#2026-12-08--rule-14-backtest-run-once-on-the-study-period)
- Before the run, the script re-checked 10 of 10 upstream gate conditions and matched 11 of 11 Rule 14 rows against the code.
- 43 tests on synthetic data back the calculations; 24 of 24 deliberately planted bugs made them fail.

All 10 RUN_LOG links above were checked on 2026-12-09 against the heading anchors GitHub renders for `logs/RUN_LOG.md` on the fork's `feature/insider-trading-signals` branch; all 10 resolve.

## 4. Pre-registered rules

All rules are in `PRE_REGISTRATION.md`, registered by Gomathy S. Rules 1–8 and 11–14 were registered before any return existed or was viewed. Rules 9 and 10 were registered after the first ENRICH run had computed per-buy returns, but **before any return, average or other return statistic was viewed** (stated in each rule). The pre-registration file the backtest used (`65c31795…2557c`) is the same copy SIGNALS used.

| Rule | Registered | What it fixes |
|---|---|---|
| 1 — flagged buys | 2026-11-04 | ESPP/DRIP and private purchases kept in data but excluded from clusters and scores; 10b5-1 plan buys may join but cannot make a cluster STRONG |
| 2 — amendments | 2026-11-04 | a 4/A that repeats its original's buy counts once, at the original's filing date |
| 3 — stale disclosures | 2026-11-04 | buys filed more than 30 calendar days after the trade are excluded |
| 4 — penny stocks | 2026-11-04 | buys below $1.00 are excluded |
| 5 — joint filings | 2026-11-04 | all owners on one filing count as one insider |
| 2a — several candidate originals | 2026-11-04 | a 4/A is linked only if exactly one candidate original contains an identical buy |
| 6 — unknown 10b5-1 status | 2026-11-04 | treated like plan buys (may join, cannot make STRONG) |
| 2b — original not found | 2026-11-05 | the 4/A is its own event at its own filing date |
| 7 — return windows | 2026-11-09 | entry = adjusted close on the first trading day after filing; exits at 21 (primary) and 63 (secondary) trading days; abnormal return = stock return − SPY return over identical dates; unclosed windows never filled |
| 8 — G3 coverage | 2026-11-09 | at least 80% priced (denominator amended 2026-11-13, below) |
| 9 — filed vs market price | 2026-11-09 | filed price more than 25% from the split-adjusted close on the trade date → unpriced |
| 10 — instrument type | 2026-11-13 | only common-equivalent shares are in scope; G3 is measured over in-scope buys; every report shows both coverage figures |
| 11 — reporting periods | 2026-11-13 | results are reported for 2023 Q2 – 2024 Q2 (in-scope coverage below 80%) and 2024 Q3 – 2026 Q3 separately, and combined |
| 12 — fund issuers | 2026-12-05 | issuers that are funds or BDCs (name, N-CSR/N-CEN/N-PORT filings, N-54A election, or Schedule 12) are excluded; 508 funds |
| 13 — clusters, scores, labels | 2026-12-05 (clarifications the same day, before any return was viewed; no value changed) | 30-day window from the anchor filing; ≥ 2 distinct insiders; score = Σ role weight × size factor up to the signal date; T_strong = 90th percentile (nearest rank) of all cluster scores; STRONG = score ≥ T_strong, > 0, ≥ 3 insiders or ≥ 2 including a CEO/CFO, and no plan or unknown 10b5-1 member |
| 14 — backtest | 2026-12-05 | groups, outcomes, cluster return, closed windows only, two-sided tests, SE clustering, Holm families, descriptive extras, periods, caveats, freeze |

**The one amendment:** on 2026-11-13, the Rule 8 denominator changed from "80% of verified buys" to "80% of in-scope buys" (Rule 10). The reason given was that instruments other than common-equivalent shares are not what the study measures. Both coverage figures (78.95% and 81.93% at the time) were seen before the change; per-buy returns existed but had not been viewed. Decided by Gomathy S.

**How Rule 14 was implemented.** Five details the rule leaves open were confirmed before the run (RUN_LOG 2026-12-08):
- p-values come from the t distribution with G − 1 degrees of freedom, using a CR1 standard error.
- Holm is applied to the main (entry-date) p-values only, in families of 9; the sensitivity p-values are not adjusted.
- A window whose price series ends before the exit date is counted as not closed.
- A cluster's return uses only the completing filing's eligible buys.
- The script refuses to overwrite existing outputs.

No rule was changed after results were seen.

## 5. Results (as computed; copied from `reports/backtest_rule14.md`)

Abnormal return = stock return − SPY return over identical dates. Tests are two-sided against a mean of 0. The main standard errors are clustered by entry date. Holm adjustment is over the 9 main tests in each window.

Column meanings:
- **N units:** clusters, or buys for "all eligible buys".
- **N:** closed windows that enter the mean.
- **Unpriced:** units with no priced buy, never filled in.

### 5.1 21-trading-day abnormal return (primary)

| Period | Group | N units | N | Unpriced | Not closed | Mean | SE | p | p (Holm) | Median | Share > 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Combined | STRONG | 518 | 444 | 74 | 0 | 0.84% | 0.73% | 0.2486 | 1.0000 | -0.09% | 49.8% |
| Combined | WATCH | 3,823 | 3,282 | 541 | 0 | 0.54% | 0.33% | 0.1028 | 0.7194 | -0.68% | 47.5% |
| Combined | all eligible buys | 50,446 | 43,733 | 6,709 | 4 | -0.05% | 0.28% | 0.8672 | 1.0000 | -1.19% | 44.9% |
| 2023 Q2 – 2024 Q2 | STRONG | 160 | 127 | 33 | 0 | 2.50% | 1.27% | 0.0515 | 0.4121 | 1.81% | 56.7% |
| 2023 Q2 – 2024 Q2 | WATCH | 1,577 | 1,245 | 332 | 0 | -0.01% | 0.53% | 0.9882 | 1.0000 | -1.35% | 45.1% |
| 2023 Q2 – 2024 Q2 | all eligible buys | 20,034 | 16,204 | 3,830 | 0 | 0.36% | 0.39% | 0.3570 | 1.0000 | -1.20% | 45.0% |
| 2024 Q3 – 2026 Q3 | STRONG | 358 | 317 | 41 | 0 | 0.17% | 0.88% | 0.8450 | 1.0000 | -0.95% | 47.0% |
| 2024 Q3 – 2026 Q3 | WATCH | 2,246 | 2,037 | 209 | 0 | 0.87% | 0.42% | 0.0382 | 0.3436 | -0.24% | 49.0% |
| 2024 Q3 – 2026 Q3 | all eligible buys | 30,412 | 27,529 | 2,879 | 4 | -0.29% | 0.38% | 0.4487 | 1.0000 | -1.17% | 44.9% |

> **Caveats (with every result).**
> - Survivorship risk: 8,808 buys have no price data (8,832 before the 2026-11-20 retry), concentrated in older quarters. They likely include delisted companies, plus some listed securities Yahoo did not return. Missing delisted stocks can bias results upward. Must be reported with the backtest.
> - Price coverage (Rule 10, both figures): over in-scope buys 81.96% (2023 Q2 – 2024 Q2 76.2%, 2024 Q3 – 2026 Q3 85.66%); over all buys 78.98% (73.62%, 82.41%).
> - T_strong limitation (Rule 13): the threshold uses scores from the whole study period, including clusters after a given signal date.
> - Deviation (2026-12-07, logs/RUN_LOG.md): before this backtest, one buy's entry price and 21-day and 63-day exit prices (filing 0000950170-25-077397, 1 of 78,495 buys) were printed during the G6 review; no return was printed or computed.

### 5.2 63-trading-day abnormal return (secondary)

| Period | Group | N units | N | Unpriced | Not closed | Mean | SE | p | p (Holm) | Median | Share > 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Combined | STRONG | 518 | 416 | 74 | 28 | -0.42% | 1.54% | 0.7870 | 1.0000 | -2.81% | 43.3% |
| Combined | WATCH | 3,823 | 3,094 | 541 | 188 | 0.89% | 0.60% | 0.1365 | 0.9553 | -1.85% | 45.6% |
| Combined | all eligible buys | 50,446 | 41,451 | 6,709 | 2,286 | 1.30% | 0.90% | 0.1479 | 0.9553 | -2.26% | 44.8% |
| 2023 Q2 – 2024 Q2 | STRONG | 160 | 127 | 33 | 0 | 2.90% | 2.50% | 0.2481 | 1.0000 | -0.29% | 48.8% |
| 2023 Q2 – 2024 Q2 | WATCH | 1,577 | 1,245 | 332 | 0 | -0.39% | 0.93% | 0.6735 | 1.0000 | -2.17% | 44.6% |
| 2023 Q2 – 2024 Q2 | all eligible buys | 20,034 | 16,204 | 3,830 | 0 | 1.00% | 0.59% | 0.0923 | 0.7382 | -1.77% | 45.7% |
| 2024 Q3 – 2026 Q3 | STRONG | 358 | 289 | 41 | 28 | -1.87% | 1.92% | 0.3308 | 1.0000 | -3.72% | 40.8% |
| 2024 Q3 – 2026 Q3 | WATCH | 2,246 | 1,849 | 209 | 188 | 1.75% | 0.78% | 0.0249 | 0.2240 | -1.55% | 46.2% |
| 2024 Q3 – 2026 Q3 | all eligible buys | 30,412 | 25,247 | 2,879 | 2,286 | 1.50% | 1.42% | 0.2942 | 1.0000 | -2.51% | 44.2% |

> **Caveats (with every result).** Same four as under 5.1: survivorship (8,808 buys without price data; missing delisted stocks can bias results upward); coverage 81.96% in scope / 78.98% all buys (by period 76.2% / 85.66% in scope, 73.62% / 82.41% all); T_strong uses scores from the whole study period; the 2026-12-07 deviation (one buy's entry and exit prices printed before the backtest, no return computed).

### 5.3 Sensitivities (unadjusted p)

`backtest_rule14.md` also reports every cell with standard errors clustered by entry month and by issuer. Two cells have unadjusted entry-date p below 0.05, both WATCH in 2024 Q3 – 2026 Q3:

| Window | Group | p (entry date) | p (entry month) | p (issuer) |
|---|---|---|---|---|
| 21d | WATCH, 2024 Q3 – 2026 Q3 | 0.0382 | 0.2546 | 0.0205 |
| 63d | WATCH, 2024 Q3 – 2026 Q3 | 0.0249 | 0.1057 | 0.0253 |

The full sensitivity tables, with their caveats, are in `reports/backtest_rule14.md`.

## 6. What the results show, and what they don't

**What they show:**
- **No reliable edge.** None of the 18 main tests has a Holm-adjusted p below 0.05. The smallest are 0.3436 (21 days) and 0.2240 (63 days), both WATCH in 2024 Q3 – 2026 Q3.
- **STRONG is not better than WATCH or than buys in general** in any consistent way:
  - At 21 days, combined, STRONG is +0.84% (p 0.25).
  - At 63 days, combined, STRONG is −0.42%, below WATCH (+0.89%) and all eligible buys (+1.30%).
  - The STRONG label, as defined in Rule 13, did not pick out better outcomes in this sample.
- **The typical outcome is negative.** Medians are negative in **17 of 18** main cells; the exception is STRONG, 2023 Q2 – 2024 Q2, 21 days (+1.81%). Share positive is below 50% in 17 of 18 cells. Where means are positive, a minority of large gains is pulling them up.
- **The two small unadjusted p-values are fragile.**
  - Both are WATCH, 2024 Q3 – 2026 Q3. Neither survives Holm.
  - Clustering by entry month weakens both, to 0.2546 and 0.1057.
  - With 18 tests, one or two unadjusted p-values below 0.05 are about what chance alone would produce.
- **STRONG, 2023 Q2 – 2024 Q2, 21 days (+2.50%, p 0.0515, Holm 0.4121) is not a finding.** It is the period with the lowest price coverage, and the one where survivorship bias is most likely.

**What they don't show:**
- **They do not show that insider purchases carry no information.** The test has limited power, especially for STRONG (see 8.6), and it uses one benchmark (SPY), one scoring rule and 3.5 years of data.
- **They do not show that a different label, window or benchmark would work.** Any such variant tried now would be exploratory, chosen after seeing these results, and would need its own pre-registration on new data.
- **They do not measure tradable profit.** There are no transaction costs, no position sizing, and no execution at the entry price.

## 7. Limitations

1. **Survivorship.**
   - 8,808 buys have no price data (8,832 before the 2026-11-20 retry), concentrated in older quarters.
   - They likely include delisted companies, plus some listed securities Yahoo did not return.
   - Missing delisted stocks can bias results upward, so the true means are more likely lower than reported than higher.
2. **Coverage.**
   - Price coverage is 81.96% over in-scope buys and 78.98% over all buys.
   - It is lower in 2023 Q2 – 2024 Q2 (76.20% / 73.62%) than in 2024 Q3 – 2026 Q3 (85.66% / 82.41%), which is why Rule 11 reports the periods separately.
   - Unpriced units are counted, not filled: 74 of 518 STRONG clusters, 541 of 3,823 WATCH clusters, and 6,709 of 50,446 buys.
3. **Shared symbols.**
   - 32 ticker symbols are used by more than one issuer (729 buys).
   - Rule 9 catches large gaps between the filed price and the market price, but not every case of symbol reuse. Some buys may be priced against the wrong company's series.
4. **T_strong look-ahead.**
   - The STRONG threshold (12) is the 90th percentile of cluster scores over the **whole** study period, including clusters after a given signal date.
   - A real-time user could not have known it in advance. It uses scores only, never returns, but it is still information from the future.
5. **The 2026-12-07 price-exposure deviation.**
   - During the G6 review, one buy's entry price and 21-day and 63-day exit prices were printed (filing 0000950170-25-077397; 1 of 78,495 buys). No return was printed or computed.
   - It was disclosed before the backtest, and no rule was changed afterwards.
6. **Yahoo Finance is not authoritative.**
   - Prices come from `yfinance`, which is not an official or audited price source. Adjusted closes, split data and symbol mapping can be wrong or change between fetches.
   - The prices were fetched through 2026-11-06, and the hash of `enriched_buys.csv` is recorded. A later fetch could differ.
7. **Other design limits.** Each is stated as a fact about the design, not a known bias:
   - SPY is the only benchmark.
   - Cluster returns are equal-weighted over the completing filing's buys.
   - Windows that had not closed by the last price date are excluded. At 63 days that is 2,286 buys and 216 clusters, all in the later period.
   - G6 was a self-attestation; external review is pending.

## 8. Possible reasons for the null result (hypotheses, not findings)

None of the following was tested. Each is a **hypothesis** that would need its own pre-registered test on data not used here.

1. **Routine trades dilute the signal (hypothesis).**
   - Cohen, Malloy and Pomorski (2012) separate "routine" insider trades, which follow a predictable pattern, from "opportunistic" ones. They report that the predictive power sits with the opportunistic trades.
   - Rule 13 does not draw that distinction. If routine buyers make up much of these clusters, any signal would be diluted.
2. **Information may already be in the price by entry (hypothesis).**
   - Entry is the first trading day after filing, and Rule 3 allows up to 30 days between trade and filing. Part of any price response may come before entry.
   - Lakonishok and Lee (2001) report that prices move little around insider trades and filings. That points the other way for the filing date itself, so this hypothesis is uncertain.
3. **The score may not measure information (hypothesis).**
   - The role weights and size buckets in Rule 13 were set by judgment, not estimated.
   - STRONG doing no better than WATCH is consistent with the score not ranking clusters by informativeness. It is also consistent with low power.
4. **Benchmark mismatch (hypothesis).**
   - SPY is a large-company index. If eligible buys lean toward smaller companies, differences between small- and large-company returns over 2023–2026 would show up as "abnormal" return, in either direction.
   - Lakonishok and Lee (2001) report that the predictive power of insider trades comes mainly from smaller firms, so size matters here. This study did not measure company size.
5. **Skewed returns (hypothesis).** Negative medians alongside some positive means suggest heavy right tails. A mean test on skewed returns, clustered by date, has less power than its N suggests.
6. **Low power, especially for STRONG (a rough derived figure, not pre-registered).**
   - A common approximation for the smallest effect a two-sided 5% test detects with 80% power is about 2.8 × SE. With the 21-day combined standard errors above:
     - STRONG ≈ 2.0% (SE 0.73%)
     - WATCH ≈ 0.9% (SE 0.33%)
     - all eligible buys ≈ 0.8% (SE 0.28%)
   - An effect for STRONG of the size reported in the literature (Cohen et al. report 82 basis points per month for opportunistic trades, measured differently) could go undetected here.
   - This is an approximation for reading the results, not a result of the backtest.
7. **Short, specific period (hypothesis).** 3.5 years, 2023 Q2 – 2026 Q3, is one market environment. Results may not carry over to other periods.

### References (verified by title, authors and year)

- Cohen, L., Malloy, C., & Pomorski, L. (2012). *Decoding Inside Information.* Journal of Finance, 67(3), 1009–1043. NBER Working Paper 16454 (2010).
- Lakonishok, J., & Lee, I. (2001). *Are Insider Trades Informative?* Review of Financial Studies, 14(1), 79–111.

The findings attributed to these papers above come from their abstracts; the full texts were not read for this report.

## 9. Insiders vs. politicians: comparison with `congressional-signals/`

The repository has a sibling module, `congressional-signals/`, that applies the same STRONG / WATCH / SKIP idea to members of Congress. This section compares the two studies using **only that module's committed recipe, status and reports**:

| File | Commit |
|---|---|
| `congressional-signals/recipes/congressional-signal-agent.md` | `d587f82` |
| `congressional-signals/status.md` | `d587f82` |
| `congressional-signals/reports/signal_report_20260630_163745.md` | `d587f82` |
| `congressional-signals/reports/backtest_report.md` | `4088e5c` |

No congressional data was pulled and nothing was recomputed. Every congressional number below is copied from one of those files. The module has no pre-registration file in git, and its code, data, RUN_LOG, `RESEARCH_REPORT.md` and `PAPER_DRAFT.md` were not read.

### 9.1 Design

| | This study (insiders) | `congressional-signals/` (politicians) |
|---|---|---|
| Who trades | corporate insiders: officers, directors, 10% owners | members of Congress (recipe, Purpose) |
| Data source | SEC Insider Transactions Data Sets: official bulk files, downloaded with hashes recorded (G1) | capitoltrades.com, a third-party site, scraped with Selenium; "no API, JS-rendered" (recipe, Source Inventory) |
| Prices | Yahoo Finance via `yfinance` | Yahoo Finance via `yfinance` (recipe) |
| Filing delay | Form 4 deadline of two business days (recipe, Look-ahead Rule). Rule 3 excludes buys filed more than 30 days after the trade. Entry is the first trading day **after** the filing date. | Entry is at the **disclosure date** (`backtest_report.md`). The files read do not state the reporting deadline or any rule on late disclosures, and none was added from outside sources. |
| Unit of signal | a cluster per issuer (CIK) | a decision per ticker (recipe, Purpose) |
| Cluster definition | ≥ 2 distinct insiders (owner sets merged) filing within 30 calendar days of the anchor filing (Rule 13) | politicians buying the same ticker "within 30 days" (`signal_report_…md` notes) |
| STRONG rule | score ≥ T_strong (90th percentile, 12) and > 0; ≥ 3 insiders, or ≥ 2 including a CEO/CFO; no 10b5-1 plan or unknown member. Score = Σ role weight × size factor (Rule 13). | "Entry-time tiering: cluster_size × max BCR (no look-ahead)" (`backtest_report.md`). The recipe's purpose names "cross-party cluster buys in sectors under active legislative oversight". The files read do not define BCR or the STRONG threshold. |
| Return measure | abnormal return = stock − SPY over identical dates; 21 trading days primary, 63 secondary (Rule 7) | alpha = return − SPY over the identical window; 30-day hold from disclosure (`backtest_report.md`). Trading or calendar days is not stated. |
| Pre-registration | `PRE_REGISTRATION.md`, Rules 1–14, registered 2026-11-04 to 2026-12-05 before any return was viewed; one amendment, before any return was viewed | none committed. The recipe has an open `[TODO: DEFINE] Statistical significance threshold for STRONG (t-test / bootstrap)`, which status.md says "blocks VERIFIED" |
| Statistical test | two-sided tests of mean = 0; SEs clustered by entry date (entry month and issuer as sensitivities); Holm over two families of 9 | none reported. The backtest gives means and win rates only, with no SE, p-value or multiple-testing adjustment |
| Gates | G1 ingest · G2 parse + conformance · G3 enrich (≥ 80% in-scope coverage) · G4 signals + pre-registration check · G5 agent + link sample · G6 attestation. All cleared and logged by a named human. | G1 conformance (columns present) · G2 GIGO promote (priced coverage ≥ 60%) · G3 cluster detect · G4 score · G5 research · G6 attest (recipe, Phase Gates) |
| Lifecycle status | DRAFT (0 open TODOs; G6 cleared as a self-attestation) | RUNNABLE-LIVE per status.md, "Not yet VERIFIED: awaiting human attestation gate (G6)". The gate decisions behind that status are in its RUN_LOG, which was not read. |
| Price coverage | 81.96% of in-scope buys; 78.98% of all buys | "4,166 priced (45%)" of 9,211 trades (status.md) |

### 9.2 Results the congressional module has committed

**Signal run** (`reports/signal_report_20260630_163745.md`, `d587f82`):
- 9,211 trades, 4,166 priced; tiers STRONG 33, WATCH 352, SKIP 40.
- Every STRONG signal is marked "Signal state: DRAFT".
- Each signal's alpha and win rate rest on n = 1 to 5 trades. These are not tests.

**Backtest** (`reports/backtest_report.md`, `4088e5c`). Mean 30-day return minus SPY, by tier, copied as reported:

| Tier | n | Alpha | Win% |
|---|---|---|---|
| STRONG | 815 | +0.23% | 50.3% |
| WATCH | 1212 | +0.54% | 50.6% |
| SKIP | 132 | -0.04% | 44.7% |
| SOLO | 3003 | -0.05% | 44.9% |
| ALL BUYS | 5162 | +0.13% | 47.1% |

The report states:
- "Alpha ordering STRONG ≥ WATCH ≥ SKIP holds: False".
- Caveats: "Small n on STRONG; in-sample; equal-weight, no transaction costs or slippage", amounts given as ranges, "Correlation, not proven causation".

**Is it comparable? Not as a test result.** The congressional backtest reports no standard errors, p-values or multiple-testing adjustment. It also differs from this study in four ways:
- The rules were not pre-registered.
- The window is 30 days, against 21 and 63 trading days here.
- It enters at the disclosure date, against the first trading day after filing here.
- Its unit is a qualifying buy within a tier: STRONG n = 815 there, while its signal report lists 33 STRONG signals.

So its figures cannot be set against the means, p-values and Holm-adjusted p-values in section 5. The two studies can only be compared by design (9.1) and descriptively.

**A descriptive observation (judgment, not a tested finding).** In both studies, the tier labeled STRONG does not show a higher mean market-adjusted return than WATCH:
- Congressional backtest: STRONG +0.23%, WATCH +0.54%.
- Here, 21 days combined: STRONG +0.84%, WATCH +0.54%, but at 63 days STRONG −0.42%, WATCH +0.89%. None of these differences is significant (section 5).

Neither study tested STRONG against WATCH directly.

Some figures in the module's committed files don't fully agree with each other; they are copied here as reported and were not investigated.

### 9.3 What the comparison shows and doesn't show

- **Shows:** two pipelines in the same framework that ask the same kind of question about different traders. Neither has evidence that its STRONG tier beats a market benchmark:
  - This study pre-registered the test and found no Holm-adjusted p < 0.05.
  - The congressional study reports small positive mean alphas without a test, and says its tier ordering does not hold.
- **Doesn't show:** whether insiders or politicians are better informed. The two studies cover different periods, sources, windows, entry rules and units, and only one of them reports statistical tests.
- **What a fair comparison would need** (hypothesis, not done):
  - the same pre-registered windows, entry rule, benchmark and tests;
  - the same unit of analysis;
  - congressional data from the official disclosure records rather than a third-party site.

---

*All results in sections 5–6 are copied from `reports/backtest_rule14.md` without change. Section 8, the readings in section 6 and the observations in section 9 are judgments (P8), labeled as such. Congressional figures in section 9 are copied from that module's committed files, cited by commit; nothing was recomputed.*
