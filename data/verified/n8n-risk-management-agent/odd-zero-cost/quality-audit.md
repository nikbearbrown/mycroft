# Quality audit: n8n-risk-management-agent, set odd-zero-cost

- rows: 5; duplicates: none
- rejects: 0
- flags: 6
  - stale-quote (NVDA): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24
  - stale-quote (MSFT): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24
  - stale-quote (GOOGL): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24
  - stale-quote (META): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24
  - avg-cost-not-positive (AMD): Avg_Cost '0': the unrealized percent is Infinity or NaN and the stop-loss price is 0 or NaN
  - stale-quote (AMD): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24

Notes:
- The rules can add up to 150 points (the largest points of each rule group: [40, 50, 30, 10, 20]), but the prompt to the model says the score is out of 100.
- 'Volatility' in the code is the size of one day's change divided by the price, times the square root of 252 times 100: a single day's move scaled to a year, not a measured volatility. The stop-loss width and the High volatility rule both move with it.

This audit says what it found. It never says pass: whether a flag matters is a person's judgment.
