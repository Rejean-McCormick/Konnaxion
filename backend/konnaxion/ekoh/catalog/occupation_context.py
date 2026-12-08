"""Read-only institutional ETF context over the same-release ESCO catalogue."""
from collections import Counter, defaultdict
from django.db import connection

from .domains import BROADER, ISCED, TYPE, KNOWLEDGE, taxonomy_codes
from .esco_source import ATTRIBUTION
from .etf import ISCO, TRANSITIVE, load_rows, occupation_result, reference
from .indirect import FORWARD, INVERSE, ASSOCIATIONS, fetch_indirect_rows, indirect_domains
from .storage import _ready, require_control, select_version


def _occupation_rows(cursor, version, uri=None):
    cursor.execute('''SELECT o.uri,o.status,e.predicate,e.target,(i.id IS NOT NULL)
        FROM public.ekoh_catalog_concept o
        LEFT JOIN public.ekoh_catalog_edge e ON e.concept_id=o.id AND e.predicate=ANY(%s) AND e.target ~ %s
        LEFT JOIN public.ekoh_catalog_concept i ON i.release_id=o.release_id AND i.uri=e.target AND i.kind='isco_category'
        WHERE o.release_id=%s AND o.kind='occupation' ''' + ('AND o.uri=%s' if uri is not None else ''),
        [[BROADER, TRANSITIVE], '^'+ISCO.replace('.', r'\.')+'[0-9]{4}$', version] + ([uri] if uri is not None else []))
    grouped = {}
    for source,status,predicate,target,present in cursor.fetchall():
        item = grouped.setdefault(source, (status, []))
        if target is not None:
            item[1].append((predicate,target,present))
    return grouped


def occupation_context(*, uri, version=None):
    from .navigation import _concept
    require_control()
    with connection.cursor() as cursor:
        _ready(cursor)
        version = select_version(cursor, version)
        _,kind,status = _concept(cursor,version,uri)
        if kind!='occupation':
            raise ValueError('ETF occupation mode requires an ESCO occupation URI')
        grouped = _occupation_rows(cursor,version,uri)
    result = occupation_result(uri,status,grouped[uri][1],rows=load_rows(),codes=taxonomy_codes())
    return {'version':version,'uri':uri,'status':status,'attribution':ATTRIBUTION,
            'etf_reference':reference(), **result}


def etf_coverage(*, version=None):
    """Count contextual reach separately from existing direct/indirect mappings."""
    require_control()
    rows = load_rows(); codes = taxonomy_codes()
    with connection.cursor() as cursor:
        _ready(cursor)
        version = select_version(cursor,version)
        grouped = _occupation_rows(cursor,version)
        results = {uri:occupation_result(uri,status,edges,rows=rows,codes=codes)
                   for uri,(status,edges) in grouped.items() if status=='released'}
        candidate_occupations = sorted(uri for uri,r in results.items() if r['state']=='context_candidate')
        cursor.execute('''WITH occupations AS MATERIALIZED (
            SELECT id,uri FROM public.ekoh_catalog_concept WHERE release_id=%s AND kind='occupation' AND status='released' AND uri=ANY(%s)
        ), skills AS MATERIALIZED (
            SELECT id,uri FROM public.ekoh_catalog_concept WHERE release_id=%s AND kind='skill' AND status='released'
        ), links AS (
            SELECT s.uri FROM occupations o JOIN public.ekoh_catalog_edge e ON e.concept_id=o.id
              JOIN skills s ON s.uri=e.target WHERE e.predicate=ANY(%s)
            UNION
            SELECT s.uri FROM skills s JOIN public.ekoh_catalog_edge e ON e.concept_id=s.id
              JOIN occupations o ON o.uri=e.target WHERE e.predicate=ANY(%s)
            UNION
            SELECT s.uri FROM public.ekoh_catalog_association a JOIN occupations o ON o.uri=a.source
              JOIN skills s ON s.uri=a.target WHERE a.release_id=%s AND a.kind=ANY(%s)
        ) SELECT s.uri,(l.uri IS NOT NULL) FROM skills s LEFT JOIN links l ON l.uri=s.uri''',
        [version,candidate_occupations,version,list(FORWARD),list(INVERSE),version,list(ASSOCIATIONS)])
        skill_rows = cursor.fetchall()
        all_skills = {uri for uri,_ in skill_rows}
        contextual = {uri for uri,linked in skill_rows if linked}
        cursor.execute('''SELECT DISTINCT c.uri,e.target FROM public.ekoh_catalog_concept c
            JOIN public.ekoh_catalog_edge e ON e.concept_id=c.id
            WHERE c.release_id=%s AND c.kind='skill' AND c.status='released'
              AND ARRAY(SELECT t.target FROM public.ekoh_catalog_edge t
                  WHERE t.concept_id=c.id AND t.predicate=%s)=ARRAY[%s]::varchar[]
              AND e.predicate=%s AND e.target LIKE %s''', [version,TYPE,KNOWLEDGE,BROADER,ISCED+'%'])
        direct = {uri for uri,target in cursor.fetchall() if target.removeprefix(ISCED) in codes}
        indirect_rows = fetch_indirect_rows(cursor,version)
    by_skill = defaultdict(list)
    for row in indirect_rows:
        by_skill[row[0]].append(row)
    indirect = {uri for uri,subset in by_skill.items() if indirect_domains(uri,subset,codes)['candidate_codes']}
    existing = direct | indirect
    return {'version':version,'etf_reference':reference(),'released_occupations':len(results),
            'occupation_states':dict(sorted(Counter(r['state'] for r in results.values()).items())),
            'occupations_with_context':len(candidate_occupations),
            'released_skills':len(all_skills),'skills_linked_to_context_occupation':len(contextual),
            'skills_with_existing_gc1_path':len(existing),
            'skills_with_context_only':len(contextual-existing),
            'skills_with_existing_path_and_context':len(contextual & existing),
            'skills_without_existing_path_or_etf_context':len(all_skills - existing - contextual),
            'interpretation':'Contextual reach only; not a skill-to-domain mapping or score. Overlaps GC1a/GC1b.',
            'score_eligible':False}
