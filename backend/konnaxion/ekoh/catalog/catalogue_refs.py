"""Bounded public-catalogue lookup for GA/GB consumer references."""
from collections import defaultdict

from django.db import connection

from .domains import TYPE
from .storage import _ready, require_control, select_version


def lookup_reference_types(version, uris):
    """One indexed, explicit-schema SQL read; no fallback to current release."""
    if not isinstance(version, str) or not version or len(uris) > 4096:
        raise ValueError('Explicit release and bounded URI list required')
    require_control()
    with connection.cursor() as cursor:
        _ready(cursor)
        version = select_version(cursor, version)
        if not uris:
            return {}
        cursor.execute('''SELECT c.uri,c.kind,c.status,e.target
            FROM public.ekoh_catalog_concept c
            LEFT JOIN public.ekoh_catalog_edge e ON e.concept_id=c.id AND e.predicate=%s
            WHERE c.release_id=%s AND c.uri=ANY(%s)''', [TYPE, version, list(uris)])
        rows = cursor.fetchall()
    found, types = {}, defaultdict(set)
    for uri, kind, status, target in rows:
        found[uri] = (kind, status)
        if target is not None:
            types[uri].add(target)
    return {uri: (kind, status, frozenset(types[uri])) for uri, (kind, status) in found.items()}
