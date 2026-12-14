# Input sensitivity map: what-if-simulation-agent (sample mode)

What this shows: for each of the request's ten fields, how many different answers the step-5 port gives when only that field changes, across everything step 3 accepts. It describes the workflow's own rules as they behave; it does not judge whether they suit investing, and it does not say pass. Every request here is invented; this is not investment advice.

Procedure: middle request = the workflow's own defaults for the eight fields it defaults (company and ticker are placeholder names) {"company": "Test Co", "current_price": 100, "debt_equity": 0.5, "market_cap_billions": 10, "pe_ratio": 25, "revenue_growth": 0.15, "risk_appetite": "medium", "sentiment_score": 0.5, "ticker": "TST", "time_horizon": "1year"}; random requests: 300, seed 34 (growth -0.2..1.0, sentiment 0..1, P/E 5..120, debt/equity 0..3, price 1..500, market cap 0.1..300; risk and horizon drawn from their allowed values).

## A. One field at a time, from the middle request, across its whole accepted range

| Field | Values tried | Different recommendations | Different scores | Different confidences | Different return estimates | Group (ours) |
|---|---:|---|---:|---:|---:|---|
| `company` | 3 | HOLD | 1 | 1 | 1 | never |
| `ticker` | 3 | HOLD | 1 | 1 | 1 | never |
| `revenue_growth` | 2101 | BUY, HOLD, SELL | 153 | 42 | 35 | dial |
| `sentiment_score` | 1001 | HOLD, SELL | 65 | 18 | 13 | dial |
| `risk_appetite` | 3 | HOLD, SELL | 2 | 2 | 2 | step |
| `time_horizon` | 3 | HOLD | 1 | 1 | 3 | never |
| `current_price` | 501 | HOLD | 1 | 1 | 1 | never |
| `pe_ratio` | 2001 | HOLD, SELL | 2 | 2 | 2 | step |
| `debt_equity` | 2001 | HOLD | 1 | 2 | 1 | step |
| `market_cap_billions` | 501 | HOLD | 1 | 1 | 1 | never |

The grouping is ours, a judgment, not the workflow's: **never** = the field changed the score in 0 of 300 random requests; **dial** = 10 or more different scores at the middle request; **step** = anything between. It is a label for the counts, not a verdict.

## B. The answer at named points

**revenue_growth** (other fields at the middle request)

| Value | Recommendation | Score | Confidence | Expected return |
|---|---|---:|---:|---|
| 0.0999 | SELL | 1.92 | 50 | -19% |
| 0.1 | SELL | 2.76 | 59 | -4% |
| 0.15 | HOLD | 2.82 | 61 | -3% |
| 0.25 | HOLD | 3.24 | 62 | +4% |
| 0.5 | HOLD | 3.54 | 72 | +10% |
| 0.9 | BUY | 4.02 | 88 | +18% |
| 1 | BUY | 4.11 | 91 | +20% |
| 2 | BUY | 4.11 | 91 | +20% |
| 5 | BUY | 4.11 | 91 | +20% |
| 10 | BUY | 4.11 | 91 | +20% |
| 19.5 | BUY | 4.11 | 91 | +20% |
| 20 | BUY | 4.11 | 91 | +20% |

**pe_ratio** (other fields at the middle request)

| Value | Recommendation | Score | Confidence | Expected return |
|---|---|---:|---:|---|
| 0 | HOLD | 2.82 | 61 | -3% |
| 25 | HOLD | 2.82 | 61 | -3% |
| 40 | HOLD | 2.82 | 61 | -3% |
| 40.01 | SELL | 2.4 | 53 | -11% |
| 80 | SELL | 2.4 | 53 | -11% |
| 150 | SELL | 2.4 | 53 | -11% |
| 400 | SELL | 2.4 | 53 | -11% |
| 2000 | SELL | 2.4 | 53 | -11% |

**debt_equity** (other fields at the middle request)

| Value | Recommendation | Score | Confidence | Expected return |
|---|---|---:|---:|---|
| 0 | HOLD | 2.82 | 61 | -3% |
| 0.5 | HOLD | 2.82 | 61 | -3% |
| 0.8 | HOLD | 2.82 | 61 | -3% |
| 1.5 | HOLD | 2.82 | 55 | -3% |
| 5 | HOLD | 2.82 | 55 | -3% |
| 20 | HOLD | 2.82 | 55 | -3% |

## C. In how many of 300 random valid requests can varying one field change the answer?

| Field | Can change the recommendation | Can change the score |
|---|---:|---:|
| `company` | 0 of 300 | 0 of 300 |
| `ticker` | 0 of 300 | 0 of 300 |
| `revenue_growth` | 300 of 300 | 300 of 300 |
| `sentiment_score` | 260 of 300 | 300 of 300 |
| `risk_appetite` | 121 of 300 | 194 of 300 |
| `time_horizon` | 0 of 300 | 0 of 300 |
| `current_price` | 0 of 300 | 0 of 300 |
| `pe_ratio` | 130 of 300 | 269 of 300 |
| `debt_equity` | 19 of 300 | 47 of 300 |
| `market_cap_billions` | 0 of 300 | 0 of 300 |

One middle request can mislead: a field can sit still there and move the answer elsewhere (see debt_equity in A and C).

## D. Which code nodes of the workflow read each field

| Node | Fields read (property reads) |
|---|---|
| 🔍 Parse & Validate Input | company (1), ticker (1), revenue_growth (3), sentiment_score (3), risk_appetite (2), time_horizon (3), current_price (1), pe_ratio (2), debt_equity (2), market_cap_billions (1) |
| 📈 Sim 1 — Growth vs Sentiment Tradeoff | revenue_growth (1), sentiment_score (1) |
| ⚖️ Sim 2 — Risk Appetite Simulator | revenue_growth (1), sentiment_score (1), risk_appetite (1), pe_ratio (1), debt_equity (1) |
| 🎯 Sim 3 — Threshold Break Simulator | revenue_growth (1), sentiment_score (1) |
| 🧠 Aggregate & Score All Simulations | revenue_growth (2), time_horizon (2), pe_ratio (2), debt_equity (2) |
| 🔄 Parse Groq Response | (none) |
| 🗄️ Prepare DB Record | company (1), ticker (1), revenue_growth (1), sentiment_score (1), risk_appetite (1), time_horizon (1), current_price (1), pe_ratio (1), debt_equity (1), market_cap_billions (1) |
| 📊 Build Final Response | company (1), ticker (1), risk_appetite (1), time_horizon (1), current_price (1), market_cap_billions (1) |
| 📝 Build AI Prompt | company (2), ticker (1), revenue_growth (1), sentiment_score (1), risk_appetite (2), time_horizon (1), current_price (1), pe_ratio (1), debt_equity (1), market_cap_billions (1) |

## E. Declared weights beside measured counts

These are two different measures. A Sim 2 criterion weight is a share of one simulator's fit score; the count is how often the final recommendation changed. A weight says how much a criterion counts when it counts; it does not say how often it counts.

Sim 2 fit score bands (cuts): [0.8, 0.55, 0.3]. Simulation weights in the final score: {'sim1': 0.45, 'sim2': 0.35, 'sim3': 0.2}.

| Field | Declared Sim 2 weight | Moves the recommendation in | Moves the score in |
|---|---:|---:|---:|
| `company` | none | 0 of 300 | 0 of 300 |
| `ticker` | none | 0 of 300 | 0 of 300 |
| `revenue_growth` | 0.3 | 300 of 300 | 300 of 300 |
| `sentiment_score` | 0.25 | 260 of 300 | 300 of 300 |
| `risk_appetite` | none | 121 of 300 | 194 of 300 |
| `time_horizon` | none | 0 of 300 | 0 of 300 |
| `current_price` | none | 0 of 300 | 0 of 300 |
| `pe_ratio` | 0.25 | 130 of 300 | 269 of 300 |
| `debt_equity` | 0.2 | 19 of 300 | 47 of 300 |
| `market_cap_billions` | none | 0 of 300 | 0 of 300 |

## F. Step 4's own counting, applied to two requests

Step 4 raises MANY_DEFAULTS when 5 or more of the ten fields were supplied by the workflow (its line, labelled there as a judgment). This applies its own function, unchanged, to two invented requests.

| Request leaves out | Fields supplied by the workflow | Count | Flagged |
|---|---|---:|---|
| the five fields that moved the verdict in 0 requests | company, ticker, time_horizon, current_price, market_cap_billions | 5 | yes |
| the four numbers that can move it | revenue_growth, sentiment_score, pe_ratio, debt_equity | 4 | no |

This is a measurement of a documented line. Nothing in step 4 was changed.

## What this does not cover

- Whether the simulators' investment logic is sound, or whether any flat region or cut suits investing: not judged.
- Any real company or real request: every request is invented.
- What the AI briefing does with price, market cap, company and ticker: sample mode never calls the AI.
- Whether 300 random requests in these ranges are representative of any real use.
- Interactions between two fields changed together: only one field changes at a time here.

This map reports what it found; it does not say pass. Whether a flat region, a cut or a count matters is a human call.
