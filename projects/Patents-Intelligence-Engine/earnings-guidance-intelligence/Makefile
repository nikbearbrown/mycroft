# Reproduce docs/results.md.
#
#   make eval            run the current code (TAG=v1.1) on test and dev, then score
#   make score           score all stored runs and write docs/results.md (no LLM calls)
#
# Stored runs live in data/eval/<tag>/ (system items, run logs, metadata are committed;
# databases are not). The v1 runs were made from commit 94b58c4, whose extraction code is
# identical to tag v1-frozen; to re-run them:
#   git worktree add ../ecis-v1 94b58c4 && cd ../ecis-v1 && make eval-test eval-dev TAG=v1-frozen
# and copy data/eval/v1-frozen/ back.
PY ?= .venv/bin/python
TAG ?= v1.1

.PHONY: eval eval-test eval-dev score estimate calendars test

eval: eval-dev eval-test score

eval-test:
	ECIS_EVAL_TAG=$(TAG) $(PY) -m ecis.eval.run_eval --split test

eval-dev:
	ECIS_EVAL_TAG=$(TAG) $(PY) -m ecis.eval.run_eval --split dev

score:
	$(PY) -m ecis.eval.score --write

estimate:
	$(PY) -m ecis.eval.run_eval --estimate --split test
	$(PY) -m ecis.eval.run_eval --estimate --split dev

calendars:          ## re-derive fiscal year-end and naming from SEC for registered tickers
	$(PY) -m ecis.main --refresh-calendars

test:
	$(PY) -m pytest -q
