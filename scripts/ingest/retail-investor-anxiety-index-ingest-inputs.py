"""Purpose: Ingest the declared sources for this recipe into the raw layer, transporting them without repair, and check every source the original workflow uses.
Input: data/raw/retail-investor-anxiety-index/run-envelope.json plus the fixture sets it names; optional JSON overrides via --input.
Output: per fixture set, one raw file per source under data/raw/retail-investor-anxiety-index/runs/<run_id>-<set>/, plus source-check.json; a run summary on stdout carrying records, source_name, source_type, fetched_at, sample_mode, rejects.
Side effects: writes into data/raw/ only. No network calls in sample mode; live mode is unimplemented and stops. Reads whether credential environment variables are SET, never their values.
Idempotent: Yes; the same envelope and fixtures produce byte-identical files, because fetched_at comes from the envelope's frozen clock and never from now().
Recipe: recipes/retail-investor-anxiety-index.md

Layer contract (docs/architecture.md 5.2): ingest may touch the network and must write only
to data/raw/. It must not write data/verified/ and must not be called by a tool script.

TRANSPORT, DO NOT REPAIR -- the load-bearing rule of this step:
    Each Reddit listing is carried into the raw layer exactly as received. This step does not
    recount, drop, fill, coerce or deduplicate; steps 3 and 4 do that, and the fixture corpus
    exists to prove they do. Three planted defects make the point:
      - D15: the defective r/wallstreetbets listing declares dist = 8 and holds 7 children.
        The declared 8 is carried verbatim as source_declared_record_count. A recount here
        would leave step 3 nothing to catch.
      - D02, D03: a child with no data object and a post with an empty title. The original's
        node 1A drops both without a word. Here they travel on untouched, so step 3 can name
        them.
      - D01: the truncated r/stocks file does not parse. This step neither raises nor skips it;
        it copies the bytes through and records a reject, so step 3 reports parse_errors.
    An ingest step that cleans data destroys the evidence that cleaning was needed.

Source and credential check (the conductor's step 2):
    The handoff condition is that every source is available, skipped with a reason, or
    approval-required. SOURCE_INVENTORY records every external connection the original
    workflow makes, as read from it on 2026-12-08. It is declared here rather than read from
    the quarantined workflow at run time; step 1 hashes that file, so a changed original is
    caught there.

Constitution notes:
    P2 - only ingest scripts touch sources, and nothing here enters the verified layer.
    P3 - every output carries _provenance: the source path, its SHA-256, and the run that
         produced it, so a later score can be walked back to a named file.
    P4 - a missing envelope or manifest, a missing declared source, or live mode without
         approval is a hard stop with a nonzero exit, not a warning.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

WORKFLOW_NAME = 'Retail Investor Anxiety Index'
WORKFLOW_SLUG = 'retail-investor-anxiety-index'
NODE_NAME = 'Ingest declared inputs'
NODE_TYPE = 'recipe-step'
CLASSIFICATION = 'ingest'

RAW_ROOT = f'data/raw/{WORKFLOW_SLUG}'
ENVELOPE_PATH = f'{RAW_ROOT}/run-envelope.json'
MANIFEST_PATH = f'{RAW_ROOT}/sample/fixture-manifest.json'
FIXTURE_ROOT = f'{RAW_ROOT}/sample'
FIXTURE_SETS = ('clean', 'defective')
REQUIRED_ENVELOPE_FIELDS = ('run_id', 'mode', 'as_of', 'fixture_sets')

# Every external connection in the original workflow, from its nodes. In sample mode the
# three Reddit fetches are replaced by frozen fixtures; everything else is approval-required.
SOURCE_INVENTORY: tuple[dict[str, Any], ...] = (
    {'node': 'Fetch WSB', 'kind': 'http_get', 'target': 'https://www.reddit.com/r/wallstreetbets.json?limit=25',
     'credential': None, 'role': 'source'},
    {'node': 'Fetch Investing', 'kind': 'http_get', 'target': 'https://www.reddit.com/r/investing.json?limit=25',
     'credential': None, 'role': 'source'},
    {'node': 'Fetch Stocks', 'kind': 'http_get', 'target': 'https://www.reddit.com/r/stocks.json?limit=25',
     'credential': None, 'role': 'source'},
    {'node': 'Claude 1-5 (Anthropic Model 1-5)', 'kind': 'model_call', 'target': 'claude-sonnet-4-20250514, five calls per run',
     'credential': {'original': "n8n credential store 'anthropicApi'", 'env': 'ANTHROPIC_API_KEY'}, 'role': 'tool'},
    {'node': 'Insert to Supabase', 'kind': 'external_write', 'target': 'YOUR_SUPABASE_URL/rest/v1/anxiety_runs',
     'credential': {'original': 'apikey and Authorization headers typed into the node (placeholder YOUR_SUPABASE_ANON_KEY)',
                    'env': 'SUPABASE_ANON_KEY'},
     'role': 'output', 'hardcoded_in_original': True},
    {'node': 'Generate Quickchart URLs', 'kind': 'third_party_url', 'target': 'https://quickchart.io/chart?c=...',
     'credential': None, 'role': 'output',
     'note': 'Builds chart URLs that send the run\'s scores to quickchart.io when opened.'},
    {'node': 'Pipeline Response / Serve Dashboard HTML', 'kind': 'webhook_reply', 'target': 'reply to the caller',
     'credential': None, 'role': 'output'},
)


def _sha256_bytes(data: bytes) -> str:
    """Return the SHA-256 of raw bytes."""
    return hashlib.sha256(data).hexdigest()


def _write_json(path: Path, obj: Any) -> None:
    # newline='\n' is required: on Windows write_text would translate to CRLF, which changes
    # every artifact's SHA-256 by platform and breaks the provenance trace.
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, default=str) + '\n',
                    encoding='utf-8', newline='\n')


def _load_envelope(root: Path, overrides: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Load and check the run envelope. Returns (envelope, stop_conditions)."""
    path = root / ENVELOPE_PATH
    if not path.is_file():
        return {}, [f'Run envelope is missing: {ENVELOPE_PATH}. Gate 2 (scope gate) cannot clear, so no run may begin.']
    try:
        envelope = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        return {}, [f'Run envelope does not parse: {ENVELOPE_PATH} ({error}).']

    stops = [f'Run envelope is missing required field {f!r}.' for f in REQUIRED_ENVELOPE_FIELDS if not envelope.get(f)]

    # Overrides apply after the file is read, so the envelope stays authoritative and the
    # override is visible in the result.
    if overrides.get('fixture_sets'):
        envelope['fixture_sets'] = list(overrides['fixture_sets'])
        envelope['fixture_sets_overridden'] = True
    bad = [s for s in envelope.get('fixture_sets') or [] if s not in FIXTURE_SETS]
    if bad:
        stops.append(f'fixture_sets may only name {list(FIXTURE_SETS)}, got {bad}.')

    mode = envelope.get('mode')
    if mode not in ('sample', 'live'):
        stops.append(f'mode must be "sample" or "live", got {mode!r}.')
    elif mode == 'live':
        stops.append(
            'Live mode is not implemented and is not approved. Recipe stop condition: live external calls '
            'require explicit human approval (gate 5). It would need real Reddit fetches with rate-limit, 403, '
            'timeout and empty-response handling that this fixture corpus does not cover.'
        )
    if envelope.get('live_calls_approved'):
        stops.append('The envelope claims live_calls_approved, but no gate-5 approval record backs it. '
                     'Approval is a logged human decision, not an envelope field (P4).')
    return envelope, stops


def _manifest_files(root: Path) -> tuple[list[dict[str, Any]], list[str]]:
    """Read the fixture manifest's file list. Manifest-driven, so the two cannot drift apart silently."""
    path = root / MANIFEST_PATH
    if not path.is_file():
        return [], [f'Fixture manifest is missing: {MANIFEST_PATH}.']
    try:
        manifest = json.loads(path.read_text(encoding='utf-8'))
    except json.JSONDecodeError as error:
        return [], [f'Fixture manifest does not parse: {MANIFEST_PATH} ({error}).']
    return manifest.get('files', []), []


def _source_check(sample_mode: bool) -> list[dict[str, Any]]:
    """Mark every source available, skipped with a reason, or approval-required (the conductor's handoff condition).

    For a credential, only whether its environment variable is SET is recorded -- the value is
    never read into the result.
    """
    checks = []
    for s in SOURCE_INVENTORY:
        entry = {k: v for k, v in s.items()}
        cred = s.get('credential')
        if cred:
            entry['credential_env_set'] = cred['env'] in os.environ
        if s['role'] == 'source':
            entry['state'] = 'available' if sample_mode else 'approval-required'
            entry['reason'] = ('replaced by the frozen fixture for this subreddit; no request made'
                               if sample_mode else 'live HTTP fetch; gate 5 must approve it')
        else:
            entry['state'] = 'approval-required'
            entry['reason'] = {
                'model_call': 'model call; not made in sample mode and blocked until gate 5 approves it',
                'external_write': 'external write; not made in sample mode and blocked until gate 5 approves it',
                'third_party_url': 'sends run data to a third party when opened; not generated in sample mode',
                'webhook_reply': 'reply to an external caller; not sent in sample mode',
            }[s['kind']]
        checks.append(entry)
    return checks


def _credential_findings() -> list[dict[str, Any]]:
    """Design findings about how the original handles credentials. Reported, never a stop in sample mode."""
    return [
        {
            'node': s['node'],
            'finding': 'credential typed into the workflow node instead of read from the environment',
            'detail': s['credential']['original'],
            'recipe_stop_condition': 'Stop if credentials, API keys, database destinations, email addresses, or tokens '
                                     'are hardcoded instead of read from environment variables.',
            'applies_now': False,
            'why_not_now': 'the value in the original is a placeholder, not a real key, and the node is never run '
                           'in sample mode; any live implementation must read it from the environment',
        }
        for s in SOURCE_INVENTORY if s.get('hardcoded_in_original')
    ]


def _ingest_one(entry: dict[str, Any], root: Path, out_dir: Path, envelope: dict[str, Any]) -> dict[str, Any]:
    """Transport one fixture file into the run directory. Never repairs, never raises on bad content."""
    rel = f'{FIXTURE_ROOT}/{entry["path"]}'
    src = root / rel
    name = Path(entry['path']).name
    result: dict[str, Any] = {
        'source': entry.get('source'), 'source_path': rel, 'manifest_defects': entry.get('defects', []),
        'source_sha256': None, 'source_size_bytes': None, 'written_to': None, 'parsed': None,
        'source_declared_record_count': None, 'reject': None,
    }
    if not src.is_file():
        result['reject'] = {'reason': 'source_missing', 'path': rel, 'detail': 'file not found'}
        return result

    raw = src.read_bytes()
    result['source_sha256'] = _sha256_bytes(raw)
    result['source_size_bytes'] = len(raw)
    provenance = {
        'run_id': envelope['run_id'],
        'recipe': f'recipes/{WORKFLOW_SLUG}.md',
        'ingested_by': f'scripts/ingest/{WORKFLOW_SLUG}-ingest-inputs.py',
        'source_path': rel,
        'source_sha256': result['source_sha256'],
        'fixture_set': out_dir.name.rsplit('-', 1)[-1],
        'manifest_declared_rows': entry.get('rows'),
        'manifest_declared_rows_basis': entry.get('rows_basis'),
        'transport_only': 'The listing body is verbatim. This step does not recount, dedupe, drop, fill or coerce.',
    }

    try:
        payload = json.loads(raw.decode('utf-8'))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        # D01. Copy the bytes through unchanged, keeping the .broken suffix so the file stays
        # out of the *.json globs in gate 3 and conformance, and record a reject.
        dest = out_dir / name
        shutil.copyfile(src, dest)
        result.update({'parsed': False, 'written_to': dest.relative_to(root).as_posix(),
                       'reject': {'reason': 'unparseable_source', 'path': rel,
                                  'detail': f'{type(error).__name__}: {error}',
                                  'copied_to': dest.relative_to(root).as_posix(),
                                  'note': 'Bytes copied through unchanged. Step 3 must report this in parse_errors.'}})
        return result

    # The listing's own declared count, read and carried verbatim -- never a recount (D15).
    data = payload.get('data') if isinstance(payload, dict) else None
    declared = data.get('dist') if isinstance(data, dict) else None
    result['source_declared_record_count'] = declared

    out = {
        'workflow': WORKFLOW_NAME,
        'node': NODE_NAME,
        'classification': CLASSIFICATION,
        'source': entry.get('source'),
        # --- the six fields the recipe declares for this step ---
        'records': payload,
        'source_name': f'Reddit {entry.get("source", "").replace("reddit ", "")} listing',
        'source_type': 'http_json',
        'fetched_at': envelope['as_of'],
        'sample_mode': envelope['mode'] == 'sample',
        'rejects': [],
        # --- carried through for the GIGO layer to check against ---
        'records_note': 'The listing body exactly as received: the posts are at records.data.children[].data. '
                        'Fixture locators such as data.children[2] apply to records directly.',
        'source_declared_record_count': declared,
        'source_declared_record_count_basis': 'data.dist in the listing body',
        'recount_performed': False,
        'recount_note': 'Deliberately absent. Recounting and comparing against source_declared_record_count is step 3.',
        'live_call_performed': False,
        '_provenance': provenance,
    }
    dest = out_dir / name
    _write_json(dest, out)
    result.update({'parsed': True, 'written_to': dest.relative_to(root).as_posix()})
    return result


def _stopped(stops: list[str], envelope: dict[str, Any]) -> dict[str, Any]:
    """A stop result that still carries the step's declared output fields."""
    return {
        'workflow': WORKFLOW_NAME, 'workflow_slug': WORKFLOW_SLUG, 'node': NODE_NAME, 'node_type': NODE_TYPE,
        'classification': CLASSIFICATION, 'step': 2, 'step_name': NODE_NAME,
        'records': {}, 'source_name': [], 'source_type': None, 'fetched_at': envelope.get('as_of'),
        'sample_mode': envelope.get('mode') == 'sample', 'rejects': [],
        'run_id': envelope.get('run_id'), 'mode': envelope.get('mode'),
        'raw_output_paths': [], 'live_call_performed': False,
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'status': 'stop', 'stop_conditions': stops,
        'next_step': 'Blocked. Resolve the stop conditions above before running step 3.',
    }


def ingest_inputs(payload: Any = None, root: Path | None = None) -> dict[str, Any]:
    """Ingest every fixture set the envelope names into the raw layer, verbatim, and check every source.

    Purpose: transport the listings into data/raw/ for the GIGO layer to validate.
    Input: optional dict with 'fixture_sets' (a list from 'clean', 'defective') overriding the envelope.
    Output: dict with records, source_name, source_type, fetched_at, sample_mode, rejects.
    Side effects: writes into data/raw/.../runs/<run_id>-<set>/ only.
    Idempotent: yes; fetched_at comes from the envelope, so reruns are byte-identical.
    Recipe: recipes/retail-investor-anxiety-index.md
    """
    root = root or Path(__file__).resolve().parents[2]
    overrides = payload if isinstance(payload, dict) else {}

    envelope, stops = _load_envelope(root, overrides)
    if stops:
        return _stopped(stops, envelope)
    files, manifest_stops = _manifest_files(root)
    if manifest_stops:
        return _stopped(manifest_stops, envelope)

    sample_mode = envelope['mode'] == 'sample'
    source_check = _source_check(sample_mode)
    credential_findings = _credential_findings()

    records: dict[str, list[dict[str, Any]]] = {}
    rejects: list[dict[str, Any]] = []
    written: list[str] = []
    missing: list[str] = []
    for fixture_set in envelope['fixture_sets']:
        selected = [f for f in files if str(f.get('path', '')).startswith(f'{fixture_set}/')]
        if not selected:
            return _stopped([f'Fixture manifest lists no files under {fixture_set!r}/.'], envelope)
        out_dir = root / f'{RAW_ROOT}/runs/{envelope["run_id"]}-{fixture_set}'
        out_dir.mkdir(parents=True, exist_ok=True)
        results = [_ingest_one(f, root, out_dir, envelope) for f in selected]

        check_path = out_dir / 'source-check.json'
        _write_json(check_path, {
            'workflow': WORKFLOW_NAME, 'run_id': envelope['run_id'], 'fixture_set': fixture_set,
            'checked_against_clock': envelope['as_of'], 'sample_mode': sample_mode,
            'sources': source_check, 'credential_findings': credential_findings,
            'handoff_condition': 'every source is available, skipped with a reason, or approval-required',
            'handoff_condition_met': all(s['state'] in ('available', 'skipped', 'approval-required') for s in source_check),
            'credential_values_read': False,
        })
        written.append(check_path.relative_to(root).as_posix())

        records[fixture_set] = [{k: r[k] for k in ('source', 'source_path', 'written_to', 'parsed',
                                                     'source_declared_record_count', 'source_sha256', 'manifest_defects')}
                                for r in results]
        rejects += [dict(r['reject'], fixture_set=fixture_set) for r in results if r['reject']]
        written += [r['written_to'] for r in results if r['written_to']]
        missing += [r['source_path'] for r in results if r['reject'] and r['reject']['reason'] == 'source_missing']

    stop_conditions = [f'Declared source is missing: {p}. Recipe stop condition: required local source data is missing '
                       'and no approved live-call path is available.' for p in missing]
    every = [r for rs in records.values() for r in rs]
    return {
        'workflow': WORKFLOW_NAME, 'workflow_slug': WORKFLOW_SLUG, 'node': NODE_NAME, 'node_type': NODE_TYPE,
        'classification': CLASSIFICATION, 'recipe': f'recipes/{WORKFLOW_SLUG}.md', 'step': 2, 'step_name': NODE_NAME,
        'run_id': envelope['run_id'], 'mode': envelope['mode'],
        'fixture_sets': envelope['fixture_sets'], 'fixture_sets_overridden': bool(envelope.get('fixture_sets_overridden')),
        # --- the six fields the recipe declares for this step ---
        'records': records,
        'source_name': sorted({f'Reddit {r["source"].replace("reddit ", "")} listing' for r in every if r['source']}),
        'source_type': 'http_json',
        'fetched_at': envelope['as_of'],
        'sample_mode': sample_mode,
        'rejects': rejects,
        # ---
        'source_check': {
            'available': [s['node'] for s in source_check if s['state'] == 'available'],
            'approval_required': [s['node'] for s in source_check if s['state'] == 'approval-required'],
            'skipped': [s['node'] for s in source_check if s['state'] == 'skipped'],
            'credential_env_set': {s['credential']['env']: s['credential_env_set'] for s in source_check if s.get('credential')},
            'credential_findings': [f['node'] for f in credential_findings],
            'handoff_condition_met': all(s['state'] in ('available', 'skipped', 'approval-required') for s in source_check),
        },
        'summary': {
            'files_ingested': len(every),
            'parsed_ok': sum(1 for r in every if r['parsed'] is True),
            'unparseable': sum(1 for r in every if r['parsed'] is False),
            'missing': len(missing),
            'defects_carried': sorted({d for r in every for d in r['manifest_defects']}),
        },
        'raw_output_paths': sorted(written),
        'live_call_performed': False,
        'network_access': 'none - sample mode reads local fixtures only',
        'transport_only': True,
        'generated_at': datetime.now(timezone.utc).isoformat(),
        'status': 'stop' if stop_conditions else 'ok',
        'stop_conditions': stop_conditions,
        'next_step': ('Blocked. Resolve the stop conditions above before running step 3.' if stop_conditions else
                      'Step 3 (validate data shape) may run against data/raw/retail-investor-anxiety-index/runs/.'),
        'human_gate': {'gate': 'Gate 2 - Scope gate', 'capacity': '[PF]', 'cleared_by': None,
                       'note': 'The declared mode is evidence for the gate, not the gate decision (P1).'},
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
    parser = argparse.ArgumentParser(description=f'Ingest declared inputs for {WORKFLOW_NAME}.')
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
    """Print JSON to stdout and, when an output path is given, write the same bytes there as UTF-8.

    ASCII-escaped on purpose: a Windows console in cp1252 cannot print the emoji some titles
    carry (D14), and the step must not crash on the data it is transporting.
    """
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=True, default=str)
    if output_path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + '\n', encoding='utf-8', newline='\n')
    print(text)


if __name__ == '__main__':
    payload = load_input({})
    result = ingest_inputs(payload['data'])
    emit(result, payload['output'])
    # A missing declared source is a hard stop, not a warning (P4).
    raise SystemExit(1 if result['status'] == 'stop' else 0)
