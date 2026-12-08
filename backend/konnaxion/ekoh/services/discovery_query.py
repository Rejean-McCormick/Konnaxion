"""Strict discovery query and pure grouping of *already authorized* projections."""
from collections import defaultdict
from decimal import Decimal
import re

from .consent_input import positive_id
from .expertise_lens import validate_lens, number
from .source_contracts import ContractError, RELEASE, FIELDS, semantic_refs

FORMAT = 'ekoh.expertise-discovery/1'
MAX_VISIBLE_GRANTS = 256


def validate_query(obj):
    allowed = {'format', 'esco_release', 'domain_codes', 'lens', 'min_score',
               'organization_scope_id', 'locale', 'limit', 'offset', *FIELDS}
    if (not isinstance(obj, dict) or set(obj) - allowed or obj.get('format') != FORMAT
            or obj.get('esco_release') != RELEASE):
        raise ContractError('invalid_discovery_query')
    refs = semantic_refs({k: obj.get(k, []) for k in FIELDS}, limit=16)
    domains = obj.get('domain_codes', [])
    if (not isinstance(domains, list) or len(domains) > 16 or any(not isinstance(c, str)
            or not re.fullmatch(r'[0-9]{2,4}', c) for c in domains) or len(set(domains)) != len(domains)):
        raise ContractError('invalid_discovery_domains')
    if not domains and not any(refs.values()):
        raise ContractError('discovery_filter_required')
    if bool(domains) != ('lens' in obj) or ('min_score' in obj and not domains):
        raise ContractError('discovery_lens_required_for_domains_only')
    score = number(obj['min_score']) if 'min_score' in obj else None
    if score is not None and not 0 <= score <= 1:
        raise ContractError('invalid_discovery_min_score')
    limit, offset = obj.get('limit', 25), obj.get('offset', 0)
    if type(limit) is not int or type(offset) is not int or not 1 <= limit <= 50 or not 0 <= offset <= 100000:
        raise ContractError('invalid_pagination')
    locale = obj.get('locale', 'fr')
    if not isinstance(locale, str) or not re.fullmatch(r'[A-Za-z]{2,8}(?:[-_][A-Za-z0-9]{1,8}){0,3}', locale):
        raise ContractError('invalid_discovery_locale')
    return {'refs': {k: sorted(v) for k, v in refs.items()}, 'domains': sorted(domains),
            'lens': validate_lens(obj['lens']) if domains else None, 'min_score': score,
            'scope_id': positive_id(obj['organization_scope_id']) if 'organization_scope_id' in obj else None,
            'locale': locale.replace('_', '-').lower(), 'limit': limit, 'offset': offset}


def resource_refs(projection):
    c = projection['content']
    if c.get('esco_release') != RELEASE:
        return {}
    if projection['resource_type'] == 'experience':
        return c.get('semantic_refs', {})
    if projection['resource_type'] == 'competence':
        field = {'knowledge': 'knowledge_refs', 'know-how': 'skill_refs'}.get(c.get('kind'))
        return {field: [c['uri']]} if field else {}
    return {}


def reference_matches(query, projections):
    """AND across requested refs, union provenance within a single person."""
    wanted = {(k, uri) for k, values in query['refs'].items() for uri in values}
    found = defaultdict(list)
    for p in projections:
        for field, values in resource_refs(p).items():
            for uri in values:
                if (field, uri) in wanted:
                    found[field, uri].append({'grant_id': p['grant_id'], 'revision': p['revision'],
                                               'resource_type': p['resource_type']})
    if set(found) != wanted:
        return None
    return [{'kind': FIELDS[k], 'uri': uri, 'qualification': 'self_declared',
             'sources': sorted(found[k, uri], key=lambda v: v['grant_id'])}
            for k, uri in sorted(found)]


def pair_key(grant):
    # Two independent permissions must cover the identical record, revision,
    # person AND organizational context, not merely the same ESCO concept.
    return (grant.owner_id, grant.resource_type, grant.resource_id,
            grant.resource_revision, grant.organization_scope_id)


def domain_matches(query, reading, discovery_sources, calculation_keys):
    """Return only the queried domain, score and authorized provenance IDs."""
    selected = {d['code']: d for d in reading['domains'] if d['code'] in query['domains']}
    if set(selected) != set(query['domains']):
        return None
    if query['min_score'] is not None and any(Decimal(d['score']) < query['min_score'] for d in selected.values()):
        return None
    result = []
    for code, d in sorted(selected.items()):
        sources = []
        for expl in reading['explanations']:
            if expl['state'] != 'interpreted' or expl['domain_code'] != code:
                continue
            ids = {v['grant_id'] for values in expl['measurements'].values() for v in values}
            sources.append({'uri': expl['uri'], 'calculation_grant_ids': sorted(ids),
                'discovery_grant_ids': sorted({g for i in ids for g in discovery_sources[calculation_keys[i]]}),
                'mapping': expl['mapping'],
                'revisions': [{'calculation_grant_id': i, 'revision': calculation_keys[i][3]} for i in sorted(ids)]})
        result.append({'code': code, 'score': d['score'], 'qualification': 'self_assessed_interpretation',
                       'sources': sorted(sources, key=lambda s: s['uri'])})
    return result


def paginate(query, people):
    # Only authorized, matched, deduplicated people can reach this function.
    def order(person):
        scores = [Decimal(d['score']) for d in person['domains']]
        return (-(sum(scores)/len(scores)) if scores else Decimal(0), person['person_key'])
    rows = sorted(people, key=order)
    start, size = query['offset'], query['limit']
    return {'total': len(rows), 'results': rows[start:start+size],
            'next_offset': start+size if start+size < len(rows) else None}
