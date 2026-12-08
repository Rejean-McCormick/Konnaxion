"""Bounded ESCO prerequisite links. Classification candidates, never expertise."""
from collections import defaultdict

from .domains import BASE, BROADER, ISCED, KNOWLEDGE, TYPE, direct_domains

KNOW_HOW = BASE + 'skill-type/skill'
MODEL = BASE + 'model#'
RELATION = BASE + 'relationship-type/'
FORWARD = {MODEL + 'relatedEssentialSkill': 'essential', MODEL + 'relatedOptionalSkill': 'optional'}
INVERSE = {MODEL + 'isEssentialSkillFor': 'essential', MODEL + 'isOptionalSkillFor': 'optional'}
ASSOCIATIONS = {RELATION + 'essential-skill': 'essential', RELATION + 'optional-skill': 'optional'}
POLICY = 'esco-knowledge-prerequisite/1'


def indirect_domains(uri, rows, codes):
    """Group SQL-qualified links; keep original RDF direction and association identity.

    Rows are from same-release active, unambiguously typed know-how/knowledge
    endpoints. They are not evidence supplied by a person. Missing direct
    knowledge paths are retained. No transitive traversal or occupation joins.
    """
    links = defaultdict(set)
    targets = defaultdict(set)
    for source, knowledge, predicate, representation, association_uri, target in rows:
        if source != uri:
            raise ValueError('Unexpected source in indirect domain rows')
        if representation == 'forward':
            relation = FORWARD[predicate]
            provenance = (source, predicate, knowledge, '')
        elif representation == 'inverse':
            relation = INVERSE[predicate]
            provenance = (knowledge, predicate, source, '')
        elif representation == 'association' and association_uri:
            relation = ASSOCIATIONS[predicate]
            provenance = (source, predicate, knowledge, association_uri)
        else:
            raise ValueError('Unexpected indirect relation representation')
        links[(knowledge, relation)].add(provenance)
        if target is not None:
            targets[knowledge].add(target)
    paths = []
    for (knowledge, relation), provenance in sorted(links.items()):
        direct = direct_domains(knowledge, 'skill', 'released', [KNOWLEDGE], targets[knowledge], codes)
        paths.append({'knowledge_uri': knowledge, 'relation': relation,
                      'links': [{'source': s, 'predicate': p, 'target': t,
                                 'association_uri': a or None} for s,p,t,a in sorted(provenance)],
                      'domain_state': direct['state'], 'domain_paths': direct['paths']})
    candidates = sorted({p['code'] for path in paths for p in path['domain_paths'] if p['in_bundled_taxonomy']})
    unresolved = sorted({p['code'] for path in paths for p in path['domain_paths'] if not p['in_bundled_taxonomy']})
    missing = sorted({path['knowledge_uri'] for path in paths if not path['domain_paths']})
    state = ('no_indirect_path' if not paths else 'unresolved_indirect_path' if not candidates else
             'multiple_indirect_domains' if len(candidates) > 1 else 'indirect_candidate')
    return {'policy': POLICY, 'state': state, 'candidate_codes': candidates,
            'unresolved_codes': unresolved, 'knowledge_without_direct_path': missing,
            'paths': paths, 'score_eligible': False}


def assemble_bulk_rows(edges, associations):
    """Same-release active skill edges, joined by URI without a SQL cross product.

    Only exact single-type endpoints qualify. Retain original forms and the
    LEFT JOIN semantics for knowledge without an ISCED-F edge.
    """
    types = defaultdict(set)
    targets = defaultdict(set)
    links = []
    for source, predicate, target in edges:
        if predicate == TYPE:
            types[source].add(target)
        elif predicate == BROADER and target.startswith(ISCED):
            targets[source].add(target)
        elif predicate in FORWARD:
            links.append((source, target, predicate, 'forward', None))
        elif predicate in INVERSE:
            links.append((target, source, predicate, 'inverse', None))
    sources = {u for u, t in types.items() if t == {KNOW_HOW}}
    knowledge = {u for u, t in types.items() if t == {KNOWLEDGE}}
    for uri, source, target, kind in associations:
        if kind in ASSOCIATIONS:
            links.append((source, target, kind, 'association', uri))
    return [(*link, domain) for link in links
            if link[0] in sources and link[1] in knowledge
            for domain in (sorted(targets[link[1]]) or [None])]


def _fetch_bulk_rows(cursor, version):
    # Two simple release-bound reads. No multi-CTE join across the edge table
    # and no correlated type subquery for every combination of endpoints.
    cursor.execute('''SELECT c.uri,e.predicate,e.target
        FROM public.ekoh_catalog_concept c
        JOIN public.ekoh_catalog_edge e ON e.concept_id=c.id
        WHERE c.release_id=%s AND c.kind='skill' AND c.status='released'
          AND (e.predicate=ANY(%s) OR (e.predicate=%s AND e.target LIKE %s))''',
        [version, [TYPE, *FORWARD, *INVERSE], BROADER, ISCED+'%'])
    edges = cursor.fetchall()
    cursor.execute('''SELECT uri,source,target,kind FROM public.ekoh_catalog_association
        WHERE release_id=%s AND kind=ANY(%s)''', [version, list(ASSOCIATIONS)])
    return assemble_bulk_rows(edges, cursor.fetchall())


def fetch_indirect_rows(cursor, version, uri=None):
    """Indexed lookup for one concept; two set-oriented reads for full coverage.

    A relation object's kind is explicit; forward/inverse/association forms
    are retained as provenance, not independent semantic links.
    """
    if uri is None:
        return _fetch_bulk_rows(cursor, version)
    source_filter = ' AND c.uri=%s'
    cursor.execute('''WITH sources AS MATERIALIZED (
        SELECT c.id,c.uri FROM public.ekoh_catalog_concept c
        WHERE c.release_id=%s AND c.kind='skill' AND c.status='released'
          AND ARRAY(SELECT e.target FROM public.ekoh_catalog_edge e
                    WHERE e.concept_id=c.id AND e.predicate=%s) = ARRAY[%s]::varchar[]
    ''' + source_filter + '''
    ), knowledge AS MATERIALIZED (
        SELECT c.id,c.uri FROM public.ekoh_catalog_concept c
        WHERE c.release_id=%s AND c.kind='skill' AND c.status='released'
          AND ARRAY(SELECT e.target FROM public.ekoh_catalog_edge e
                    WHERE e.concept_id=c.id AND e.predicate=%s) = ARRAY[%s]::varchar[]
    ), links AS (
        SELECT s.uri AS source,k.uri AS knowledge,k.id AS kid,e.predicate,
               'forward'::text AS representation,NULL::varchar AS association_uri
        FROM sources s JOIN public.ekoh_catalog_edge e ON e.concept_id=s.id
        JOIN knowledge k ON k.uri=e.target WHERE e.predicate=ANY(%s)
        UNION ALL
        SELECT s.uri,k.uri,k.id,e.predicate,'inverse',NULL::varchar
        FROM knowledge k JOIN public.ekoh_catalog_edge e ON e.concept_id=k.id
        JOIN sources s ON s.uri=e.target WHERE e.predicate=ANY(%s)
        UNION ALL
        SELECT s.uri,k.uri,k.id,a.kind,'association',a.uri
        FROM public.ekoh_catalog_association a JOIN sources s ON s.uri=a.source
        JOIN knowledge k ON k.uri=a.target WHERE a.release_id=%s AND a.kind=ANY(%s)
    ) SELECT l.source,l.knowledge,l.predicate,l.representation,l.association_uri,d.target
    FROM links l LEFT JOIN public.ekoh_catalog_edge d
      ON d.concept_id=l.kid AND d.predicate=%s AND d.target LIKE %s''',
        [version, TYPE, KNOW_HOW, *([uri] if uri is not None else []),
         version, TYPE, KNOWLEDGE, list(FORWARD), list(INVERSE), version,
         list(ASSOCIATIONS), BROADER, ISCED+'%'])
    return cursor.fetchall()


def coverage_from_rows(rows, total, codes):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row[0]].append(row)
    states = defaultdict(int)
    relation_counts = defaultdict(int)
    compatible = unresolved = without_direct = 0
    for uri, subset in grouped.items():
        result = indirect_domains(uri, subset, codes)
        states[result['state']] += 1
        compatible += bool(result['candidate_codes'])
        unresolved += bool(result['unresolved_codes'])
        without_direct += bool(result['knowledge_without_direct_path'])
        for path in result['paths']:
            relation_counts[path['relation']] += 1
    states['no_indirect_path'] = total - len(grouped)
    return {'policy': POLICY, 'released_know_how': total, 'with_knowledge_link': len(grouped),
            'with_compatible_path': compatible, 'with_unresolved_code': unresolved,
            'with_knowledge_without_direct_path': without_direct,
            'semantic_links_by_relation': dict(sorted(relation_counts.items())),
            'states': dict(sorted(states.items())), 'score_eligible': False}
