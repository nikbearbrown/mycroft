# Self-test results: what-if-simulation-agent, step 2 (ingest)

29 of 29 checks behaved as expected. Each row says what was run, what was seen and what was expected; the break tests are the rows in section C.

| Section | Ran | Saw | Expected | As expected |
|---|---|---|---|---|
| A baseline | step 2 on every set (--set all) | exit 1; (ingested, rejected) per set {'clean': (15, 0), 'defective': (9, 1), 'quality-duplicate': (5, 0), 'quality-defaulted': (3, 0), 'quality-extreme': (4, 0)} | exit 1 because the defective set holds one truncated file; counts {'clean': (15, 0), 'defective': (9, 1), 'quality-duplicate': (5, 0), 'quality-defaulted': (3, 0), 'quality-extreme': (4, 0)} | yes |
| A baseline | step 2 with no --set (the default set) | exit 0; set clean: 15 ingested, 0 rejected | exit 0; the clean set, 15 ingested | yes |
| A baseline | every clean record's body and hash against its file | all equal | each body is the file's JSON unchanged and each hash is the file's SHA-256 | yes |
| A baseline | the defective set: out-of-range, list and truncated requests | d01 ingested True; d09 top-level array; rejects ['defective/d10-truncated-json.txt']; reason not valid JSON (Expecting ','  | d01 (growth above 20) and d09 (a list) are ingested without judgment; only the truncated .txt is rejected, as not valid JSON | yes |
| A baseline | source-check.json: the nodes that carry a source or a credential | [('Webh', 'skipped'), ('Groq', 'approval-required'), ('Save', 'approval-required'), ('Resp', 'skipped')]; live calls performed: False | webhook skipped, Groq approval-required, PostgreSQL approval-required, respond skipped; none approved, none performed | yes |
| B with step 3 | the files step 2 ingested or rejected, against the requests step 3 read, per set | clean: 15/15; defective: 10/10; quality-duplicate: 5/5; quality-defaulted: 3/3; quality-extreme: 4/4 | the same files in every set (step 2 and step 3 see one population) | yes |
| B with step 3 | each clean request step 3 accepted against the body step 2 ingested | equal | equal: step 3's request is the ingested body | yes |
| C break step 2 | one fixture's byte changed after it was frozen | exit 1; rejects ['clean/c01-strong-buy-on-the-thresholds.json']; stops [] | exit 1; rejects ['clean/c01-strong-buy-on-the-thresholds.json'] | yes |
| C break step 2 | one fixture removed | exit 1; rejects ['clean/c01-strong-buy-on-the-thresholds.json']; stops [] | exit 1; rejects ['clean/c01-strong-buy-on-the-thresholds.json'] | yes |
| C break step 2 | an unlisted file added to the set | exit 1; rejects ['clean/zz-extra.json']; stops [] | exit 1; rejects ['clean/zz-extra.json'] | yes |
| C break step 2 | a truncated fixture whose hash was re-frozen | exit 1; rejects ['clean/c01-strong-buy-on-the-thresholds.json']; stops [] | exit 1; rejects ['clean/c01-strong-buy-on-the-thresholds.json'] | yes |
| C break step 2 | a hash altered in the quality manifest | exit 1; rejects ['quality-extreme/q10-growth-nineteen-and-debt-eight.json']; stops [] | exit 1; rejects ['quality-extreme/q10-growth-nineteen-and-debt-eight.json'] | yes |
| C break step 2 | the envelope declares mode live | exit 1; rejects []; stops ["the run envelope declares mode 'live'; this step implements sample mod"] | exit 1; a stop naming 'implements sample mode only' | yes |
| C break step 2 | the envelope declares live_calls true | exit 1; rejects []; stops ['the run envelope declares live_calls: True; sample mode needs false'] | exit 1; a stop naming 'live_calls' | yes |
| C break step 2 | the envelope declares network true | exit 1; rejects []; stops ['the run envelope declares network: True; sample mode needs false'] | exit 1; a stop naming 'network' | yes |
| C break step 2 | the envelope declares database_writes true | exit 1; rejects []; stops ['the run envelope declares database_writes: True; sample mode needs fal'] | exit 1; a stop naming 'database_writes' | yes |
| C break step 2 | no run envelope | exit 1; rejects []; stops ['the run envelope is missing (data/raw/what-if-simulation-agent/run-env'] | exit 1; a stop naming 'run envelope is missing' | yes |
| C break step 2 | a workflow with no Groq request node | exit 1; rejects []; stops ['the workflow has no Groq request (httpRequest) node'] | exit 1; a stop naming 'no Groq request' | yes |
| C break step 2 | the declared workflow removed | exit 1; rejects []; stops ['the workflow the recipe declares is missing (data/mycroft-main/n8n-wor'] | exit 1; a stop naming 'workflow the recipe declares is missing' | yes |
| C break step 2 | the declared workflow truncated | exit 1; rejects []; stops ['the workflow is not readable JSON (Unterminated string starting at: li'] | exit 1; a stop naming 'workflow is not readable JSON' | yes |
| C break step 2 | the quality manifest removed | exit 1; rejects []; stops ['the manifest data/raw/what-if-simulation-agent/sample/quality-manifest'] | exit 1; a stop naming 'is missing' | yes |
| C break step 2 | a set that has no folder | exit 2 | exit 2 and a message naming the set | yes |
| D handoffs | an approval record present | exit 0; approval_record_present [True, True]; approved_for_live_action [False, False]; performed [False, False] | the record is noticed but nothing is called: the handoffs stay unapproved and unperformed | yes |
| D handoffs | a search of the script for network, subprocess and environment access | 0 match(es) | none: it imports nothing that can reach a network and never reads the environment | yes |
| E repeatability | step 2 run twice on every set | same | byte-identical outputs | yes |
| E repeatability | --no-write | exit 1; ingest folder exists: False | nothing written | yes |
| E repeatability | --now pins fetched_at | 2030-01-02T03:04:05+00:00 | 2030-01-02T03:04:05+00:00 | yes |
| E repeatability | the real corpus before and after a run into a temp folder | unchanged | the corpus is read, never written | yes |
| E repeatability | the committed ingest outputs against a fresh run | byte-identical | byte-identical (the committed files are what the script writes) | yes |

## Did not test

- Any live call: there is no approval record, and the Groq request and the PostgreSQL write are never made.
- Any real request or company: every file in the sample corpus is invented.
- Whether the manifests list the right fixtures (that is for a person to judge).
- A running webhook: the step starts no listener.
- The recipe's status and TODO markers, which this contribution did not edit.
