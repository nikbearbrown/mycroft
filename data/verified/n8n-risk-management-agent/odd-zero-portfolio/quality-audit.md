# Quality audit: n8n-risk-management-agent, set odd-zero-portfolio

- rows: 5; duplicates: none
- rejects: 0
- flags: 10
  - portfolio-value-not-positive (NVDA): Portfolio_Value '0': the position share is Infinity, so 'Position severely oversized' fires and the action is TRIM 50%
  - stale-quote (NVDA): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24
  - portfolio-value-not-positive (MSFT): Portfolio_Value '0': the position share is Infinity, so 'Position severely oversized' fires and the action is TRIM 50%
  - stale-quote (MSFT): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24
  - portfolio-value-not-positive (GOOGL): Portfolio_Value '0': the position share is Infinity, so 'Position severely oversized' fires and the action is TRIM 50%
  - stale-quote (GOOGL): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24
  - portfolio-value-not-positive (META): Portfolio_Value '0': the position share is Infinity, so 'Position severely oversized' fires and the action is TRIM 50%
  - stale-quote (META): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24
  - portfolio-value-not-positive (AMD): Portfolio_Value '0': the position share is Infinity, so 'Position severely oversized' fires and the action is TRIM 50%
  - stale-quote (AMD): latest trading day 2026-10-09 is 76 days before the run's date 2026-12-24

Notes:
- The rules can add up to 150 points (the largest points of each rule group: [40, 50, 30, 10, 20]), but the prompt to the model says the score is out of 100.
- 'Volatility' in the code is the size of one day's change divided by the price, times the square root of 252 times 100: a single day's move scaled to a year, not a measured volatility. The stop-loss width and the High volatility rule both move with it.

This audit says what it found. It never says pass: whether a flag matters is a person's judgment.
