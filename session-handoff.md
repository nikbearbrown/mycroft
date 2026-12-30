# Session Handoff — Mycroft

> Portable resume point for the next session/agent. Read this + `status.md` to
> continue without replaying the full conversation. Decisions and next actions in;
> narrative and raw tool output out. Full history: `logs/RUN_LOG.md`.

## Goal (one line)
Keep Mycroft (the book + finance-recipe system) current, and make the map match the repo.

## State now — 2026-12-30
- **Done:** Every recipe carries lifecycle frontmatter, so a status claim can be contradicted by evidence. `snickerdoodle` CLI (`run`/`gate`/`check`/`list`) is built and `check --all` reports 494 defects, nearly all one template-wide defect: gate tests that cannot fail (or, for `[DATE]`, cannot pass) in 95 of 97 recipes. The recipe Flags column was reconciled with what the step scripts implement — it gates `run`'s flag passthrough, so the mismatch was a crash, not a documentation nit. `_MANIFEST.md` and `.ai/manifest.yaml` now classify all 51 top-level paths, including the 10 contributor subsystems (1,005 tracked files) the map had never mentioned.
- **In progress:** Reviewing those subsystems. They are classified and marked `unreviewed`; none has been checked against `SNICKERDOODLE.md`, but 8 of the 10 are now inside the conformance default surface, so `npm run verify` reads them.
- **Blocked:** nothing.

## Key decisions
- `SNICKERDOODLE.md` is the constitution and governs; Snickerdoodle is the framework, and Mycroft, Madison, the-reallocation-engine are domains on it.
- Tool shims are generated, never hand-edited (rebuild via `node scripts/build-instructions.mjs --promote`).
- Portable layer is a thin index over the existing system — no content moved.
- Classifying a subsystem is not reviewing it. `unreviewed: true` is recorded deliberately so the open question stays visible instead of being silently resolved by listing it.
- Nothing belonging to another contributor is moved, renamed or edited. The map grows to fit the repo; the repo is not rearranged to fit the map.

## Next actions
1. **Continue `retail-investor-anxiety-index`** (in progress, 4/6 steps): step 5 (run approved tools) next: port the keyword pre-scorer and signal aggregator against sample/original-reference.json, record the five model calls as approval-required handoffs, and catch D12 (slang tickers) and D13 (an empty subreddit reported as 50). Note: the defective set halts step 3 by design, so a completed full sample run will need an envelope naming only the clean set. The fixture manifest names the step and output field that must catch each of D01-D15. The recipe body is another author's, so closing its `[TODO: DEV]` markers needs that edit agreed first.
2. **Fix the gate tests that cannot do their job.** `snickerdoodle check` lists them: 95 of 97 recipes, the same four template shapes in each. The recipes belong to many contributors, so this is a request with the check's output attached, starting with the two `RUNNABLE-SAMPLE` recipes it flags (`market-sentiment-analysis-part-1` gates 1, 3, 6; `scenariostresstestingagent` gates 1, 3, 4, 5, 6). A tested replacement for each shape would make the request easy to accept.
3. **Get `congressional-signals/` into the verify surface.** Its `data/verified/conformance_report.json` holds bare `NaN`, which `JSON.parse` rejects. The producer is that subsystem's, so this is a request to its owner, not an edit here. (The multi-document YAML defect this slot held is fixed — it was ours.)
4. **Decide what `multi-agents/` is.** It implements this book's central claim — a human answer key frozen and hashed before AI code generation, two independent checkers, a human approving — and nothing in the repo references it. Live work, finished artifact, or demonstration to cite from the manuscript?
5. **Run the `eval/` suite for real** — carried forward from the 2026-06-15 handoff and still open. Both runs under `eval/runs/` are named `__example`, so the §19 scorecard has never been produced from a real full-vs-baseline comparison (`npm run eval:score` / `eval:report`).

## Files that matter (and only these)
- canonical: `SNICKERDOODLE.md`, `DOMAIN.md`, `AGENTS.md`, `status.md`, `logs/RUN_LOG.md`
- the map: `_MANIFEST.md`, `.ai/manifest.yaml`
- touch next: nothing pending a decision here; see Next actions

## Do NOT
- Edit `AGENTS.md`/`CLAUDE.md`/tool shims by hand (generated — edit `instructions/`, then rebuild).
- Load `scripts/|docs/|data/mycroft-main/` as source (quarantined Tier 3).
- Commit `data/private/` or `.env`.
- Move, rename or rewrite another contributor's subsystem. Add to it or document it; do not rearrange it.
