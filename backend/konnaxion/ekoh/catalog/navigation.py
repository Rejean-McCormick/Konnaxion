"""Read-only, version-bound navigation of the existing public projection."""

import json

from .domains import BASE, BROADER, ISCED, KNOWLEDGE, TYPE, direct_domains, taxonomy_codes
from .esco_source import ATTRIBUTION
from .indirect import KNOW_HOW, fetch_indirect_rows, indirect_domains, coverage_from_rows
from .storage import catalogue_cursor, _ready, require_control, select_version

SKOS = 'http://www.w3.org/2004/02/skos/core#'
PREDICATES = (BROADER, SKOS + 'narrower', SKOS + 'related', SKOS + 'broaderTransitive',
              TYPE, *(BASE + 'model#' + p for p in ('relatedEssentialSkill', 'relatedOptionalSkill',
                  'isEssentialSkillFor', 'isOptionalSkillFor')))


class UnknownConcept(ValueError):
    pass


def _concept(cursor, version, uri):
    if not uri.startswith(('http://', 'https://')) or len(uri) > 512:
        raise ValueError('Invalid concept URI')
    cursor.execute('SELECT id,kind,status FROM public.ekoh_catalog_concept WHERE release_id=%s AND uri=%s', [version, uri])
    row = cursor.fetchone()
    if row is None:
        raise UnknownConcept('Unknown ESCO concept in selected version')
    return row


def relations(*, uri, version=None, limit=25, offset=0):
    require_control()
    if not 1 <= limit <= 100 or not 0 <= offset <= 100000 or (offset and not version):
        raise ValueError('Invalid pagination; pin version for subsequent pages')
    with catalogue_cursor() as cursor:
        _ready(cursor)
        version = select_version(cursor, version)
        cid, kind, status = _concept(cursor, version, uri)
        # Edges have their original direction. Association objects have stable
        # source/target and type, and are not silently merged with RDF edges.
        cursor.execute('''WITH links AS (
            SELECT %s::text AS source,e.predicate,e.target,NULL::varchar AS association_uri,
                'rdf_edge'::text AS representation,e.target AS other
            FROM public.ekoh_catalog_edge e WHERE e.concept_id=%s AND e.predicate=ANY(%s)
            UNION ALL
            SELECT a.source,a.kind,a.target,a.uri,'association',
                CASE WHEN a.source=%s THEN a.target ELSE a.source END
            FROM public.ekoh_catalog_association a WHERE a.release_id=%s AND (a.source=%s OR a.target=%s)
        ) SELECT l.source,l.predicate,l.target,l.association_uri,l.representation,c.kind,c.status
          FROM links l LEFT JOIN public.ekoh_catalog_concept c ON c.release_id=%s AND c.uri=l.other
          ORDER BY l.source COLLATE "C",l.predicate COLLATE "C",l.target COLLATE "C",
              l.representation COLLATE "C",l.association_uri COLLATE "C" NULLS FIRST LIMIT %s OFFSET %s''',
                       [uri, cid, list(PREDICATES), uri, version, uri, uri, version, limit+1, offset])
        rows = cursor.fetchall()
    return {'version': version, 'uri': uri, 'kind': kind, 'status': status, 'attribution': ATTRIBUTION,
            'results': [dict(zip(('source','predicate','target','association_uri','representation','related_kind','related_status'), row)) for row in rows[:limit]],
            'next_offset': offset+limit if len(rows)>limit else None}


def resolve_domains(*, uri, version=None, mode='direct', occupation_uri=None):
    if mode == 'enriched':
        from .enrichment_service import resolve_enriched
        return resolve_enriched(uri=uri, version=version, occupation_uri=occupation_uri)
    if occupation_uri is not None:
        raise ValueError('Explicit occupation context requires enriched mode')
    if mode == 'occupation':
        from .occupation_context import occupation_context
        return occupation_context(uri=uri, version=version)
    if mode not in ('direct', 'expanded'):
        raise ValueError('Unknown domain resolution mode')
    require_control()
    with catalogue_cursor() as cursor:
        _ready(cursor)
        version = select_version(cursor, version)
        cid, kind, status = _concept(cursor, version, uri)
        cursor.execute('SELECT predicate,target FROM public.ekoh_catalog_edge WHERE concept_id=%s AND (predicate=%s OR (predicate=%s AND target LIKE %s))', [cid, TYPE, BROADER, ISCED+'%'])
        edges = cursor.fetchall()
        eligible_for_indirect = kind == 'skill' and status == 'released' and {t for p,t in edges if p == TYPE} == {KNOW_HOW}
        indirect_rows = fetch_indirect_rows(cursor, version, uri) if mode == 'expanded' and eligible_for_indirect else []
    result = direct_domains(uri, kind, status, [t for p,t in edges if p == TYPE],
                            [t for p,t in edges if p == BROADER], taxonomy_codes())
    if mode == 'expanded':
        result['indirect'] = (indirect_domains(uri, indirect_rows, taxonomy_codes()) if eligible_for_indirect else
                              {'state': 'not_applicable', 'score_eligible': False})
    return {'version': version, 'uri': uri, 'status': status, 'attribution': ATTRIBUTION,
            'taxonomy': 'bundled ISCED-F 2013 profile', **result}


def domain_coverage(*, version=None):
    """Reproducible SQL coverage of direct source paths, not score eligibility."""
    require_control()
    with catalogue_cursor() as cursor:
        _ready(cursor)
        version = select_version(cursor, version)
        cursor.execute('''WITH typed AS (
            SELECT c.id,c.uri,c.kind,c.status,
                ARRAY(SELECT e.target FROM public.ekoh_catalog_edge e WHERE e.concept_id=c.id AND e.predicate=%s) AS types,
                ARRAY(SELECT e.target FROM public.ekoh_catalog_edge e WHERE e.concept_id=c.id AND e.predicate=%s AND e.target LIKE %s) AS paths
            FROM public.ekoh_catalog_concept c WHERE c.release_id=%s AND c.kind IN ('skill','occupation')
        ) SELECT kind,status,types,paths FROM typed''', [TYPE, BROADER, ISCED+'%', version])
        rows = cursor.fetchall()
        if getattr(cursor, 'sqlite_reference', False):
            rows = [(kind, status, json.loads(types), json.loads(paths))
                    for kind, status, types, paths in rows]
    groups = {}
    codes = taxonomy_codes()
    for kind, status, types, paths in rows:
        source_type = 'occupation' if kind == 'occupation' else ('knowledge' if set(types)=={KNOWLEDGE} else 'know-how' if set(types)=={BASE+'skill-type/skill'} else 'unknown_or_ambiguous')
        key = (source_type, status)
        group = groups.setdefault(key, {'type': source_type, 'status': status, 'total': 0, 'with_direct_path': 0, 'with_compatible_path': 0, 'states': {}})
        group['total'] += 1
        result = direct_domains('', kind, status, types, paths, codes)
        group['with_direct_path'] += bool(result['paths'])
        group['with_compatible_path'] += any(p['in_bundled_taxonomy'] for p in result['paths'])
        state = result['state']
        group['states'][state] = group['states'].get(state, 0) + 1
    return {'version': version, 'taxonomy': 'bundled ISCED-F 2013 profile', 'groups': [groups[k] for k in sorted(groups)]}


def indirect_coverage(*, version=None):
    """Administrative coverage on the pinned reference release, not person data."""
    require_control()
    codes = taxonomy_codes()
    with catalogue_cursor() as cursor:
        _ready(cursor)
        version = select_version(cursor, version)
        cursor.execute('''SELECT count(*) FROM public.ekoh_catalog_concept c
            WHERE c.release_id=%s AND c.kind='skill' AND c.status='released'
              AND ARRAY(SELECT e.target FROM public.ekoh_catalog_edge e
                  WHERE e.concept_id=c.id AND e.predicate=%s) = ARRAY[%s]::varchar[]''', [version, TYPE, KNOW_HOW])
        total = cursor.fetchone()[0]
        rows = fetch_indirect_rows(cursor, version)
        cursor.execute('''SELECT substring(e.target from %s),count(DISTINCT c.id)
            FROM public.ekoh_catalog_concept c JOIN public.ekoh_catalog_edge e ON e.concept_id=c.id
            WHERE c.release_id=%s AND c.kind='skill' AND c.status='released'
              AND ARRAY(SELECT t.target FROM public.ekoh_catalog_edge t
                  WHERE t.concept_id=c.id AND t.predicate=%s) = ARRAY[%s]::varchar[]
              AND e.predicate=%s AND e.target LIKE %s
            GROUP BY 1 ORDER BY 1''', [len(ISCED)+1, version, TYPE, KNOWLEDGE, BROADER, ISCED+'%'])
        missing_codes = {code: count for code,count in cursor.fetchall() if code not in codes}
    return {'version': version, 'taxonomy': 'bundled ISCED-F 2013 profile',
            'unresolved_direct_knowledge_codes': missing_codes,
            **coverage_from_rows(rows, total, codes)}
