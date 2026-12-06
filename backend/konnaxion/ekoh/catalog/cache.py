"""Reusable, local-only projection cache; never accept a third-party SQLite file.

The manifest detects accidental damage, not malicious changes by a writer with
access to the work directory. Keep the work directory private to the operator.
"""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unicodedata

import rdflib

from . import projection
from .esco_source import inspect_sources

CACHE_FORMAT = 'konnaxion.ekoh.esco-projection-cache/1'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _identity(source):
    return {'format': CACHE_FORMAT, 'source': source,
            'projection_format': projection.FORMAT,
            'projection_code_sha256': digest(Path(projection.__file__)),
            'rdflib': rdflib.__version__, 'unicode': unicodedata.unidata_version}


def _read(folder, identity):
    stage = folder / 'projection.sqlite'
    if any(Path(str(stage) + suffix).exists() for suffix in ('-journal', '-wal', '-shm')):
        raise ValueError(f'ESCO cache has unexpected SQLite sidecars: {folder}')
    manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
    if (manifest['identity'] != identity or manifest['bytes'] != stage.stat().st_size
            or manifest['sha256'] != digest(stage)):
        raise ValueError(f'ESCO cache integrity mismatch: {folder}; use a new work directory or rebuild after review')
    # No writable connection or automatic repair of an existing cache.
    with closing(sqlite3.connect(stage.resolve().as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
        report = json.loads(db.execute("SELECT value FROM metadata WHERE key='report'").fetchone()[0])
    if (report != manifest['report'] or report['source'] != identity['source']
            or report['format'] != projection.FORMAT):
        raise ValueError(f'ESCO cache report mismatch: {folder}')
    return stage, report


def get_projection(source_root, work_dir, *, progress=None):
    emit = progress or projection._quiet
    emit('ESCO: verifying original sources before cache selection')
    inspection = inspect_sources(source_root)
    identity = _identity(inspection)
    key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
    root = Path(work_dir) / 'projection-cache'
    root.mkdir(parents=True, exist_ok=True)
    folder = root / key
    if not folder.exists():
        emit('ESCO: cache miss; preparing a new local projection')
        with tempfile.TemporaryDirectory(prefix='build-', dir=root) as tmp:
            # Publish an entire nonempty directory atomically. A concurrent
            # publisher may win; verify its result instead of replacing it.
            pending = Path(tmp) / 'ready'
            pending.mkdir()
            stage = pending / 'projection.sqlite'
            report = projection._prepare(source_root, stage, inspection, emit)
            manifest = {'identity': identity, 'bytes': stage.stat().st_size,
                        'sha256': digest(stage), 'report': report}
            (pending / 'manifest.json').write_text(json.dumps(manifest, sort_keys=True, indent=2), encoding='utf-8')
            try:
                pending.rename(folder)
            except OSError:
                if not folder.is_dir():
                    raise
    else:
        emit('ESCO: cache hit; RDF parsing skipped')
    emit(f'ESCO: verifying local projection cache {key}')
    result = _read(folder, identity)
    emit(f'ESCO: projection cache ready: {result[0]}')
    return result
