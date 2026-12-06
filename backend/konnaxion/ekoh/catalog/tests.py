"""PostgreSQL integration tests, designed for the isolated qualification settings."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
from unittest.mock import patch
from unittest import skipUnless

from django.conf import settings
from django.db import close_old_connections, connection, transaction
from django.test import TransactionTestCase

from konnaxion.ekoh.tests.test_esco_projection import S1, S2, sample
from . import projection as p
from . import storage
from .esco_source import RELEASE


@skipUnless(getattr(settings, "EKOH_DISPOSABLE_QUALIFICATION", False), "Run with the isolated ESCO PostgreSQL qualification settings")
class CataloguePostgresTests(TransactionTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.stage = Path(self.temp.name) / 'fixture.sqlite'
        source = {'classification_release': RELEASE, 'archive': {'sha256': 'a' * 64}, 'turtle': {'sha256': 'b' * 64}, 'ontology': {'sha256': 'c' * 64}}
        db = sqlite3.connect(self.stage)
        try:
            db.executescript(p.SCHEMA)
            for graph in p.graphs(io.BytesIO(sample()), hashlib.sha256()):
                p.store_graph(db, graph)
            self.report = p.finish(db, source, 2)
            db.commit()
        finally:
            db.close()

    def test_replay_activation_and_lexical_order(self):
        first = storage.install_projection(self.stage, self.report)
        self.assertFalse(first['active'])
        with self.assertRaises(storage.CatalogueUnavailable):
            storage.search_catalogue(query='machine')
        second = storage.install_projection(self.stage, self.report, activate=True)
        self.assertEqual(second['state'], 'replayed')
        self.assertEqual(first['counts'], second['counts'])
        matches = storage.search_catalogue(query='ÉQUIPEMENT', locale='fr-CA', limit=1)
        self.assertEqual(matches['results'][0]['uri'], S1)
        self.assertEqual(matches['results'][0]['match'], 'preferred_exact')
        self.assertEqual(matches['next_offset'], 1)
        other = storage.search_catalogue(query='equipement', version=RELEASE, limit=1, offset=1)
        self.assertEqual(other['results'][0]['uri'], S2)
        self.assertEqual(storage.search_catalogue(query='machine')['results'][0]['match'], 'alternative_exact')
        self.assertEqual(storage.search_catalogue(query='equ')['results'][0]['match'], 'prefix')
        self.assertEqual(storage.search_catalogue(query=S1, locale='ja')['results'][0]['label_locale'], 'en')
        self.assertEqual(storage.search_catalogue(query='%')['results'], [])
        with self.assertRaises(storage.UnknownCatalogueVersion):
            storage.search_catalogue(query='test', version='0')
        with self.assertRaises(ValueError):
            storage.search_catalogue(query='test', offset=1)

    def test_failed_copy_rolls_back_and_conflicting_identity_rejected(self):
        original_copy = storage._copy
        def fail(cursor, table, columns, rows):
            if table == 'term':
                raise RuntimeError('synthetic interruption')
            original_copy(cursor, table, columns, rows)
        with patch.object(storage, '_copy', side_effect=fail), self.assertRaisesRegex(RuntimeError, 'interruption'):
            storage.install_projection(self.stage, self.report, activate=True)
        with connection.cursor() as cursor:
            cursor.execute('SELECT count(*) FROM public.ekoh_catalog_release')
            self.assertEqual(cursor.fetchone()[0], 0)
            cursor.execute('SELECT count(*) FROM public.ekoh_catalog_concept')
            self.assertEqual(cursor.fetchone()[0], 0)
        storage.install_projection(self.stage, self.report, activate=True)
        conflicting = json.loads(json.dumps(self.report))
        conflicting['source']['archive']['sha256'] = 'd' * 64
        with closing(sqlite3.connect(self.stage)) as db:
            db.execute("UPDATE metadata SET value=? WHERE key='report'", [json.dumps(conflicting)])
            db.commit()
        with self.assertRaisesRegex(ValueError, 'version conflict'):
            storage.install_projection(self.stage, conflicting)
        self.assertEqual(storage.search_catalogue(query=S1)['results'][0]['uri'], S1)

    def test_control_tables_cannot_be_shadowed_by_world_search_path(self):
        storage.install_projection(self.stage, self.report, activate=True)
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute('CREATE SCHEMA ekoh_catalog_test_shadow')
            cursor.execute('CREATE TABLE ekoh_catalog_test_shadow.ekoh_catalog_release (version text, active boolean)')
            cursor.execute("INSERT INTO ekoh_catalog_test_shadow.ekoh_catalog_release VALUES ('false-world-version',true)")
            cursor.execute('SET LOCAL search_path TO ekoh_catalog_test_shadow,public')
            self.assertEqual(storage.search_catalogue(query=S1)['version'], RELEASE)
            cursor.execute('SELECT current_schema()')
            self.assertEqual(cursor.fetchone()[0], 'ekoh_catalog_test_shadow')
            cursor.execute('DROP SCHEMA ekoh_catalog_test_shadow CASCADE')

    def test_concurrent_identical_imports_serialize(self):
        def run():
            close_old_connections()
            try:
                return storage.install_projection(self.stage, self.report, activate=True)
            finally:
                connection.close()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(run) for _ in range(2)]
            results = [future.result(timeout=60) for future in futures]
        self.assertEqual(sorted(result['state'] for result in results), ['imported', 'replayed'])
        self.assertEqual(storage.search_catalogue(query=S1)['version'], RELEASE)
