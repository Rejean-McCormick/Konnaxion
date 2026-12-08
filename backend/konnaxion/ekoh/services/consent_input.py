"""Explicit disclosure terms; no client authority or inferred permissions."""
from datetime import datetime, timezone
import re
from uuid import UUID
from .experience_input import _revision
from .source_contracts import ContractError

FORMAT = 'ekoh.consent/1'
PURPOSES = ('discovery', 'consultation', 'calculation', 'smart_vote')
RESOURCE_TYPES = ('experience', 'competence')
# Each field is separately opt-in. Identity and source references are never
# part of this projection. No arbitrary paths into private JSON.
IDENTIFIERS = {'experience': ('semantic_refs',), 'competence': ('kind', 'uri')}
DETAILS = {'experience': ('context', 'task', 'contribution', 'outcome', 'performance_state'),
           'competence': ('note', 'valuations')}
MEASUREMENTS = {'experience': ('performance_state',), 'competence': ('valuations',)}
VALUATION_FIELDS = ('dimension', 'value_semantics', 'value_state', 'value', 'method',
                    'scale', 'assessed_on', 'basis', 'context', 'unit')


def fail(code):
    raise ContractError(code)


def positive_id(value):
    if type(value) is not int or not 1 <= value <= 2147483647:
        fail('invalid_consent_identity')
    return value


def timestamp(value):
    if not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)', value):
        fail('invalid_consent_time')
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(timezone.utc)
    except (ValueError, OverflowError):
        fail('invalid_consent_time')


def normalize_terms(obj):
    required = {'format', 'resource_type', 'resource_id', 'revision', 'recipient_id',
                'purpose', 'fields', 'starts_at', 'expires_at'}
    if not isinstance(obj, dict) or not required <= set(obj) <= required | {'organization_scope_id'}:
        fail('invalid_consent_fields')
    kind, purpose = obj['resource_type'], obj['purpose']
    if obj['format'] != FORMAT or kind not in RESOURCE_TYPES or purpose not in PURPOSES:
        fail('invalid_consent_type_or_purpose')
    try:
        uid = str(UUID(obj['resource_id']))
    except (ValueError, TypeError, AttributeError):
        fail('invalid_consent_resource')
    fields = obj['fields']
    allowed = set(IDENTIFIERS[kind])
    if purpose == 'consultation':
        allowed.update(DETAILS[kind])
    if purpose in ('calculation', 'smart_vote'):
        allowed.update(MEASUREMENTS[kind])
    if (not isinstance(fields, list) or not fields or len(fields) > len(allowed)
            or any(not isinstance(f, str) or f not in allowed for f in fields)
            or len(set(fields)) != len(fields) or not set(IDENTIFIERS[kind]).issubset(fields)):
        fail('invalid_consent_projection')
    start, end = timestamp(obj['starts_at']), timestamp(obj['expires_at'])
    if start >= end:
        fail('invalid_consent_period')
    scope_id = positive_id(obj['organization_scope_id']) if 'organization_scope_id' in obj else None
    return {'resource_type': kind, 'resource_id': uid, 'resource_revision': _revision(obj['revision']),
            'recipient_id': positive_id(obj['recipient_id']), 'purpose': purpose, 'fields': sorted(fields),
            'starts_at': start, 'expires_at': end, 'organization_scope_id': scope_id}


def temporal_state(starts_at, expires_at, revoked_at, now):
    if revoked_at is not None:
        return 'revoked'
    if now < starts_at:
        return 'pending'
    if now >= expires_at:
        return 'expired'
    return 'active'


def project(payload, kind, fields):
    """Allowlist at both levels; no external authority or linked record expansion."""
    result = {'esco_release': payload['esco_release']}
    for field in fields:
        if field not in IDENTIFIERS[kind] + DETAILS[kind] or field not in payload:
            continue
        if field == 'valuations':
            result[field] = [{k: v[k] for k in VALUATION_FIELDS if k in v} for v in payload[field]]
        elif field == 'semantic_refs':
            result[field] = {k: payload[field][k] for k in ('occupation_refs', 'skill_refs', 'knowledge_refs') if k in payload[field]}
        elif field == 'context':
            result[field] = {k: payload[field][k] for k in ('kind', 'organization_label', 'department', 'role_title', 'start', 'end', 'conditions') if k in payload[field]}
        else:
            result[field] = payload[field]
    return result
