"""GA/GB consumer checks. No authentication, admission, grants or score writes.

The only public-data reads are through catalogue_refs. Caller must perform
owner-native authentication, subject binding and World authorization before
any personal operation. Never expose these inspection results to another user.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Callable, Mapping

from jsonschema import Draft202012Validator, FormatChecker

RELEASE = '1.2.1'
GA = 'arketype.kristal-ekoh.experience-candidate/0.2'
EXCERPT = 'arketype.kristal-ekoh.excerpt-preview/0.1'
GB = 'orgo.esco-work-references/1'
SCHEMAS = {
    GA: ('ga_experience_0_2.schema.json', 'aee497c3df99eb81f54d8030f64ba2da6a2b94387ffd9b1bc501daf0e4057aab'),
    EXCERPT: ('ga_excerpt_0_1.schema.json', '0868209e4bf30e89972ca23ca883e7b9d4e3d1eeb0575e3e89f8ad55ae6424e1'),
}
FIELDS = {'occupation_refs': 'occupation', 'skill_refs': 'know-how', 'knowledge_refs': 'knowledge'}
URI = re.compile(r'http://data\.europa\.eu/esco/(occupation|skill)/[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}')
MAX_BYTES = 1024 * 1024
MAX_EXPERIENCES = 256
MAX_REFS = 4096


class ContractError(ValueError):
    """Stable error code only; never put private values in logs/errors."""


def fail(code):
    raise ContractError(code)


def _pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            fail('duplicate_json_key')
        obj[key] = value
    return obj


def _bounds(value, depth=0):
    if depth > 32:
        fail('json_depth_limit')
    if isinstance(value, float) and not math.isfinite(value):
        fail('nonfinite_json_number')
    if isinstance(value, str):
        try:
            value.encode('utf-8', errors='strict')
        except UnicodeError:
            fail('invalid_unicode')
        if '\x00' in value:
            fail('invalid_unicode')
    elif isinstance(value, dict):
        for key, item in value.items():
            _bounds(key, depth+1)
            _bounds(item, depth+1)
    elif isinstance(value, list):
        if len(value) > MAX_EXPERIENCES:
            fail('json_array_limit')
        for item in value:
            _bounds(item, depth+1)


def parse_json(raw: bytes):
    if not isinstance(raw, bytes) or not raw or len(raw) > MAX_BYTES:
        fail('json_size_limit')
    try:
        obj = json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs,
                         parse_constant=lambda _: fail('nonfinite_json_number'))
        _bounds(obj)
    except (UnicodeError, json.JSONDecodeError, RecursionError, OverflowError) as exc:
        raise ContractError('invalid_json') from exc
    except ValueError as exc:
        if isinstance(exc, ContractError):
            raise
        raise ContractError('invalid_json') from exc
    if not isinstance(obj, dict):
        fail('object_required')
    return obj


@lru_cache(maxsize=2)
def _validator(fmt):
    name, digest = SCHEMAS[fmt]
    data = Path(__file__).with_name(name).read_bytes().replace(b'\r\n', b'\n')
    if hashlib.sha256(data).hexdigest() != digest:
        raise RuntimeError('GA source schema digest mismatch')
    schema = json.loads(data)
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _schema(obj, fmt):
    if obj.get('format') != fmt:
        fail('unsupported_candidate_format')
    if not _validator(fmt).is_valid(obj):
        fail('candidate_schema_invalid')
    if obj['esco_release'] != RELEASE:
        fail('unsupported_esco_release')
    if len(obj['experiences']) > MAX_EXPERIENCES:
        fail('experience_limit')
    if type(obj['revision']) is not int:  # JSON Schema accepts integral floats
        fail('revision_not_integer')
    _refs_shape(obj)


def _refs_shape(obj):
    # JSON Schema $ can match before trailing newline. Require exact URNs.
    for key in ('state_ref', 'subject_ref'):
        if any(c.isspace() for c in obj[key]):
            fail('invalid_reference')


def _urns(obj):
    # GA reference fields are schema-checked; reject whitespace anywhere in them.
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key.endswith('_ref') or key in ('asserted_by', 'assessed_by', 'scale'):
                if isinstance(value, str) and any(c.isspace() for c in value):
                    fail('invalid_reference')
            if key in ('provenance_refs', 'evidence_refs', 'validation_refs'):
                if any(any(c.isspace() for c in ref) for ref in value):
                    fail('invalid_reference')
            _urns(value)
    elif isinstance(obj, list):
        for item in obj:
            _urns(item)


def semantic_refs(block, *, limit=64, role=False):
    if not isinstance(block, dict) or set(block) != set(FIELDS):
        fail('semantic_ref_fields')
    normalized = {}
    for field, kind in FIELDS.items():
        refs = block[field]
        if not isinstance(refs, list) or len(refs) > limit:
            fail('semantic_ref_limit')
        expected = 'occupation' if kind == 'occupation' else 'skill'
        if role and expected != 'occupation' and refs:
            fail('role_only_occupation_refs')
        for ref in refs:
            match = URI.fullmatch(ref) if isinstance(ref, str) else None
            if match is None or match[1] != expected:
                fail('invalid_esco_uri')
        if len(set(refs)) != len(refs):
            fail('duplicate_esco_ref')
        normalized[field] = list(refs)
    if set(normalized['skill_refs']) & set(normalized['knowledge_refs']):
        fail('ambiguous_esco_ref')
    return normalized


def _pairs_for(block):
    return {(uri, FIELDS[field]) for field, refs in block.items() for uri in refs}


def _resolve(pairs, lookup):
    if len(pairs) > MAX_REFS:
        fail('reference_limit')
    # Lookup is the server's versioned SQL catalogue, not the incoming receipt.
    uris = sorted({uri for uri, _ in pairs})
    found = lookup(RELEASE, uris)
    result = []
    for uri, expected in sorted(pairs):
        item = found.get(uri)
        if item is None:
            state, actual = 'unknown', None
        else:
            kind, status, types = item
            actual = ('occupation' if kind == 'occupation' else
                      'knowledge' if kind == 'skill' and set(types) == {'http://data.europa.eu/esco/skill-type/knowledge'} else
                      'know-how' if kind == 'skill' and set(types) == {'http://data.europa.eu/esco/skill-type/skill'} else None)
            state = ('historical_or_unreleased' if status != 'released' else
                     'ambiguous_type' if actual is None else
                     'type_mismatch' if actual != expected else 'resolved')
        result.append({'uri': uri, 'expected_type': expected, 'actual_type': actual, 'state': state})
    return result


@dataclass(frozen=True)
class CandidateDocument:
    """Private parsed source, intentionally not a public DTO or authorization."""
    raw: bytes = field(repr=False)
    data: dict = field(repr=False)
    sha256: str = field(repr=False)
    resolutions: tuple = field(repr=False)

    @property
    def catalogue_resolved(self):
        return all(row['state'] == 'resolved' for row in self.resolutions)


def inspect_candidate(raw: bytes, lookup: Callable) -> CandidateDocument:
    obj = parse_json(raw)
    _schema(obj, GA)
    _urns(obj)
    pairs = set()
    for ref, exp in obj['experiences'].items():
        if any(c.isspace() for c in ref):
            fail('invalid_reference')
        rev = exp['revision']
        if type(rev) is not int or ('supersedes_revision' in exp and
                (type(exp['supersedes_revision']) is not int or exp['supersedes_revision'] >= rev)):
            fail('invalid_experience_lineage')
        context = exp['context']
        if context.get('start') and context.get('end') and context['start'] > context['end']:
            fail('invalid_context_period')
        if context.get('organization_ref') and context['organization_ref'] not in exp['provenance_refs']:
            fail('organization_source_not_cited')
        if 'orgo_task' in exp:
            orgo = exp['orgo_task']
            if type(orgo['revision']) is not int or (context.get('organization_ref') and
                    orgo['organization_ref'] != context['organization_ref']):
                fail('orgo_reference_context_mismatch')
        for val in exp['valuations']:
            if val['basis'] == 'self_assessed' and val['assessed_by'] != obj['subject_ref']:
                fail('self_assessment_subject_mismatch')
            if val['dimension'] == 'ability_to_teach' and val['value_semantics'] != 'boolean':
                fail('teaching_requires_boolean')
        pairs.update(_pairs_for(semantic_refs(exp['semantic_refs'])))
    return CandidateDocument(raw, obj, hashlib.sha256(raw).hexdigest(), tuple(_resolve(pairs, lookup)))


def inspect_excerpt(raw, source: CandidateDocument):
    """Exact minimized projection; never evidence of a disclosure grant."""
    excerpt = parse_json(raw)
    _schema(excerpt, EXCERPT)
    _urns(excerpt)
    candidate = source.data
    for field in ('state_ref', 'revision', 'subject_ref', 'esco_release', 'synthetic'):
        if excerpt[field] != candidate[field]:
            fail('excerpt_source_mismatch')
    seen = set()
    for item in excerpt['experiences']:
        ref = item['experience_ref']
        if ref in seen or ref not in candidate['experiences']:
            fail('excerpt_experience_mismatch')
        seen.add(ref)
        exp = candidate['experiences'][ref]
        if type(item['revision']) is not int or any(item[k] != exp[k] for k in ('revision', 'performance_state', 'semantic_refs')):
            fail('excerpt_experience_mismatch')
    return {'source_sha256': source.sha256, 'excerpt_sha256': hashlib.sha256(raw).hexdigest(),
            'selected_count': len(seen), 'state': 'preview_matches_source',
            'share_authorized': False, 'score_eligible': False}


def check_subject(source: CandidateDocument, *, bound_subject_ref: str, qualification=False):
    """Only compare a subject already resolved by the trusted host, not by label.

    Does NOT establish issuer identity, World permission or proof authenticity.
    No callers are exposed as API until those gates have been implemented.
    """
    if not bound_subject_ref or source.data['subject_ref'] != bound_subject_ref:
        fail('subject_binding_mismatch')
    if source.data['synthetic'] and not qualification:
        fail('synthetic_candidate_not_admissible')
    if not source.catalogue_resolved:
        fail('unresolved_esco_references')


def plan_revision(current: CandidateDocument | None, incoming: CandidateDocument):
    """Plan replay/advance under a future caller's locked, subject-scoped state.

    No persistence. Missing experiences are not implicit withdrawals; the
    owner must use an explicit withdrawal/reconciliation operation instead.
    """
    after = incoming.data
    if current is None:
        if after['revision'] != 1 or any(x['revision'] != 1 for x in after['experiences'].values()):
            fail('initial_lineage_missing')
        return 'new'
    before = current.data
    for key in ('subject_ref', 'state_ref', 'esco_release', 'synthetic'):
        if before[key] != after[key]:
            fail('state_identity_conflict')
    if after['revision'] < before['revision']:
        fail('older_state_revision')
    if after['revision'] == before['revision']:
        if current.sha256 != incoming.sha256:
            fail('state_revision_conflict')
        return 'replay'
    old, new = before['experiences'], after['experiences']
    if set(old) - set(new):
        fail('explicit_withdrawal_required')
    for ref, exp in new.items():
        prior = old.get(ref)
        if prior is None:
            if exp['revision'] != 1:
                fail('initial_experience_lineage_missing')
        elif exp['revision'] < prior['revision']:
            fail('older_experience_revision')
        elif exp['revision'] == prior['revision']:
            if json.dumps(exp, sort_keys=True, ensure_ascii=False) != json.dumps(prior, sort_keys=True, ensure_ascii=False):
                fail('experience_revision_conflict')
        elif exp.get('supersedes_revision') != prior['revision']:
            fail('experience_lineage_conflict')
    return 'advance'


def inspect_orgo_annotation(block, lookup, *, role=False):
    """GB annotation; no change to Orgo resolution_status or role permissions."""
    if block is None:
        return {'state': 'absent', 'score_eligible': False, 'source_contract': GB}
    if not isinstance(block, dict) or set(block) - {'esco_release', 'resolution_status', *FIELDS}:
        fail('orgo_annotation_fields')
    if block.get('esco_release') != RELEASE or block.get('resolution_status', 'unverified') != 'unverified':
        fail('orgo_annotation_version_or_status')
    refs = semantic_refs({k: block[k] for k in FIELDS if k in block}, role=role)
    results = _resolve(_pairs_for(refs), lookup)
    state = ('unclassified' if not results else 'catalogue_resolved' if all(r['state'] == 'resolved' for r in results)
             else 'catalogue_unresolved')
    return {'source_contract': GB, 'state': state, 'esco_release': RELEASE,
            'resolution_status': 'unverified', 'semantic_refs': refs, 'resolutions': results,
            'score_eligible': False}


@dataclass(frozen=True)
class OrgoTaskBinding:
    """Trusted caller's existing identity mapping; never built from a request.

    source_ref is the exact tuple already resolved (including World), not
    guessed by stripping URN prefixes. IDs are the native GB identifiers.
    """
    source_ref: Mapping = field(repr=False)
    authenticated_organization_id: str = field(repr=False)
    task_id: str = field(repr=False)


def inspect_orgo_task(cited_ref, binding: OrgoTaskBinding, authorized_read, lookup):
    """Compare an already authorized GET /api/v3/tasks/:id response.

    No network access, no authentication claim or historical retrieval. Do not
    retain response detail/timeline. Even completion is not individual proof.
    """
    if (not isinstance(cited_ref, dict) or
            type(cited_ref.get('revision')) is not int or cited_ref['revision'] < 1 or
            dict(binding.source_ref) != cited_ref or not binding.authenticated_organization_id or not binding.task_id):
        fail('orgo_binding_mismatch')
    if authorized_read is None:
        return {'state': 'source_unavailable', 'score_eligible': False}
    if not isinstance(authorized_read, dict) or authorized_read.get('organization_id') != binding.authenticated_organization_id or authorized_read.get('task_id') != binding.task_id:
        fail('orgo_source_scope_mismatch')
    if type(authorized_read.get('revision')) is not int or authorized_read['revision'] != cited_ref['revision']:
        return {'state': 'exact_revision_unavailable', 'score_eligible': False}
    meta = authorized_read.get('metadata')
    if meta is not None and not isinstance(meta, dict):
        fail('orgo_metadata_invalid')
    annotation = inspect_orgo_annotation((meta or {}).get('semantic_refs'), lookup)
    return {'state': 'exact_task_revision_read', 'annotation': annotation,
            'event_state': 'cited_unverified' if 'event_ref' in cited_ref else 'not_cited',
            'contribution_state': 'not_established', 'score_eligible': False}
