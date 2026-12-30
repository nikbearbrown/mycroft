// Purpose: Produce the original workflow's own outputs on the frozen fixtures, as a reference the ported steps are checked against.
// Input: the original n8n workflow (one named file in quarantined data/mycroft-main/) and the frozen fixtures in data/raw/retail-investor-anxiety-index/sample/.
// Output: data/raw/retail-investor-anxiety-index/sample/original-reference.json -- per fixture set, every node's output, plus SHA-256s of the workflow and every fixture read.
// Side effects: writes that one file. No network calls. The original's code runs in-process with only n8n's globals shimmed.
// Idempotent: Yes; the Signal Aggregator's wall-clock fields (timestamp, date) are removed before writing.
// Recipe: recipes/retail-investor-anxiety-index.md
//
// Why this exists: a port is only as trustworthy as the comparison that checks it. Describing the
// original's behaviour from reading its code is a claim; running its code is a measurement. Step 4
// (nodes 1A and 1B) and step 5 (Keyword Pre-Scorer, Aggregate for Claude, Signal Aggregator) are
// compared post for post against this file.
//
// Quarantine: data/mycroft-main/ is Tier 3, provenance only. The maintainer allowed this one file
// to be opened (2026-12-08) and chose to keep this generator in the repository (2026-12-30). It is
// executed here ONLY to produce a comparison; nothing in the pipeline imports or runs it.
//
// The five model calls sit between Aggregate for Claude and Signal Aggregator. A sample run makes
// none, so Signal Aggregator receives no model outputs -- exactly what the original does when every
// model call goes unanswered.
//
// Usage (from the repository root): node scripts/tools/retail-investor-anxiety-index-original-reference.mjs
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

const SLUG = 'retail-investor-anxiety-index';
const WORKFLOW = 'data/mycroft-main/n8n-workflows/originals/n8n_Workflows/Retail_Investor_Anxiety_Index/workflow.json';
const SAMPLE = `data/raw/${SLUG}/sample`;
const OUT = `${SAMPLE}/original-reference.json`;
// Merge Reddit Feeds (v3, append) takes Fetch WSB, Fetch Investing, Fetch Stocks on inputs 0, 1, 2.
const MERGE_ORDER = ['wallstreetbets', 'investing', 'stocks'];
const FILES = {
  clean: { wallstreetbets: 'reddit-wallstreetbets.json', investing: 'reddit-investing.json', stocks: 'reddit-stocks.json' },
  defective: { wallstreetbets: 'reddit-wallstreetbets.json', investing: 'reddit-investing.json', stocks: 'reddit-stocks-unparseable.json.broken' },
};

const sha256 = (buf) => crypto.createHash('sha256').update(buf).digest('hex');
const workflowBytes = fs.readFileSync(WORKFLOW);
const wf = JSON.parse(workflowBytes.toString('utf8'));
const code = (name) => {
  const node = wf.nodes.find((n) => n.name === name);
  if (!node) throw new Error(`node not found in the original workflow: ${name}`);
  return node.parameters.jsCode;
};

function runNode(name, items, ctx = {}) {
  const $input = { all: () => items, first: () => items[0] };
  const $getWorkflowStaticData = () => ctx.staticData || {};
  const $ = (nodeName) => ({ first: () => ctx.outputs[nodeName][0] });
  return new Function('$input', '$getWorkflowStaticData', '$', code(name))($input, $getWorkflowStaticData, $);
}

const json = (items) => items.map((i) => i.json);
const fixturesRead = {};

function runSet(set) {
  const bodies = [];
  const unreadable = [];
  for (const sub of MERGE_ORDER) {
    const rel = `${SAMPLE}/${set}/${FILES[set][sub]}`;
    const bytes = fs.readFileSync(rel);
    fixturesRead[rel] = sha256(bytes);
    // A file that will not parse never reaches 1A: in the original the Fetch node would have failed.
    try { bodies.push({ json: JSON.parse(bytes.toString('utf8')) }); } catch (e) { unreadable.push({ file: rel, error: String(e.message) }); }
  }
  const a = runNode('1A: Raw Merge & Structural Clean', bodies);
  const b = runNode('1B: Linguistic & Relevance Filter', a);
  const k = runNode('Keyword Pre-Scorer', b);
  const agg = runNode('Aggregate for Claude', k, { staticData: {} });
  const sig = runNode('Signal Aggregator', [], { outputs: { 'Aggregate for Claude': agg } })[0].json;
  delete sig.timestamp;
  delete sig.date;
  return {
    merge_order: MERGE_ORDER,
    unreadable,
    node_1A: json(a),
    node_1B: json(b),
    keyword_pre_scorer: json(k),
    aggregate_for_claude: { tickersBySubreddit: agg[0].json.tickersBySubreddit, previousTopics: agg[0].json.previousTopics,
      post_count: agg[0].json.allPosts.length },
    signal_aggregator: sig,
  };
}

const sets = { clean: runSet('clean'), defective: runSet('defective') };
const out = {
  produced_by: `scripts/tools/${SLUG}-original-reference.mjs`,
  method: 'the original workflow\'s code nodes executed unchanged, n8n globals ($input, $getWorkflowStaticData, $) shimmed',
  workflow: { path: WORKFLOW, sha256: sha256(workflowBytes), name: wf.name },
  nodes_run: ['1A: Raw Merge & Structural Clean', '1B: Linguistic & Relevance Filter', 'Keyword Pre-Scorer',
    'Aggregate for Claude', 'Signal Aggregator'],
  model_calls: 'none -- sample mode; Signal Aggregator received no model outputs',
  removed_fields: ['signal_aggregator.timestamp', 'signal_aggregator.date'],
  fixtures_read: fixturesRead,
  sets,
};
fs.writeFileSync(OUT, `${JSON.stringify(out, null, 2)}\n`, { encoding: 'utf8' });
console.log(`wrote ${OUT}: ${Object.entries(sets).map(([s, r]) => `${s} 1A=${r.node_1A.length} 1B=${r.node_1B.length}`).join(', ')}`);
