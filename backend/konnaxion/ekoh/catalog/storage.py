"""Explicitly qualified PostgreSQL catalogue storage, independent of World scope.

This service writes reference data only. All tables are in the canonical public
control schema. Never change search_path or read a person table here.
"""
from __future__ import annotations

from contextlib import contextmanager
import hashlib
import json
import sqlite3
from pathlib import Path

from django.conf import settings
from django.db import connection, transaction

from .esco_source import ATTRIBUTION, RELEASE
from .projection import FORMAT, normalize
from . import sqlite_reader


class CatalogueUnavailable(RuntimeError):
    pass


class UnknownCatalogueVersion(ValueError):
    pass


def require_control():
    if connection.vendor != 'postgresql' or getattr(settings, 'KONNAXION_CONTROL_SCHEMA', 'public') != 'public':
        raise CatalogueUnavailable('ESCO requires the canonical public PostgreSQL control schema')


# Table names/columns are developer-owned constants, never request inputs.
TABLES = {
    'concept': 'public.ekoh_catalog_concept',
    'term': 'public.ekoh_catalog_term',
    'edge': 'public.ekoh_catalog_edge',
    'description': 'public.ekoh_catalog_description',
    'association': 'public.ekoh_catalog_association',
}


@contextmanager
def catalogue_cursor():
    if sqlite_reader.enabled():
        with sqlite_reader.open_reference() as cursor:
            yield cursor
    else:
        with connection.cursor() as cursor:
            yield cursor


def _ready(cursor):
    if getattr(cursor, 'sqlite_reference', False):
        return
    for table in ('public.ekoh_catalog_release', *TABLES.values()):
        cursor.execute('SELECT to_regclass(%s)', [table])
        if cursor.fetchone()[0] is None:
            raise CatalogueUnavailable('ESCO catalogue migration not applied')


def _copy(cursor, table, columns, rows):
    with cursor.copy(f'COPY {TABLES[table]} ({columns}) FROM STDIN') as stream:
        for row in rows:
            stream.write_row(row)


def _counts(cursor, version):
    result = {}
    for table in ('concept', 'association'):
        cursor.execute(f'SELECT count(*) FROM {TABLES[table]} WHERE release_id = %s', [version])
        result[table] = cursor.fetchone()[0]
    for table in ('term', 'edge', 'description'):
        cursor.execute(f'SELECT count(*) FROM {TABLES[table]} t JOIN {TABLES["concept"]} c ON c.id=t.concept_id WHERE c.release_id=%s', [version])
        result[table] = cursor.fetchone()[0]
    return result


def install_projection(stage: Path, report: dict, *, activate=False, progress=None):
    """Internal administrative entry point; stage must be locally built or verified by the cache service.

    Lock the release registry; COPY and optional activation commit together.
    A failed copy/count check leaves all previously committed versions intact.
    """
    if sqlite_reader.enabled():
        raise ValueError('Disable SQLite catalogue mode before PostgreSQL import')
    emit = progress or (lambda message: None)
    emit("ESCO: PostgreSQL import / release lock")
    require_control()
    from konnaxion.ekoh.db import _active_world_runtime
    if _active_world_runtime() is not None:
        raise RuntimeError('ESCO import must run outside a World runtime')
    source = report['source']
    version = source['classification_release']
    if version != RELEASE or report['format'] != FORMAT or not report['qualification']['selected_rdf_records_parsed']:
        raise ValueError('Unsupported catalogue projection')
    identity = (source['archive']['sha256'], source['turtle']['sha256'], source['ontology']['sha256'], report['format'])
    # SQLite is temporary local data, not an externally supplied import contract.
    db = sqlite3.connect(Path(stage).resolve().as_uri() + '?mode=ro', uri=True)
    stage_cursor = db.cursor()
    try:
        staged_report = json.loads(stage_cursor.execute("SELECT value FROM metadata WHERE key='report'").fetchone()[0])
        if staged_report != report:
            raise ValueError('Staging report mismatch')
        with transaction.atomic(), connection.cursor() as cursor:
            _ready(cursor)
            cursor.execute('LOCK TABLE public.ekoh_catalog_release IN SHARE ROW EXCLUSIVE MODE')
            cursor.execute('SELECT archive_sha256,turtle_sha256,ontology_sha256,projection_format,report FROM public.ekoh_catalog_release WHERE version=%s', [version])
            previous = cursor.fetchone()
            if previous:
                old_report = previous[4] if isinstance(previous[4], dict) else json.loads(previous[4])
                if tuple(previous[:4]) != identity or old_report != report:
                    raise ValueError('ESCO version conflict; explicit revision procedure required')
                state = 'replayed'
            else:
                cursor.execute('INSERT INTO public.ekoh_catalog_release (version,archive_sha256,turtle_sha256,ontology_sha256,projection_format,report,active) VALUES (%s,%s,%s,%s,%s,%s::jsonb,false)', [version, *identity, json.dumps(report)])
                emit('ESCO: PostgreSQL COPY concept')
                _copy(cursor, 'concept', 'release_id,uri,kind,status', ((version, *row) for row in stage_cursor.execute('SELECT uri,kind,status FROM concept ORDER BY uri')))
                cursor.execute('SELECT uri,id FROM public.ekoh_catalog_concept WHERE release_id=%s', [version])
                ids = dict(cursor.fetchall())
                emit('ESCO: PostgreSQL COPY term')
                _copy(cursor, 'term', 'concept_id,locale,kind,value,normalized,search_key,value_sha256', ((ids[uri], locale, kind, value, norm, norm[:256], hashlib.sha256(value.encode('utf-8')).hexdigest()) for uri, locale, kind, value, norm in stage_cursor.execute('SELECT uri,locale,kind,value,normalized FROM term')))
                emit('ESCO: PostgreSQL COPY edge')
                _copy(cursor, 'edge', 'concept_id,predicate,target', ((ids[uri], pred, target) for uri, pred, target in stage_cursor.execute('SELECT uri,predicate,target FROM edge')))
                emit('ESCO: PostgreSQL COPY description')
                _copy(cursor, 'description', 'concept_id,source_node,locale,value,datatype', ((ids[uri], *row) for uri, *row in stage_cursor.execute('SELECT uri,source_node,locale,value,datatype FROM description')))
                emit('ESCO: PostgreSQL COPY association')
                _copy(cursor, 'association', 'release_id,uri,source,target,kind', ((version, *row) for row in stage_cursor.execute('SELECT uri,source,target,kind FROM association')))
                state = 'imported'
            emit('ESCO: verifying PostgreSQL counts and activation')
            counts = _counts(cursor, version)
            if counts != report['counts']:
                raise ValueError('ESCO stored row counts differ from the projection')
            if activate:
                cursor.execute('UPDATE public.ekoh_catalog_release SET active=false WHERE active AND version<>%s', [version])
                cursor.execute('UPDATE public.ekoh_catalog_release SET active=true WHERE version=%s', [version])
            cursor.execute('SELECT active FROM public.ekoh_catalog_release WHERE version=%s', [version])
            return {'version': version, 'state': state, 'active': cursor.fetchone()[0], 'counts': counts, 'attribution': ATTRIBUTION}
    finally:
        # A retained COPY generator can keep an implicit SQLite cursor alive.
        # Finalize the statement explicitly before closing the connection.
        try:
            stage_cursor.close()
        finally:
            db.close()


def _locale(value):
    value = value.strip().replace('_', '-').lower()
    if not value or len(value) > 35 or any(not (c.isascii() and (c.isalnum() or c == '-')) for c in value):
        raise ValueError('Invalid locale')
    # ESCO source language tags are retained verbatim; match the language profile.
    return value.split('-')[0]


def select_version(cursor, version):
    """Resolve one immutable release for an entire read operation."""
    if version:
        cursor.execute('SELECT version FROM public.ekoh_catalog_release WHERE version=%s', [version])
    else:
        cursor.execute('SELECT version FROM public.ekoh_catalog_release WHERE active')
    selected = cursor.fetchone()
    if not selected:
        if version:
            raise UnknownCatalogueVersion('Unknown ESCO catalogue version')
        raise CatalogueUnavailable('No active ESCO catalogue')
    return selected[0]


def search_catalogue(*, query, locale='fr', version=None, limit=25, offset=0, kind='skill'):
    """Public vocabulary only; exact URI, preferred exact, alternative exact, prefix.

    Use an explicit returned version for subsequent pages; no cross-World lookup.
    Language fallback applies to display, not to lexical matching.
    """
    require_control()
    locale = _locale(locale)
    query = query.strip()
    if not query or len(query) > 512 or not 1 <= limit <= 100 or not 0 <= offset <= 100000:
        raise ValueError('Invalid query or pagination')
    if offset and not version:
        raise ValueError('Explicit version required for subsequent pages')
    if kind not in ('skill', 'know-how', 'knowledge', 'occupation'):
        raise ValueError('Unknown catalogue kind')
    # Legacy skill search includes both knowledge and know-how. Refined filters
    # require an unambiguous source skillType; no inference from labels.
    kind_sql = 'c.kind=%s'
    kind_params = ['occupation' if kind == 'occupation' else 'skill']
    if kind in ('knowledge', 'know-how'):
        kind_sql += """ AND EXISTS (SELECT 1 FROM public.ekoh_catalog_edge e
            WHERE e.concept_id=c.id AND e.predicate=%s AND e.target=%s)
            AND NOT EXISTS (SELECT 1 FROM public.ekoh_catalog_edge e
            WHERE e.concept_id=c.id AND e.predicate=%s AND e.target<>%s)"""
        predicate = 'http://data.europa.eu/esco/model#skillType'
        target = 'http://data.europa.eu/esco/skill-type/' + ('knowledge' if kind == 'knowledge' else 'skill')
        kind_params += [predicate, target, predicate, target]
    uri_query = query.startswith(('http://', 'https://'))
    norm = normalize(query)
    if not uri_query and (not norm or len(norm) > 128):
        raise ValueError('Invalid normalized search length (1–128)')
    # Escape LIKE wildcards. Backslash is the explicit escape character.
    prefix = norm.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
    with catalogue_cursor() as cursor:
        _ready(cursor)
        version = select_version(cursor, version)
        if uri_query:
            matches = f'SELECT c.id, 0 AS rank FROM public.ekoh_catalog_concept c WHERE c.release_id=%s AND {kind_sql} AND c.uri=%s'
            params = [version, *kind_params, query]
        else:
            matches = f'''SELECT c.id, min(CASE WHEN t.normalized=%s AND t.kind='preferred' THEN 1 WHEN t.normalized=%s AND t.kind='alternative' THEN 2 ELSE 3 END) AS rank
                FROM public.ekoh_catalog_concept c JOIN public.ekoh_catalog_term t ON t.concept_id=c.id
                WHERE c.release_id=%s AND {kind_sql} AND c.status='released' AND t.locale=%s AND t.kind IN ('preferred','alternative') AND t.search_key LIKE %s ESCAPE chr(92)
                GROUP BY c.id'''
            params = [norm, norm, version, *kind_params, locale, prefix]
        # Immutable versions ensure stable ordering and pagination without leaking person data.
        if getattr(cursor, 'sqlite_reference', False):
            cursor.execute(f'''WITH matches AS ({matches})
                SELECT c.uri,c.status,m.rank,
                    (SELECT json_array(t.value,t.locale) FROM public.ekoh_catalog_term t
                     WHERE t.concept_id=c.id AND t.kind='preferred' AND t.value<>''
                     ORDER BY CASE WHEN t.locale=%s THEN 0 WHEN t.locale='en' THEN 1 ELSE 2 END,
                         t.locale COLLATE "C",t.value COLLATE "C" LIMIT 1)
                FROM matches m JOIN public.ekoh_catalog_concept c ON c.id=m.id
                ORDER BY m.rank,c.uri COLLATE "C" LIMIT %s OFFSET %s''',
                [*params, locale, limit+1, offset])
            rows = [(uri, status, rank, *(json.loads(label) if label else (None, None)))
                    for uri, status, rank, label in cursor.fetchall()]
        else:
            cursor.execute(f'''WITH matches AS ({matches})
                SELECT c.uri,c.status,m.rank,label.value,label.locale
                FROM matches m JOIN public.ekoh_catalog_concept c ON c.id=m.id
                LEFT JOIN LATERAL (SELECT t.value,t.locale FROM public.ekoh_catalog_term t
                    WHERE t.concept_id=c.id AND t.kind='preferred' AND t.value<>''
                    ORDER BY CASE WHEN t.locale=%s THEN 0 WHEN t.locale='en' THEN 1 ELSE 2 END,
                        t.locale COLLATE "C",t.value COLLATE "C" LIMIT 1) label ON true
                ORDER BY m.rank,c.uri COLLATE "C" LIMIT %s OFFSET %s''', [*params, locale, limit+1, offset])
            rows = cursor.fetchall()
    names = ('uri_exact', 'preferred_exact', 'alternative_exact', 'prefix')
    return {'version': version, 'locale': locale, 'attribution': ATTRIBUTION, 'results': [{'uri': uri, 'status': status, 'match': names[rank], 'label': label, 'label_locale': lang} for uri, status, rank, label, lang in rows[:limit]], 'next_offset': offset+limit if len(rows)>limit else None}
