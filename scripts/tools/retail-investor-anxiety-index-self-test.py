"""Purpose: Self-test for the retail-investor-anxiety-index pipeline: the frozen fixture corpus and every built step, including deliberate attempts to break each step.
Input: None. Reads the recipe's declared paths and builds throwaway copies of them in a temporary directory for the break tests.
Output: One line per check and a total; exit 1 if any check is not as expected.
Side effects: Creates and removes a temporary directory outside the repository. Writes nothing in the repository. No network calls.
Idempotent: Yes.
Recipe: recipes/retail-investor-anxiety-index.md

Covers step 1 (verify provenance) and the fixture corpus. Each later step adds its checks here.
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


def main() -> int:
    fixture_checks()
    step1_checks()
    bad = [r for r in results if not r[0]]
    for ok, name, detail in results:
        print(f'{"ok  " if ok else "FAIL"}  {name}' + (f'  [{detail}]' if detail and not ok else ''))
    print(f'\n{len(results) - len(bad)}/{len(results)} checks as expected')
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
