"""Purpose: Self-test for the retail-investor-anxiety-index pipeline: the frozen fixture corpus and every built step, including deliberate attempts to break each step.
Input: None. Reads the recipe's declared paths and builds throwaway copies of them in a temporary directory for the break tests.
Output: One line per check and a total; exit 1 if any check is not as expected.
Side effects: Creates and removes a temporary directory outside the repository. Writes nothing in the repository. No network calls.
Idempotent: Yes.
Recipe: recipes/retail-investor-anxiety-index.md

Covers the fixture corpus, step 1 (verify provenance) and step 2 (ingest declared inputs).
Each later step adds its checks here.
"""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLUG = 'retail-investor-anxiety-index'
SAMPLE = ROOT / f'data/raw/{SLUG}/sample'
STEP1 = ROOT / f'scripts/tools/{SLUG}-verify-provenance.py'
STEP2 = ROOT / f'scripts/ingest/{SLUG}-ingest-inputs.py'

results: list[tuple[bool, str, str]] = []


def check(name: str, ok: bool, detail: str = '') -> None:
    results.append((bool(ok), name, detail))


def load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem.replace('-', '_'), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def mirror(step1, tmp: Path) -> Path:
    """Copy every declared source that exists into tmp, preserving repo-relative paths."""
    for source in step1.DECLARED_SOURCES:
        src = ROOT / source['path']
        if src.is_file():
            dst = tmp / source['path']
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
    return tmp


# --- the fixture corpus ---------------------------------------------------------------

def fixture_checks() -> None:
    manifest = json.loads((SAMPLE / 'fixture-manifest.json').read_text(encoding='utf-8'))
    ids = [d['id'] for d in manifest['defects']]
    check('manifest: defect ids are D01..D15, each once', ids == [f'D{i:02d}' for i in range(1, 16)], f'{ids}')
    check('manifest: every defect names a step and an output field',
          all(d['expected_detection'].get('step') in range(1, 7) and d['expected_detection'].get('output_field')
              for d in manifest['defects']))
    check('manifest: every listed file exists', all((SAMPLE / f['path']).is_file() for f in manifest['files']),
          ', '.join(f['path'] for f in manifest['files'] if not (SAMPLE / f['path']).is_file()))

    clock = manifest['frozen_clock_epoch']
    window = manifest['freshness_policy']['window_hours'] * 3600
    posts, dist_ok = [], True
    for name in ('wallstreetbets', 'investing', 'stocks'):
        body = json.loads((SAMPLE / f'clean/reddit-{name}.json').read_text(encoding='utf-8'))
        children = body['data']['children']
        dist_ok &= body['data']['dist'] == len(children)
        posts += [c['data'] for c in children]
    required = manifest['required_fields']['post']
    check('clean: 24 posts, as the manifest says', len(posts) == manifest['expected_totals']['clean']['posts'], f'{len(posts)}')
    check('clean: every post has all seven required fields', all(all(k in p for k in required) for p in posts))
    check('clean: every id is unique', len({p['id'] for p in posts}) == len(posts))
    check('clean: score and num_comments are integers',
          all(isinstance(p['score'], int) and isinstance(p['num_comments'], int) for p in posts))
    check('clean: upvote_ratio is within [0, 1]', all(0 <= p['upvote_ratio'] <= 1 for p in posts))
    check('clean: every post is inside the freshness window and not after the clock',
          all(clock - window <= p['created_utc'] <= clock for p in posts))
    check('clean: every listing dist equals its number of children', dist_ok)
    # Node 1B keeps a post only if at least four words survive its cleaning.
    check('clean: every title has at least four words', all(len(p['title'].split()) >= 4 for p in posts))

    broken = SAMPLE / 'defective/reddit-stocks-unparseable.json.broken'
    try:
        json.loads(broken.read_text(encoding='utf-8'))
        parses = True
    except json.JSONDecodeError:
        parses = False
    check('defective: D01 file is unparseable, as planted', not parses)

    ob = manifest.get('original_behaviour', {}).get('sets', {})
    check('manifest: the original workflow\'s behaviour is recorded for both sets', set(ob) == {'clean', 'defective'})
    if 'defective' in ob:
        d = ob['defective']
        stocks_posts = sum(1 for p in d['posts'] if p['subreddit'] == 'stocks')
        check('original behaviour: r/stocks scores 50 from 0 posts in the defective set (D13 is real)',
              stocks_posts == 0 and d['subredditScores'].get('stocks') == 50,
              f'{stocks_posts} posts, score {d["subredditScores"].get("stocks")}')


# --- step 1 ---------------------------------------------------------------------------

def step1_checks() -> None:
    step1 = load(STEP1)

    first = step1.verify_provenance({})
    check('step 1: real tree -> status ok', first['status'] == 'ok', '; '.join(first['stop_conditions']))
    check('step 1: 13 declared, 11 required, all required present',
          first['summary']['declared'] == 13 and first['summary']['required'] == 11 and not first['summary']['missing_required'])
    broken = next(f for f in first['source_paths'] if f['path'].endswith('.json.broken'))
    check('step 1: D01 reported as unparseable as expected, not as a failure', broken['verdict'] == 'OK_UNPARSEABLE_AS_EXPECTED')
    check('step 1: no approval record -> live action not approved',
          first['approval_state']['approved_for_live_action'] is False and first['approval_state']['state'] == 'no-approval-record')
    check('step 1: live_call_performed is false', first['live_call_performed'] is False)
    second = step1.verify_provenance({})
    check('step 1: findings_digest is stable across runs', first['findings_digest'] == second['findings_digest'])

    with tempfile.TemporaryDirectory() as raw:
        base = mirror(step1, Path(raw) / 'base')
        check('step 1: a mirror of the declared sources is itself ok', step1.verify_provenance({}, root=base)['status'] == 'ok')

        # Break 1: a required fixture goes missing.
        t = Path(shutil.copytree(base, Path(raw) / 'missing'))
        (t / f'data/raw/{SLUG}/sample/clean/reddit-stocks.json').unlink()
        r = step1.verify_provenance({}, root=t)
        check('break: missing required fixture -> stop, and it is named',
              r['status'] == 'stop' and any('clean/reddit-stocks.json' in p for p in r['summary']['missing_required']))

        # Break 2: someone "repairs" the deliberately broken file.
        t = Path(shutil.copytree(base, Path(raw) / 'repaired'))
        (t / f'data/raw/{SLUG}/sample/defective/reddit-stocks-unparseable.json.broken').write_text('{"kind": "Listing"}', encoding='utf-8')
        r = step1.verify_provenance({}, root=t)
        check('break: repaired D01 file -> stop (the defect catalogue no longer matches)',
              r['status'] == 'stop' and any('UNEXPECTEDLY_PARSED' == f['verdict'] for f in r['source_paths']))

        # Break 3: a clean fixture is corrupted.
        t = Path(shutil.copytree(base, Path(raw) / 'corrupt'))
        p = t / f'data/raw/{SLUG}/sample/clean/reddit-investing.json'
        p.write_text(p.read_text(encoding='utf-8')[:-40], encoding='utf-8')
        r = step1.verify_provenance({}, root=t)
        check('break: corrupted clean fixture -> stop with PARSE_FAILED',
              r['status'] == 'stop' and any(f['verdict'] == 'PARSE_FAILED' for f in r['source_paths']))

        # Break 4: a changed fixture changes the digest.
        t = Path(shutil.copytree(base, Path(raw) / 'edited'))
        p = t / f'data/raw/{SLUG}/sample/clean/reddit-wallstreetbets.json'
        p.write_text(p.read_text(encoding='utf-8').replace('"score": 1840', '"score": 1841'), encoding='utf-8')
        check('break: a one-character fixture edit changes the digest',
              step1.verify_provenance({}, root=t)['findings_digest'] != step1.verify_provenance({}, root=base)['findings_digest'])

        # Break 5: --sample against a live envelope, and against no envelope at all.
        t = Path(shutil.copytree(base, Path(raw) / 'live'))
        env = t / f'data/raw/{SLUG}/run-envelope.json'
        env.write_text(json.dumps({'mode': 'live'}), encoding='utf-8')
        try:
            step1._require_sample_mode(t)
            refused = False
        except SystemExit:
            refused = True
        check('break: --sample with a live envelope -> refused', refused)
        env.unlink()
        try:
            step1._require_sample_mode(t)
            refused = False
        except SystemExit:
            refused = True
        check('break: --sample with no envelope -> refused', refused)

        # Break 6: --no-write must write nothing even with --output.
        out = Path(raw) / 'should-not-exist.json'
        proc = subprocess.run([sys.executable, str(STEP1), '--sample', '--no-write', '--output', str(out)],
                              capture_output=True, text=True, cwd=ROOT)
        check('break: --no-write with --output writes nothing and still exits 0',
              proc.returncode == 0 and not out.exists() and '"write_suppressed_by_no_write": true' in proc.stdout)
        proc = subprocess.run([sys.executable, str(STEP1), '--sample', '--output', str(out)],
                              capture_output=True, text=True, cwd=ROOT)
        check('step 1: --output without --no-write writes the record, LF only',
              proc.returncode == 0 and out.is_file() and b'\r\n' not in out.read_bytes())

    source = STEP1.read_text(encoding='utf-8')
    net = re.findall(r'^\s*(?:import|from)\s+(requests|urllib|httpx|http\.client|socket|aiohttp)\b', source, re.M)
    check('step 1: imports no network library', not net, f'{net}')


# --- step 2 ---------------------------------------------------------------------------

def step2_checks() -> None:
    step1 = load(STEP1)
    step2 = load(STEP2)
    with tempfile.TemporaryDirectory() as raw:
        base = mirror(step1, Path(raw) / 'base')
        r = step2.ingest_inputs({}, root=base)
        runs = base / f'data/raw/{SLUG}/runs'
        check('step 2: mirror -> status ok, both fixture sets ingested',
              r['status'] == 'ok' and r['fixture_sets'] == ['clean', 'defective'], '; '.join(r['stop_conditions']))
        check('step 2: 6 files in, 5 parsed, 1 unparseable, 0 missing',
              (r['summary']['files_ingested'], r['summary']['parsed_ok'], r['summary']['unparseable'], r['summary']['missing']) == (6, 5, 1, 0),
              f'{r["summary"]}')
        check('step 2: the recipe\'s six output fields are present',
              all(k in r for k in ('records', 'source_name', 'source_type', 'fetched_at', 'sample_mode', 'rejects')))
        check('step 2: D01 becomes a reject, not a crash or a skip',
              [x['reason'] for x in r['rejects']] == ['unparseable_source'] and r['rejects'][0]['path'].endswith('.json.broken'))
        check('step 2: writes only under data/raw/', all(p.startswith(f'data/raw/{SLUG}/') for p in r['raw_output_paths']))

        # Transport, do not repair: every listing arrives exactly as it left.
        verbatim = True
        for s in ('clean', 'defective'):
            for src in (base / f'data/raw/{SLUG}/sample/{s}').iterdir():
                out = runs / f'sample-001-{s}' / src.name
                if not out.is_file():
                    verbatim = False   # a source that never arrived is the worst transport failure
                elif src.suffix == '.broken':
                    verbatim &= src.read_bytes() == out.read_bytes()
                else:
                    verbatim &= json.loads(src.read_text(encoding='utf-8')) == json.loads(out.read_text(encoding='utf-8'))['records']
        check('step 2: every listing transported unchanged (content equal; D01 byte-identical)', verbatim)
        wsb = json.loads((runs / 'sample-001-defective/reddit-wallstreetbets.json').read_text(encoding='utf-8'))
        check('step 2: D15 declared count carried, not recounted (8 declared, 7 children)',
              wsb['source_declared_record_count'] == 8 and len(wsb['records']['data']['children']) == 7
              and wsb['recount_performed'] is False)
        inv = json.loads((runs / 'sample-001-defective/reddit-investing.json').read_text(encoding='utf-8'))['records']['data']['children']
        check('step 2: D02, D03, D04/D06 travel on untouched (no data object, empty title, two id-less posts)',
              inv[2] == {'kind': 't3'} and inv[3]['data']['title'] == '' and sum(1 for c in inv if 'data' in c and 'id' not in c['data']) == 2)
        check('step 2: D07 "1.2k" is not coerced', wsb['records']['data']['children'][2]['data']['score'] == '1.2k')

        sc = json.loads((runs / 'sample-001-clean/source-check.json').read_text(encoding='utf-8'))
        states = {s['node']: s['state'] for s in sc['sources']}
        check('step 2: source check -- Reddit available, model/write/charts/replies approval-required',
              all(states[n] == 'available' for n in ('Fetch WSB', 'Fetch Investing', 'Fetch Stocks'))
              and all(v == 'approval-required' for n, v in states.items() if not n.startswith('Fetch ')))
        check('step 2: the hardcoded Supabase key in the original is reported as a finding',
              [f['node'] for f in sc['credential_findings']] == ['Insert to Supabase'])
        check('step 2: handoff condition computed and met', sc['handoff_condition_met'] is True and r['source_check']['handoff_condition_met'] is True)

        before = {p: p.read_bytes() for p in runs.rglob('*') if p.is_file()}
        step2.ingest_inputs({}, root=base)
        after = {p: p.read_bytes() for p in runs.rglob('*') if p.is_file()}
        check('step 2: a rerun produces byte-identical files', before == after)
        check('step 2: no written file has CRLF line endings', all(b'\r\n' not in v for v in after.values()))

        # Break 1: live mode.
        t = Path(shutil.copytree(base, Path(raw) / 'live'))
        env = t / f'data/raw/{SLUG}/run-envelope.json'
        e = json.loads(env.read_text(encoding='utf-8')); e['mode'] = 'live'; env.write_text(json.dumps(e), encoding='utf-8')
        r = step2.ingest_inputs({}, root=t)
        check('break: live envelope -> stop', r['status'] == 'stop' and any('Live mode' in s for s in r['stop_conditions']))

        # Break 2: an envelope that claims approval.
        e['mode'] = 'sample'; e['live_calls_approved'] = True; env.write_text(json.dumps(e), encoding='utf-8')
        r = step2.ingest_inputs({}, root=t)
        check('break: envelope claiming live_calls_approved -> stop (approval is a logged decision)',
              r['status'] == 'stop' and any('live_calls_approved' in s for s in r['stop_conditions']))

        # Break 3: a declared fixture goes missing.
        t = Path(shutil.copytree(base, Path(raw) / 'missing'))
        (t / f'data/raw/{SLUG}/sample/defective/reddit-investing.json').unlink()
        r = step2.ingest_inputs({}, root=t)
        check('break: missing declared fixture -> stop, and it is named',
              r['status'] == 'stop' and any('defective/reddit-investing.json' in s for s in r['stop_conditions']))

        # Break 4: no envelope at all.
        t = Path(shutil.copytree(base, Path(raw) / 'noenv'))
        (t / f'data/raw/{SLUG}/run-envelope.json').unlink()
        r = step2.ingest_inputs({}, root=t)
        check('break: no run envelope -> stop', r['status'] == 'stop' and any('envelope is missing' in s for s in r['stop_conditions']))
        try:
            step2._require_sample_mode(t)
            refused = False
        except SystemExit:
            refused = True
        check('break: --sample with no envelope -> refused', refused)

    # Break 5: a credential's value must never reach any output.
    secret = 'dummy-secret-value-do-not-print-7f3a'
    with tempfile.TemporaryDirectory() as raw:
        base = mirror(step1, Path(raw) / 'cred')
        code = (f'import importlib.util,json,sys;from pathlib import Path;'
                f'spec=importlib.util.spec_from_file_location("s2",r"{STEP2}");m=importlib.util.module_from_spec(spec);'
                f'spec.loader.exec_module(m);print(json.dumps(m.ingest_inputs({{}},root=Path(r"{base}"))))')
        proc = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True,
                              env={**__import__('os').environ, 'ANTHROPIC_API_KEY': secret})
        files = ''.join(p.read_text(encoding='utf-8', errors='replace') for p in (base / f'data/raw/{SLUG}/runs').rglob('*') if p.is_file())
        result = json.loads(proc.stdout) if proc.returncode == 0 else {}
        check('break: a set credential is reported as set, and its value appears nowhere',
              result.get('source_check', {}).get('credential_env_set', {}).get('ANTHROPIC_API_KEY') is True
              and secret not in proc.stdout and secret not in files)

    source = STEP2.read_text(encoding='utf-8')
    net = re.findall(r'^\s*(?:import|from)\s+(requests|urllib|httpx|http\.client|socket|aiohttp)\b', source, re.M)
    check('step 2: imports no network library', not net, f'{net}')


def main() -> int:
    # A section that crashes is reported as a failed check, never as a bare traceback: a crash
    # says something broke without saying what, and the run must still print every result.
    for section in (fixture_checks, step1_checks, step2_checks):
        try:
            section()
        except Exception as error:  # noqa: BLE001 -- reporting, not handling
            check(f'{section.__name__} ran to completion', False, f'{type(error).__name__}: {error}')
    bad = [r for r in results if not r[0]]
    for ok, name, detail in results:
        print(f'{"ok  " if ok else "FAIL"}  {name}' + (f'  [{detail}]' if detail and not ok else ''))
    print(f'\n{len(results) - len(bad)}/{len(results)} checks as expected')
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
