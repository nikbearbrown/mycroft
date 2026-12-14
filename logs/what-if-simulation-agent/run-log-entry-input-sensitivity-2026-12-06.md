# Run-log entry, 2026-12-06: What-If Simulation Agent, input sensitivity map (sample mode)

Written as its own file because this change does not edit any existing file, including `logs/RUN_LOG.md`. A maintainer may paste it there.

- **Recipe:** `recipes/what-if-simulation-agent.md` (status DRAFT, unchanged; steps 2, 4 and 6 still carry `[TODO: DEV]` in the recipe text).
- **Added:** `scripts/gigo/what-if-simulation-agent-input-sensitivity.py`, its self-test, the map it writes (`data/verified/what-if-simulation-agent/sensitivity/input-sensitivity.{md,json}`), the self-test results and a README.
- **Inputs:** the step-5 port run on invented requests (a middle request and 300 seeded random valid requests); the workflow the recipe declares (read for sections D and E); step 4's counting function. No request file, no network, no clock.
- **Result:** company, ticker, price, market cap and horizon changed neither the recommendation nor the score in any of 300 requests; growth changed the recommendation in 300, sentiment 260, P/E 130, risk appetite 121, debt/equity 19. Self-test 19 of 19 as expected (12 deliberate breaks). Two runs are byte-identical.
- **Open:** the recipe is not edited; step 4's `MANY_DEFAULTS` count is reported, not changed; no gate cleared, no live call, no approval record; `snickerdoodle check what-if-simulation-agent` lists the same 20 defects before and after (15 `built-not-documented` from the earlier change, 5 `gate-test-cannot-*`); this change adds none.
