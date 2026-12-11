from types import SimpleNamespace as NS
from contextlib import contextmanager
from datetime import datetime, timezone
from unittest.mock import patch, Mock
from django.test import SimpleTestCase
from rest_framework.exceptions import PermissionDenied
from . import katalyse_context as m

class ContextTest(SimpleTestCase):
    def setUp(self):
        self.runtime=NS(universe_key='fakeplant',world_key='world',release_id=132,domain_schema='world_schema')
        self.user=NS(is_authenticated=True,is_active=True,account_type='human',is_klone=False)
        self.req=NS(user=self.user,world_runtime=self.runtime)
        self.view=Mock();self.view.get_object.return_value=NS(pk=7,title='Training',status='progress',updated_at=datetime.now(timezone.utc))
    def test_no_runtime_or_persona(self):
        for runtime,persona in ((None,None),(self.runtime,object())):
            self.req.world_persona=persona
            with patch.object(m,'get_world_runtime',return_value=runtime),self.assertRaises(PermissionDenied):
                m.project_context(self.req,self.view)
        self.view.get_object.assert_not_called()
    def test_guarded_scope_membership_and_response(self):
        @contextmanager
        def cursor():
            yield NS(execute=lambda *a:None,fetchone=lambda:('world_schema',))
        fake=NS(vendor='postgresql',cursor=cursor)
        with patch.object(m,'get_world_runtime',return_value=self.runtime),patch.object(m,'connection',fake),patch.object(m,'user_can_participate_project',return_value=False):
            with self.assertRaises(PermissionDenied):m.project_context(self.req,self.view)
        with patch.object(m,'get_world_runtime',return_value=self.runtime),patch.object(m,'connection',fake),patch.object(m,'user_can_participate_project',return_value=True):
            r=m.project_context(self.req,self.view)
            self.assertEqual(r.data['context']['release_id'],132)
            self.assertFalse(r.data['context']['delegation'])
            self.assertEqual(r.data['context']['project_id'],'7')
    def test_public_fallback_denied(self):
        @contextmanager
        def cursor():yield NS(execute=lambda *a:None,fetchone=lambda:('public',))
        with patch.object(m,'get_world_runtime',return_value=self.runtime),patch.object(m,'connection',NS(vendor='postgresql',cursor=cursor)):
            self.assertEqual(m.project_context(self.req,self.view).status_code,503)
        self.view.get_object.assert_not_called()
