"""Purpose: Validate the shape of the ingested Reddit listings and promote shape-clean posts into the verified layer.
Input: the step-2 run directories under data/raw/retail-investor-anxiety-index/runs/ for every fixture set the run envelope names, plus the required-field schema in sample/fixture-manifest.json.
Output: per fixture set, one verified file per listing and a validate-audit.md under data/verified/retail-investor-anxiety-index/runs/<run_id>-<set>/; a summary on stdout carrying record_count, required_fields_present, missing_fields, parse_errors, schema_version.
Side effects: writes into data/verified/ only. No network calls.
Idempotent: Yes; reruns over unchanged run directories produce byte-identical files (no wall-clock value enters them).
Recipe: recipes/retail-investor-anxiety-index.md

Layer contract (docs/architecture.md 5.2): GIGO may read data/raw/, must validate against a
declared schema, must write only data/verified/, and must not make network requests. Nothing
enters the verified layer without passing this step (P2).

SCOPE -- what this step catches, and what it deliberately leaves alone:
    Against the frozen corpus it must surface exactly five of the fifteen planted defects, in
    the fields fixture-manifest.json names:
      parse_errors   : D01 (the truncated r/stocks file will not parse)
      shape_errors   : D02 (a child with no data object)
      missing_fields : D03 (empty title), D04 (no id)
      record_count   : D15 (the listing declares dist 8 and holds 7 children)
    Duplicates, types, timestamps, ranges, slang tickers and empty buckets belong to steps 4
    and 5. Catching them here would leave those steps nothing to prove.

WITHHOLDING RULE -- which rows are kept out of the verified layer:
    A row is withheld only when nothing downstream can use it: it is not an object, it has no
    data object (D02), or it has no usable title -- absent, null or blank (D03). There is
    nothing to score without a title; the original's node 1A drops these too, but silently.
    Every other missing required field is REPORTED and the row is still promoted. That matters
    most for id (D04): the manifest defines a fallback identity (subreddit, title, created_utc)
    for id-less posts, and step 4 must see both id-less posts to catch them as duplicates (D06).
    Withholding them here would hide one defect behind another.

Constitution notes:
    P2 - only shape-clean rows are written to data/verified/; withheld rows are recorded with
         their locators, never quietly repaired.
    P3 - record_count is recomputed and reported beside the count the source declared; a count
         no record produced is not evidence. promoted_locators keeps each verified post traceable
         to its position in the raw listing.
    P4 - a file that will not parse, or a row that is not a record, halts the run. Every
         finding is collected and every shape-clean row promoted first, so one early failure
         cannot hide the rest.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

WORKFLOW_NAME = 'Retail Investor Anxiety Index'
WORKFLOW_SLUG = 'retail-investor-anxiety-index'
NODE_NAME = 'Validate data shape'
NODE_TYPE = 'recipe-step'
CLASSIFICATION = 'gigo'

RAW_ROOT = f'data/raw/{WORKFLOW_SLUG}'
VERIFIED_ROOT = f'data/verified/{WORKFLOW_SLUG}'
ENVELOPE_PATH = f'{RAW_ROOT}/run-envelope.json'
MANIFEST_PATH = f'{RAW_ROOT}/sample/fixture-manifest.json'
FIXTURE_SETS = ('clean', 'defective')

# A row missing one of these is withheld (see WITHHOLDING RULE). Every other required field
# is reported when missing, and the row is promoted.
WITHHOLD_IF_MISSING = ('title',)
ROWS_AT = 'records.data.children[].data'


def _rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _write_text(path: Path, text: str) -> None:
    # newline='\n' is required: on Windows write_text would translate to CRLF, which changes
    # every artifact's SHA-256 by platform and breaks the provenance trace.
    path.write_text(text, encoding='utf-8', newline='\n')


def _load_schema(root: Path) -> tuple[dict[str, Any], list[str]]:
    """Read the required-field schema from the fixture manifest, the only declared schema for this recipe."""
    path = root / MANIFEST_PATH
    if not path.is_file():
        return {}, [f'Required-field schema is missing: {MANIFEST_PATH}.']
    try:
        manifest = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        return {}, [f'Required-field schema does not parse: {MANIFEST_PATH} ({error}).']
    required = (manifest.get('required_fields') or {}).get('post')
    if not required:
        return {}, [f'{MANIFEST_PATH} declares no required_fields.post.']
    return {'schema_version': manifest.get('manifest_version'), 'schema_source': MANIFEST_PATH,
            'required_fields': list(required)}, []


def _fixture_sets(root: Path, overrides: dict[str, Any]) -> tuple[str | None, list[str], list[str]]:
    """Return (run_id, fixture sets, stop_conditions) from the run envelope."""
    path = root / ENVELOPE_PATH
    if not path.is_file():
        return None, [], [f'Run envelope is missing: {ENVELOPE_PATH}.']
    try:
        envelope = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        return None, [], [f'Run envelope does not parse: {ENVELOPE_PATH} ({error}).']
    sets = list(overrides.get('fixture_sets') or envelope.get('fixture_sets') or [])
    stops = []
    if not envelope.get('run_id'):
        stops.append('Run envelope is missing run_id.')
    if not sets:
        stops.append('Run envelope names no fixture_sets.')
    bad = [s for s in sets if s not in FIXTURE_SETS]
    if bad:
        stops.append(f'fixture_sets may only name {list(FIXTURE_SETS)}, got {bad}.')
    return envelope.get('run_id'), sets, stops


def _missing(value: Any, field: str) -> str | None:
    """Why a required field counts as missing, or None. Null counts as missing; for title, so does blank."""
    if value is None:
        return 'present_but_null'
    if field == 'title' and isinstance(value, str) and not value.strip():
        return 'blank'
    return None


def _validate_listing(path: Path, root: Path, required: list[str]) -> dict[str, Any]:
    """Validate one ingested listing. Never raises on bad content."""
    rel = _rel(path, root)
    finding: dict[str, Any] = {
        'file': rel, 'listing': path.name, 'parse_error': None, 'shape_errors': [], 'missing_fields': [],
        'record_count': None, 'source_declared_record_count': None, 'count_matches_declared': None,
        'promoted': [], 'promoted_locators': [], 'withheld': [], 'source': None,
    }
    try:
        envelope = json.loads(path.read_text(encoding='utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        finding['parse_error'] = {'file': rel, 'detail': f'{type(error).__name__}: {error}',
                                  'note': 'The file will not parse, so no post in it can be validated or promoted.'}
        return finding

    prov = envelope.get('_provenance') or {}
    finding['source'] = {'source_name': envelope.get('source_name'), 'fetched_at': envelope.get('fetched_at'),
                         'sample_mode': envelope.get('sample_mode'), 'source_path': prov.get('source_path'),
                         'source_sha256': prov.get('source_sha256')}
    finding['source_declared_record_count'] = envelope.get('source_declared_record_count')

    records = envelope.get('records')
    data = records.get('data') if isinstance(records, dict) else None
    children = data.get('children') if isinstance(data, dict) else None
    if not isinstance(children, list):
        finding['shape_errors'].append({'locator': 'data.children',
                                        'detail': 'expected a list of posts; the listing has no data.children list'})
        return finding

    finding['record_count'] = len(children)
    declared = finding['source_declared_record_count']
    finding['count_matches_declared'] = (declared == len(children)) if declared is not None else None

    for i, child in enumerate(children):
        if not isinstance(child, dict):
            finding['shape_errors'].append({'locator': f'data.children[{i}]',
                                            'detail': f'expected an object, got {type(child).__name__}'})
            finding['withheld'].append({'locator': f'data.children[{i}]', 'reason': 'not an object'})
            continue
        post = child.get('data')
        if not isinstance(post, dict):
            finding['shape_errors'].append({'locator': f'data.children[{i}]',
                                            'detail': 'no data object' if post is None
                                            else f'data is {type(post).__name__}, expected an object'})
            finding['withheld'].append({'locator': f'data.children[{i}]', 'reason': 'no data object'})
            continue

        loc = f'data.children[{i}].data'
        gaps = []
        for field in required:
            reason = 'key_absent' if field not in post else _missing(post[field], field)
            if reason:
                gaps.append(field)
                finding['missing_fields'].append({'locator': loc, 'field': field, 'reason': reason,
                                                  'row_withheld': field in WITHHOLD_IF_MISSING})
        blocking = [g for g in gaps if g in WITHHOLD_IF_MISSING]
        if blocking:
            finding['withheld'].append({'locator': loc, 'reason': f'missing {", ".join(blocking)}: nothing to score'})
            continue
        finding['promoted'].append(post)          # verbatim: no field filled, no value coerced
        finding['promoted_locators'].append(loc)
    return finding


def _audit(fixture_set: str, run_id: str, findings: list[dict[str, Any]], schema: dict[str, Any]) -> str:
    """The human-readable audit beside the verified data (P5). It says what it found, never 'pass'."""
    lines = [f'# Validate-data-shape audit — {WORKFLOW_NAME}, `{fixture_set}` set', '',
             f'Run `{run_id}`. Schema: required fields from `{schema["schema_source"]}` '
             f'(version {schema["schema_version"]}): {", ".join(f"`{f}`" for f in schema["required_fields"])}.', '',
             'This audit reports what step 3 found. It does not say pass; whether the result is adequate '
             'is the human decision at gate 3.', '',
             '| Listing | Posts found | Declared | Promoted | Withheld | Missing-field entries |',
             '|---|---:|---:|---:|---:|---:|']
    for f in findings:
        if f['parse_error']:
            lines.append(f'| `{f["listing"]}` | — | — | 0 | — | — (file will not parse) |')
        else:
            lines.append(f'| `{f["listing"]}` | {f["record_count"] if f["record_count"] is not None else "—"} | '
                         f'{f["source_declared_record_count"] if f["source_declared_record_count"] is not None else "—"} | '
                         f'{len(f["promoted"])} | {len(f["withheld"])} | {len(f["missing_fields"])} |')
    lines += ['', '## Findings', '']
    any_finding = False
    for f in findings:
        if f['parse_error']:
            any_finding = True
            lines.append(f'- **Will not parse:** `{f["listing"]}` — {f["parse_error"]["detail"]}')
        if f['count_matches_declared'] is False:
            any_finding = True
            lines.append(f'- **Count mismatch:** `{f["listing"]}` declares {f["source_declared_record_count"]} posts '
                         f'and holds {f["record_count"]}. The recount is reported; the declared number is not used.')
        for s in f['shape_errors']:
            any_finding = True
            lines.append(f'- **Shape:** `{f["listing"]}` {s["locator"]} — {s["detail"]}. Withheld.')
        for m in f['missing_fields']:
            any_finding = True
            action = 'post withheld (nothing to score)' if m['row_withheld'] else 'post still promoted'
            lines.append(f'- **Missing field:** `{f["listing"]}` {m["locator"]} — `{m["field"]}` ({m["reason"]}); {action}.')
    if not any_finding:
        lines.append('- None. Every post in this set has every required field and every listing count matches.')
    lines += ['', '## Not checked here', '',
              '- Duplicates, value types, timestamps, value ranges, slang read as tickers and empty subreddits '
              'are steps 4 and 5. Their absence above is not a finding.']
    return '\n'.join(lines) + '\n'


def validate_data_shape(payload: Any = None, root: Path | None = None) -> dict[str, Any]:
    """Validate every ingested listing and promote shape-clean posts to the verified layer.

    Purpose: enforce the required-field contract before any scoring step sees the data.
    Input: optional dict with 'fixture_sets' overriding the envelope.
    Output: dict with record_count, required_fields_present, missing_fields, parse_errors, schema_version.
    Side effects: writes into data/verified/.../runs/<run_id>-<set>/ only.
    Idempotent: yes; no wall-clock value enters the written files.
    Recipe: recipes/retail-investor-anxiety-index.md
    """
    root = root or Path(__file__).resolve().parents[2]
    overrides = payload if isinstance(payload, dict) else {}

    schema, stops = _load_schema(root)
    run_id, sets, env_stops = _fixture_sets(root, overrides)
    stops += env_stops
    if stops:
        return _stopped(stops, run_id, sets, schema)

    per_set: dict[str, dict[str, Any]] = {}
    for fixture_set in sets:
        run_dir = root / f'{RAW_ROOT}/runs/{run_id}-{fixture_set}'
        listings = sorted(p for p in run_dir.glob('reddit-*') if p.is_file()) if run_dir.is_dir() else []
        if not listings:
            return _stopped([f'No ingested listings in {_rel(run_dir, root)}. Run step 2 (ingest-inputs) first.'],
                            run_id, sets, schema)
        findings = [_validate_listing(p, root, schema['required_fields']) for p in listings]

        out_dir = root / f'{VERIFIED_ROOT}/runs/{run_id}-{fixture_set}'
        out_dir.mkdir(parents=True, exist_ok=True)
        written = []
        for f in findings:
            if f['parse_error']:
                continue
            dest = out_dir / f['listing']
            _write_text(dest, json.dumps({
                'workflow': WORKFLOW_NAME, 'node': NODE_NAME, 'classification': CLASSIFICATION,
                'schema_version': schema['schema_version'], 'schema_source': schema['schema_source'],
                'required_fields': schema['required_fields'],
                'record_count': len(f['promoted']),
                'record_count_basis': 'posts that passed shape validation and were promoted',
                'records': f['promoted'],
                'promoted_locators': f['promoted_locators'],
                'shape_validation': {
                    'posts_found': f['record_count'], 'posts_promoted': len(f['promoted']),
                    'posts_withheld': f['withheld'], 'missing_fields': f['missing_fields'],
                    'shape_errors': f['shape_errors'],
                    'source_declared_record_count': f['source_declared_record_count'],
                    'count_matches_declared': f['count_matches_declared'],
                },
                'deferred_to_later_steps': ['duplicates', 'value types', 'timestamps', 'value ranges',
                                            'slang read as tickers', 'empty subreddits'],
                '_provenance': {'run_id': run_id, 'fixture_set': fixture_set,
                                'validated_by': f'scripts/gigo/{WORKFLOW_SLUG}-validate-data-shape.py',
                                'raw_input': f['file'], 'source': f['source']},
            }, indent=2, sort_keys=True, ensure_ascii=False) + '\n')
            written.append(_rel(dest, root))
            f['verified_output'] = _rel(dest, root)
        audit = out_dir / 'validate-audit.md'
        _write_text(audit, _audit(fixture_set, run_id, findings, schema))
        written.append(_rel(audit, root))

        parse_errors = [dict(f['parse_error'], fixture_set=fixture_set) for f in findings if f['parse_error']]
        shape_errors = [dict(s, file=f['file'], fixture_set=fixture_set) for f in findings for s in f['shape_errors']]
        missing = [dict(m, file=f['file'], fixture_set=fixture_set) for f in findings for m in f['missing_fields']]
        mismatches = [{'file': f['file'], 'fixture_set': fixture_set, 'declared': f['source_declared_record_count'],
                       'recounted': f['record_count'], 'note': 'The listing disagrees with its own payload; the recount is reported.'}
                      for f in findings if f['count_matches_declared'] is False]
        per_set[fixture_set] = {
            'findings': findings, 'written': written, 'parse_errors': parse_errors, 'shape_errors': shape_errors,
            'missing_fields': missing, 'count_mismatches': mismatches,
            'gate_3_evidence': {
                'every_listing_parses': not parse_errors,
                'every_post_is_a_record': not shape_errors,
                'note': 'Evidence for the data-shape gate, not its decision (P1).',
            },
        }

    def allof(key: str) -> list[dict[str, Any]]:
        return [x for s in per_set.values() for x in s[key]]

    parse_errors, shape_errors, missing = allof('parse_errors'), allof('shape_errors'), allof('missing_fields')
    stop_conditions = [
        f'Shape validation failed in the {e["fixture_set"]} set at {e.get("locator") or e["file"]}'
        f'{" (" + e["file"].split("/")[-1] + ")" if e.get("locator") else ""}: {e["detail"]}. '
        'A file that will not parse, or a row that is not a record, halts the run (P4); every finding was '
        'collected and every shape-clean post promoted first.'
        for e in parse_errors + shape_errors
    ]
    every = [f for s in per_set.values() for f in s['findings']]
    return {
        'workflow': WORKFLOW_NAME, 'workflow_slug': WORKFLOW_SLUG, 'node': NODE_NAME, 'node_type': NODE_TYPE,
        'classification': CLASSIFICATION, 'recipe': f'recipes/{WORKFLOW_SLUG}.md', 'step': 3, 'step_name': NODE_NAME,
        'run_id': run_id, 'fixture_sets': sets,
        # --- the five fields the recipe declares for this step ---
        'record_count': {s: {f['listing']: {'found': f['record_count'], 'declared': f['source_declared_record_count'],
                                            'promoted': len(f['promoted'])} for f in d['findings']}
                         for s, d in per_set.items()},
        'required_fields_present': not missing,
        'missing_fields': missing,
        'parse_errors': parse_errors,
        'schema_version': schema['schema_version'],
        # --- beyond the five ---
        'shape_errors': shape_errors,
        'count_mismatches': allof('count_mismatches'),
        'schema_source': schema['schema_source'],
        'required_fields': schema['required_fields'],
        'withholding_rule': f'withheld only if not a record, no data object, or missing {", ".join(WITHHOLD_IF_MISSING)}; '
                            'every other missing field reported and the post promoted',
        'gate_3_evidence': {s: d['gate_3_evidence'] for s, d in per_set.items()},
        'summary': {s: {'listings': len(d['findings']),
                        'unparseable': len(d['parse_errors']),
                        'posts_found': sum(f['record_count'] or 0 for f in d['findings']),
                        'posts_promoted': sum(len(f['promoted']) for f in d['findings']),
                        'posts_withheld': sum(len(f['withheld']) for f in d['findings']),
                        'missing_field_entries': len(d['missing_fields']),
                        'count_mismatches': len(d['count_mismatches'])}
                    for s, d in per_set.items()},
        'verified_output_paths': sorted(p for d in per_set.values() for p in d['written']),
        'deferred_to_later_steps': ['duplicates', 'value types', 'timestamps', 'value ranges',
                                    'slang read as tickers', 'empty subreddits'],
        'network_access': 'none',
        'live_call_performed': False,
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'status': 'stop' if stop_conditions else 'ok',
        'stop_conditions': stop_conditions,
        'next_step': ('The run halts. Shape-clean posts were still promoted, so step 4 can run on them once a '
                      'human has read validate-audit.md and accepts what was withheld (gate 3).'
                      if stop_conditions else 'Step 4 (transform and quality check) may run.'),
        'human_gate': {'gate': 'Gate 3 - Data-shape gate', 'capacity': '[PA]', 'cleared_by': None,
                       'note': 'An audit reports what it found; it does not say pass. Adequacy is the human gate (P1).'},
        'listings_checked': len(every),
    }


def _stopped(stops: list[str], run_id: str | None, sets: list[str], schema: dict[str, Any]) -> dict[str, Any]:
    """A stop result that still carries the step's declared output fields."""
    return {
        'workflow': WORKFLOW_NAME, 'workflow_slug': WORKFLOW_SLUG, 'node': NODE_NAME, 'node_type': NODE_TYPE,
        'classification': CLASSIFICATION, 'step': 3, 'step_name': NODE_NAME, 'run_id': run_id, 'fixture_sets': sets,
        'record_count': {}, 'required_fields_present': None, 'missing_fields': [], 'parse_errors': [],
        'schema_version': schema.get('schema_version'), 'shape_errors': [], 'verified_output_paths': [],
        'live_call_performed': False, 'generated_at': datetime.now(timezone.utc).isoformat(),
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
    parser = argparse.ArgumentParser(description=f'Validate data shape for {WORKFLOW_NAME}.')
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
    def strip(obj: Any) -> Any:
        # The per-listing findings carry whole posts; the summary does not need them on stdout.
        if isinstance(obj, dict):
            return {k: strip(v) for k, v in obj.items() if k not in ('promoted',)}
        if isinstance(obj, list):
            return [strip(v) for v in obj]
        return obj
    text = json.dumps(strip(data), indent=2, sort_keys=True, ensure_ascii=True, default=str)
    if output_path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + '\n', encoding='utf-8', newline='\n')
    print(text)


if __name__ == '__main__':
    payload = load_input({})
    result = validate_data_shape(payload['data'])
    emit(result, payload['output'])
    # A file that will not parse, or a row that is not a record, halts the run (P4).
    raise SystemExit(1 if result['status'] == 'stop' else 0)
