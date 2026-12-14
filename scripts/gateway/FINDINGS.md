# How Mycroft picks models today

Findings for the Adaptive Model Routing & Inference Gateway.
Written 2026-09-02; updated 2026-09-10 (live calls), 2026-09-17 (fixture set
and first full run). Based on a read of scripts/, recipes/,
case-study-workflows/, projects/, data/, and logs/RUN_LOG.md. No PM or billing
access was available; every claim below cites a file or a logged call.

## 1. Model choice is hardcoded four incompatible ways

None is a routing abstraction, and one is not machine-readable at all.

| Where | How the model is chosen | Readable by code? |
|---|---|---|
| 204 stub scripts in `scripts/tools/` | Baked into the filename and a `NODE_NAME` constant, e.g. `'Groq Chat Model'`, `'Anthropic Model 3'` | No — an identity, not a setting |
| `scripts/tools/llm-model-invocation.py` | A `provider` payload field defaulting to `google_gemini`, with a `credential_env` lookup | Yes — but the file cannot be imported |
| `recipes/vendor-intelligence-brief.yaml:107` | Prose inside a description: `LLM (AWS Bedrock Nova Micro)` | No — it is documentation |
| 8 dirs under `case-study-workflows/` | `llm_provider/factory.py`, env-selected among fake/claude/gpt/gemini | Yes — but duplicated per workflow |

## 2. No live call existed in this repository

- 204 files under `scripts/tools/` hardcode `"live_call_performed": False`.
- Zero SDK or HTTP imports (`anthropic`, `openai`, `groq`, `httpx`, `requests`)
  anywhere under `scripts/`, excluding the quarantined `scripts/mycroft-main/`.
- No `requirements.txt` or `pyproject.toml` at the repo root.

The gateway is the first real inference path this repository has had.

## 3. 101 scripts cannot be imported

Every shared module is stored with hyphens and imported with underscores —
e.g. `scripts/gigo/ai-talent-shared.py` imported as `scripts.gigo.ai_talent_shared`.
A hyphen is a minus sign in Python, so these can never resolve. There are also
no `__init__.py` files. All 10 distinct shared-module imports are broken,
affecting 101 of 460 scripts across `tools/`, `gigo/`, and `ingest/`.

Consequence: `scripts/gateway/` imports nothing from those trees.

## 4. What Mycroft actually pays for

**One free-tier Groq account is the only provider with evidence of real use.**

### Evidence for Groq

- `scripts/gigo/ai-talent-shared.py:201` is the only script in the repo naming a
  concrete provider/model/credential triple:
  `{"provider": "groq", "model": "llama-3.1-8b-instant", "credential_env": "GROQ_API_KEY"}`
- `logs/RUN_LOG.md:92` — `[BLOCKER] Groq token limit at company #33 of 50 batch`
- `logs/RUN_LOG.md:99` — `Phase 3: Solve Groq token limit (upgrade tier or
  secondary provider for news classification)`

Hitting a token ceiling partway through a 50-company batch, with "upgrade tier"
named as a candidate fix, indicates a **free tier**. No paid plan is evidenced
anywhere in the repo.

### Everything else is configured, not confirmed

| Provider | What the repo shows | Reading |
|---|---|---|
| Anthropic | 44 `ANTHROPIC_API_KEY` references, all in the 8 case-study reference workflows or `finance-event-signals`, where `LLM_PROVIDER=deterministic` is the default | Configured, not evidenced |
| OpenAI / Gemini | Alternates in `.env.example` files that say "fill in the one provider you're using" | Options, not commitments |
| Ollama | `OLLAMA_BASE_URL` → `localhost:11434` | Local, free, no key |
| HuggingFace | One spec, `ProsusAI/finbert` — an embedding model | Not a chat tier |
| AWS Bedrock Nova Micro | Prose in `recipes/vendor-intelligence-brief.yaml:107`; no credential reference anywhere | Documentation only |

### Tier models changed twice

**2026-09-02.** Groq publishes no per-token rate for `llama-3.1-8b-instant` or
`llama-3.3-70b-versatile` — both show "Contact Sales". `prices.json` refuses
unpriced models by design, so the gateway could not call the models the repo
evidenced. All three tiers moved to publicly priced models on the same key.

**2026-09-17.** `qwen/qwen3.6-27b` began returning 404 "does not exist or you
do not have access", after two successful calls on 2026-09-10. It is gone from
Groq's model list. Groq's own deprecation page still recommends it as a
migration target, so their docs contradict their API. Replaced with
`qwen/qwen3.8-27b`.

| Tier | Model | Input /1M | Output /1M |
|---|---|---|---|
| cheap | `openai/gpt-oss-20b` | $0.075 | $0.30 |
| mid | `openai/gpt-oss-120b` | $0.15 | $0.60 |
| strong | `qwen/qwen3.8-27b` | $0.80 | $4.00 |

A pinned model can disappear between runs. That is an argument for checking
model availability at the start of a sweep rather than discovering it mid-run.

### Open question for whoever holds the budget

Groq's free-tier limit already blocked a production batch once (RUN_LOG
2026-07-09), and the strong tier's output cap of 1000 tokens per minute now
limits a full benchmark sweep to roughly one strong call per minute. Sprints
7–8 run at volume. Either a paid tier or a second provider is needed — a
spending decision, not an engineering one.

All three tiers share one provider and one key, so a rate limit or an auth
failure takes out the whole ladder at once. There is no tier to escalate to.

## 5. What the first live calls showed

Six gated calls, 2026-09-02 and 2026-09-10, prompt `"Reply with exactly one
word: ok"`. Source: `logs/gateway/first-live-call.jsonl`.

| # | Tier | max_tokens | In | Out | Cost | Latency | Result |
|---|---|---|---|---|---|---|---|
| 1 | cheap | 16 | 78 | 16 | $0.00001065 | 1,126 ms | empty — budget spent on reasoning |
| 2 | cheap | 256 | 78 | 77 | $0.00002895 | 382 ms | `ok` |
| 3 | cheap | 256 | 0 | 0 | $0.00 | 177 ms | invalid key → `provider_error` |
| 4 | mid | 256 | 78 | 47 | $0.00003990 | 617 ms | `ok` |
| 5 | strong | 256 | 17 | 181 | $0.00055320 | 1,170 ms | `ok` wrapped in a `<think>` block |
| 6 | strong | 256 | 17 | 245 | $0.00074520 | 1,424 ms | `ok`, after the fix |

Every successful call's cost was recomputed from the price table and matched
the log exactly. These are single observations on one trivial prompt.

**The price table does not give the cost.** Reasoning tokens are billed, and
each model reasons a different amount:

| | Sticker (output price) | Observed on this prompt |
|---|---|---|
| cheap → mid | 2× | 1.4× — the bigger model reasoned less (47 vs 77 tokens) |
| cheap → strong (3.6) | 10× | 19–26× — qwen reasoned 181–245 tokens at the top price |

**Models expose reasoning differently.** `gpt-oss` keeps reasoning out of the
response text. `qwen3.6-27b` returned it inline, in `<think>...</think>` tags,
ahead of the answer. That response passed every check the gate had at the
time — it was well-formed and wrong. Fixed by `strip_reasoning()` in the Groq
adapter, plus an answer check in the gate script.

**Reasoning length varies run to run.** Calls 5 and 6: identical prompt,
181 vs 245 output tokens, +35% cost. One call is not a cost measurement.

**Input tokens depend on the model.** 78 for `gpt-oss`, 19 for `qwen`, same
prompt. The overhead is `gpt-oss`'s prompt format, not a general cost.

**Cold start.** Call 1 took 1,126 ms, call 2 382 ms, same model. Latency
across single calls is not comparable.

**Auth errors must not escalate.** A 401 is `provider_error`, correctly — but
every tier shares the key, so a retry fails identically.

**`outcome: "ok"` means the provider returned, not that the answer is usable.**
Calls 1 and 5 were both `ok`.

## 6. What the first fixture set showed

24 synthetic fixtures, 4 per task type, labeled and frozen
(`scripts/gateway/bench/manifest.json`). Findings about the router and the
checks, before any model had been run.

**The simple router cannot reach strong on a short input.** Its only paths to
strong are a long input or escalation. Every seed input is under 200
characters, so the router sent 8 fixtures to cheap, 16 to mid and 0 to strong.
The labeler put 7 on strong — all short inputs with a trap. Router and labels
agree on 10 of 24.

**Deterministic checks catch malformed answers, not wrong ones.** A misread
sarcastic post still returns a valid label, so `label_in_set` passes and
nothing escalates. The benchmark sees the error because it has an answer key;
production has none.

**Some fixtures test the checks, not the models.** `summ-004`: a correct unit
conversion fails `numbers_grounded`. `summ-003`: the superseded figure passes
it. `extract-004`: an invented value passes `required_keys`.

**Why the fixtures are synthetic.** No real request corpus exists in the repo:
203 of 217 script sample payloads are generic placeholders;
`data/raw/market-sentiment-analysis-part-1/sample/` declares itself synthetic;
the Klarna mock transactions file holds 0 records. Fictional companies are
used so no fixture can be mistaken for market data. Results support claims
about how models handle these task types — not about Mycroft's traffic mix.

## 7. What the first full run showed

Three sweeps on 2026-09-17; the final one is `logs/gateway/runs/2026-09-17T015116-sprint4-run.jsonl`.

| | Value |
|---|---|
| Requests / attempts | 24 / 26 |
| Escalation | 8% (`rag-001`, `rag-004`) |
| Failure | 0% |
| Cost | $0.00250 total · $0.000104 per request |
| Latency | p50 393 ms · p95 734 ms |
| Graded | 16 of 24 · 14 correct |

**No wrong-but-valid answers appeared.** The count this sprint exists to
measure — an answer that passes every free check and is still wrong — came out
at **zero real cases** across 24 fixtures, including every deliberate trap:
sarcasm, a headline whose negative words belong to a rival company, two
statements in tension that do not contradict, and two distractor passages that
share the question's keywords. The two entries the run printed under that
heading are answer-key errors: `sent-001` and `sent-004` are keyed `negative`,
the models answered `positive`, and the models are right.

**The cheap tier handled the wrong-entity trap.** `sent-004` attributes
sentiment to the named company while the negative words belong to a rival —
the failure class that reached a finished brief per RUN_LOG. The 20b model got
it right.

**The first check failure was the check's fault, not a model's.** In the 01:44
sweep, all three escalations came from `verdict_with_quote` rejecting a quote
that spanned both statements — a sensible answer to "quote the conflicting
span". After the prompt was narrowed to one continuous span from a single
statement, all four contradiction fixtures passed and graded correct, and
escalation fell from 11% to 8%. The one remaining escalation pair was genuine:
the mid model answered without citing a passage.

**Escalated requests cost 3.2× a single-attempt one.** 8% of requests consumed
23% of the spend: $0.000282 each against $0.000088. Retrying is cheap in
absolute terms and expensive in relative terms, which is exactly why the
trigger has to be right.

**The cost ladder is not monotonic on trivial prompts.** On the gate prompt
the strong tier cost $0.0000232 (19 in / 2 out) against cheap's $0.00002895
(78 in / 77 out) — strong was 20% *cheaper* while its sticker output price is
13× higher. The crossover is near five output tokens: any real answer puts
strong far above cheap. What this establishes is narrow and still useful — the
sticker ratio and the observed ratio can point in opposite directions, and
which model is cheaper depends on how much each one says.

**A model can vanish between runs, and a cap can make a tier unusable.**
`qwen/qwen3.6-27b` 404'd a week after working. Its replacement was then
refused on every call because the configured 1024-token budget exceeded the
account's 1000 output-tokens-per-minute cap — a failure of configuration, not
of the model, which answered fine at 896.

## 8. Consequences

- Policy refers to tier names, never models; `prices.json` stays versioned and
  keeps retired models so old rows stay traceable.
- `max_tokens` is set per tier in `policy.json`, and must stay under the
  account's per-minute output cap or every call is refused before it runs.
- The router measures input in characters, because token counts depend on the model.
- A 429 about pacing is worth one retry; a 429 about request size is not.
- Sprint 5's judge is needed for the 8 extraction and summarization fixtures
  that no deterministic check can grade.
- Sprint 6 should ask whether `numbers_grounded` earns its place, given that it
  fails a correct unit conversion by design.
- Sprint 7 should run every fixture on all three tiers, several times each,
  discarding a warmup call — so the cheapest correct tier is measured rather
  than predicted, and cost is reported as a spread. At the strong tier's
  current cap that is roughly one call per minute.
- Sprint 8 must compare cost per *useful answer*, not per token.

## 9. What the first judged run showed

Three runs on 2026-09-24 -- a 2-fixture smoke (13:29), the full 8 (13:43), and
a 4-fixture re-run after the validator fix (14:00). 14 comparisons, 28 judging
calls, on `summarization` and `rag_answer` only: the tasks where no answer key
can exist. cheap wrote answer A, mid wrote answer B, strong judged, each pair
both ways round.

| result | count |
|---|---|
| tie | 10 |
| mid won | 1 |
| cheap won | 0 |
| inconsistent (verdict flipped when the answers swapped) | 3 |
| unparsed | 0 |

**Judging costs more than answering.** An answer cost $0.000086 on average; a
comparison cost $0.000420 in judging -- 2.4x the cost of producing the two
answers it compares, plus two strong-tier calls of latency. That ratio is the
argument for keeping the judge offline, and it is why a "route by judged
quality" design would be more expensive than always using the strong model.

**Three of 28 answers failed their check over a bracket glyph.** The mid tier
wrote its citation as 【0】 rather than [0], and `cites_context` saw no
citation at all. The answers were correct and cited the right passage. In the
request path each one is an escalation to a dearer tier bought by punctuation
-- the same class of defect as the `verdict_with_quote` false alarms in
section 7, found the same way: by reading what the models actually wrote.
`cites_context` now translates fullwidth brackets before matching, and the
out-of-range check is unchanged, so widening what counts as a bracket did not
widen what counts as a valid passage.

**The judge's disagreements are about degree, not direction.** All three
inconsistent results were `tie` one way round and a winner the other. Not once
did it pick A in one order and B in the other. And all 28 replies were a bare
FIRST / SECOND / TIE at a 256-token budget -- nothing unparseable, no
reasoning leaking into the verdict.

**The same pair judged twice does not give the same verdict.** rag-001 came
back `tie` at 13:29 and `inconsistent` at 13:43 and 14:00. rag-003 came back
`b` at 13:43 and `tie` at 14:00. The models rewrite their answers each run, so
a single sweep is one sample, not a measurement.

**On open prose, mid bought nothing measurable over cheap.** Ten ties, one mid
win, no cheap win. Read this as a hypothesis with evidence behind it, not a
result: the verdicts are model judgments no human has checked yet, the sample
is 8 fixtures, and the answers are one or two sentences long. Sprint 6 is what
decides whether these verdicts can be quoted at all.

### Consequences

- The judge never runs in the request path, and no routing decision reads a
  verdict. It costs more than the work it grades.
- Sprint 6 must hand-score these same pairs blind and measure agreement. Until
  then, no quality number from the judge belongs in a report.
- Sprint 7 needs several runs per fixture, not one: the answers, and therefore
  the verdicts, change between runs.
- A check that rejects a correct answer over formatting is a cost bug, not a
  cosmetic one. Both found so far (quote spans, citation brackets) were
  invisible until someone read the raw answers.

## 10. What the scorer check showed

Sprint 6. 32 pairs — 8 open-ended fixtures, 4 independently generated answer
pairs each — scored twice: once by the strong-model judge from section 9, once
by a human who could not see which tier wrote which answer, could not see the
judge's verdict, and was shown the two answers in a seeded random order so that
the human's own position bias could be measured the same way the judge's was.

|  | picked cheap | picked mid | tie |
|---|---|---|---|
| human | 11 | 16 | 5 |
| judge | 0 | 0 | 28 |

Four further pairs got no verdict at all: the judge contradicted itself when the
answers were swapped.

**Cohen's kappa is 0.00.** Raw agreement was 18%, which is exactly what chance
predicts given the two distributions. Per task type: `rag_answer` 27% raw, kappa
0.00; `summarization` 8% raw, kappa 0.00. Not weak agreement -- none.

**The judge never once picked a winner; the human picked one on 27 of 32.** A
rater that uses a single category has no discrimination to measure, so there is
nothing here to calibrate or tune toward. The judge is not a weak instrument for
these tasks, it is not an instrument.

**Section 9's main conclusion is withdrawn.** "On open-ended work, mid bought
nothing measurable over cheap -- 10 ties, 1 mid win, 0 cheap wins" was a
property of the instrument, not of the models. A human reading the same kind of
pairs saw a difference in 27 of 32 and favoured mid 16 to 11. Section 9 stays as
written, because the record is append-only; this section supersedes its
conclusion.

**The human showed no detectable order bias**: 13 picks for the first answer
shown, 14 for the second. The judge flipped its verdict on 4 pairs when the
order changed. Of the two raters, the one that cannot scale is the one whose
judgments are stable.

**Caveat, from the human's own notes.** Three notes read "more detailed", "well
detailed", "more clearer". The mid tier writes longer answers, so some of the
16-11 split may be a preference for thoroughness rather than for correctness.
This is a confound to watch in Sprint 7, not a reason to discount a kappa of
zero.

**Scope.** 32 pairs over 8 distinct fixtures. Four samples of one fixture are
four observations of the same task, not four tasks, so the effective coverage
is 8.

### Consequences

- The pairwise judge is retired as a quality measure for `summarization` and
  `rag_answer`. No number it produced may be quoted as a quality figure.
- Sprint 7's baseline reports judged quality for no prose task. Those two task
  types carry cost, latency and check-pass rate only, with quality recorded as
  unmeasured.
- Sprint 8's ship / don't-ship decision rests on the four task types that have
  an answer key, plus cost and latency everywhere. If that is not enough to
  decide, the honest outcome is "undecidable on the available evidence".
- The next cheap experiment is to remove TIE from the judge's options and force
  a choice, then re-measure. It separates two diagnoses that look identical from
  the outside: a judge that cannot tell these answers apart, and a judge that
  can but takes the safe option. One prompt change, 32 pairs, about two cents.
- Blind, independent scoring found this one week after the number was produced.
  The same discipline applied to section 9 at the time would have caught it
  immediately; the lesson is to run the check in the same sprint as the claim.

## 11. What the baseline showed

Sprint 7. Every fixture on every tier, three times each, with the router taken
out of the picture: 216 counted calls plus three discarded warmups, 0 provider
errors, $0.0147 total. Policy had only ever sent four fixtures to the cheap
tier; this is the first measurement of what each tier can actually do.

| tier | check ok | correct | mean cost | p50 | p95 |
|---|---|---|---|---|---|
| cheap | 99% | 55/60 (92%) | $0.000063 | 438 ms | 922 ms |
| mid | 100% | 59/60 (98%) | $0.000103 | 610 ms | 919 ms |
| strong | 99% | 55/60 (92%) | $0.000198 | 280 ms | 937 ms |

**The strong tier is the best at nothing.** It never leads on accuracy for any
task type -- it ties on three and loses on contradiction detection (75% against
mid's 100%) and structured extraction (83% against 92%) -- while costing 3.1x
cheap and 1.9x mid. Policy currently names it as an escalation target.

**Cost does not buy correctness.** 92% / 98% / 92% up the ladder. The premise
behind escalating to a dearer model does not hold here.

**The dearest tier is the fastest.** p50 280 ms against cheap 438 and mid 610.
Mid is the slowest thing in the system. Whatever the top tier is worth, latency
is the only axis where it leads.

**Every error in the run comes from two fixtures.** 169 of 180 graded answers
were correct, and all 11 failures are `contra-003` (5) and `extract-004` (6).
On the other 22 fixtures all three tiers were perfect on every repeat. Both
look like answer-key disputes rather than model errors:

- `contra-003` is keyed `consistent`; every tier that misses it answers
  `insufficient_evidence`. Its key was already flagged as debatable in Sprint 3
  and never resolved.
- `extract-004` is the no-guidance case, keyed `none` for all three fields.
  Models answer `{"metric":"none","direction":"none","period":"Q2"}`, taking
  the period from "Fake Industries CFO, Q2 call". Reading `period` as the
  call's own period is not unreasonable.

The entire measured accuracy difference between the tiers therefore rests on
two contested items.

**Routing by task type is 25.6% cheaper at identical measured accuracy.**
Taking the best tier per task type -- mid for contradiction detection and
extraction, cheap for the rest -- costs $0.001839 a sweep against all-mid's
$0.002473, with the same correctness on every gradeable type, and lower latency
because cheap's p50 beats mid's. That clears the threshold fixed in August:
at least 20% cheaper at equal quality and no more than 20% slower.

All-cheap would be 38.6% cheaper ($0.001519). If the two disputed fixtures
resolve in the models' favour, cheap and mid become indistinguishable on
everything measurable and all-cheap becomes the honest recommendation.

### Consequences

- Sprint 8 cannot be decided until `contra-003` and `extract-004` are ruled on,
  because they are the whole difference between the tiers. A second reader
  should rule, since the labeller who wrote them would otherwise adjudicate
  their own key.
- `summarization` carries no correctness figure and its routing is decided on
  cost alone. That must be stated wherever the recommendation appears.
- The escalation ladder as configured sends failures to a tier that is less
  accurate on the two task types that actually fail. Sprint 8 should test
  escalating cheap to mid and stopping there.
- 24 synthetic fixtures, three repeats, one provider, one day. The numbers are
  about these task types, not about Mycroft's traffic.


## 12. The decision

Sprint 8. Six routing policies replayed against the Sprint 7 baseline, fitted
on repeats 1-2 and evaluated on the held-out repeat 3. No new calls: the
baseline recorded cost, latency, check result and correctness for every fixture
on every tier, so a policy's behaviour is a lookup. Every policy is therefore
judged on the same answers, and a difference between two of them cannot be
run-to-run noise.

The thresholds were fixed in August, before any of this was measured: at least
20% cheaper at equal quality, and at most 20% slower.

| policy | mean cost | p50 | correct | vs current |
|---|---|---|---|---|
| current policy | $0.000098 | 633 ms | 19/20 | incumbent |
| **always cheap** | **$0.000067** | **438 ms** | 19/20 | **31% cheaper, 31% faster** |
| always mid | $0.000109 | 633 ms | 19/20 | 12% dearer |
| always strong | $0.000195 | 257 ms | 18/20 | 100% dearer, 59% faster |
| task-type table | $0.000084 | 522 ms | 19/20 | 14% cheaper, 18% faster |
| break-even | $0.000084 | 522 ms | 19/20 | 14% cheaper, 18% faster |

**One candidate clears the thresholds, and it is the simplest one available:
send every request to the cheap tier.** No router, no table, no per-request
arithmetic. 31% cheaper and 31% faster than what the gateway does today, at the
same measured correctness.

**The two clever policies lost, and lost for the same reason.** Both route
contradiction detection and structured extraction to mid, because the fit split
measured mid as more accurate on those task types (100% and 92% against cheap's
83% and 75%). On the held-out repeat that advantage did not reproduce: the only
errors were `extract-004`, wrong on all three tiers, and `contra-003`, wrong on
strong alone. So both policies paid mid's premium and got nothing for it, and
both landed at 14% cheaper -- short of the 20% bar.

This is what the holdout was for. Fitted, mid looked worth paying for.
Evaluated, it wasn't.

**The break-even rule and the task-type table made identical choices.** The rule
that has been reserved since Sprint 3 as the "clever version" reduces, on this
data, to the same table a human would write by eye. It is not wrong; it is
redundant.

### What this result does not establish

- **The holdout can barely separate quality.** Every policy but always-strong
  scores 19/20. "Quality held" is satisfied arithmetically, but at n=20 with a
  single error it is a weak claim, and that error is `extract-004`, whose
  answer key is itself disputed. If the ruling goes the models' way, every
  policy scores 20/20 and the decision rests on cost and latency alone.
- **No escalation fired.** There were no check failures at all in the held-out
  repeat, so Sprint 4's retry rule contributed nothing here and is untested by
  this comparison.
- **Summarization is routed on cost alone** -- four of the 24 requests -- because
  the judge that was supposed to grade it scored kappa 0.00 (section 10).
- 24 synthetic fixtures, one provider, one held-out repeat.

### Consequences

- Sprint 9 packages "always cheap" as the recommendation, with the escalation
  machinery retained but no longer load-bearing: it costs nothing when checks
  pass and it is the only thing standing between a malformed answer and the
  caller.
- The strong tier should be dropped from the default ladder. It is dearer than
  mid, less accurate than mid on the two task types that fail, and its single
  advantage -- latency -- is not something any current caller has asked for.
- The honest headline is that the project set out to build adaptive routing and
  the measurement says not to. A rule that chooses per request has to beat a
  constant, and here it did not.


## 13. What shipping it changed

Sprint 9. The decision from section 12 is now what the code does.

**policy.json 0.3.0** sets every task type to start on cheap and escalate to
mid. Four types moved off mid: structured extraction, contradiction detection,
summarization and rag_answer. Strong is no longer any task type's escalation
target. It stays in `tier_order` and keeps its budget, because the
context-window walk-up still needs it for an input that fits nothing smaller.

A consequence worth naming rather than discovering: length promotion moves a
request one tier, and everything now starts on cheap, so promotion reaches mid
and stops. Strong is reachable only when an input does not fit mid's window.
That is intended.

**`quality_check: "none"`** is now a legal value, and summarization and
rag_answer carry it. They were `offline_judge` until the judge scored kappa
0.00 (section 10). A task routed on cost alone should say so in the file that
routes it, not only in a report.

**Reliability has tests rather than assumptions.** Thirteen new ones covering
the two layers where failure is decided: how a provider error is classified
(a bad key terminal, a pacing 429 retryable, an oversize 429 terminal despite
being a 429, a timeout recorded as a timeout) and what the gateway does about
it (a total outage returns a result and not an exception; every failed attempt
still writes a row; a partial outage still answers). None touch the network.

**The manifest was re-cut, and the reason matters.** Merging main normalised
line endings in two fixture files, so their SHA-256 no longer matched. The
parsed content was verified identical to commit `2df2f37` before re-freezing,
and `.gitattributes` now pins those files so the hashes are stable across
machines. A re-freeze without that verification would be indistinguishable
from editing the answer key.

**An attestation exists** (`ATTESTATION.md`), in the SNICKERDOODLE format,
including the mandatory "did not test" section. Its largest entries are that
no real Mycroft traffic has ever passed through the gateway, and that two of
six task types have no quality measure at all.

## 14. There is no traffic to measure

Sprint 10. The plan was to capture Mycroft's real model requests and re-run
the whole measurement against them, because every number in sections 1-13
describes 24 synthetic fixtures. The inventory ended that plan in its first
day.

**Every run artifact in this repository says `live_call_performed: false`.**
That holds for all six steps of `scenariostresstestingagent`, for
`contradiction-detection-agent`, for `market-sentiment-analysis-part-1`, and
for every `run-approved-tools` record. Every recipe is gated at Gate 5 and runs
in sample mode. A recorder that captures live calls would capture nothing.

`bench/corpus.py` collects every model request in the repository from both
sources that exist -- prepared handoff artifacts and the gateway's own logbook
-- and reports what it finds:

| | |
|---|---|
| request records | 509 |
| prepared but never sent | 16 (5 with empty payloads) |
| calls that actually happened | 493, costing $0.06300 |
| sources other than the gateway | 1 recipe, 16 requests |

| caller | requests |
|---|---|
| bench/baseline.py | 228 |
| bench/judge_run.py | 92 |
| bench.judge | 92 |
| bench/run.py | 81 |
| contradiction-detection-agent | 16 |

**The gateway is 97% of Mycroft's model traffic, and the only thing that has
ever generated any.** The instrument built to measure the platform's spending
is, so far, the platform's spending -- all $0.063 of it, across nine sprints.

### What the sixteen real requests show

They are not traffic, but they are real intentions: prompts written, a model
named, a budget chosen, awaiting a gate that has not cleared. All sixteen come
from `contradiction-detection-agent`, all name the same model, and all ask for
the same budget. Prompt sizes run 1,302 to 1,642 characters, median 1,334 --
comfortably under contradiction detection's 4,000-character promotion
threshold, so policy 0.3.0 would route every one of them to the cheap tier.

Routing is not the problem. **27 of them fail before routing matters:**

- **16 unpriced model.** Every request names `llama-3.3-70b-versatile`, which
  is not in the tier ladder and for which Groq publishes no per-token rate --
  the reason the ladder moved off Llama in Sprint 2 (section 4). Sent through
  the gateway today, each raises `UnknownModelPrice` and never reaches the
  provider. The gateway cannot price the model Mycroft's recipes actually name.
- **11 over budget.** Each asks for 2,000 output tokens. The tier budgets are
  512, 512 and 896, and 2,000 is more than double the largest -- and twice the
  strong tier's entire per-minute cap. Policy 0.3.0 would truncate all of them.

The five requests with empty payloads are recorded as incomplete rather than
dropped, because a corpus that hides its gaps is worse than one that shows
them.

### Consequences

- The recorder planned for Sprint 11 is cancelled. There is nothing to record.
- The question becomes answerable instead as: **can the gateway serve what
  Mycroft's recipes intend to ask, and at what cost?** Sprint 11 replays the
  sixteen offline against the router and price table.
- Two concrete blockers now have owners: price `llama-3.3-70b-versatile` from
  an evidenced source or map the recipe's intent onto a priced tier, and
  establish whether 2,000 tokens is a measured requirement or an inherited
  default.
- Prompt text is deliberately absent from the corpus. Records carry a length
  and a SHA-256, which is enough to size, price and deduplicate a request, and
  keeps other people's data out of a committed file.
- A standing caveat for every claim this project has made: nothing here has
  been measured against production load, because there is no production load.
## 15. What the gateway would do with Mycroft's real requests

Sprint 11. The 16 prepared requests found in section 14, replayed through the
router and the price table. Nothing was called: the router is a pure function
of task type and input length, and pricing is arithmetic.

Eleven are routable; five have empty payloads. All eleven are between 1,302 and
1,642 characters, far below contradiction detection's 4,000-character promotion
threshold, so **every one routes to the cheap tier** under policy 0.3.0.

| | estimate | upper bound |
|---|---|---|
| whole batch of 11 | $0.001976 | $0.002835 |

The estimate reads four characters to a token; the upper bound reads one, and
gives every request its full output budget. `contradiction-detection-agent`'s
entire model workload costs about **two tenths of a cent**.

**The budget cut is not an economic decision.** Each request asks for 2,000
output tokens and policy 0.3.0 would serve 512, truncating all eleven. Serving
the full 2,000 would cost **$0.006886** for the batch against $0.001976 — a
difference of **$0.004910**. Half a cent buys the whole recipe its asked-for
budget. The 512 limit was set from gate calls that used at most 77 output
tokens on one-word answers; a contradiction review that must quote a
conflicting span is not that shape of work, and nothing has measured what it
actually needs.

**What this cannot say.** The recipe names `llama-3.3-70b-versatile`, which has
no published per-token rate, so there is no figure to compare the gateway's
cost against. A cost is stated here; no saving is claimed.

### Consequences

- Raising the cheap tier's budget for this task type is a question about
  truncation, not about money. It needs one measurement -- what a real
  contradiction review actually emits -- not a cost argument.
- Whether this account permits 2,000 output tokens on `openai/gpt-oss-20b` is
  unverified. The 1,000-per-minute cap found in Sprint 4 was specific to the
  strong tier's model.
- The action-to-task mapping (`llm_review_of_flags` to
  `contradiction_detection`) is a human judgment recorded in `replay.py`. An
  unmapped action is reported, never guessed.


## 16. The model Mycroft's recipes name cannot be bought

Sprint 12. Section 14 found that all 16 prepared requests name
`llama-3.3-70b-versatile`, and that the price table has no rate for it. The
assumption was that this was a gap in our table. Rechecking Groq's published
model list on 2026-11-17 shows it is not.

| model | published price | max completion tokens |
|---|---|---|
| llama-3.3-70b-versatile | **Contact Sales** (Enterprise tier) | 32,768 |
| openai/gpt-oss-20b (cheap) | $0.075 / $0.60 per 1M | 65,536 |
| openai/gpt-oss-120b (mid) | $0.15 / $0.60 per 1M | 65,536 |
| qwen/qwen3.8-27b (strong) | $0.80 / $4.00 per 1M | 16,384 |

**There is no rate to record.** The model is sold on an Enterprise tier with
"Contact Sales" where a number would be. The price table now carries it as an
entry marked `unpriced`, with the reason, so the refusal explains itself
instead of telling a caller to go and add a figure that does not exist.
`prices.py` now rejects any entry carrying neither rates nor a reason -- a
half-finished price entry is how a rate later gets read as zero.

**The recipe may not be able to run as written at all**, with or without the
gateway. An Enterprise-only model on a developer-plan key is likely to be
refused outright. That is worth telling `contradiction-detection-agent`'s owner
before its approval gate clears rather than after.

**All three tier prices were unchanged** from the 2026-09-17 reading, two
months on. Re-stamped rather than re-derived.

**2,000 output tokens is not a model limit.** `gpt-oss-20b` permits 65,536
completion tokens, so the 512 that would truncate all 16 requests is purely our
own policy budget. Whether the work needs 2,000 remains unmeasured; one call
with a generous budget would settle it, and that is the next sprint.

**A rate limit we had attributed to the model belongs to the account.** The
published developer-plan limit is 250,000 tokens per minute. In Sprint 4 this
account was refused at 1,000 output tokens per minute on qwen, which set the
strong tier's 896-token budget. That cap is a property of this plan, not of the
model, and a paid plan would lift it.


## 16. The model Mycroft's recipes name cannot be bought

Sprint 12. Section 14 found that all 16 prepared requests name
`llama-3.3-70b-versatile`, and that the price table has no rate for it. The
assumption was that this was a gap in our table. Rechecking Groq's published
model list on 2026-11-17 shows it is not.

| model | published price | max completion tokens |
|---|---|---|
| llama-3.3-70b-versatile | **Contact Sales** (Enterprise tier) | 32,768 |
| openai/gpt-oss-20b (cheap) | $0.075 / $0.30 per 1M | 65,536 |
| openai/gpt-oss-120b (mid) | $0.15 / $0.60 per 1M | 65,536 |
| qwen/qwen3.8-27b (strong) | $0.80 / $4.00 per 1M | 16,384 |

**There is no rate to record.** The model is sold on an Enterprise tier with
"Contact Sales" where a number would be. The price table now carries it as an
entry marked `unpriced`, with the reason, so the refusal explains itself
instead of telling a caller to add a figure that does not exist. `prices.py`
now also rejects any entry carrying neither rates nor a reason -- a
half-finished price entry is how a rate later gets read as zero.

**The recipe may not be able to run as written at all**, with or without the
gateway: an Enterprise-only model on a developer-plan key is likely to be
refused outright.

**All three tier prices were unchanged** from the 2026-09-17 reading.

**2,000 output tokens is not a model limit.** `gpt-oss-20b` permits 65,536, so
the 512 that truncated these requests is policy, not capability.

**A rate limit attributed to the model belongs to the account.** The published
developer-plan limit is 250,000 tokens per minute; this account was refused at
1,000 output tokens per minute on qwen in Sprint 4, which set the strong
tier's 896 budget. That cap is a property of this plan.

## 17. What it took to serve one real request

Sprint 13. The first request Mycroft ever prepared and never sent, served
through the gateway end to end. It took three live calls and two fixes to get
there, and both fixes were defects in the gateway rather than the recipe.

**The budget override reached the plan and not the call.** A measurement
requested at 2,000 output tokens quietly ran at policy's 512, truncated on
cheap, escalated, truncated again on mid, and returned nothing -- for
$0.000552. The printed plan said 2,000 the whole time. `gateway.handle` now
takes `max_tokens`, and it follows the request onto the retry, because
retrying a truncated answer at the budget that truncated it buys nothing.

**The topic matched and the contract did not.** The request had been mapped
onto `contradiction_detection`, whose validator demands a verdict and a quote.
The recipe produces a flag report: `ticker`, `company`, `resolve_id`, `flags`.
So the gateway served the request correctly and then rejected a good answer
against a checker never written for it, twice, at 464 and 803 output tokens.
The mapping was a human judgment recorded as one, and only a live call could
have shown it was wrong.

Policy 0.4.0 adds `contradiction_report` for the contract the recipe actually
has. Adoption was promised without a rewrite, so the gateway gained the
recipe's contract rather than the recipe adopting the gateway's.

**A budget set by measurement instead of judgment.** Observed output: 464
tokens on cheap, 803 on mid, 963 on the passing run. The task type carries
`max_tokens_override: 1024` rather than raising every tier's budget, which
would weaken truncation detection for every other task type -- truncation is
only detectable against the budget given.

**It then worked.** One real request, routed to cheap, 963 output tokens,
check passed, **$0.000319**. The recipe's whole 11-request workload would cost
about $0.0035.

### Consequences

- 963 of 1,024 is 61 tokens of headroom, and the measured range is now
  464-963 across three runs. That is the same shape as the strong tier in
  Sprint 2 (245 of 256) shortly before it truncated. Watch it; 1,280 may be
  the honest number.
- `contradiction_report` has no benchmark fixtures. `test_fixtures.py` names
  the gap in a `WITHOUT_FIXTURES` list that fails the moment it closes, so the
  exemption cannot rot quietly. They are owed before any result quotes this
  task type.
- Which recipe action maps to which task type now lives in policy
  (`serves_actions`), not in a table inside a tool, so the two cannot drift.
- Adoption is now a one-line call site for that recipe, waiting on its
  approval gate -- and on whoever owns it deciding whether a model it cannot
  price is a blocker worth raising.

## 18. What real traffic says about the recommendation

Sprint 14. The Sprint 8 decision -- always use the cheap tier -- was measured
on 24 synthetic fixtures. This is the first test of it against work Mycroft
actually wrote: all 11 servable requests from `contradiction-detection-agent`,
run once on cheap and once on mid, one attempt each, no retries, so the two
tiers are compared on the same work rather than mixed into one number.

| | cheap | mid |
|---|---|---|
| served | 10 (1 rate-limited) | 11 |
| **check passed** | **4/10 (40%)** | **7/11 (64%)** |
| total cost | $0.002686 | $0.006023 |
| mean per request | $0.000269 | $0.000548 |
| mean output tokens | 792 | 809 |
| p50 latency | 1,237 ms | 2,110 ms |

On the benchmark the two tiers were close -- 92% against 98%. On real work the
gap is 24 points, and it runs the same direction but far wider.

**The 1,024 budget is wrong, and it is contaminating the comparison.** Four of
the 21 calls stopped at exactly 1,024 and were recorded as truncated: FXF and
FXR on cheap, FXC and FXP on mid. Section 17 noted that 963 of 1,024 left 61
tokens of headroom and was worth watching; it was exceeded within one sprint.

The recipe asked for 2,000 output tokens. Sprint 11 called that inherited
rather than needed, and Sprint 13 set 1,024 from three observations. Twenty-one
observations say the recipe was closer to right than the measurement that
overruled it. Three samples looked like a settled range and were not.

**The failures are two different things and should not be pooled.**

| failure | cheap | mid |
|---|---|---|
| `missing_keys` -- did not follow the output contract | 4 | 2 |
| `truncated` -- hit our budget | 2 | 2 |

Excluding truncation, which is this project's defect rather than the model's:
cheap 4/8 (50%), mid 7/9 (78%).

**The break-even rule, run on these numbers, lands on a knife edge.** Starting
cheap pays only when `c_cheap + (1 - p_cheap) * c_mid < c_mid`:

- at the observed pass rates: $0.000597 against $0.000548 -- **mid wins**
- excluding truncated calls: $0.000542 against $0.000548 -- **cheap wins, by
  $0.000006**

A rule that reduced to a hand-written table on synthetic fixtures (section 12)
produces a genuinely close call on real work. Which side it falls on depends
entirely on a budget now known to be set too low, so neither answer can be
quoted yet.

**The first live rate limit in the project's history.** FXL returned a 429 on
cheap. In serving mode the retry rule would have caught it as a retryable
provider error; in measuring mode it was correctly left to fail, because a
retry would have put two tiers in one row.

### The verdict, stated exactly

"Always cheap" was measured on six synthetic task types and holds there.
On the one real task type that can be tested, cheap passes its free check 40%
of the time against mid's 64%, and the comparison is corrupted by a token
budget that truncated calls on both tiers. **The recommendation is suspended
for `contradiction_report`** pending a re-measurement at a corrected budget.
It is not withdrawn for the six benchmark task types, where nothing new has
been measured.

### What this cannot say

- These are **check-pass rates, not correctness**. No answer key exists for
  real requests, and `contradiction_report` has no fixtures, so nothing here
  says whether a passing answer was right -- only that it had the required
  shape.
- One task type, one recipe, 21 calls, one provider.
- Both tiers show large latency tails (cheap up to 9.9 s, mid to 11.5 s)
  consistent with rate-limit pacing on a free plan, so the latency figures
  describe this account rather than the models.

### Consequences

- Raise `contradiction_report`'s budget override and re-run both tiers. Until
  then neither the 40/64 split nor the break-even result should be quoted.
- A budget set from three observations was wrong within a sprint. Budgets
  should be set from a distribution, not a handful of samples, and should be
  revisited when the sample grows.
- `contradiction_report` still has no fixtures, so this task type has a free
  check and no correctness measure of any kind.
## 19. How a recipe actually adopts this

Sprint 15. The question that opened this sprint was how anyone would use the
gateway. The first answer drafted was a one-line Python helper and a
`python -m gateway` CLI -- designing for a developer who does not exist in
this repository. Reading how Mycroft already runs its agents gave a different
answer.

**Mycroft runs steps, not libraries.** `snickerdoodle run <recipe> --step
<slug>` parses two tables out of the recipe's own markdown -- Step Commands
and Script Locations -- and spawns `python <script> --flags`. The recipe file
is the registry; there is nothing else to configure. Every step takes
`--input` as a JSON string or path, writes `--output`, and prints a JSON node
result.

So adoption is **two rows in a recipe's markdown**:

| Serve the LLM call | `snickerdoodle run <recipe> --step serve-llm` | `--input` `--output` `--approved` |
| Serve the LLM call | `scripts/tools/gateway-serve.py` | tools |

No import, no path manipulation, no new vocabulary, and no change to any other
step. One generic script serves every recipe rather than one copy per recipe.

**The gate is respected, not bypassed.** Every converted node in this
repository emits `live_call_performed: false` and waits for Gate 5. So does
this one: without `--approved` it emits a plan -- tier, budget, cost ceiling,
routing reason, and any notes about an unpriceable model -- and calls nothing.
Approval is a flag a human types. A gate that defaults to open is not a gate
(SNICKERDOODLE P4).

**A failed check is not a failed step.** When an answer comes back and fails
its validator, the step still exits 0 and reports `served_check_failed` with
`review_required: true`. The call happened, it is in the logbook, and it cost
money; whether the answer is usable is a human's judgment, not an exit code.
A provider error is different and does exit 1.

**The project's oldest finding, applied to itself.** The entry point has to be
`gateway-serve.py` to match this repo's tool naming -- and a file with a
hyphen in its name cannot be imported, which is exactly the defect section 3
recorded about 101 scripts under `scripts/tools|gigo|ingest`. So the logic
lives in `scripts/gateway/recipe.py`, which is importable and unit tested, and
the hyphenated file is a 40-line shim. The one test that must run as a
subprocess says so in its docstring.

**No HTTP service, deliberately.** Sprint 9's plan allowed for one. Section 14
found that Mycroft makes no live model calls at all -- every recipe is gated
and in sample mode, and 493 of 509 requests in the repository are the
gateway's own. Building a service for traffic that does not exist is the
mistake this project keeps catching in other people's reasoning. The handover
says what would have to be true first.

### Consequences

- `contradiction-detection-agent` can adopt the gateway with a two-row diff,
  and the step will refuse to call until its Gate 5 clears -- which is the
  state it is already in.
- Any other recipe with an LLM node can do the same without a line of code.
- The step's output carries cost, tier, tokens, check result, request id and
  both config versions, so a recipe's own report inherits the provenance
  rather than having to reconstruct it.

## 20. A ceiling set from censored data, and a comparison inside its own noise

Sprint 16. Sprint 14 suspended "always cheap" for `contradiction_report`
pending a corrected budget. This sprint corrects the budget, and finds that
the budget was the smaller of two problems.

**Sprint 14's own correction was underdetermined.** Truncation is this
project's defect rather than the model's, so section 18 reported the
comparison with truncated calls removed. There is more than one defensible way
to remove them, and on Sprint 14's data they do not agree:

| correction | p_cheap | p_mid | start cheap | start mid | winner |
|---|---|---|---|---|---|
| as observed | 40% | 64% | $0.000597 | $0.000548 | mid by $0.000050 |
| pass rate only, as published | 50% | 78% | $0.000542 | $0.000548 | cheap by $0.000005 |
| excluded from cost too | 50% | 78% | $0.000510 | $0.000517 | cheap by $0.000007 |
| paired complete cases, n=6 | 33% | 67% | $0.000562 | $0.000500 | mid by $0.000062 |

Section 18 took truncated calls out of the pass rate and left them in the cost
means, where they sit at the ceiling and are the most expensive output a call
can produce. Taking them out of both flips nothing -- but then the two tiers
are averaged over different requests, because they truncated on different
ones. Pairing restores identical work and costs five of eleven requests to do
it. Two corrections say cheap, two say mid. The choice of correction decided
the answer, which means there was not one.
`scripts/gateway/bench/realtraffic.py` now computes all four and refuses to
name a winner when any call sat at the ceiling.

**The ceiling was derived from lengths an older ceiling had censored.** Sprint
13 set 1,024 from three observations -- 464, 803, 963 -- of which 464 and 803
were themselves cut off at the 512 then in force. Sprint 14 then found 4 of 21
calls stopping at exactly 1,024. A run whose answers stop at the budget cannot
say where the budget belongs: the lengths it did not observe are exactly the
ones that would have said.

**Measured uncensored.** On 2026-12-14 both tiers served the same eleven
requests with the budget at 2,000 and nothing reached it.

| | cheap | mid |
|---|---|---|
| served | 11 of 11 | 10 of 11 (one rate-limited) |
| check passed | 5 (45%) | 7 (70%) |
| truncated | 0 | 0 |
| missing keys | 6 | 3 |
| output tokens p50 | 899 | 782 |
| output tokens max | 1,306 | 1,131 |
| total cost | $0.003321 | $0.005392 |
| mean per request | $0.000302 | $0.000539 |
| p50 latency | 1,645 ms | 2,126 ms |

Across the 21 served calls: minimum 576 output tokens, median 825, p90 1,131,
maximum 1,306. **Five exceeded 1,024 and one exceeded 1,280** -- the number
section 17 had floated as the honest one. Policy 0.5.0 sets
`max_tokens_override` to 2,000, which is also the figure the recipe asked for
from the start. The floor is measured; the headroom over 1,306 is judgment.

**Half the comparable calls changed outcome between the two runs.** Taking only
requests served on both dates and truncated on neither -- so the budget change
cannot explain them -- 8 of 16 flipped pass to fail or fail to pass. Five of
eight on cheap, three of eight on mid. Output lengths moved by 250 tokens on
average on cheap, and `FXG` went from 655 tokens to 1,306 on the same prompt,
same tier, same model.

**The decision sits inside that noise.** Starting cheap pays iff
`p_cheap > c_cheap / c_mid`, which on these costs is **56.0%**. The observed
rate is 45.5%, five of eleven. Two more passing requests out of eleven move it
to 63.6% and the answer flips. The instrument has just demonstrated swings
larger than that between two runs of the same eleven requests.

### The verdict, stated exactly

- The budget is fixed and the fix is recorded with the rule that should have
  governed it: a ceiling is set only from a run in which no call reached it.
- Mid is ahead on both dates -- 64% against 40%, then 70% against 45% -- and
  every correction on the uncensored run agrees.
- The margin is nevertheless inside the measurement's own noise, so **the
  recommendation stays suspended for `contradiction_report`**. What it is
  waiting on has changed: not a budget, which is now correct, but repeats.
- "Always cheap" for the six synthetic task types is untouched. Nothing in
  this sprint measured them.

### What this cannot say

- Nothing here is about correctness. `required_keys` is a shape check, and no
  answer key exists for a real request. A wrong report with four correct keys
  passes.
- One task type, one recipe, one provider, one attempt per request.
- The rate limit moved: Sprint 14 lost `FXL` on cheap, this run lost `FXR` on
  mid. It is a property of the account and the moment, not of a tier.
- Why the answers vary this much is not established. Temperature, provider-side
  batching and prompt sensitivity are all untested here.

### Consequences

- `scripts/gateway/handoff.py` records the effective budget on every measured
  row and in the result header. Until now a result file revealed its ceiling
  only when some call had hit it, so the one run you could read the budget off
  was the run the budget had censored.
- Settling the tier question needs repeats, which the Sprint 7 baseline had and
  the real-traffic harness never inherited. Three repeats over eleven requests
  on both tiers is 66 calls and roughly $0.028 at the rates measured here.
- Section 18's 40%/64% and both of its break-even figures should be read as
  one draw from a noisy process, not as measurements of tier quality.
