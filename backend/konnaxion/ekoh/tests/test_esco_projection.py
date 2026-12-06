"""Offline tests for the RDF projection; no database server or network."""
from contextlib import closing
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from konnaxion.ekoh.catalog import projection as p
from konnaxion.ekoh.catalog.esco_source import ARCHIVE_NAME, MEMBER, RELEASE

PREFIX = '''@prefix esco: <http://data.europa.eu/esco/model#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix iso: <http://purl.org/iso25964/skos-thes#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .

'''
S1 = p.BASE + 'skill/a'
S2 = p.BASE + 'skill/b'
N1 = p.BASE + 'node-literal/d'
A1 = p.BASE + 'relation/r'
O1 = p.BASE + 'occupation/o'
LANGS = 'ar bg cs da de el en es et fi fr ga hr hu is it lt lv mt nl no pl pt ro sk sl sv uk'.split()


def sample(languages=('fr', 'en'), dangling=False):
    labels = ', '.join(f'"Équipement"@{lang}' for lang in languages)
    return (PREFIX + f'''<{S1}>
    a esco:Skill, skos:Concept ;
    iso:status "released" ;
    skos:prefLabel {labels} ;
    skos:altLabel "Machine"@fr ;
    esco:hasAssociation <{A1}> ;
    dct:description <{N1}> .

<{S2}>
    a esco:Skill, skos:Concept ;
    iso:status "released" ;
    skos:prefLabel "Équipement"@fr, "Tools"@en ;
    skos:broader <{S1}> .

<{O1}>
    a esco:Occupation, skos:Concept ;
    skos:prefLabel "Métier"@fr .

<{A1}>
    a esco:AssociationObject ;
    esco:isAssociationFor <{O1}> ;
    esco:target <{S1}> ;
    dct:type <{p.BASE}relationship-type/essential-skill> .

''' + ('' if dangling else f'''<{N1}>
    a esco:NodeLiteral ;
    esco:language "fr" ;
    esco:nodeLiteral "Une description \\"citée\\"." .
''')).encode('utf-8')


def populate(db, data, expected_languages=2):
    db.executescript(p.SCHEMA)
    digest = hashlib.sha256()
    for graph in p.graphs(io.BytesIO(data), digest):
        p.store_graph(db, graph)
    return p.finish(db, {'classification_release': RELEASE}, expected_languages)


class ProjectionTests(unittest.TestCase):
    def test_source_terms_and_associations(self):
        with closing(sqlite3.connect(':memory:')) as db:
            report = populate(db, sample())
            self.assertEqual(report['counts']['concept'], 3)
            self.assertEqual(report['skill_preferred_coverage'], {'fr': 2, 'en': 2})
            self.assertEqual(report['counts']['association'], 1)
            self.assertEqual(db.execute('SELECT locale,value FROM description').fetchone(), ('fr', 'Une description "citée".'))
            self.assertEqual(db.execute("SELECT count(*) FROM term WHERE normalized='equipement' AND locale='fr'").fetchone()[0], 2)
            self.assertFalse(report['qualification']['full_rdf_graph_parsed'])

    def test_dangling_required_description_fails(self):
        with closing(sqlite3.connect(':memory:')) as db, self.assertRaisesRegex(ValueError, 'unresolved description'):
            populate(db, sample(dangling=True))

    def test_normalization_does_not_strip_non_latin_marks(self):
        self.assertEqual(p.normalize('  ÉQUIPEMENT  Mécanique '), 'equipement mecanique')
        self.assertNotEqual(p.normalize('مُ'), p.normalize('م'))

    def test_rdf_framing_and_parser_reject_invalid_selected_record(self):
        with self.assertRaises(Exception):
            list(p.graphs(io.BytesIO((PREFIX + f'<{S1}>\n skos:prefLabel "unterminated .\n').encode()), hashlib.sha256()))

    def test_atomic_projection_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / 'classification' / RELEASE / ARCHIVE_NAME
            archive.parent.mkdir(parents=True)
            data = sample(LANGS)
            with zipfile.ZipFile(archive, 'w') as z:
                z.writestr(MEMBER, data)
            target = root / 'stage.sqlite'
            report = {'classification_release': RELEASE, 'turtle': {'sha256': hashlib.sha256(data).hexdigest()}}
            with patch.object(p, 'inspect_sources', return_value=report):
                result = p.prepare(root, target)
                with self.assertRaises(FileExistsError):
                    p.prepare(root, target)
                self.assertEqual(len(result['skill_preferred_coverage']), 28)
            with closing(sqlite3.connect(target)) as db:
                self.assertEqual(json.loads(db.execute("SELECT value FROM metadata WHERE key='report'").fetchone()[0]), result)
            report['turtle']['sha256'] = 'wrong'
            target2 = root / 'bad.sqlite'
            with patch.object(p, 'inspect_sources', return_value=report), self.assertRaisesRegex(ValueError, 'changed after preflight'):
                p.prepare(root, target2)
            self.assertFalse(target2.exists())
