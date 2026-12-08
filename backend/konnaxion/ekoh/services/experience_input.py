"""Small local declaration contract, never an asserted Kristal document."""
from datetime import date
import hashlib
import json
import re
from .source_contracts import ContractError, RELEASE, semantic_refs, inspect_orgo_annotation

FORMAT = 'ekoh.personal-declaration/1'
MAX_REVISION = 2147483647
KINDS = {'employment', 'practice', 'training', 'mentoring', 'volunteering', 'other'}
STATES = {'declared', 'assigned', 'performed_claimed', 'contribution_unknown'}


def _fail(code):
    raise ContractError(code)


def _text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 2000 or '\x00' in value:
        _fail('invalid_text')
    return value.strip()


def _ref(value):
    if not isinstance(value, str) or len(value) > 512 or not re.fullmatch(r'urn:[^\s]+', value):
        _fail('invalid_reference')
    return value


def _date(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        _fail('invalid_date')
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        _fail('invalid_date')


def _revision(value):
    if type(value) is not int or not 1 <= value <= MAX_REVISION:
        _fail('invalid_revision')
    return value


def validate_command(obj):
    if not isinstance(obj, dict) or set(obj) not in ({'revision', 'declaration'}, {'revision', 'withdrawn'}):
        _fail('invalid_command_fields')
    revision = _revision(obj['revision'])
    if 'withdrawn' in obj:
        if obj['withdrawn'] is not True:
            _fail('invalid_withdrawal')
        return revision, True, {}
    return revision, False, normalize_declaration(obj['declaration'])


def normalize_declaration(obj):
    required = {'format', 'esco_release', 'context', 'task', 'contribution', 'performance_state', 'semantic_refs'}
    optional = {'outcome', 'orgo_task'}
    if not isinstance(obj, dict) or not required <= set(obj) <= required | optional:
        _fail('invalid_declaration_fields')
    if obj['format'] != FORMAT or obj['esco_release'] != RELEASE:
        _fail('unsupported_declaration_format_or_release')
    if not isinstance(obj['performance_state'], str) or obj['performance_state'] not in STATES:
        _fail('invalid_performance_state')
    context = obj['context']
    if not isinstance(context, dict) or 'kind' not in context or set(context) - {
            'kind', 'organization_label', 'department', 'role_title', 'start', 'end', 'conditions'}:
        _fail('invalid_context_fields')
    if not isinstance(context['kind'], str) or context['kind'] not in KINDS:
        _fail('invalid_context_kind')
    if context['kind'] == 'employment' and not {'organization_label', 'role_title'} <= set(context):
        _fail('employment_context_required')
    c = {k: (_date(v) if k in {'start', 'end'} else _text(v)) for k, v in context.items()}
    if 'start' in c and 'end' in c and c['start'] > c['end']:
        _fail('invalid_context_period')
    result = {'format': FORMAT, 'esco_release': RELEASE, 'context': c,
              'task': _text(obj['task']), 'contribution': _text(obj['contribution']),
              'performance_state': obj['performance_state'],
              'semantic_refs': {k: sorted(v) for k, v in semantic_refs(obj['semantic_refs']).items()}}
    if 'outcome' in obj:
        result['outcome'] = _text(obj['outcome'])
    if 'orgo_task' in obj:
        ref = obj['orgo_task']
        required = {'owner_ref', 'world_ref', 'organization_ref', 'task_ref', 'revision'}
        if not isinstance(ref, dict) or not required <= set(ref) <= required | {'event_ref'}:
            _fail('invalid_orgo_reference')
        result['orgo_task'] = {k: _revision(v) if k == 'revision' else _ref(v) for k, v in ref.items()}
    return result


def verify_catalogue(payload, lookup):
    result = inspect_orgo_annotation({'esco_release': RELEASE, **payload['semantic_refs']}, lookup)
    if result['state'] not in {'catalogue_resolved', 'unclassified'}:
        _fail('unresolved_esco_references')


def content_digest(withdrawn, payload):
    return hashlib.sha256(json.dumps({'withdrawn': withdrawn, 'declaration': payload},
                       sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()


def plan_update(current_revision, current_withdrawn, current_digest, revision, withdrawn, digest):
    if current_revision is None:
        if revision != 1 or withdrawn:
            _fail('initial_revision_required')
        return 'created'
    if revision == current_revision:
        if digest != current_digest:
            _fail('revision_conflict')
        return 'replay'
    if revision < current_revision:
        _fail('older_revision')
    if current_withdrawn:
        _fail('experience_withdrawn')
    if revision != current_revision + 1:
        _fail('revision_gap')
    return 'withdrawn' if withdrawn else 'advanced'
