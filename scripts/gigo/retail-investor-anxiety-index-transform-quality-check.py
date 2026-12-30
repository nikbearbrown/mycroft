"""Purpose: Rebuild the original workflow's two cleaning nodes (1A structural clean and dedup, 1B linguistic filter) and report every quality problem they hide.
Input: step 3's verified listings under data/verified/retail-investor-anxiety-index/runs/<run_id>-<set>/ for every fixture set the run envelope names; the envelope's frozen clock; the fixture manifest's identity keys and freshness window.
Output: per set, quality-check.json and quality-notes.md in the same run folder; a summary on stdout carrying verified_records, record_count, duplicates, rejects, flags, quality_notes.
Side effects: writes into data/verified/ only. No network calls.
Idempotent: Yes; the clock comes from the run envelope, never from now(), so reruns are byte-identical.
Recipe: recipes/retail-investor-anxiety-index.md

Layer contract (docs/architecture.md 5.2): GIGO reads raw or verified data, writes only
data/verified/, and makes no network requests.

FAITHFUL PORT, FLAG -- DON'T FIX:
    verified_records is exactly what the original's nodes 1A and 1B would output for the same
    posts, field for field and in the same order (r/wallstreetbets, r/investing, r/stocks: the
    order Merge Reddit Feeds receives them). That is checked post for post against
    sample/original-reference.json, produced by running the original's own code.
    Where the original silently changes or drops something, this step reproduces it AND reports
    it:
      - 1A drops a repeated id without a word (D05)        -> duplicates, rejects
      - 1A keeps id-less copies, so one post counts twice  -> duplicates (D06)
      - 1A turns a non-numeric score into null             -> flags (D07)
      - 1B drops titles under four words                   -> filtered_out (D11, D14)
    Values it does not question are flagged here: a timestamp in the future (D08), one outside
    the freshness window (D09), an upvote ratio outside [0, 1] (D10). Flagged records are kept,
    not corrected; what the index does with them is step 5's decision, made in the open.

    Not reported here: slang read as tickers (D12) and empty subreddits (D13) are step 5's. 1B
    still extracts YOLO and WSB as tickers, because the original does.

JS -> Python, where the two differ:
    JavaScript's `typeof x === 'number'` excludes booleans; regex \\b is ASCII-only (re.ASCII);
    `x || fallback` treats '' and null alike; a Set keeps insertion order (dict.fromkeys).
    String.trim also strips U+FEFF, which str.strip does not -- no fixture contains it.

Constitution notes:
    P2 - nothing is promoted that step 3 did not promote; nothing is repaired.
    P3 - every record keeps the verified file and raw locator it came from, and every flag names
         its file, locator, field and value.
    P8 - the freshness window is the fixture corpus's assumption, not a recipe decision, and every
         stale flag says so.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

WORKFLOW_NAME = 'Retail Investor Anxiety Index'
WORKFLOW_SLUG = 'retail-investor-anxiety-index'
NODE_NAME = 'Transform and quality check'
NODE_TYPE = 'recipe-step'
CLASSIFICATION = 'gigo'

RAW_ROOT = f'data/raw/{WORKFLOW_SLUG}'
VERIFIED_ROOT = f'data/verified/{WORKFLOW_SLUG}'
ENVELOPE_PATH = f'{RAW_ROOT}/run-envelope.json'
MANIFEST_PATH = f'{RAW_ROOT}/sample/fixture-manifest.json'
MERGE_ORDER = ('wallstreetbets', 'investing', 'stocks')
FIXTURE_SETS = ('clean', 'defective')

# --- node 1B's constants, copied from the original ------------------------------------------
COMMON_WORDS = frozenset([
    'I', 'A', 'AI', 'IT', 'US', 'UK', 'THE', 'AND', 'FOR',
    'IPO', 'CEO', 'GDP', 'FED', 'IMF', 'ETF', 'SEC', 'IRA',
    'BUT', 'NOT', 'ARE', 'ALL', 'NEW', 'NOW', 'GET', 'GOT',
])
EMOJI = re.compile(
    '[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF\U0001F680-\U0001F6FF\U0001F700-\U0001F77F'
    '\U0001F780-\U0001F7FF\U0001F800-\U0001F8FF\U0001F900-\U0001F9FF\U0001FA00-\U0001FA6F'
    '\U0001FA70-\U0001FAFF\u2600-\u26FF\u2700-\u27BF\uFE00-\uFE0F\U0001F1E0-\U0001F1FF]')
MIN_WORDS = 4
ORIGINAL_FIELDS = ('id', 'title', 'cleanTitle', 'subreddit', 'tickers', 'isQuestion', 'wordCount', 'score', 'upvoteRatio')


def _is_number(value: Any) -> bool:
    """JavaScript's typeof x === 'number': ints and floats, never booleans."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _write(path: Path, text: str) -> None:
    # newline='\n': on Windows write_text would translate to CRLF and change every SHA-256.
    path.write_text(text, encoding='utf-8', newline='\n')


# --- the port ------------------------------------------------------------------------------

def node_1a(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Node 1A, faithfully. items carry the post under 'post'. Returns (kept, dropped_as_repeat_id)."""
    shaped = []
    for item in items:
        d = item['post']
        title = d.get('title') or ''
        title = title.strip() if isinstance(title, str) else title
        if not title:
            continue          # step 3 has already withheld these; kept for fidelity
        shaped.append({**item, 'out': {
            'id': d.get('id') or None,
            'title': title,
            'subreddit': (d.get('subreddit') or '').lower(),
            'score': d['score'] if _is_number(d.get('score')) else None,
            'numComments': d['num_comments'] if _is_number(d.get('num_comments')) else None,
            'createdUtc': d['created_utc'] if _is_number(d.get('created_utc')) else None,
            'upvoteRatio': d['upvote_ratio'] if _is_number(d.get('upvote_ratio')) else None,
        }})
    seen: set[Any] = set()
    kept, dropped = [], []
    for item in shaped:
        pid = item['out']['id']
        if pid and pid not in seen:
            seen.add(pid)
            kept.append(item)
        elif not pid:
            kept.append(item)
        else:
            dropped.append(item)
    return kept, dropped


def node_1b(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Node 1B, faithfully. Returns (kept, filtered_out)."""
    kept, filtered = [], []
    for item in items:
        post = item['out']
        title = post['title'] or ''
        dollar = re.findall(r'\$[A-Z]{1,5}\b', title, re.ASCII)
        upper = [t for t in re.findall(r'\b[A-Z]{2,5}\b', title, re.ASCII) if t not in COMMON_WORDS]
        tickers = list(dict.fromkeys([t.replace('$', '', 1) for t in dollar] + upper))

        clean = title.lower()
        clean = re.sub(r'\$[a-z]{1,5}\b', '', clean, flags=re.ASCII).strip()
        clean = re.sub(r'https?://[^\s]+', '', clean).strip()
        clean = EMOJI.sub('', clean).strip()
        clean = re.sub(r"[^a-z0-9 '\-?]", ' ', clean)
        clean = re.sub(r'\s+', ' ', clean).strip()
        word_count = len([w for w in clean.split(' ') if w])
        if word_count < MIN_WORDS:
            filtered.append({**item, 'cleanTitle': clean, 'wordCount': word_count})
            continue
        kept.append({**item, 'out': {
            'id': post['id'], 'title': post['title'], 'cleanTitle': clean, 'subreddit': post['subreddit'],
            'tickers': tickers, 'isQuestion': title.rstrip().endswith('?'), 'wordCount': word_count,
            'score': post['score'], 'upvoteRatio': post['upvoteRatio'],
        }})
    return kept, filtered


# --- what the original does not check ------------------------------------------------------

def _flags(items: list[dict[str, Any]], clock: int, window_h: int) -> list[dict[str, Any]]:
    """Flag values the original never questions. Computed before 1B, which discards created_utc."""
    out = []

    def flag(item: dict[str, Any], kind: str, field: str, detail: str, original: str, **extra: Any) -> None:
        out.append({'flag': kind, 'file': item['file'], 'locator': item['locator'], 'field': field,
                    'value': item['post'].get(field), 'detail': detail, 'what_the_original_does': original, **extra})

    for item in items:
        p = item['post']
        for field in ('score', 'num_comments'):
            if field in p and not (isinstance(p[field], int) and not isinstance(p[field], bool)):
                flag(item, 'type_violation', field, f'{field} should be an integer, got {type(p[field]).__name__} {p[field]!r}',
                     f'node 1A sets {field} to null, silently' if not _is_number(p[field]) else 'node 1A keeps it')
        ts = p.get('created_utc')
        if not _is_number(ts):
            flag(item, 'type_violation', 'created_utc', f'created_utc should be epoch seconds, got {ts!r}',
                 'node 1A sets it to null, silently')
        elif ts > clock:
            years = (ts - clock) / (365.25 * 86400)
            flag(item, 'timestamp_in_future', 'created_utc',
                 f'{ts} is {years:,.0f} years after the frozen clock ({clock}); it looks like milliseconds, not seconds',
                 'node 1A keeps it; nothing downstream reads it')
        elif ts < clock - window_h * 3600:
            flag(item, 'stale', 'created_utc', f'posted {(clock - ts) / 3600:,.0f} hours before the frozen clock; '
                 f'the window is {window_h} hours', 'node 1A keeps it and it is scored like a fresh post',
                 window_is='a fixture assumption, not a recipe decision')
        ratio = p.get('upvote_ratio')
        if not _is_number(ratio):
            flag(item, 'type_violation', 'upvote_ratio', f'upvote_ratio should be a number, got {ratio!r}', 'node 1A sets it to null')
        elif not 0 <= ratio <= 1:
            flag(item, 'range_violation', 'upvote_ratio', f'upvote_ratio {ratio} is outside [0, 1]', 'node 1A keeps it unchanged')
    return out


def _duplicates(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group posts by identity: id, or subreddit + title + created_utc when there is no id."""
    groups: dict[tuple, list[dict[str, Any]]] = {}
    for item in items:
        p = item['post']
        key = ('id', p.get('id')) if p.get('id') else ('fallback', p.get('subreddit'), p.get('title'), p.get('created_utc'))
        groups.setdefault(key, []).append(item)
    out = []
    for key, members in groups.items():
        if len(members) < 2:
            continue
        by_id = key[0] == 'id'
        out.append({
            'identity_key': {'id': key[1]} if by_id else {'subreddit': key[1], 'title': key[2], 'created_utc': key[3]},
            'key_basis': 'id' if by_id else 'fallback: subreddit + title + created_utc (no id)',
            'occurrences': [{'file': m['file'], 'locator': m['locator']} for m in members],
            'duplicates': len(members) - 1,
            'what_the_original_does': (f'node 1A keeps the first and drops {len(members) - 1} without reporting it' if by_id
                                       else f'node 1A deduplicates by id only, so it keeps all {len(members)} and the post '
                                            f'is scored {len(members)} times'),
        })
    return out


# --- inputs --------------------------------------------------------------------------------

def _load(root: Path, overrides: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    stops = []
    env_path, man_path = root / ENVELOPE_PATH, root / MANIFEST_PATH
    envelope, manifest = {}, {}
    for path, rel in ((env_path, ENVELOPE_PATH), (man_path, MANIFEST_PATH)):
        if not path.is_file():
            stops.append(f'Required input is missing: {rel}.')
    if stops:
        return {}, stops
    try:
        envelope = json.loads(env_path.read_text(encoding='utf-8'))
        manifest = json.loads(man_path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        return {}, [f'Envelope or manifest does not parse ({error}).']
    try:
        clock = int(datetime.fromisoformat(envelope['as_of']).timestamp())
    except (KeyError, ValueError, TypeError):
        return {}, ['Run envelope has no readable as_of; the quality checks need its frozen clock.']
    window = (manifest.get('freshness_policy') or {}).get('window_hours')
    if not isinstance(window, int):
        stops.append('Fixture manifest has no freshness_policy.window_hours.')
    sets = list(overrides.get('fixture_sets') or envelope.get('fixture_sets') or [])
    if not sets or any(s not in FIXTURE_SETS for s in sets):
        stops.append(f'fixture_sets must name some of {list(FIXTURE_SETS)}, got {sets}.')
    return {'run_id': envelope.get('run_id'), 'clock': clock, 'as_of': envelope.get('as_of'), 'window': window,
            'sets': sets}, stops


def _subreddit_of(name: str) -> str | None:
    for sub in MERGE_ORDER:
        if name.startswith(f'reddit-{sub}'):
            return sub
    return None


def _inputs(root: Path, run_id: str, fixture_set: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Step 3's promoted posts in merge order, plus what step 3 withheld. Returns (items, carried_rejects, stops)."""
    vdir = root / f'{VERIFIED_ROOT}/runs/{run_id}-{fixture_set}'
    rdir = root / f'{RAW_ROOT}/runs/{run_id}-{fixture_set}'
    verified = {_subreddit_of(p.name): p for p in vdir.glob('reddit-*.json')} if vdir.is_dir() else {}
    if not verified:
        return [], [], [f'No step-3 output in {VERIFIED_ROOT}/runs/{run_id}-{fixture_set}/. Run step 3 (validate-data-shape) first.']
    items, carried = [], []
    for sub in MERGE_ORDER:
        path = verified.get(sub)
        if path is None:
            raw = sorted(p.name for p in rdir.glob(f'reddit-{sub}*')) if rdir.is_dir() else []
            carried.append({'reason': 'not promoted by step 3', 'subreddit': sub,
                            'detail': f'no verified listing for r/{sub}; raw: {", ".join(raw) or "none"} (see validate-audit.md)',
                            'stage': 'step 3'})
            continue
        data = json.loads(path.read_text(encoding='utf-8'))
        for withheld in data['shape_validation']['posts_withheld']:
            carried.append({'reason': 'withheld by step 3', 'file': _rel(path, root), 'locator': withheld['locator'],
                            'detail': withheld['reason'], 'stage': 'step 3'})
        for locator, post in zip(data['promoted_locators'], data['records']):
            items.append({'file': _rel(path, root), 'locator': locator, 'post': post})
    return items, carried, []


def _record(item: dict[str, Any], flags_by_loc: dict[tuple, list[str]], dup_by_loc: dict[tuple, int]) -> dict[str, Any]:
    key = (item['file'], item['locator'])
    return {**item['out'],
            '_provenance': {'file': item['file'], 'locator': item['locator']},
            '_quality': {'flags': flags_by_loc.get(key, []), 'duplicate_group': dup_by_loc.get(key)}}


def _notes_md(fixture_set: str, run_id: str, res: dict[str, Any], window: int) -> str:
    rc = res['record_count']
    lines = [f'# Quality notes — {WORKFLOW_NAME}, `{fixture_set}` set', '',
             f'Run `{run_id}`. Step 4 rebuilds the original workflow\'s cleaning nodes 1A and 1B and reports what they '
             'do without saying so. It says what it found; whether that is acceptable is a human decision.', '',
             f'**Posts:** {rc["in"]} in from step 3 → {rc["after_1A"]} after 1A → {rc["after_1B"]} after 1B.', '']
    sections = [('Duplicates', res['duplicates'], lambda d: f'{d["key_basis"]} {json.dumps(d["identity_key"], ensure_ascii=False)}: '
                 f'{len(d["occurrences"])} occurrences ({", ".join(o["file"].split("/")[-1] + " " + o["locator"] for o in d["occurrences"])}), '
                 f'{d["duplicates"]} duplicate. Original: {d["what_the_original_does"]}.'),
                ('Flags', res['flags'], lambda f: f'`{f["flag"]}` — `{f["file"].split("/")[-1]}` {f["locator"]} `{f["field"]}`: '
                 f'{f["detail"]}. Original: {f["what_the_original_does"]}.'),
                ('Filtered out by node 1B', res['filtered_out'], lambda f: f'`{f["file"].split("/")[-1]}` {f["locator"]}: '
                 f'"{f["title"]}" → {f["wordCount"]} word(s) after cleaning ("{f["cleanTitle"]}"). The original drops it without a count.'),
                ('Rejects', res['rejects'], lambda r: f'{r["stage"]}: {r["reason"]} — ' + ' '.join(
                    x for x in (r.get('file', '').split('/')[-1], r.get('locator', ''), r['detail']) if x))]
    for title, items, fmt in sections:
        lines += [f'## {title}', '']
        lines += [f'- {fmt(x)}' for x in items] or ['- None.']
        lines.append('')
    lines += ['## Assumption', '', f'- Stale means older than {window} hours before the frozen clock. That window is the '
              'fixture corpus\'s assumption; the recipe does not define one.', '',
              '## Not checked here', '', '- Slang read as tickers and subreddits with no posts are step 5\'s. 1B still '
              'extracts every capitalised 2-5 letter word as a ticker, as the original does.']
    return '\n'.join(lines) + '\n'


def transform_quality_check(payload: Any = None, root: Path | None = None) -> dict[str, Any]:
    """Rebuild nodes 1A and 1B over step 3's posts and report every quality problem they hide.

    Purpose: produce the records the original would score, with every silent change made visible.
    Input: optional dict with 'fixture_sets' overriding the envelope.
    Output: dict with verified_records, record_count, duplicates, rejects, flags, quality_notes.
    Side effects: writes quality-check.json and quality-notes.md into data/verified/.../runs/<run_id>-<set>/.
    Idempotent: yes; the clock comes from the run envelope.
    Recipe: recipes/retail-investor-anxiety-index.md
    """
    root = root or Path(__file__).resolve().parents[2]
    overrides = payload if isinstance(payload, dict) else {}
    ctx, stops = _load(root, overrides)
    if stops:
        return _stopped(stops, ctx)

    per_set: dict[str, dict[str, Any]] = {}
    written: list[str] = []
    for fixture_set in ctx['sets']:
        items, carried, in_stops = _inputs(root, ctx['run_id'], fixture_set)
        if in_stops:
            return _stopped(in_stops, ctx)
        flags = _flags(items, ctx['clock'], ctx['window'])
        dups = _duplicates(items)
        after_1a, repeat_ids = node_1a(items)
        after_1b, filtered = node_1b(after_1a)

        flags_by_loc: dict[tuple, list[str]] = {}
        for f in flags:
            flags_by_loc.setdefault((f['file'], f['locator']), []).append(f['flag'])
        dup_by_loc = {(o['file'], o['locator']): i for i, d in enumerate(dups) for o in d['occurrences']}

        filtered_out = [{'file': f['file'], 'locator': f['locator'], 'title': f['out']['title'], 'cleanTitle': f['cleanTitle'],
                         'wordCount': f['wordCount'],
                         'reason': 'no words left after cleaning' if f['wordCount'] == 0 else f'fewer than {MIN_WORDS} words after cleaning'}
                        for f in filtered]
        rejects = carried + [
            {'reason': 'dropped by node 1A as a repeated id', 'file': r['file'], 'locator': r['locator'],
             'detail': f'id {r["out"]["id"]!r} was already seen', 'stage': 'step 4 (node 1A)'} for r in repeat_ids
        ] + [{'reason': 'filtered out by node 1B', 'file': f['file'], 'locator': f['locator'], 'detail': f['reason'],
              'stage': 'step 4 (node 1B)'} for f in filtered_out]
        records = [_record(i, flags_by_loc, dup_by_loc) for i in after_1b]
        record_count = {'in': len(items), 'after_1A': len(after_1a), 'after_1B': len(after_1b),
                        'per_subreddit_after_1B': {s: sum(1 for r in records if r['subreddit'] == s) for s in MERGE_ORDER}}
        flagged_kept = sum(1 for r in records if r['_quality']['flags'] or r['_quality']['duplicate_group'] is not None)
        notes = [
            f'{len(items)} posts came in from step 3; the rebuilt nodes 1A and 1B keep {len(after_1b)}.',
            f'{sum(d["duplicates"] for d in dups)} duplicate(s) in {len(dups)} group(s); the original drops '
            f'{len(repeat_ids)} of them without reporting it and keeps the rest.',
            f'{len(flags)} value flag(s) the original never checks; {flagged_kept} kept record(s) carry a flag or a duplicate group.',
            f'{len(filtered_out)} post(s) filtered out by node 1B, which the original does not count.',
            f'Stale is judged against a {ctx["window"]}-hour window, which is the fixture corpus\'s assumption, not the recipe\'s.',
        ]
        result = {'verified_records': records, 'record_count': record_count, 'duplicates': dups, 'rejects': rejects,
                  'flags': flags, 'quality_notes': notes, 'filtered_out': filtered_out}

        out_dir = root / f'{VERIFIED_ROOT}/runs/{ctx["run_id"]}-{fixture_set}'
        qc = out_dir / 'quality-check.json'
        _write(qc, json.dumps({
            'workflow': WORKFLOW_NAME, 'node': NODE_NAME, 'classification': CLASSIFICATION, 'step': 4,
            'run_id': ctx['run_id'], 'fixture_set': fixture_set, 'clock': ctx['as_of'],
            'freshness_window_hours': ctx['window'], 'freshness_window_is': 'a fixture assumption, not a recipe decision',
            **result,
            'original_fields': list(ORIGINAL_FIELDS),
            'records_note': 'Each record holds exactly the fields the original node 1B outputs, in its order, plus '
                            '_provenance (verified file and raw locator) and _quality (flags, duplicate group).',
            'merge_order': list(MERGE_ORDER),
            'live_call_performed': False,
            '_provenance': {'transformed_by': f'scripts/gigo/{WORKFLOW_SLUG}-transform-quality-check.py',
                            'inputs': sorted({i['file'] for i in items}),
                            'reference': f'{RAW_ROOT}/sample/original-reference.json'},
        }, indent=2, sort_keys=True, ensure_ascii=False) + '\n')
        md = out_dir / 'quality-notes.md'
        _write(md, _notes_md(fixture_set, ctx['run_id'], result, ctx['window']))
        written += [_rel(qc, root), _rel(md, root)]
        per_set[fixture_set] = result

    return {
        'workflow': WORKFLOW_NAME, 'workflow_slug': WORKFLOW_SLUG, 'node': NODE_NAME, 'node_type': NODE_TYPE,
        'classification': CLASSIFICATION, 'recipe': f'recipes/{WORKFLOW_SLUG}.md', 'step': 4, 'step_name': NODE_NAME,
        'run_id': ctx['run_id'], 'fixture_sets': ctx['sets'],
        # --- the six fields the recipe declares for this step, per fixture set ---
        'verified_records': {s: r['verified_records'] for s, r in per_set.items()},
        'record_count': {s: r['record_count'] for s, r in per_set.items()},
        'duplicates': {s: r['duplicates'] for s, r in per_set.items()},
        'rejects': {s: r['rejects'] for s, r in per_set.items()},
        'flags': {s: r['flags'] for s, r in per_set.items()},
        'quality_notes': {s: r['quality_notes'] for s, r in per_set.items()},
        # --- beyond the six ---
        'filtered_out': {s: r['filtered_out'] for s, r in per_set.items()},
        'verified_output_paths': sorted(written),
        'live_call_performed': False,
        'network_access': 'none',
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'status': 'ok',
        'stop_conditions': [],
        'next_step': 'Step 5 (run approved tools) may run: the keyword pre-scorer and signal aggregator, with the five model calls as approval-required handoffs.',
        'human_gate': {'gate': 'Gate 4 - Script-readiness gate', 'capacity': '[IJ]', 'cleared_by': None,
                       'note': 'Quality notes report what was found; adequacy is the human gate (P1).'},
    }


def _stopped(stops: list[str], ctx: dict[str, Any]) -> dict[str, Any]:
    """A stop result that still carries the step's declared output fields. Nothing is written."""
    return {
        'workflow': WORKFLOW_NAME, 'workflow_slug': WORKFLOW_SLUG, 'node': NODE_NAME, 'node_type': NODE_TYPE,
        'classification': CLASSIFICATION, 'step': 4, 'step_name': NODE_NAME, 'run_id': ctx.get('run_id'),
        'verified_records': {}, 'record_count': {}, 'duplicates': {}, 'rejects': {}, 'flags': {}, 'quality_notes': {},
        'filtered_out': {}, 'verified_output_paths': [], 'live_call_performed': False,
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'status': 'stop', 'stop_conditions': stops,
        'next_step': 'Blocked. Resolve the stop conditions above; nothing was written.',
    }


def _require_sample_mode(root: Path | None = None) -> None:
    """Enforce --sample: refuse unless the run envelope exists and declares sample mode."""
    envelope = (root or Path(__file__).resolve().parents[2]) / ENVELOPE_PATH
    if not envelope.is_file():
        raise SystemExit(f'--sample was given, but there is no run envelope at {ENVELOPE_PATH} to confirm it. Refusing to run.')
    try:
        mode = json.loads(envelope.read_text(encoding='utf-8')).get('mode')
    except (json.JSONDecodeError, OSError, UnicodeDecodeError) as error:
        raise SystemExit(f'--sample was given, but the run envelope cannot be read ({error}). Refusing to run.')
    if mode != 'sample':
        raise SystemExit(f"--sample was given, but the run envelope declares mode={mode!r}. "
                         'Refusing to run: the flag asserts a sample run and this is not one.')


def load_input(sample: Any | None = None) -> dict[str, Any]:
    """Parse arguments: --input overrides, --output path, and the recipe's --sample."""
    parser = argparse.ArgumentParser(description=f'Transform and quality check for {WORKFLOW_NAME}.')
    parser.add_argument('--input', help='JSON string or path to a JSON file with overrides (fixture_sets).')
    parser.add_argument('--output', help='Optional path to write the run summary JSON.')
    # The recipe's Step Commands table lists exactly this flag for this step.
    parser.add_argument('--sample', action='store_true',
                        help='Require sample mode; refuse to run unless the run envelope declares it.')
    args = parser.parse_args()
    if args.sample:
        _require_sample_mode()
    if args.input:
        candidate = Path(args.input)
        data = json.loads(candidate.read_text(encoding='utf-8') if candidate.exists() else args.input)
    else:
        data = dict(sample) if isinstance(sample, dict) else {}
    return {'data': data, 'output': args.output}


def emit(data: Any, output_path: str | None = None) -> None:
    """Print JSON to stdout (ASCII-escaped, so a cp1252 console cannot crash on emoji) and optionally write it."""
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=True, default=str)
    if output_path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + '\n', encoding='utf-8', newline='\n')
    print(text)


if __name__ == '__main__':
    payload = load_input({})
    result = transform_quality_check(payload['data'])
    emit(result, payload['output'])
    raise SystemExit(1 if result['status'] == 'stop' else 0)
