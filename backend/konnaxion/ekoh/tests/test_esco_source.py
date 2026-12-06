"""Offline preflight tests, runnable without Django or a database."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from konnaxion.ekoh.catalog import esco_source as source


class EscoSourceTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.archive = self.root / 'classification' / source.RELEASE / source.ARCHIVE_NAME
        self.archive.parent.mkdir(parents=True)
        self.model = self.root / 'ontology' / source.MODEL_RELEASE / 'model.rdf'
        self.model.parent.mkdir(parents=True)
        self.model.write_text('''<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:owl="http://www.w3.org/2002/07/owl#"><owl:Ontology rdf:about="http://data.europa.eu/esco/model"/></rdf:RDF>''', encoding='utf-8')
        self.ttl = b'@prefix skos: <http://www.w3.org/2004/02/skos/core#> .\n'
        self.make_zip(source.MEMBER)

    def make_zip(self, member):
        with zipfile.ZipFile(self.archive, 'w') as z:
            z.writestr('/', '')
            z.writestr(member, self.ttl)

    def inspect_fixture(self):
        with patch.multiple(source, ARCHIVE_SHA256=source._digest(self.archive), MODEL_SHA256=source._digest(self.model)):
            return source.inspect_sources(self.root)

    def test_replay_identical_and_no_extraction(self):
        before = sorted(self.root.rglob('*'))
        report = self.inspect_fixture()
        self.assertEqual(report, self.inspect_fixture())
        self.assertEqual(report['turtle']['sha256'], hashlib.sha256(self.ttl).hexdigest())
        self.assertFalse(report['qualification']['rdf_semantics'])
        self.assertFalse(report['qualification']['catalogue_imported'])
        self.assertEqual(before, sorted(self.root.rglob('*')))

    def test_wrong_hash_rejected(self):
        with self.assertRaisesRegex(ValueError, 'SHA256 mismatch'):
            source.inspect_sources(self.root)

    def test_unexpected_member_rejected_even_if_hash_matches(self):
        self.make_zip('../outside.ttl')
        with self.assertRaisesRegex(ValueError, 'member layout'):
            self.inspect_fixture()

    def test_wrong_ontology_identity_rejected(self):
        self.model.write_text('<other/>', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'ontology identity'):
            self.inspect_fixture()

    def test_missing_file_rejected(self):
        self.model.unlink()
        with self.assertRaises(FileNotFoundError):
            source.inspect_sources(self.root)
