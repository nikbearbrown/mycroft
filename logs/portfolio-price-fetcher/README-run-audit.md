# Portfolio Price Fetcher: a run audit across steps 1 to 6, sample mode

Adds an audit of a whole sample run of `recipes/portfolio-price-fetcher.md`: one script, `scripts/gigo/portfolio-price-fetcher-run-audit.py`, its
self-test, and its outputs beside each fixture set's data. Every step already audits itself (`ingest-audit.md`, `validate-audit.md`,
`quality-audit.md`); nothing compared the steps with one another, which is what a person has to do when they read the audits before
deciding anything about the recipe. `SNICKERDOODLE.md` says an audit "counts, compares and surfaces ... does not say pass; it says what it
found", and lists "audits generated and read" among the evidence for the step from SPECIFIED to RUNNABLE-SAMPLE. Python 3.9+ standard
library only; no network, no keys. Run every command from the repository root. **Nothing that was already in the repository was edited:** the
recipe, every earlier script, `logs/RUN_LOG.md` and every earlier output are byte-identical; this change is new files only.

## Run it

```bash
python3 scripts/gigo/portfolio-price-fetcher-run-audit.py                  # all six sets; writes the audits below; exit 0
python3 scripts/gigo/portfolio-price-fetcher-run-audit.py --set clean      # one set
python3 scripts/gigo/portfolio-price-fetcher-run-audit.py --no-write       # print the counts only
python3 scripts/tools/portfolio-price-fetcher-run-audit-self-test.py       # every check, recorded
```

## What it reads and writes

It reads, and never modifies (each input's SHA-256 is recorded in the audit): the recipe, the workflow it declares, the run envelope, the
frozen corpus with its two manifests, step 2's `ingested.json`, step 3's `validated.json`, step 4's `quality-checked.json`, step 5's
`portfolio-summary.json` and log, step 1's record and step 6's agent log and report. It writes, for each of the six sets:

| File | What it holds |
|---|---|
| `data/verified/portfolio-price-fetcher/<set>/run-audit.md` | for a person: the comparisons that differ first, then every comparison, then what the steps surfaced |
| `data/verified/portfolio-price-fetcher/<set>/run-audit.json` | the same rows for a machine, with the full left and right values and the inputs read |
| `data/verified/portfolio-price-fetcher/run-audit-summary.md` | one line per set: how many comparisons agree, differ or cannot be made |

## What it compares

28 comparisons per set, each naming the two things it compares and showing both values. Four of the kinds:

- **Conservation:** the corpus against its frozen manifest (names and SHA-256), every file either ingested or rejected by step 2, step 3's
  counts against step 2's and the corpus's, step 4's records in against step 3's promoted, verified plus rejected against records seen.
- **Recomputation:** each promoted price recomputed from the ingested body with the workflow's own rule (`regularMarketPrice`, unless it is
  null, absent or 0, then `previousClose`); each holding's value, cost, gain and percentage, and every total, recomputed from shares and
  prices with JavaScript's `toFixed(2)` rounding, which the recipe's porting notes describe (65098.125 is written 65098.13).
- **Carry-through:** step 4's prices against step 3's, step 5's against step 4's, step 5's shares and buy prices against the workflow's
  `Define Portfolio` node, the previous-close fallbacks counted again against the flags.
- **Step 6 against everything before it:** the counts in the agent log and in the report's own sentence, every path the log names, the steps
  the log says were completed against the outputs that exist now, and whether any gate decision is on file.

A comparison is **agrees**, **differs** or **not available** (an earlier step's output does not exist for that set, with the reason). A
difference is a finding, never an exit code; the audit stops only when an input that exists does not parse, or the recipe, workflow or
envelope cannot be read (exit 1), which is a conformance failure, not an audit result.

## What it found on the committed outputs

168 comparisons over six sets: **105 agree, 3 differ, 60 are not available.**

| Set | Agree | Differ | Not available | Differing rows |
|---|---:|---:|---:|---|
| clean | 26 | 2 | 0 | L3, L6 |
| defective | 10 | 0 | 18 | none |
| quality-duplicate | 21 | 1 | 6 | L3 |
| quality-far | 16 | 0 | 12 | none |
| quality-missing | 16 | 0 | 12 | none |
| quality-move | 16 | 0 | 12 | none |

- **Every comparison among steps 2 to 5 agrees** where both sides exist, including the recomputed prices, products and totals (L-rows are step 6).
- **The three differences are step 6 against what exists now, and they follow the recipe text.** The clean set's agent log lists steps 1, 3, 4, 5 and 6
  as completed (row L3) and its report says "step 2 (ingest) has no script yet" (row L6), while step 2's script exists and its output exists for the
  set. The quality-duplicate set's agent log lists the same five steps (row L3). Each audit's "recipe against scripts" table shows why: all six
  scripts exist, but the recipe still marks steps 2, 4 and 6 `[TODO: DEV]`, and step 6 takes its statuses from the recipe. Regenerating step 6
  gives the same two differences (checked in a scratch copy), so they are not stale output.
- **The not-available rows are outputs that were never produced for a set**, and each says so: the defective set has no step 4, 5 or 6 output
  because step 3 promoted nothing; step 5 has output only for the clean set; step 6 has an agent log and report only for the clean and
  quality-duplicate sets.
- **What the steps surfaced** is listed whole in each set's audit: the defective set's five rejects with their reasons, the conflicting NVDA records in
  the quality-duplicate set and the missing holding that follows from them, the two previous-close fallbacks in the clean set, the recipe against
  its scripts (above), and that no gate decision is on file for this recipe.

## Checks

`scripts/tools/portfolio-price-fetcher-run-audit-self-test.py`: 36 checks, all as expected, results in
`logs/portfolio-price-fetcher/run-audit-self-test-results.{json,md}`. They include the baseline above; that no input file changes when the audit
runs; reruns that are byte-identical; that the written audits contain no verdict word; that the audit's source cannot reach the network, read a
credential, start a process or read a clock; 23 deliberate attempts to break it, 22 of them changing one thing in a scratch copy and expecting
the audit to show that difference and the rows that logically depend on it (a changed byte in a fixture, a removed or added fixture, an altered
ingest hash, moved counts in steps 3 and 4, a changed price, a deleted flag, a changed total, shares or holding in step 5, a changed log count, a
changed report sentence, a deleted report, a deleted step 2 or step 3 output, emptied duplicate rejects, truncated JSON, no envelope, no
workflow, a removed step script, an unknown set); and a regeneration check that the committed audits are what the script writes now.

## Seams left for the maintainers (please read)

- **The recipe was not edited.** It still lists steps 2, 4 and 6 as `[TODO: DEV]` with `todos_open: 3` and status `DRAFT`. This audit is evidence
  for a person to read; it does not promote anything and clears no gate.
- **Re-running steps 5 and 6 on more sets would change the picture:** the baseline rows in the self-test state today's expected differences and
  not-available counts and will need updating when more outputs are committed. L3 and L6 follow the recipe text, not the age of the log, so they persist when step 6 is
  regenerated; they would be expected to stop once the recipe's step 2 is closed (the small edit `README-step-2.md` already describes), which is the
  maintainers' call and was not tested.
- **The audit is not one of the recipe's six steps.** It is run after the flow, and the recipe's step table and `snickerdoodle` do not list it, so
  `snickerdoodle check` reports no flags for it.
- **Not covered:** the adequacy of the numbers (for example the three quality lines), any live call (there is no approval record and every price is
  invented), whether the manifests list the right fixtures, and whether any gate has been cleared by a named person.
