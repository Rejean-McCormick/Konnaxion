"""Cache qualification using a synthetic 28-language distribution."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from konnaxion.ekoh.catalog import cache, projection
from konnaxion.ekoh.catalog.esco_source import ARCHIVE_NAME, MEMBER, RELEASE
from .test_esco_projection import LANGS, sample


class CacheTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        archive = self.root / 'classification' / RELEASE / ARCHIVE_NAME
        archive.parent.mkdir(parents=True)
        data = sample(LANGS)
        with zipfile.ZipFile(archive, 'w') as zipped:
            zipped.writestr(MEMBER, data)
        self.inspection = {'classification_release': RELEASE,
                           'turtle': {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}}
        self.work = self.root / 'work'
        mock = patch.object(cache, 'inspect_sources', return_value=self.inspection)
        self.inspect = mock.start()
        self.addCleanup(mock.stop)

    def get(self, progress=None):
        return cache.get_projection(self.root, self.work, progress=progress)

    def test_reuse_without_reparse_and_source_rechecked(self):
        events = []
        stage, report = self.get(events.append)
        with patch.object(projection, '_prepare', side_effect=AssertionError('unexpected reparse')):
            self.assertEqual(self.get(), (stage, report))
        self.assertEqual(self.inspect.call_count, 2)
        self.assertTrue(any('RDF read' in event and 'terms=' in event for event in events))
        self.assertTrue(any('projection published' in event for event in events))
        self.assertEqual(report['counts']['concept'], 3)

    def test_corrupt_cache_refused_without_overwriting(self):
        stage, _ = self.get()
        with stage.open('ab') as stream:
            stream.write(b'corruption')
        with patch.object(projection, '_prepare', side_effect=AssertionError('unexpected rebuild')):
            with self.assertRaisesRegex(ValueError, 'integrity mismatch'):
                self.get()
        self.assertTrue(stage.read_bytes().endswith(b'corruption'))

    def test_manifest_report_mismatch(self):
        stage, _ = self.get()
        manifest_path = stage.parent / 'manifest.json'
        manifest = json.loads(manifest_path.read_text())
        manifest['report']['counts']['concept'] += 1
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, 'report mismatch'):
            self.get()

    def test_failed_source_preflight_never_uses_cache(self):
        self.get()
        self.inspect.side_effect = ValueError('source changed')
        with self.assertRaisesRegex(ValueError, 'source changed'):
            self.get()

    def test_failed_build_does_not_publish_cache(self):
        self.inspection['turtle']['sha256'] = 'invalid'
        with self.assertRaisesRegex(ValueError, 'RDF changed'):
            self.get()
        self.assertEqual(list((self.work / 'projection-cache').iterdir()), [])

    def test_parser_identity_change_creates_distinct_cache(self):
        first, report = self.get()
        with patch.object(cache.rdflib, '__version__', 'test-version'):
            second, other = self.get()
        self.assertNotEqual(first, second)
        self.assertEqual(report, other)
        self.assertTrue(first.exists())

    def test_unexpected_sqlite_sidecar_refused(self):
        stage, _ = self.get()
        Path(str(stage) + '-wal').touch()
        with self.assertRaisesRegex(ValueError, 'unexpected SQLite sidecars'):
            self.get()
