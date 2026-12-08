"""Version-pinned, read-only reference candidates; no admission or score writes."""
from copy import deepcopy
from functools import lru_cache
import gzip
import hashlib
import json
from pathlib import Path

from django.db import connection

from .domains import BASE, taxonomy_codes
from .esco_source import ATTRIBUTION, ARCHIVE_SHA256, MODEL_SHA256, RELEASE
from .indirect import FORWARD, INVERSE, ASSOCIATIONS
from .semantic_enrichment import POLICY, PREDICATES, build, load_proposals, short
from .storage import CatalogueUnavailable, _ready, require_control, select_version

SOURCE_IDENTITY = {
    'version': RELEASE, 'archive_sha256': ARCHIVE_SHA256,
    'turtle_sha256': 'b003edd850f32d61a11e4713611ed4ad2a87597b413238de647ca08f5e0eb272',
    'ontology_sha256': MODEL_SHA256,
    'projection_format': 'konnaxion.ekoh.esco-projection/1',
}
DATA_SHA256 = 'dee91dc2c46a0323849a885247e307ff47094a9047fa60e3597f03950bea086e'


def canonical_bytes(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',', ':'))+'\n').encode('utf-8')


@lru_cache(maxsize=1)
def _data():
    try:
        path = Path(__file__).with_name('enrichment_1_2_1.json.gz')
        with gzip.open(path, 'rb') as f:
            raw = f.read(32*1024*1024+1)
        if len(raw)>32*1024*1024 or hashlib.sha256(raw).hexdigest()!=DATA_SHA256:
            raise ValueError('Reference enrichment digest mismatch')
        data=json.loads(raw)
        if data['source_identity']!=SOURCE_IDENTITY or data['policy']!=POLICY or data['score_eligible'] is not False:
            raise ValueError('Reference enrichment identity mismatch')
        return data
    except (OSError, EOFError, ValueError, KeyError) as exc:
        raise CatalogueUnavailable('ESCO enrichment reference is unavailable or invalid') from exc


def _identity(cursor, version):
    cursor.execute('''SELECT version,archive_sha256,turtle_sha256,ontology_sha256,projection_format
        FROM public.ekoh_catalog_release WHERE version=%s''',[version])
    row=cursor.fetchone()
    return dict(zip(SOURCE_IDENTITY,row)) if row else None


def _check_identity(cursor, version):
    if _identity(cursor,version)!=SOURCE_IDENTITY:
        raise CatalogueUnavailable('No enrichment qualified for this ESCO source identity')
    data=_data()
    if set(data['bundled_taxonomy_codes'])!=taxonomy_codes():
        raise CatalogueUnavailable('Enrichment must be rebuilt after a taxonomy change')
    return data


def build_from_catalogue(cursor, version, *, bundled, proposals, etf_rows=None):
    """Administrative batch; exact SQL projection, never executed per HTTP request."""
    cursor.execute('''SELECT uri,kind,status FROM public.ekoh_catalog_concept
        WHERE release_id=%s AND uri LIKE %s''',[version,BASE+'%'])
    concepts={short(u):(kind,status) for u,kind,status in cursor.fetchall()}
    cursor.execute('''SELECT c.uri,e.predicate,e.target FROM public.ekoh_catalog_concept c
        JOIN public.ekoh_catalog_edge e ON e.concept_id=c.id
        WHERE c.release_id=%s AND c.uri LIKE %s AND e.target LIKE %s AND e.predicate=ANY(%s)''',
        [version,BASE+'%',BASE+'%',list(PREDICATES)])
    edges=[(short(u),p,short(t)) for u,p,t in cursor.fetchall()]
    cursor.execute('''SELECT uri,source,target,kind FROM public.ekoh_catalog_association
        WHERE release_id=%s AND kind=ANY(%s)''',[version,list(ASSOCIATIONS)])
    associations=[(short(a),short(s),short(t),p) for a,s,t,p in cursor.fetchall()]
    return build(concepts,edges,associations,bundled=bundled,proposals=proposals,etf_rows=etf_rows)


def qualify_enrichment(*, version=None):
    """Recompute from the installed graph and compare every canonical result."""
    require_control()
    with connection.cursor() as cursor:
        _ready(cursor); version=select_version(cursor,version)
        _check_identity(cursor,version)
        actual=build_from_catalogue(cursor,version,bundled=taxonomy_codes(),proposals=load_proposals())
        actual['source_identity']=_identity(cursor,version)
    digest=hashlib.sha256(canonical_bytes(actual)).hexdigest()
    if digest!=DATA_SHA256:
        raise ValueError(f'SQL enrichment differs from source-derived reference: {digest}; no silent replacement')
    return {'version':version,'policy':POLICY,'data_sha256':digest,
            'sql_reproduction':'identical',**actual['coverage']}


def _occupation_link(cursor, version, skill, occupation):
    cursor.execute('''SELECT EXISTS (
        SELECT 1 FROM public.ekoh_catalog_concept c JOIN public.ekoh_catalog_edge e ON e.concept_id=c.id
         WHERE c.release_id=%s AND ((c.uri=%s AND e.target=%s AND e.predicate=ANY(%s))
          OR (c.uri=%s AND e.target=%s AND e.predicate=ANY(%s)))
        UNION ALL SELECT 1 FROM public.ekoh_catalog_association a WHERE a.release_id=%s
          AND a.source=%s AND a.target=%s AND a.kind=ANY(%s)
    )''',[version,occupation,skill,list(FORWARD),skill,occupation,list(INVERSE),
         version,occupation,skill,list(ASSOCIATIONS)])
    return cursor.fetchone()[0]


def resolve_enriched(*, uri, version=None, occupation_uri=None):
    from .navigation import _concept
    require_control()
    with connection.cursor() as cursor:
        _ready(cursor); version=select_version(cursor,version)
        _,kind,status=_concept(cursor,version,uri)
        if kind not in ('skill','occupation'):
            raise ValueError('Enrichment requires an ESCO skill or occupation URI')
        if occupation_uri and kind!='skill':
            raise ValueError('Explicit occupation context requires a skill URI')
        data=_check_identity(cursor,version)
        if status!='released':
            return {'version':version,'uri':uri,'status':status,'state':'historical_or_unreleased',
                    'candidate_codes':[],'score_eligible':False}
        table=data['skills'] if kind=='skill' else data['occupations']
        if short(uri) not in table:
            raise CatalogueUnavailable('Released concept absent from the pinned enrichment')
        result=deepcopy(table[short(uri)])
        if occupation_uri:
            _,okind,ostatus=_concept(cursor,version,occupation_uri)
            if okind!='occupation' or ostatus!='released':
                raise ValueError('Explicit context must be a released ESCO occupation')
            profile=data['occupations'].get(short(occupation_uri))
            if profile is None:
                raise CatalogueUnavailable('Released occupation absent from the pinned enrichment')
            # Even a valid explicit occupational link supplies context, not
            # credit. An unlisted actual role/task pair is not deemed invalid.
            linked=_occupation_link(cursor,version,uri,occupation_uri)
            result['selected_occupation_context']={'occupation_uri':occupation_uri,
                'esco_linked':linked, 'profile':deepcopy(profile), 'score_eligible':False}
    return {'version':version,'uri':uri,'kind':kind,'status':status,'attribution':ATTRIBUTION,
            'policy':POLICY,'data_sha256':DATA_SHA256,'uri_base':BASE,
            'interpretation':'Reference candidates and context, not demonstrated expertise.',
            **result,'score_eligible':False}
