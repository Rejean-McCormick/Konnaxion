"""Opt-in read-only ESCO catalogue; the PostgreSQL World connection is untouched."""
from contextlib import contextmanager, closing
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3

from .esco_source import ARCHIVE_SHA256, MODEL_SHA256, RELEASE


def enabled():
    return bool(os.environ.get('EKOH_CATALOGUE_SQLITE'))


def _fingerprint(path):
    s = path.stat()
    return (s.st_size, s.st_mtime_ns, s.st_ino, s.st_ctime_ns)


@lru_cache(maxsize=4)
def _verify(path, pin, fingerprint):
    if not re.fullmatch('[0-9a-f]{64}', pin):
        raise ValueError('Missing or invalid ESCO SQLite SHA-256 pin')
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != pin:
            raise ValueError('ESCO SQLite digest mismatch')
    if _fingerprint(path) != fingerprint:
        raise ValueError('ESCO SQLite changed during validation')


def _file():
    path = Path(os.environ['EKOH_CATALOGUE_SQLITE']).resolve(strict=True)
    for suffix in ('-wal', '-shm', '-journal'):
        if Path(str(path) + suffix).exists():
            raise ValueError('Unexpected ESCO SQLite sidecar')
    pin = os.environ.get('EKOH_CATALOGUE_SHA256', '')
    _verify(path, pin, _fingerprint(path))
    return path


# These views expose the columns read by the existing version-bound queries.
# The only persistent storage is the sealed, public reference file.
VIEWS = """
CREATE TEMP TABLE ekoh_catalog_release (
    version TEXT PRIMARY KEY, archive_sha256 TEXT, turtle_sha256 TEXT,
    ontology_sha256 TEXT, projection_format TEXT, active INTEGER
);
CREATE TEMP VIEW ekoh_catalog_concept AS
    SELECT c.*, '1.2.1' AS release_id FROM main.concept_data c;
CREATE TEMP VIEW ekoh_catalog_edge AS
    SELECT e.concept_id, p.uri AS predicate, t.uri AS target FROM main.relation e
    JOIN main.resource p ON p.id=e.predicate_id JOIN main.resource t ON t.id=e.target_id;
CREATE TEMP VIEW ekoh_catalog_term AS
    SELECT t.*, t.normalized AS search_key FROM main.lexeme t;
CREATE TEMP VIEW ekoh_catalog_association AS
    SELECT a.*, '1.2.1' AS release_id FROM main.association a;
"""


class ReferenceCursor:
    """Adapt the handful of PostgreSQL expressions used by catalogue reads."""
    sqlite_reference = True

    def __init__(self, cursor):
        self.cursor = cursor

    def execute(self, sql, params=()):
        # Only fixed, first-party SELECT statements are passed here. Values
        # remain bound, and JSON lists implement PostgreSQL ANY without SQL list expansion.
        sql = sql.replace('public.ekoh_catalog_', 'ekoh_catalog_')
        sql = sql.replace('=ANY(%s)', ' IN (SELECT value FROM json_each(%s))')
        sql = sql.replace(' COLLATE "C"', ' COLLATE BINARY')
        sql = re.sub(r'::(?:text|varchar)(?!\[)', '', sql)
        sql = re.sub(r'ARRAY\(SELECT ([et]\.target) FROM', r'(SELECT json_group_array(\1) FROM', sql)
        sql = sql.replace('ARRAY[%s]::varchar[]', 'json_array(%s)')
        sql = sql.replace('substring(e.target from %s)', 'substr(e.target, %s)')
        sql = sql.replace('e.target ~ %s', 'e.target REGEXP %s')
        sql = sql.replace('chr(92)', 'char(92)')
        sql = sql.replace('%s', '?')
        bound = [json.dumps(value, ensure_ascii=False) if isinstance(value, list) else value
                 for value in params]
        self.cursor.execute(sql, bound)

    def fetchone(self):
        return self.cursor.fetchone()

    def fetchall(self):
        return self.cursor.fetchall()


def _connect():
    path = _file()
    db = sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True)
    try:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA case_sensitive_like=ON')
        if db.execute("SELECT 'a' LIKE 'A'").fetchone()[0]:
            raise ValueError('SQLite requires binary LIKE behavior')
        db.create_function('regexp', 2, lambda expr, value:
                           bool(re.search(expr, value)) if value is not None else False,
                           deterministic=True)
        report = json.loads(db.execute("SELECT value FROM main.metadata WHERE key='report'").fetchone()[0])
        source = report['source']
        if (source['classification_release'] != RELEASE
                or source['archive']['sha256'] != ARCHIVE_SHA256
                or source['ontology']['sha256'] != MODEL_SHA256
                or source['turtle']['sha256'] != 'b003edd850f32d61a11e4713611ed4ad2a87597b413238de647ca08f5e0eb272'
                or report['format'] != 'konnaxion.ekoh.esco-projection/1'
                or report['language_scope']['languages'] != ['de','en','es','fi','fr','it']
                or report['counts'] != {'concept':19077,'term':351346,'edge':920436,
                                        'description':105767,'association':120374}):
            raise ValueError('Unexpected sealed ESCO reference identity')
        db.executescript(VIEWS)
        db.execute('INSERT INTO ekoh_catalog_release VALUES (?,?,?,?,?,1)',
                   [RELEASE, ARCHIVE_SHA256, source['turtle']['sha256'], MODEL_SHA256, report['format']])
        db.execute('PRAGMA query_only=ON')
        return db
    except BaseException:
        db.close()
        raise


@contextmanager
def open_reference():
    from .storage import CatalogueUnavailable

    try:
        db = _connect()
    except (OSError, sqlite3.Error, KeyError, TypeError, ValueError) as exc:
        raise CatalogueUnavailable('ESCO SQLite reference unavailable or invalid') from exc
    with closing(db), closing(db.cursor()) as cursor:
        try:
            yield ReferenceCursor(cursor)
        except sqlite3.Error as exc:
            raise CatalogueUnavailable('ESCO SQLite reference query failed') from exc
