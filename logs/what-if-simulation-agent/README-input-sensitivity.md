# What-If Simulation Agent: an input sensitivity map (sample mode)

Adds one script, its self-test, and the map it writes. Python 3.9+ standard library only; no network, no keys. Run every command from the
repository root. **Nothing that was already in the repository was edited:** the recipe, steps 1 to 6, the run audit, `logs/RUN_LOG.md`, `README.md` here and
every earlier output are byte-identical; this change is new files only.

## Why

The run audit asks whether the six steps agree with each other and with the workflow's JavaScript, and every comparison it can make agrees. That
settles whether the pipeline computes what the workflow says. It does not say what the answer *depends on*. Step 3 accepts anything inside five ranges, so a
reader of a recommendation does not know which of the request's ten fields could have changed it. This map answers that for the step-5 port, one field at a
time, and puts the answer beside what the workflow's own code declares for the field.

## Run it

```bash
python3 scripts/gigo/what-if-simulation-agent-input-sensitivity.py                # writes the two outputs below (about 7 seconds)
python3 scripts/gigo/what-if-simulation-agent-input-sensitivity.py --no-write     # prints a one-line summary, writes nothing
python3 scripts/tools/what-if-simulation-agent-input-sensitivity-self-test.py     # records its own results under logs/what-if-simulation-agent/
```

Other options: `--requests N` (random requests for section C, default 300), `--seed S` (default 34), `--port PATH` (measure another copy of the step-5 port),
`--workflow PATH`, `--out-dir DIR`, `--repo DIR`, `--sample`.

## What it writes

`data/verified/what-if-simulation-agent/sensitivity/input-sensitivity.md` (for a person) and `.json` (for a program), with six sections:

| Section | What it shows |
|---|---|
| A | One field at a time from a middle request (the workflow's own defaults for the eight fields it defaults; company and ticker are placeholder names), across the field's whole accepted range: how many different recommendations, scores, confidences and return estimates come out |
| B | The port's answer at named points on the growth, P/E and debt/equity curves |
| C | The same change from 300 seeded random valid requests: in how many can varying the field change the recommendation, and the score |
| D | Which code nodes of the workflow read each of the ten fields (property reads, found by regular expression over the node's JavaScript) |
| E | The workflow's declared Sim 2 criterion weights beside the counts from C, labelled as two different measures |
| F | Step 4's own `MANY_DEFAULTS` counting function applied, unchanged, to two invented requests |

The grouping into **dial / step / never** is ours, a judgment, and its rule is written into the output (never: 0 of 300 requests where the field changed the
score; dial: ten or more different scores at the middle request; step: anything between). It labels the counts; it is not a verdict.

## What it found (on the committed output)

- **Five fields never changed the score:** `company`, `ticker`, `current_price`, `market_cap_billions` and `time_horizon` changed neither the recommendation nor the
  score in any of 300 requests. The workflow's Sim 1, Sim 2, Sim 3 and aggregate code does not read the first four (section D); the horizon only scales the
  scenario return estimates. They are read by the code that parses the request, builds the AI briefing, prepares the stored record and answers the caller.
- **Five fields can:** growth changed the recommendation in 300 of 300 requests, sentiment 260, P/E 130, risk appetite 121, debt/equity 19.
- **Shapes from the middle request:** growth gives 153 different scores across -1 to 20 and then gives the same answer from 1.0 to 20 (4.11, BUY, 91); P/E gives two
  scores in total, one step at 40 (HOLD 2.82 at 40, SELL 2.4 at 40.01); debt/equity gives one score across 0 to 20.
- **A declared weight and a measured count are different measures:** Sim 2 gives debt/equity a criterion weight of 0.20 (a share of that simulator's fit score);
  it changed the final recommendation in 19 of 300 requests. A weight says how much a criterion counts when it counts, not how often. The fit score changes band only at
  0.80, 0.55 and 0.30, so a criterion worth 0.20 changes the band only when the other three already sit near a cut.
- **Step 4's line, measured (section F):** a request that leaves out company, ticker, horizon, price and market cap (five fields, none of which changed the verdict) is
  flagged `MANY_DEFAULTS`; one that leaves out growth, sentiment, P/E and debt/equity (four fields, the numbers that can) is not. This reports a documented line
  that step 4 labels as a judgment; step 4 is not changed here.

## Self-test

`scripts/tools/what-if-simulation-agent-input-sensitivity-self-test.py`: 19 checks, 12 of them deliberate attempts to break the map, each changing one thing in a scratch
copy and expecting only the effect the logic of that change gives (a P/E cut moved in the port; an aggregate made to read price; the horizon multiplier fixed; a
different seed; step 4's line moved; a workflow weight changed; a workflow read added; the workflow removed, truncated or the port removed; bad options). All behaved as
expected on the first run. Results with a "Did not test" list: `input-sensitivity-self-test-results.{json,md}`. Because every check passed first time, the break
tests carry the weight; the two simpler checks (read-only, `--no-write`) were rewritten for clarity before that first run.

## Seams left for the maintainers (please read)

- **Recipe text:** the recipe still shows steps 2, 4 and 6 `[TODO: DEV]`, `todos_open: 3`, `DRAFT`; this change does not touch it and promotes nothing.
- **`snickerdoodle check what-if-simulation-agent`** lists 20 defects before and after this change: the 15 `built-not-documented` flags for the options of steps 2, 4 and 6 (from the merged change; the recipe is not edited) and 5 `gate-test-cannot-*` flags that were already there. This script is not a recipe step, so it adds none.
- **Step 4's `MANY_DEFAULTS`** counts the ten fields alike. Whether to weigh them is a decision for whoever owns step 4; this change only reports the count.
- **Not covered:** whether the simulators' investment logic is sound or whether any flat region or cut suits investing (described, not judged); any real company or request
  (every request is invented); what the AI briefing does with price, market cap, company and ticker (sample mode never calls the AI); whether 300 random requests in these ranges
  represent any real use; two fields changed together; any live call (there is no approval record).

A run-log entry for `logs/RUN_LOG.md` is in `logs/what-if-simulation-agent/run-log-entry-input-sensitivity-2026-12-06.md`, for a maintainer to paste if wanted.
