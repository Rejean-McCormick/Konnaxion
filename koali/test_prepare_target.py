"""No Django, credentials, database or network needed."""
from pathlib import Path
import unittest
import json
import tempfile
import runpy
from types import SimpleNamespace as Box
from unittest.mock import MagicMock

guard = runpy.run_path(str(Path(__file__).with_name('check-launch-profile.py')))


class PreparationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name).resolve() / 'target.json'
        self.redis = 'redis://127.0.0.1:6001/1'
        self.doc = dict(host='127.0.0.1', port='5544', database='dev', user='tester',
                        redis=self.redis, serverAddress='10.0.0.1', serverPort='5432')
        self.path.write_text(json.dumps(self.doc))
        self.env = dict(DJANGO_SETTINGS_MODULE='config.settings.local', REDIS_URL=self.redis,
                        DATABASE_URL='postgresql://tester@127.0.0.1:5544/dev')
        self.db = dict(ENGINE='django.db.backends.postgresql', NAME='dev', USER='tester',
                       HOST='127.0.0.1', PORT=5544)
        self.settings = Box(DATABASES={'default':self.db}, CELERY_BROKER_URL=self.redis,
                            CELERY_RESULT_BACKEND=self.redis)
        self.connection = MagicMock()
        self.cursor = self.connection.cursor.return_value.__enter__.return_value
        self.cursor.fetchone.return_value = ('dev','tester','10.0.0.1',5432)
        self.calls = []

    def invoke(self):
        ref = guard['approved'](self.env, str(self.path))
        guard['prepare'](self.env, self.settings, self.connection, ref, '1.0',
                         lambda *args: self.calls.append(args))

    def test_no_implicit_targets(self):
        for path in (None,'relative.json'):
            with self.assertRaises(ValueError):
                guard['approved'](self.env, path)
        self.env['KOALI_KX_TEST_PROFILE'] = '1'
        with self.assertRaises(ValueError):
            self.invoke()
        self.assertFalse(self.calls)

    def test_wrong_effective_or_inherited_endpoint_never_writes(self):
        for mapping, key, value in (
            (self.db, 'NAME','other'), (self.db,'OPTIONS',{'service':'external'}),
            (self.env,'DATABASE_URL','postgresql://tester@127.0.0.1:5544/other'),
            (self.env,'KONNAXION_WORLDS_DATABASE_URL','postgresql://other@127.0.0.1:5544/dev'),
            (self.env,'REDIS_URL','redis://127.0.0.1:6001/4'), (self.env,'PGHOSTADDR','192.0.2.1'),
            (vars(self.settings),'CELERY_RESULT_BACKEND','redis://localhost:7000/0')):
            old = mapping.copy()
            with self.subTest(key=key):
                mapping[key] = value
                with self.assertRaises(ValueError):
                    self.invoke()
                self.assertFalse(self.calls)
                mapping.clear()
                mapping.update(old)
        self.connection.cursor.assert_not_called()

    def test_server_mismatch_has_no_effect(self):
        self.cursor.fetchone.return_value = ('dev','tester','10.0.0.2',5432)
        with self.assertRaises(ValueError):
            self.invoke()
        self.assertFalse(self.calls)

    def test_recheck_before_promotion(self):
        self.cursor.fetchone.side_effect = [('dev','tester','10.0.0.1',5432),('dev','other','10.0.0.1',5432)]
        with self.assertRaises(ValueError):
            self.invoke()
        self.assertEqual(self.calls,[('migrate','--noinput')])

    def test_explicit_match_only(self):
        self.invoke()
        self.assertEqual([args[0] for args in self.calls],['migrate','worlds_apply_universe'])
        self.assertEqual(self.calls[-1][-1],'--promote')
        self.assertEqual(self.cursor.execute.call_count,2)

    def test_test_profile_is_fixed(self):
        ref = guard['approved']({'KOALI_KX_TEST_PROFILE':'1'}, None)
        self.assertEqual(ref[0],('127.0.0.1','15433','koali_konnaxion_test','koali_test'))
        with self.assertRaises(ValueError):
            guard['prepare'](self.env,self.settings,self.connection,ref,'1',lambda *a:self.calls.append(a))
        self.assertFalse(self.calls)
