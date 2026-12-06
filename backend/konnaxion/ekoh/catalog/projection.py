"""Bounded projection of the byte-pinned ESCO Turtle distribution.

Framing uses the export's blank-line-separated URI records; RDFLib parses
complete Turtle chunks. This is not a general-purpose Turtle splitter.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import time
import tempfile
import unicodedata
import zipfile

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

from .esco_source import ARCHIVE_NAME, MEMBER, RELEASE, inspect_sources

BASE = 'http://data.europa.eu/esco/'
ESCO = Namespace(BASE + 'model#')
STATUS = URIRef('http://purl.org/iso25964/skos-thes#status')
XL = 'http://www.w3.org/2008/05/skos-xl#'
KINDS = {'skill', 'occupation', 'isco', 'isced-f', 'concept-scheme', 'skill-type', 'skill-reuse-level', 'relationship-type', 'structure', 'regulated-professions'}
SELECTED = KINDS | {'node-literal', 'relation'}
FORMAT = 'konnaxion.ekoh.esco-projection/1'
TERM_TYPES = {SKOS.prefLabel: 'preferred', SKOS.altLabel: 'alternative', SKOS.hiddenLabel: 'hidden'}
MAX_RECORD = 8 * 1024 * 1024
CHUNK = 512 * 1024
SCHEMA = '''
CREATE TABLE concept(uri TEXT PRIMARY KEY, kind TEXT NOT NULL, status TEXT NOT NULL);
CREATE TABLE term(uri TEXT NOT NULL, locale TEXT NOT NULL, kind TEXT NOT NULL, value TEXT NOT NULL, normalized TEXT NOT NULL, PRIMARY KEY(uri,locale,kind,value));
CREATE TABLE edge(uri TEXT NOT NULL, predicate TEXT NOT NULL, target TEXT NOT NULL, PRIMARY KEY(uri,predicate,target));
CREATE TABLE node(uri TEXT PRIMARY KEY, locale TEXT NOT NULL, value TEXT NOT NULL, datatype TEXT NOT NULL);
CREATE TABLE association(uri TEXT PRIMARY KEY, source TEXT NOT NULL, target TEXT NOT NULL, kind TEXT NOT NULL);
CREATE TABLE description(uri TEXT NOT NULL, source_node TEXT NOT NULL, locale TEXT NOT NULL, value TEXT NOT NULL, datatype TEXT NOT NULL, PRIMARY KEY(uri,source_node));
CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
'''


def normalize(value: str) -> str:
    output = []
    latin = False
    for char in unicodedata.normalize('NFKD', value.casefold()):
        if unicodedata.combining(char):
            if not latin:
                output.append(char)
        else:
            latin = unicodedata.name(char, '').startswith('LATIN ')
            output.append(char)
    return ' '.join(unicodedata.normalize('NFC', ''.join(output)).split())


def _kind(uri: str) -> str:
    return uri[len(BASE):].split('/', 1)[0] if uri.startswith(BASE) else ''


def _blocks(stream, digest):
    prefixes, block = bytearray(), bytearray()
    started = False
    for line in stream:
        digest.update(line)
        if not started and (line.startswith(b'@prefix ') or not line.strip()):
            prefixes.extend(line)
            if len(prefixes) > MAX_RECORD:
                raise ValueError('oversized prefix header')
            continue
        started = True
        if not line.strip():
            if block:
                yield bytes(prefixes), bytes(block)
                block.clear()
            continue
        block.extend(line)
        if len(block) > MAX_RECORD:
            raise ValueError('oversized RDF record')
    if block:
        yield bytes(prefixes), bytes(block)


def graphs(stream, digest):
    chunk = bytearray()
    for prefixes, block in _blocks(stream, digest):
        header = block.splitlines()[0]
        if header.startswith(b'nace:') and block.rstrip().endswith(b'.'):
            continue  # NACE is outside the EkoH projection.
        if not (header.startswith(b'<') and header.endswith(b'>') and block.rstrip().endswith(b'.')):
            raise ValueError(f'Unexpected ESCO RDF record framing: {header[:100]!r}')
        if _kind(header[1:-1].decode('utf-8')) not in SELECTED:
            continue
        chunk.extend(block + b'\n')
        if len(chunk) >= CHUNK:
            yield Graph().parse(data=(prefixes + chunk).decode('utf-8'), format='turtle')
            chunk.clear()
    if chunk:
        yield Graph().parse(data=(prefixes + chunk).decode('utf-8'), format='turtle')


def _one(values, label):
    values = set(values)
    if len(values) != 1:
        raise ValueError(f'Expected one {label}, got {len(values)}')
    return next(iter(values))


def _uri(value):
    if not isinstance(value, URIRef):
        raise ValueError('Expected an RDF URI')
    return str(value)


def store_graph(db, graph, counts=None):
    statements = {
        'node': 'INSERT INTO node VALUES(?,?,?,?)',
        'association': 'INSERT INTO association VALUES(?,?,?,?)',
        'concept': 'INSERT INTO concept VALUES(?,?,?)',
        'term': 'INSERT INTO term VALUES(?,?,?,?,?)',
        'edge': 'INSERT INTO edge VALUES(?,?,?)',
    }

    def insert(table, values):
        db.execute(statements[table], values)
        if counts is not None:
            counts[table] += 1

    subjects = defaultdict(list)
    for s, p, o in graph:
        subjects[s].append((p, o))
    for s, pairs in subjects.items():
        uri = _uri(s)
        props = defaultdict(list)
        for p, o in pairs:
            props[p].append(o)
        types = set(props[RDF.type])
        if ESCO.NodeLiteral in types:
            value = _one(props[ESCO.nodeLiteral], 'nodeLiteral')
            locale = _one(props[ESCO.language], 'node language')
            if not isinstance(value, Literal) or not isinstance(locale, Literal):
                raise ValueError('Invalid description node')
            insert('node', (uri, str(locale).lower(), str(value), str(value.datatype or '')))
        elif ESCO.AssociationObject in types:
            insert('association', (uri, _uri(_one(props[ESCO.isAssociationFor], 'association source')), _uri(_one(props[ESCO.target], 'association target')), _uri(_one(props[DCTERMS.type], 'association type'))))
        elif SKOS.Concept in types or SKOS.ConceptScheme in types:
            kind = 'skill' if ESCO.Skill in types else 'occupation' if ESCO.Occupation in types else _kind(uri) + '_category'
            status = str(_one(props[STATUS], 'status')) if props[STATUS] else ''
            insert('concept', (uri, kind, status))
            for p, term_kind in TERM_TYPES.items():
                for value in props[p]:
                    if not isinstance(value, Literal):
                        raise ValueError(f'Invalid language-tagged term: {uri}')
                    insert('term', (uri, (value.language or 'und').lower(), term_kind, str(value), normalize(str(value))))
            for p, o in pairs:
                if isinstance(o, URIRef) and not str(p).startswith(XL):
                    insert('edge', (uri, str(p), str(o)))


def finish(db, inspection, expected_languages=28):
    missing = db.execute('SELECT count(*) FROM edge e LEFT JOIN node n ON n.uri=e.target WHERE e.predicate=? AND n.uri IS NULL', (str(DCTERMS.description),)).fetchone()[0]
    if missing:
        raise ValueError(f'{missing} unresolved description nodes')
    db.execute('INSERT INTO description SELECT e.uri,n.uri,n.locale,n.value,n.datatype FROM edge e JOIN node n ON n.uri=e.target WHERE e.predicate=?', (str(DCTERMS.description),))
    dangling = db.execute('SELECT count(*) FROM association a LEFT JOIN concept s ON s.uri=a.source LEFT JOIN concept t ON t.uri=a.target WHERE s.uri IS NULL OR t.uri IS NULL').fetchone()[0]
    missing_associations = db.execute('SELECT count(*) FROM edge e LEFT JOIN association a ON a.uri=e.target WHERE e.predicate=? AND a.uri IS NULL', (str(ESCO.hasAssociation),)).fetchone()[0]
    if dangling or missing_associations:
        raise ValueError(f'Unresolved ESCO associations: endpoints={dangling}, references={missing_associations}')
    no_terms = db.execute("SELECT count(*) FROM concept c WHERE c.kind='skill' AND NOT EXISTS(SELECT 1 FROM term t WHERE t.uri=c.uri AND t.kind='preferred')").fetchone()[0]
    duplicate_pref = db.execute("SELECT count(*) FROM (SELECT uri,locale FROM term WHERE kind='preferred' GROUP BY uri,locale HAVING count(*)>1)").fetchone()[0]
    if duplicate_pref:
        raise ValueError(f'{duplicate_pref} duplicate preferred language groups')
    if no_terms:
        raise ValueError(f'{no_terms} skills without preferred terms')
    counts = {table: db.execute(f'SELECT count(*) FROM {table}').fetchone()[0] for table in ('concept','term','edge','description','association')}
    coverage = dict(db.execute("SELECT t.locale,count(DISTINCT t.uri) FROM term t JOIN concept c ON c.uri=t.uri WHERE c.kind='skill' AND t.kind='preferred' GROUP BY t.locale"))
    if len(coverage) != expected_languages:
        raise ValueError(f'Unexpected skill language coverage: {coverage}')
    unresolved = db.execute('SELECT count(*) FROM edge e LEFT JOIN concept c ON c.uri=e.target LEFT JOIN node n ON n.uri=e.target LEFT JOIN association a ON a.uri=e.target WHERE c.uri IS NULL AND n.uri IS NULL AND a.uri IS NULL').fetchone()[0]
    report = {'format': FORMAT, 'source': inspection, 'counts': counts, 'concept_kinds': dict(db.execute('SELECT kind,count(*) FROM concept GROUP BY kind')), 'skill_preferred_coverage': coverage, 'skill_preferred_duplicate_groups': duplicate_pref, 'skill_statuses': dict(db.execute("SELECT status,count(*) FROM concept WHERE kind='skill' GROUP BY status")), 'association_external_endpoints': dangling, 'missing_association_references': missing_associations, 'edge_outside_projection': unresolved, 'qualification': {'selected_rdf_records_parsed': True, 'full_rdf_graph_parsed': False, 'catalogue_imported': False}}
    db.execute('INSERT INTO metadata VALUES(?,?)', ('report', json.dumps(report, sort_keys=True, ensure_ascii=False)))
    return report


def _quiet(message):
    pass


class _ReadProgress:
    """Digest and count uncompressed bytes; report at graph boundaries."""
    def __init__(self):
        self.digest = hashlib.sha256()
        self.bytes = 0

    def update(self, data):
        self.digest.update(data)
        self.bytes += len(data)


def prepare(root: Path, target: Path, *, progress=None):
    """Publish a new staging file only after a complete successful parse."""
    if Path(target).exists():
        raise FileExistsError(target)
    emit = progress or _quiet
    emit('ESCO: source verification (SHA256 and ZIP CRC)')
    inspection = inspect_sources(root)
    return _prepare(root, target, inspection, emit)


def _prepare(root, target, inspection, emit):
    root, target = Path(root), Path(target)
    if target.exists():
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    total = inspection['turtle'].get('bytes')
    emit('ESCO: RDF projection started (uncompressed bytes)')
    with tempfile.TemporaryDirectory(prefix='esco-', dir=target.parent) as work:
        temp = Path(work) / 'stage.sqlite'
        db = sqlite3.connect(temp)
        try:
            db.executescript(SCHEMA)
            reader = _ReadProgress()
            counts = defaultdict(int)
            last = started - 5
            with zipfile.ZipFile(root / 'classification' / RELEASE / ARCHIVE_NAME) as archive, archive.open(MEMBER) as stream:
                for graph in graphs(stream, reader):
                    store_graph(db, graph, counts)
                    now = time.monotonic()
                    if now - last >= 5:
                        pct = f'{100 * reader.bytes / total:.1f}%' if total else '?%'
                        rate = reader.bytes / max(now - started, 0.001) / 1024**2
                        emit(f'ESCO: RDF read {pct} ({reader.bytes} bytes, {rate:.2f} MiB/s); '
                             f'concepts={counts["concept"]}, terms={counts["term"]}, '
                             f'edges={counts["edge"]}, associations={counts["association"]}; '
                             f'elapsed={now-started:.1f}s')
                        last = now
            if reader.digest.hexdigest() != inspection['turtle']['sha256']:
                raise ValueError('RDF changed after preflight')
            emit('ESCO: RDF read complete; resolving descriptions and validating projection')
            report = finish(db, inspection)
            db.commit()
        finally:
            db.close()
        target.hardlink_to(temp)
    emit(f'ESCO: projection published in {time.monotonic()-started:.1f}s; counts={report["counts"]}')
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    print(json.dumps(prepare(args.source_root, args.output, progress=lambda message: print(message, file=sys.stderr, flush=True)), ensure_ascii=True, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
