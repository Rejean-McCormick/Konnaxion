"""Local self declarations and references, not a Kristal assertion registry."""
from copy import deepcopy
from functools import lru_cache
import json
from uuid import UUID
from jsonschema import Draft202012Validator, FormatChecker
from .source_contracts import (GA, RELEASE, ContractError, _validator, _bounds,
                               semantic_refs, inspect_candidate, check_subject)
from .experience_input import _revision, _text, _ref, content_digest, verify_catalogue

FORMAT = 'ekoh.competence-declaration/1'
REF_FIELDS = ('assertion_refs', 'provenance_refs', 'evidence_refs', 'validation_refs')


def fail(code):
    raise ContractError(code)


def refs(value):
    if not isinstance(value, list) or len(value) > 64:
        fail('invalid_citation_list')
    result = [_ref(v) for v in value]
    if len(set(result)) != len(result):
        fail('duplicate_citation')
    return sorted(result)


@lru_cache(maxsize=1)
def valuation_validator():
    # Reuse GA typed value semantics; the local authenticated owner is the
    # assessor, never a client-supplied Kristal identity or external authority.
    definitions = deepcopy(_validator(GA).schema['$defs'])
    val = definitions['valuation']
    val['required'].remove('assessed_by')
    del val['properties']['assessed_by']
    val['properties']['basis'] = {'const': 'self_assessed'}
    # Quality is an EkoH local dimension, not an extension of the GA contract.
    val['properties']['dimension']['enum'].append('quality')
    schema = {'$schema': 'https://json-schema.org/draft/2020-12/schema',
              '$defs': definitions, '$ref': '#/$defs/valuation'}
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def normalize_valuation(value):
    if not isinstance(value, dict) or not valuation_validator().is_valid(value):
        fail('invalid_self_valuation')
    _bounds(value)
    if value['dimension'] == 'ability_to_teach' and value['value_semantics'] != 'boolean':
        fail('teaching_requires_boolean')
    result = deepcopy(value)
    for k in ('method', 'context', 'unit'):
        if k in result:
            result[k] = _text(result[k])
    if 'scale' in result:
        result['scale'] = _ref(result['scale'])
    for k in ('evidence_refs', 'validation_refs'):
        if k in result:
            result[k] = refs(result[k])
    if isinstance(result.get('value'), str):
        result['value'] = _text(result['value'])
    # PostgreSQL JSONB and later numeric calculations must not receive huge ints.
    if type(result.get('value')) in (int, float) and abs(result['value']) > 10**12:
        fail('valuation_numeric_limit')
    return result


def normalize_candidate_citation(obj):
    required = {'state_ref', 'state_revision', 'experience_ref', 'experience_revision'}
    if not isinstance(obj, dict) or set(obj) != required:
        fail('invalid_candidate_citation')
    return {k: _revision(v) if k.endswith('revision') else _ref(v) for k, v in obj.items()}


def validate_command(obj):
    _bounds(obj)
    if not isinstance(obj, dict) or set(obj) not in ({'revision', 'declaration'}, {'revision', 'withdrawn'}):
        fail('invalid_command_fields')
    rev = _revision(obj['revision'])
    if 'withdrawn' in obj:
        if obj['withdrawn'] is not True:
            fail('invalid_withdrawal')
        return rev, True, {}
    data = obj['declaration']
    required = {'format', 'esco_release', 'kind', 'uri'}
    optional = {'experience', 'note', 'valuations', 'candidate_citation', *REF_FIELDS}
    if not isinstance(data, dict) or not required <= set(data) <= required | optional:
        fail('invalid_competence_fields')
    if data['format'] != FORMAT or data['esco_release'] != RELEASE:
        fail('unsupported_competence_format_or_release')
    kind = data['kind']
    if not isinstance(kind, str) or kind not in ('know-how', 'knowledge'):
        fail('invalid_competence_kind')
    block = {'occupation_refs': [], 'skill_refs': [], 'knowledge_refs': []}
    block['skill_refs' if kind == 'know-how' else 'knowledge_refs'] = [data['uri']]
    semantic_refs(block)
    result = {k: data[k] for k in required}
    if 'experience' in data:
        link = data['experience']
        if not isinstance(link, dict) or set(link) != {'experience_id', 'revision'}:
            fail('invalid_experience_link')
        try:
            uid = str(UUID(link['experience_id']))
        except (ValueError, TypeError, AttributeError):
            fail('invalid_experience_link')
        result['experience'] = {'experience_id': uid, 'revision': _revision(link['revision'])}
    if 'note' in data:
        result['note'] = _text(data['note'])
    for k in REF_FIELDS:
        result[k] = refs(data.get(k, []))
    valuations = data.get('valuations', [])
    if not isinstance(valuations, list) or len(valuations) > 64:
        fail('valuation_limit')
    result['valuations'] = [normalize_valuation(v) for v in valuations]
    canonical = [json.dumps(v, sort_keys=True, ensure_ascii=False, allow_nan=False) for v in result['valuations']]
    if len(set(canonical)) != len(canonical):
        fail('duplicate_valuation')
    # Preserve the submitted sequence of distinct measurements.
    if 'candidate_citation' in data:
        result['candidate_citation'] = normalize_candidate_citation(data['candidate_citation'])
    return rev, False, result


def check_catalogue(data, lookup):
    block = {'occupation_refs': [], 'skill_refs': [], 'knowledge_refs': []}
    block['skill_refs' if data['kind'] == 'know-how' else 'knowledge_refs'] = [data['uri']]
    verify_catalogue({'semantic_refs': block}, lookup)


def inspect_candidate_citation(data, raw, *, bound_subject_ref, lookup):
    """Internal adapter for an already authorized source read and host binding.

    Not an API, not an issuer verification, no persistence of native material.
    Do not pass a subject supplied by a client as the trusted binding.
    """
    citation = data.get('candidate_citation')
    if not citation:
        fail('candidate_citation_required')
    source = inspect_candidate(raw, lookup)
    check_subject(source, bound_subject_ref=bound_subject_ref)
    state = source.data
    exp = state['experiences'].get(citation['experience_ref'])
    if (state['state_ref'] != citation['state_ref'] or state['revision'] != citation['state_revision']
            or exp is None or exp['revision'] != citation['experience_revision']):
        fail('candidate_citation_mismatch')
    field = 'skill_refs' if data['kind'] == 'know-how' else 'knowledge_refs'
    if data['uri'] not in exp['semantic_refs'][field]:
        fail('candidate_competence_mismatch')
    return {'state': 'candidate_reference_matches', 'source_sha256': source.sha256,
            'native_admission': False, 'issuer_verified': False, 'score_eligible': False}
