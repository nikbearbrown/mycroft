# Backtest — PRE_REGISTRATION.md Rule 14

- Run at: 2026-12-08T19:37:42Z
- Script: backtest.py `c39a44bd3df8…`
- `enriched_buys.csv`: `bd5fdf25b9df…`
- `clusters.json`: `77aaf3c8dc05…`
- `fund_lookup.csv`: `ee8262ad1cd9…`
- `PRE_REGISTRATION.md`: `65c3179590cd…`
- T_strong: 12
- Gate checks: 10 of 10 pass
- Rule 14 vs code: 11 of 11 match

Abnormal return = stock return − SPY return over identical dates (Rule 7). Two-sided tests of mean = 0. Main SE clustered by entry date; Holm over the 9 main tests of each window. This is research, not financial advice.

## 21-trading-day abnormal return (primary)

| Period | Group | N units | N (closed) | N unpriced | N not closed | Mean | SE (entry date) | t | df | p | p (Holm) | Median | Share > 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Combined | STRONG | 518 | 444 | 74 | 0 | 0.84% | 0.73% | 1.16 | 307 | 0.2486 | 1.0000 | -0.09% | 49.8% |
| Combined | WATCH | 3,823 | 3,282 | 541 | 0 | 0.54% | 0.33% | 1.63 | 775 | 0.1028 | 0.7194 | -0.68% | 47.5% |
| Combined | all_eligible_buys | 50,446 | 43,733 | 6,709 | 4 | -0.05% | 0.28% | -0.17 | 867 | 0.8672 | 1.0000 | -1.19% | 44.9% |
| 2023 Q2 – 2024 Q2 | STRONG | 160 | 127 | 33 | 0 | 2.50% | 1.27% | 1.97 | 100 | 0.0515 | 0.4121 | 1.81% | 56.7% |
| 2023 Q2 – 2024 Q2 | WATCH | 1,577 | 1,245 | 332 | 0 | -0.01% | 0.53% | -0.01 | 277 | 0.9882 | 1.0000 | -1.35% | 45.1% |
| 2023 Q2 – 2024 Q2 | all_eligible_buys | 20,034 | 16,204 | 3,830 | 0 | 0.36% | 0.39% | 0.92 | 309 | 0.3570 | 1.0000 | -1.20% | 45.0% |
| 2024 Q3 – 2026 Q3 | STRONG | 358 | 317 | 41 | 0 | 0.17% | 0.88% | 0.20 | 206 | 0.8450 | 1.0000 | -0.95% | 47.0% |
| 2024 Q3 – 2026 Q3 | WATCH | 2,246 | 2,037 | 209 | 0 | 0.87% | 0.42% | 2.08 | 497 | 0.0382 | 0.3436 | -0.24% | 49.0% |
| 2024 Q3 – 2026 Q3 | all_eligible_buys | 30,412 | 27,529 | 2,879 | 4 | -0.29% | 0.38% | -0.76 | 557 | 0.4487 | 1.0000 | -1.17% | 44.9% |

> **Caveats (with every result).**
> - Survivorship risk: 8,808 buys have no price data (8,832 before the 2026-11-20 retry), concentrated in older quarters. They likely include delisted companies, plus some listed securities Yahoo did not return. Missing delisted stocks can bias results upward. Must be reported with the backtest.
> - Price coverage (Rule 10, both figures): over in-scope buys 81.96% (2023 Q2 – 2024 Q2 76.2%, 2024 Q3 – 2026 Q3 85.66%); over all buys 78.98% (73.62%, 82.41%).
> - T_strong limitation (Rule 13): the threshold uses scores from the whole study period, including clusters after a given signal date.
> - Deviation (2026-12-07, logs/RUN_LOG.md): before this backtest, one buy's entry price and 21-day and 63-day exit prices (filing 0000950170-25-077397, 1 of 78,495 buys) were printed during the G6 review; no return was printed or computed.

### 21-day sensitivities: SE clustered by entry month and by issuer (p unadjusted)

| Period | Group | Mean | SE (month) | clusters | p (month) | SE (issuer) | clusters | p (issuer) |
|---|---|---|---|---|---|---|---|---|
| Combined | STRONG | 0.84% | 1.03% | 43 | 0.4221 | 0.67% | 351 | 0.2137 |
| Combined | WATCH | 0.54% | 0.66% | 43 | 0.4234 | 0.29% | 1,414 | 0.0657 |
| Combined | all_eligible_buys | -0.05% | 0.61% | 43 | 0.9391 | 0.32% | 2,874 | 0.8852 |
| 2023 Q2 – 2024 Q2 | STRONG | 2.50% | 1.48% | 16 | 0.1121 | 1.28% | 101 | 0.0545 |
| 2023 Q2 – 2024 Q2 | WATCH | -0.01% | 1.31% | 15 | 0.9953 | 0.43% | 695 | 0.9855 |
| 2023 Q2 – 2024 Q2 | all_eligible_buys | 0.36% | 1.08% | 16 | 0.7433 | 0.46% | 1,608 | 0.4343 |
| 2024 Q3 – 2026 Q3 | STRONG | 0.17% | 1.32% | 28 | 0.8967 | 0.79% | 273 | 0.8264 |
| 2024 Q3 – 2026 Q3 | WATCH | 0.87% | 0.75% | 28 | 0.2546 | 0.37% | 1,084 | 0.0205 |
| 2024 Q3 – 2026 Q3 | all_eligible_buys | -0.29% | 0.72% | 28 | 0.6966 | 0.40% | 2,437 | 0.4698 |

> **Caveats (with every result).**
> - Survivorship risk: 8,808 buys have no price data (8,832 before the 2026-11-20 retry), concentrated in older quarters. They likely include delisted companies, plus some listed securities Yahoo did not return. Missing delisted stocks can bias results upward. Must be reported with the backtest.
> - Price coverage (Rule 10, both figures): over in-scope buys 81.96% (2023 Q2 – 2024 Q2 76.2%, 2024 Q3 – 2026 Q3 85.66%); over all buys 78.98% (73.62%, 82.41%).
> - T_strong limitation (Rule 13): the threshold uses scores from the whole study period, including clusters after a given signal date.
> - Deviation (2026-12-07, logs/RUN_LOG.md): before this backtest, one buy's entry price and 21-day and 63-day exit prices (filing 0000950170-25-077397, 1 of 78,495 buys) were printed during the G6 review; no return was printed or computed.

## 63-trading-day abnormal return (secondary)

| Period | Group | N units | N (closed) | N unpriced | N not closed | Mean | SE (entry date) | t | df | p | p (Holm) | Median | Share > 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Combined | STRONG | 518 | 416 | 74 | 28 | -0.42% | 1.54% | -0.27 | 288 | 0.7870 | 1.0000 | -2.81% | 43.3% |
| Combined | WATCH | 3,823 | 3,094 | 541 | 188 | 0.89% | 0.60% | 1.49 | 739 | 0.1365 | 0.9553 | -1.85% | 45.6% |
| Combined | all_eligible_buys | 50,446 | 41,451 | 6,709 | 2,286 | 1.30% | 0.90% | 1.45 | 830 | 0.1479 | 0.9553 | -2.26% | 44.8% |
| 2023 Q2 – 2024 Q2 | STRONG | 160 | 127 | 33 | 0 | 2.90% | 2.50% | 1.16 | 100 | 0.2481 | 1.0000 | -0.29% | 48.8% |
| 2023 Q2 – 2024 Q2 | WATCH | 1,577 | 1,245 | 332 | 0 | -0.39% | 0.93% | -0.42 | 277 | 0.6735 | 1.0000 | -2.17% | 44.6% |
| 2023 Q2 – 2024 Q2 | all_eligible_buys | 20,034 | 16,204 | 3,830 | 0 | 1.00% | 0.59% | 1.69 | 309 | 0.0923 | 0.7382 | -1.77% | 45.7% |
| 2024 Q3 – 2026 Q3 | STRONG | 358 | 289 | 41 | 28 | -1.87% | 1.92% | -0.98 | 187 | 0.3308 | 1.0000 | -3.72% | 40.8% |
| 2024 Q3 – 2026 Q3 | WATCH | 2,246 | 1,849 | 209 | 188 | 1.75% | 0.78% | 2.25 | 461 | 0.0249 | 0.2240 | -1.55% | 46.2% |
| 2024 Q3 – 2026 Q3 | all_eligible_buys | 30,412 | 25,247 | 2,879 | 2,286 | 1.50% | 1.42% | 1.05 | 520 | 0.2942 | 1.0000 | -2.51% | 44.2% |

> **Caveats (with every result).**
> - Survivorship risk: 8,808 buys have no price data (8,832 before the 2026-11-20 retry), concentrated in older quarters. They likely include delisted companies, plus some listed securities Yahoo did not return. Missing delisted stocks can bias results upward. Must be reported with the backtest.
> - Price coverage (Rule 10, both figures): over in-scope buys 81.96% (2023 Q2 – 2024 Q2 76.2%, 2024 Q3 – 2026 Q3 85.66%); over all buys 78.98% (73.62%, 82.41%).
> - T_strong limitation (Rule 13): the threshold uses scores from the whole study period, including clusters after a given signal date.
> - Deviation (2026-12-07, logs/RUN_LOG.md): before this backtest, one buy's entry price and 21-day and 63-day exit prices (filing 0000950170-25-077397, 1 of 78,495 buys) were printed during the G6 review; no return was printed or computed.

### 63-day sensitivities: SE clustered by entry month and by issuer (p unadjusted)

| Period | Group | Mean | SE (month) | clusters | p (month) | SE (issuer) | clusters | p (issuer) |
|---|---|---|---|---|---|---|---|---|
| Combined | STRONG | -0.42% | 2.29% | 41 | 0.8567 | 1.48% | 330 | 0.7790 |
| Combined | WATCH | 0.89% | 0.89% | 41 | 0.3253 | 0.58% | 1,360 | 0.1272 |
| Combined | all_eligible_buys | 1.30% | 1.19% | 41 | 0.2829 | 1.07% | 2,782 | 0.2232 |
| 2023 Q2 – 2024 Q2 | STRONG | 2.90% | 2.85% | 16 | 0.3247 | 2.67% | 101 | 0.2796 |
| 2023 Q2 – 2024 Q2 | WATCH | -0.39% | 1.65% | 15 | 0.8161 | 0.84% | 695 | 0.6421 |
| 2023 Q2 – 2024 Q2 | all_eligible_buys | 1.00% | 1.19% | 16 | 0.4168 | 1.19% | 1,608 | 0.4016 |
| 2024 Q3 – 2026 Q3 | STRONG | -1.87% | 3.11% | 26 | 0.5526 | 1.78% | 250 | 0.2945 |
| 2024 Q3 – 2026 Q3 | WATCH | 1.75% | 1.04% | 26 | 0.1057 | 0.78% | 1,017 | 0.0253 |
| 2024 Q3 – 2026 Q3 | all_eligible_buys | 1.50% | 1.82% | 26 | 0.4201 | 1.62% | 2,323 | 0.3574 |

> **Caveats (with every result).**
> - Survivorship risk: 8,808 buys have no price data (8,832 before the 2026-11-20 retry), concentrated in older quarters. They likely include delisted companies, plus some listed securities Yahoo did not return. Missing delisted stocks can bias results upward. Must be reported with the backtest.
> - Price coverage (Rule 10, both figures): over in-scope buys 81.96% (2023 Q2 – 2024 Q2 76.2%, 2024 Q3 – 2026 Q3 85.66%); over all buys 78.98% (73.62%, 82.41%).
> - T_strong limitation (Rule 13): the threshold uses scores from the whole study period, including clusters after a given signal date.
> - Deviation (2026-12-07, logs/RUN_LOG.md): before this backtest, one buy's entry price and 21-day and 63-day exit prices (filing 0000950170-25-077397, 1 of 78,495 buys) were printed during the G6 review; no return was printed or computed.
