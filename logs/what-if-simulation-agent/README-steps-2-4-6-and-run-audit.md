# What-If Simulation Agent: steps 2, 4 and 6, and a run audit (sample mode)

Adds the three scripts the recipe names for steps 2, 4 and 6, the fixtures and outputs they need, a self-test for each, and one
audit that reads what all six steps left behind. Python 3.9+ standard library only; no network, no keys. Run every command from the
repository root. **Nothing that was already in the repository was edited:** the recipe, steps 1, 3 and 5, `README.md` here,
`logs/RUN_LOG.md` and every earlier output are byte-identical; this change is new files only.

## Run it

```bash
python3 scripts/ingest/what-if-simulation-agent-ingest-inputs.py --set all           # step 2 (exits 1 by design: one truncated file in the defective set)
python3 scripts/gigo/what-if-simulation-agent-validate-data-shape.py --sample-dir data/raw/what-if-simulation-agent/sample/quality-duplicate   # step 3, per quality set
python3 scripts/gigo/what-if-simulation-agent-transform-quality-check.py             # step 4 (clean set)
python3 scripts/gigo/what-if-simulation-agent-transform-quality-check.py --fixture-set quality-duplicate   # exits 1 by design
python3 scripts/tools/what-if-simulation-agent-produce-human-report.py --now 2026-12-06T12:00:00+00:00    # step 6 (clean set)
python3 scripts/gigo/what-if-simulation-agent-run-audit.py                           # the run audit, every set
python3 scripts/tools/what-if-simulation-agent-ingest-self-test.py                   # each self-test records its own results
python3 scripts/tools/what-if-simulation-agent-quality-report-self-test.py
python3 scripts/tools/what-if-simulation-agent-run-audit-self-test.py
```

## What each piece adds

| Step | Script | What it does that the others do not | Writes |
|---|---|---|---|
| 2 | `scripts/ingest/what-if-simulation-agent-ingest-inputs.py` | reads the declared inputs without a live call: every fixture is ingested only if it matches the SHA-256 its manifest froze; every node of the workflow that carries a source or a credential is accounted for (webhook and respond skipped, the Groq request and the PostgreSQL write approval-required and never made); it judges nothing | `data/raw/what-if-simulation-agent/ingest/<set>/ingested.json` and `ingest-audit.md`, `ingest/source-check.json` |
| 4 | `scripts/gigo/what-if-simulation-agent-transform-quality-check.py` | step 3 accepts anything inside the workflow's five ranges and lets the workflow fill every empty field with a default. Step 4 normalises each accepted request as the workflow does (it calls the step-5 port's own function) and reports what step 3 cannot: repeated tickers (identical collapsed, conflicting both rejected), an empty ticker or company, five or more fields supplied by the workflow, an unknown horizon turned into `1year`, text numbers, zeros, values exactly on a Sim 1 threshold, extreme values | `data/verified/what-if-simulation-agent/<set>/quality-checked.json` and `quality-audit.md` |
| 6 | `scripts/tools/what-if-simulation-agent-produce-human-report.py` | the recipe's human report (reader, decision enabled, the fifteen sections in order) and agent log (the sixteen contract fields). It judges the four stop conditions from evidence, reports the six gates as what the files show (none is cleared), cross-checks steps 2, 3, 4 and 5 against each other before writing, and recommends only a sample-mode next phase | `reports/generated/what-if-simulation-agent-2026-12-06[-<set>].md`, `logs/what-if-simulation-agent-2026-12-06[-<set>].json` |
| audit | `scripts/gigo/what-if-simulation-agent-run-audit.py` | 34 comparisons per set across the steps; recomputes every step-5 component, score, recommendation, scenario probability, risk-flag count and confidence from the workflow's own JavaScript constants (read from its Aggregate & Score node); never says pass | `data/verified/what-if-simulation-agent/<set>/run-audit.{md,json}`, `run-audit-summary.md` |

The three numeric lines in step 4 (five defaulted fields, P/E over 150, debt/equity over 5, revenue growth over 5.0) are **ours, a
judgment**, written into every output; a flag asks a person to look and is not a verdict.

## The sample corpus added

`data/raw/what-if-simulation-agent/sample/` gains three sets next to `clean/` and `defective/`, frozen in their own
`quality-manifest.json` (the existing `manifest.json` is untouched): `quality-duplicate` (two conflicting requests for ALD, one request for
BFS sent twice and identical once normalised, one for CVL), `quality-defaulted` (an empty object; a name and ticker only; a risk level and an
unknown horizon only) and `quality-extreme` (P/E 400; growth 19.5 with debt/equity 8; zeros and text numbers; values on the thresholds).
**Every company, ticker and number is invented** and each file says so. Step 3 was run on each set; step 5 on `quality-duplicate`.

## What the checks found

- **Self-tests:** 38 of 38 for steps 4 and 6 (20 are deliberate attempts to break them), 29 of 29 for step 2 (15 deliberate breaks) and 44 of 44
  for the audit (33 deliberate breaks, each changing one thing in a scratch copy and expecting exactly the rows that depend on it). Results are in
  `logs/what-if-simulation-agent/*-self-test-results.{json,md}`, each with a "Did not test" list. Writing the audit's expectations from the logic of
  each row, and not from a run, corrected seven of my first-draft expectations (for example, a removed fixture is also named in step 6's log, so that row differs too), and one
  break test found a real gap: when step 5's log named another set's files, the audit reported "not available" and not "differs"; it now reports
  the difference.
- **Step 4 on the committed corpus:** the clean set has 10 flags over 15 requests (two threshold edges, an empty body, a blank name, text numbers,
  zeros); `quality-duplicate` rejects both ALD requests and collapses the repeated BFS one (exit 1); `quality-defaulted` raises `MANY_DEFAULTS` on all
  three; `quality-extreme` raises five flags. Step 5 simulated all five `quality-duplicate` requests, ALD twice with growth 0.22 and 0.27, without
  complaint: step 3 judges each file alone, and step 4 is where the pair is seen.
- **The audit on the committed outputs:** 170 comparisons over five sets: 113 agree, 0 differ, 57 are not available (outputs never produced for a set:
  step 4 for the defective set, step 5 and step 6 for the sets they were not run on). Every comparison that could be made agrees, including the 15 clean
  and 5 `quality-duplicate` step-5 results recomputed from the workflow's JavaScript. The audit also lists the recipe's steps against their scripts: all six
  exist, and the recipe still marks steps 2, 4 and 6 `[TODO: DEV]`.
- **Conformance:** `node scripts/conformance.mjs` over the new paths (68 files: 23 Markdown, 38 JSON, 7 Python) and `node scripts/manifest-check.mjs` pass.

## Seams left for the maintainers (please read)

- **Recipe text:** the recipe still shows steps 2, 4 and 6 `[TODO: DEV]` with `todos_open: 3` and status `DRAFT`, because it was not edited. Step 6's report
  lists them as typed TODOs and says so. Closing those steps and updating the status fields is a small edit to that one file. This change promotes
  nothing and clears no gate.
- **`snickerdoodle check what-if-simulation-agent`** adds 15 `built-not-documented` flags for options of the new scripts (the recipe's step-command
  table lists only `--sample`, `--no-write`). Rows to add when the recipe is next edited: step 2 `--set` `--raw-dir` `--out-dir` `--now` `--no-write` `--repo`;
  step 4 `--fixture-set` `--verified-dir`; step 6 `--fixture-set` `--now` `--repo` `--verified-dir` `--raw-dir` `--log-dir` `--report-dir`. The five
  `gate-test-cannot-*` flags it also lists were already there (the recipe's gate tests 1, 3, 4, 5 and 6).
- **Steps 3 and 5 still read their own inputs**, not step 2's or step 4's output; step 6 and the audit cross-check them (the committed audit shows they agree).
- Step 6 was run for the clean and `quality-duplicate` sets only; its reports and logs are dated `2026-12-06` and pinned with `--now`, and step 5's log for `quality-duplicate` carries the same date.
- **Not covered:** any live call (there is no approval record; the Groq request and the PostgreSQL write are only recorded handoffs), real company data (every request is
  invented), whether the simulators' investment logic is sound (it is compared with the workflow's JavaScript, not judged), whether the step-4 lines suit real requests, whether the
  manifests list the right fixtures, and whether any gate has been cleared by a named person.
