"""SQL + DRF handler tests using the actual Worlds runtime and migration owner.

Authentication/middleware are represented by explicit fixture context; no real
user or live World is read. Full middleware and production users remain GC3.
"""
import json
from dataclasses import replace
from datetime import timedelta
from unittest.mock import patch
from django.utils import timezone
from uuid import uuid4
from unittest import skipUnless

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.test import TransactionTestCase
from django.urls import resolve
from rest_framework.test import APIRequestFactory, force_authenticate
from konnaxion.worlds.runtime import WorldRuntime
from konnaxion.worlds.models import Universe, World, WorldMembership, WorldRelease
from konnaxion.worlds.db import world_db_scope
from konnaxion.worlds.services.provisioning import run_scoped_migrations
from konnaxion.ekoh.models.experience import ExperienceRevision
from konnaxion.ekoh.models.scores import UserExpertiseScore
from konnaxion.ekoh.catalog.models import Release, Concept, Edge
from konnaxion.ekoh.catalog.domains import TYPE
from .test_source_contracts import sample_rows
from .test_experience_input import declaration
from .test_competence_input import competence
from .test_source_contracts import KNOWLEDGE
from konnaxion.ekoh.models.competence import CompetenceRevision
from konnaxion.ekoh.models.consent import ExperienceConsent
from konnaxion.ekoh.models.access import RatingAccessScope, RatingScopeSubject
from konnaxion.ekoh.models.privacy import ConfidentialitySetting
from konnaxion.ekoh.services.experience_consent import authorized_projection, ConsentNotFound


@skipUnless(getattr(settings, 'EKOH_DOSSIER_QUALIFICATION', False), 'disposable dossier settings only')
class DossierSQLTests(TransactionTestCase):
    schemas = ('gc2a_aux_a', 'gc2a_aux_b', 'gc2a_domain_a', 'gc2a_domain_b')

    def setUp(self):
        self.addCleanup(self.drop_schemas)
        with connection.cursor() as cursor:
            for name in self.schemas:
                cursor.execute(f'CREATE SCHEMA {name}')
        for name in self.schemas[:2]:
            run_scoped_migrations(schema=name, app_labels=('ekoh',), rewrite_legacy_auxiliary=True)
        self.a = WorldRuntime(universe_id=101, universe_key='fixture', world_id=1, world_key='a',
            release_id=11, release_number=1, domain_schema=self.schemas[2], ekoh_schema=self.schemas[0])
        self.b = WorldRuntime(universe_id=101, universe_key='fixture', world_id=2, world_key='b',
            release_id=22, release_number=1, domain_schema=self.schemas[3], ekoh_schema=self.schemas[1])
        self.owner = get_user_model().objects.create_user(username='fixture-owner')
        self.staff = get_user_model().objects.create_user(username='fixture-staff', is_staff=True, is_superuser=True)
        self.recipient = get_user_model().objects.create_user(username='fixture-recipient')
        for user in (self.owner, self.staff, self.recipient):
            # Fixture auth model lacks the host's account metadata. This tests
            # the real guard using explicit values, not a replacement user model.
            user.account_type, user.is_klone = 'human', False
        universe = Universe.objects.create(pk=101, key='fixture', title='Fixture', visibility='public', created_by=self.owner)
        for runtime in (self.a, self.b):
            world = World.objects.create(pk=runtime.world_id, universe=universe, key=runtime.world_key,
                title=runtime.world_key, visibility='private', created_by=self.owner)
            world_release = WorldRelease.objects.create(pk=runtime.release_id, world=world, release_number=1,
                status='current', domain_schema=runtime.domain_schema, ekoh_schema=runtime.ekoh_schema)
            world.current_release = world_release
            world.save(update_fields=['current_release'])
            WorldMembership.objects.create(world=world, user=self.recipient, role='viewer')
        release = Release.objects.create(version='1.2.1', archive_sha256='a'*64,
            turtle_sha256='b'*64, ontology_sha256='c'*64, projection_format='test', report={}, active=True)
        for uri, (kind, status, types) in sample_rows().items():
            concept = Concept.objects.create(release=release, uri=uri, kind=kind, status=status)
            for typ in types: Edge.objects.create(concept=concept, predicate=TYPE, target=typ)
        self.id = uuid4()
        self.factory = APIRequestFactory()

    def drop_schemas(self):
        with connection.cursor() as cursor:
            for name in self.schemas:
                cursor.execute(f'DROP SCHEMA IF EXISTS {name} CASCADE')

    def tearDown(self):
        # Drop release-local FKs before Django flushes public fixture identities.
        self.drop_schemas()

    def _fixture_teardown(self):
        # TransactionTestCase flushes after tearDown (including after setUp
        # failures). The two release-local auxiliary schemas are disposable,
        # but the initial Django migrations also create ekoh_smartvote. Its
        # tables have FKs to public.auth_user and must be visible to flush.
        # Keep the legacy schema in the search path ONLY for this fixture
        # cleanup; normal request scopes must not fall back to it.
        self.drop_schemas()
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('SET LOCAL search_path TO ekoh_smartvote, public')
            # Fail explicitly if model introspection cannot see both sides
            # of the FK. Do not weaken constraints or use a cascade flush.
            tables = set(connection.introspection.django_table_names(only_existing=True))
            required = {'auth_user', 'confidentiality_setting', 'ekoh_experience_revision', 'ekoh_competence_revision', 'ekoh_experience_consent'}
            if not required.issubset(tables):
                raise RuntimeError(f'Fixture flush tables missing: {sorted(required - tables)}')
            super()._fixture_teardown()

    def call(self, method='get', *, user=None, runtime=None, command=None, detail=True,
             query='', actor=None, anonymous=False, collection='experiences', record_id=None):
        prefix = '/' if collection.startswith('shared/') else '/me/'
        path = f'{prefix}{collection}/' + (f'{record_id or self.id}/' if detail else '')
        if method == 'put':
            req = self.factory.put(path+query, json.dumps(command), content_type='application/json')
        elif method == 'post':
            req = self.factory.post(path+query, json.dumps(command), content_type='application/json')
        elif method == 'delete':
            req = self.factory.delete(path+query)
        else:
            req = self.factory.get(path+query)
        if not anonymous:
            force_authenticate(req, user=user or self.owner)
        req.world_runtime = runtime
        req.world_actor_user = actor
        match = resolve(path)
        def invoke():
            response = match.func(req, **match.kwargs)
            response.render()
            self.assertEqual(response['Cache-Control'], 'private, no-store')
            return response
        if runtime is None:
            return invoke()
        with world_db_scope(runtime):
            return invoke()

    def put(self, revision=1, *, runtime=None, user=None, data=None):
        return self.call('put', runtime=runtime or self.a, user=user,
                         command={'revision':revision,'declaration':data or declaration()})

    def test_create_replay_conflict_revision_withdrawal(self):
        self.assertEqual(self.put().status_code, 201)
        self.assertEqual(self.put().data['operation'], 'replay')
        d = declaration(); d['task'] = 'Different task'
        self.assertEqual(self.put(data=d).status_code, 409)
        self.assertEqual(self.put(3, data=d).status_code, 409)
        self.assertEqual(self.put(2, data=d).data['operation'], 'advanced')
        self.assertEqual(self.call(runtime=self.a, query='?revision=1').data['declaration']['task'], 'Maintain equipment')
        self.assertEqual(self.put().status_code, 409)
        result = self.call('put', runtime=self.a, command={'revision':3,'withdrawn':True})
        self.assertEqual(result.data['experience']['state'], 'withdrawn')
        self.assertIsNone(result.data['experience']['declaration'])
        self.assertEqual(self.call('put', runtime=self.a, command={'revision':3,'withdrawn':True}).data['operation'], 'replay')
        self.assertEqual(self.put(4).status_code, 409)
        with world_db_scope(self.a):
            self.assertEqual(ExperienceRevision.objects.count(), 3)
            self.assertEqual(UserExpertiseScore.objects.count(), 0)

    def test_owner_staff_world_and_release_isolation(self):
        self.assertEqual(self.put().status_code, 201)
        self.assertEqual(self.call(runtime=self.a,user=self.staff).status_code,404)
        self.assertEqual(self.call(runtime=self.a,user=self.staff,detail=False).data['results'],[])
        self.assertEqual(self.call(runtime=self.b).status_code,404)
        self.assertEqual(self.call(runtime=replace(self.a, release_id=99)).status_code,404)
        # Worlds clones can physically copy rows; original scope stays bound.
        with connection.cursor() as cursor:
            cursor.execute("""INSERT INTO gc2a_aux_b.ekoh_experience_revision
                (owner_id,world_id,release_id,experience_id,revision,withdrawn,payload,payload_sha256,created_at)
                SELECT owner_id,world_id,release_id,experience_id,revision,withdrawn,payload,payload_sha256,created_at
                FROM gc2a_aux_a.ekoh_experience_revision""")
        self.assertEqual(self.call(runtime=self.b).status_code,404)
        self.assertEqual(self.call(runtime=self.b,detail=False).data['results'],[])
        self.assertEqual(self.put(runtime=self.b).status_code,201)
        self.assertEqual(self.put(user=self.staff).status_code,201)
        self.assertEqual(len(self.call(runtime=self.a,detail=False).data['results']),1)

    def test_no_world_anonymous_service_or_persona(self):
        self.assertEqual(self.call().status_code,403)
        self.assertIn(self.call(runtime=self.a, anonymous=True).status_code,(401,403))
        self.assertEqual(self.call(runtime=self.a, actor=self.staff).status_code,403)
        self.owner.account_type='service'
        self.assertEqual(self.call(runtime=self.a).status_code,403)
        self.owner.account_type='human'; self.owner.is_klone=True
        self.assertEqual(self.call(runtime=self.a).status_code,403)

    def test_missing_local_table_does_not_fallback(self):
        with connection.cursor() as cursor:
            cursor.execute('DROP TABLE gc2a_aux_b.ekoh_experience_revision')
            cursor.execute('CREATE TABLE gc2a_domain_b.ekoh_experience_revision (id bigint)')
        self.assertEqual(self.call(runtime=self.b).status_code,503)
        self.assertEqual(self.put(runtime=self.b).status_code,503)
        self.assertEqual(self.call(runtime=replace(self.b,ekoh_schema='ekoh_smartvote')).status_code,503)

    def test_unresolved_reference_and_pagination(self):
        d=declaration(); d['semantic_refs']['occupation_refs']=['http://data.europa.eu/esco/occupation/00000000-0000-0000-0000-000000000000']
        self.assertEqual(self.put(data=d).status_code,400)
        self.assertEqual(self.call(runtime=self.a).status_code,404)
        self.assertEqual(self.put().status_code,201)
        first=self.id; self.id=uuid4(); self.assertEqual(self.put().status_code,201)
        self.id=first; self.assertEqual(self.put(2).status_code,200)
        page=self.call(runtime=self.a,detail=False,query='?limit=1').data
        self.assertEqual(len(page['results']),1); self.assertEqual(page['next_offset'],1)
        page2=self.call(runtime=self.a,detail=False,query='?limit=1&offset=1').data
        self.assertEqual(len(page2['results']),1); self.assertIsNone(page2['next_offset'])
        self.assertNotEqual(page['results'][0]['experience_id'],page2['results'][0]['experience_id'])
        self.assertEqual(self.call(runtime=self.a,detail=False,query='?limit=51').status_code,400)


    def comp(self, method='get', **kwargs):
        kwargs.setdefault('runtime', self.a)
        return self.call(method, collection='competences', **kwargs)

    def comp_put(self, revision=1, data=None, **kwargs):
        return self.comp('put', command={'revision':revision,'declaration':data or competence()}, **kwargs)

    def test_competence_private_revisions_and_withdrawal(self):
        self.assertEqual(self.comp_put().status_code,201)
        self.assertEqual(self.comp_put().data['operation'],'replay')
        d=competence(); d['note']='Changed note'
        self.assertEqual(self.comp_put(data=d).status_code,409)
        self.assertEqual(self.comp_put(2,d).status_code,200)
        self.assertNotIn('note',self.comp(query='?revision=1').data['declaration'])
        d.update(kind='knowledge',uri=KNOWLEDGE)
        self.assertEqual(self.comp_put(3,d).status_code,409)
        result=self.comp('put',command={'revision':3,'withdrawn':True})
        self.assertEqual(result.data['competence']['state'],'withdrawn')
        self.assertIsNone(result.data['competence']['declaration'])
        self.assertEqual(self.comp_put(4).status_code,409)
        with world_db_scope(self.a):
            self.assertEqual(CompetenceRevision.objects.count(),3)
            self.assertEqual(UserExpertiseScore.objects.count(),0)

    def test_competence_exact_link_revision_and_withdrawal(self):
        d=competence(); d['experience']={'experience_id':str(self.id),'revision':1}
        self.assertEqual(self.comp_put(data=d).status_code,409)
        self.assertEqual(self.put().status_code,201)
        cid=uuid4()
        r=self.comp_put(data=d,record_id=cid)
        self.assertEqual(r.status_code,201)
        self.assertEqual(r.data['competence']['experience_state'],'current_declared_experience')
        self.assertEqual(r.data['competence']['citation_state'],'cited_unverified')
        self.assertFalse(r.data['competence']['score_eligible'])
        self.assertEqual(self.put(2).status_code,200)
        self.assertEqual(self.comp(record_id=cid).data['experience_state'],'revision_changed')
        self.assertEqual(self.comp_put(2,d,record_id=cid).status_code,409)
        d['experience']['revision']=2
        self.assertEqual(self.comp_put(2,d,record_id=cid).status_code,200)
        self.assertEqual(self.call('put',runtime=self.a,command={'revision':3,'withdrawn':True}).status_code,200)
        self.assertEqual(self.comp(record_id=cid).data['experience_state'],'withdrawn')
        self.assertFalse(self.comp(record_id=cid).data['score_eligible'])

    def test_competence_staff_world_persona_no_fallback(self):
        self.assertEqual(self.comp_put().status_code,201)
        self.assertEqual(self.comp(user=self.staff).status_code,404)
        self.assertEqual(self.comp(user=self.staff,detail=False).data['results'],[])
        self.assertEqual(self.comp(runtime=self.b).status_code,404)
        self.assertEqual(self.comp(runtime=replace(self.a,release_id=99)).status_code,404)
        self.assertEqual(self.comp(actor=self.staff).status_code,403)
        self.assertEqual(self.comp(runtime=None).status_code,403)
        with connection.cursor() as cursor:
            cursor.execute('DROP TABLE gc2a_aux_b.ekoh_competence_revision')
            cursor.execute('CREATE TABLE gc2a_domain_b.ekoh_competence_revision (id bigint)')
        self.assertEqual(self.comp(runtime=self.b).status_code,503)
        self.assertEqual(self.comp_put(runtime=self.b).status_code,503)

    def test_competence_citation_no_authority_or_score(self):
        d=competence(); d['assertion_refs']=['urn:example:ka:1']; d['validation_refs']=['urn:example:validation:1']
        d['valuations'][0]['basis']='attested'
        self.assertEqual(self.comp_put(data=d).status_code,400)
        d['valuations'][0]['basis']='self_assessed'
        r=self.comp_put(data=d); self.assertEqual(r.status_code,201)
        data=r.data['competence']; self.assertEqual(data['qualification'],'self_declared')
        self.assertEqual(data['citation_state'],'cited_unverified'); self.assertFalse(data['source_verified'])
        self.assertFalse(data['native_admission']); self.assertFalse(data['share_authorized'])
        self.assertEqual(self.comp_put(record_id=uuid4()).status_code,201)
        page=self.comp(detail=False,query='?limit=1').data
        self.assertEqual(len(page['results']),1); self.assertEqual(page['next_offset'],1)
        with world_db_scope(self.a): self.assertEqual(UserExpertiseScore.objects.count(),0)

    def terms(self, *, kind='competence', purpose='consultation', fields=None, recipient=None, revision=1):
        now = timezone.now()
        return {'format':'ekoh.consent/1','resource_type':kind,'resource_id':str(self.id),
                'revision':revision,'recipient_id':(recipient or self.recipient).pk,'purpose':purpose,
                'fields':fields or (['kind','uri','valuations'] if kind=='competence' else ['semantic_refs','task']),
                'starts_at':(now-timedelta(minutes=1)).isoformat(), 'expires_at':(now+timedelta(hours=1)).isoformat()}

    def consent(self, method='get', **kwargs):
        kwargs.setdefault('runtime',self.a)
        return self.call(method, collection='consents', **kwargs)

    def share(self, gid, *, purpose='consultation', **kwargs):
        kwargs.setdefault('runtime', self.a)
        kwargs.setdefault('user', self.recipient)
        return self.call(collection=f'shared/{purpose}', record_id=gid, **kwargs)

    def issue(self, gid, terms):
        return self.consent('put', record_id=gid, command=terms)

    def test_consent_private_fields_replay_and_revocation(self):
        d=competence(); d['note']='Not selected'; d['valuations'][0]['evidence_refs']=['urn:private:proof']
        self.assertEqual(self.comp_put(data=d).status_code,201)
        gid=uuid4(); terms=self.terms()
        self.assertEqual(self.share(gid).status_code,404)
        self.assertEqual(self.issue(gid,terms).status_code,201)
        self.assertEqual(self.issue(gid,terms).data['operation'],'replay')
        self.assertEqual(self.issue(gid,{**terms,'fields':['kind','uri']}).status_code,409)
        self.assertEqual(self.consent(record_id=gid,user=self.recipient).status_code,404)
        self.assertEqual(self.consent(record_id=gid,user=self.staff).status_code,404)
        self.assertEqual(self.consent(detail=False,user=self.recipient).data['results'],[])
        self.assertEqual(self.share(gid,user=self.staff).status_code,404)
        self.assertEqual(self.share(gid,purpose='discovery').status_code,404)
        self.assertEqual(self.comp(user=self.recipient).status_code,404)
        r=self.share(gid); self.assertEqual(r.status_code,200)
        self.assertEqual(set(r.data['content']),{'esco_release','kind','uri','valuations'})
        self.assertNotIn('evidence_refs',r.data['content']['valuations'][0])
        self.assertNotIn('owner_id',r.data); self.assertFalse(r.data['source_verified'])
        self.assertEqual(self.consent('delete',record_id=gid,user=self.recipient).status_code,404)
        self.assertEqual(self.consent('delete',record_id=gid,user=self.staff).status_code,404)
        revoked=self.consent('delete',record_id=gid).data
        self.assertEqual(revoked['state'],'revoked')
        self.assertEqual(self.consent('delete',record_id=gid).data['revoked_at'],revoked['revoked_at'])
        self.assertEqual(self.issue(gid,terms).data['consent']['state'],'revoked')
        self.assertEqual(self.share(gid).status_code,404)
        with world_db_scope(self.a):
            self.assertEqual(ExperienceConsent.objects.count(),1)
            self.assertEqual(UserExpertiseScore.objects.count(),0)

    def test_consent_revision_link_and_withdrawal(self):
        self.assertEqual(self.put().status_code,201)
        d=competence(); d['experience']={'experience_id':str(self.id),'revision':1}
        self.assertEqual(self.comp_put(data=d).status_code,201)
        cgid,egid=uuid4(),uuid4()
        self.assertEqual(self.issue(cgid,self.terms()).status_code,201)
        self.assertEqual(self.issue(egid,self.terms(kind='experience')).status_code,201)
        self.assertEqual(self.share(cgid).status_code,200)
        self.assertEqual(set(self.share(egid).data['content']),{'esco_release','semantic_refs','task'})
        self.assertEqual(self.put(2).status_code,200)
        self.assertEqual(self.share(egid).status_code,404)
        self.assertEqual(self.share(cgid).status_code,404)
        self.assertEqual(self.consent(record_id=cgid).data['state'],'resource_unavailable')
        self.assertEqual(self.issue(uuid4(),self.terms()).status_code,404)
        d['experience']['revision']=2
        self.assertEqual(self.comp_put(2,data=d).status_code,200)
        gid=uuid4(); self.assertEqual(self.issue(gid,self.terms(revision=2)).status_code,201)
        self.assertEqual(self.share(gid).status_code,200)
        self.assertEqual(self.call('put',runtime=self.a,command={'revision':3,'withdrawn':True}).status_code,200)
        self.assertEqual(self.share(gid).status_code,404)

    def test_consent_time_purpose_and_calculation_boundary(self):
        self.assertEqual(self.comp_put().status_code,201)
        gid=uuid4(); terms=self.terms(purpose='discovery',fields=['kind','uri'])
        start=timezone.now()+timedelta(minutes=5); end=start+timedelta(hours=1)
        terms.update(starts_at=start.isoformat(),expires_at=end.isoformat())
        self.assertEqual(self.issue(gid,terms).data['consent']['state'],'pending')
        self.assertEqual(self.share(gid,purpose='discovery').status_code,404)
        with patch('konnaxion.ekoh.services.experience_consent.timezone.now',return_value=start):
            self.assertEqual(self.share(gid,purpose='discovery').status_code,200)
            self.assertEqual(self.share(gid).status_code,404)
        with patch('konnaxion.ekoh.services.experience_consent.timezone.now',return_value=end):
            self.assertEqual(self.share(gid,purpose='discovery').status_code,404)
            self.assertEqual(self.consent(record_id=gid).data['state'],'expired')
        # GC2e allows a distinct third-party competence calculation permission.
        external=uuid4()
        self.assertEqual(self.issue(external,self.terms(purpose='calculation')).status_code,201)
        self.assertTrue(self.consent(record_id=external).data['processing_requires_discovery'])
        self.assertFalse(self.consent(record_id=external).data['processing_activated'])
        self.assertEqual(self.share(external).status_code,404)
        self.assertEqual(self.issue(uuid4(),self.terms(purpose='smart_vote')).status_code,400)
        calc=uuid4(); vote=uuid4()
        self.assertEqual(self.issue(calc,self.terms(purpose='calculation',recipient=self.owner)).status_code,201)
        self.assertEqual(self.issue(vote,self.terms(purpose='smart_vote',recipient=self.owner)).status_code,201)
        self.assertEqual(self.share(calc,user=self.owner).status_code,404)
        self.assertEqual(self.share(vote,user=self.owner,purpose='discovery').status_code,404)
        from types import SimpleNamespace
        request=SimpleNamespace(user=self.owner,world_runtime=self.a)
        with world_db_scope(self.a):
            result=authorized_projection(request,calc,purpose='calculation')
            self.assertFalse(result['score_eligible']); self.assertIn('valuations',result['content'])
            with self.assertRaises(ConsentNotFound): authorized_projection(request,vote,purpose='smart_vote')
            with self.assertRaises(ConsentNotFound): authorized_projection(request,vote,purpose='calculation')
            self.assertEqual(UserExpertiseScore.objects.count(),0)

    def test_consent_scope_membership_privacy_and_no_fallback(self):
        self.assertEqual(self.comp_put().status_code,201)
        with world_db_scope(self.a):
            org=RatingAccessScope.objects.create(key='maintenance',name='Maintenance')
            RatingScopeSubject.objects.create(scope=org,user=self.owner)
            membership=RatingScopeSubject.objects.create(scope=org,user=self.recipient)
        gid=uuid4(); terms=self.terms(); terms['organization_scope_id']=org.pk
        self.assertEqual(self.issue(gid,terms).status_code,201)
        self.assertEqual(self.share(gid).status_code,200)
        self.assertEqual(self.share(gid,runtime=self.b).status_code,404)
        self.assertEqual(self.share(gid,runtime=replace(self.a,release_id=99)).status_code,404)
        self.assertEqual(self.share(gid,actor=self.staff).status_code,403)
        self.assertEqual(self.share(gid,runtime=None).status_code,403)
        with world_db_scope(self.a):
            RatingScopeSubject.objects.filter(pk=membership.pk).update(active=False)
        self.assertEqual(self.share(gid).status_code,404)
        with world_db_scope(self.a):
            RatingScopeSubject.objects.filter(pk=membership.pk).update(active=True)
            ConfidentialitySetting.objects.create(user=self.owner,level='anonymous')
        self.assertEqual(self.share(gid).status_code,404)
        with world_db_scope(self.a):
            ConfidentialitySetting.objects.filter(user=self.owner).update(level='pseudonym')
        self.assertEqual(self.share(gid).status_code,200)
        WorldMembership.objects.filter(world_id=self.a.world_id,user=self.recipient).update(is_active=False)
        self.assertEqual(self.share(gid).status_code,404)
        WorldMembership.objects.filter(world_id=self.a.world_id,user=self.recipient).update(is_active=True)
        self.assertEqual(self.share(gid).status_code,200)
        with connection.cursor() as cursor:
            cursor.execute('DROP TABLE gc2a_aux_b.ekoh_experience_consent')
            cursor.execute('CREATE TABLE gc2a_domain_b.ekoh_experience_consent (id bigint)')
        self.assertEqual(self.share(gid,runtime=self.b).status_code,503)

    def test_consent_no_foreign_resource_or_grant_reassignment(self):
        self.assertEqual(self.comp_put().status_code,201)
        gid=uuid4(); terms=self.terms()
        self.assertEqual(self.consent('put',record_id=gid,command=terms,user=self.staff).status_code,404)
        self.assertEqual(self.issue(gid,terms).status_code,201)
        self.assertEqual(self.consent('put',record_id=gid,command=terms,user=self.staff).status_code,404)
        self.assertEqual(self.issue(uuid4(),{**terms,'revision':2}).status_code,404)
        self.assertEqual(self.issue(uuid4(),{**terms,'fields':['kind','uri','evidence_refs']}).status_code,400)
        self.assertEqual(self.issue(uuid4(),{**terms,'owner_id':self.staff.pk}).status_code,400)
        # Physical copy remains inaccessible due to the bound original release.
        with connection.cursor() as cursor:
            cursor.execute('''INSERT INTO gc2a_aux_b.ekoh_experience_consent
                (owner_id,recipient_id,world_id,release_id,grant_id,resource_type,resource_id,resource_revision,purpose,fields,organization_scope_id,starts_at,expires_at,revoked_at,created_at)
                SELECT owner_id,recipient_id,world_id,release_id,grant_id,resource_type,resource_id,resource_revision,purpose,fields,organization_scope_id,starts_at,expires_at,revoked_at,created_at FROM gc2a_aux_a.ekoh_experience_consent''')
        self.assertEqual(self.share(gid,runtime=self.b).status_code,404)
        self.assertEqual(self.consent(runtime=self.b,record_id=gid).status_code,404)

    def lens_fixture(self, *, linked=False):
        from .test_expertise_lens import measurements
        from konnaxion.ekoh.catalog.domains import BROADER, ISCED
        from konnaxion.ekoh.models.taxonomy import ExpertiseCategory
        Edge.objects.create(concept=Concept.objects.get(release_id='1.2.1',uri=KNOWLEDGE),
                            predicate=BROADER,target=ISCED+'0715')
        with world_db_scope(self.a):
            category, _ = ExpertiseCategory.objects.get_or_create(code='0715',defaults={
                'name':'Fixture mechanics','depth':3,'path':'07.071.0715'})
        d=competence(); d.update(kind='knowledge',uri=KNOWLEDGE,
            valuations=measurements(timezone.now().date().isoformat()))
        if linked:
            self.assertEqual(self.put().status_code,201)
            d['experience']={'experience_id':str(self.id),'revision':1}
        self.assertEqual(self.comp_put(data=d).status_code,201)
        return category, d

    def lens_read(self, cfg=None, **kwargs):
        from .test_expertise_lens import lens_config
        kwargs.setdefault('runtime', self.a)
        return self.call('post', collection='expertise-reading',detail=False,
                         command=cfg if cfg is not None else lens_config(), **kwargs)

    def test_lens_explicit_consent_weights_and_no_legacy_write(self):
        from .test_expertise_lens import lens_config
        category, d=self.lens_fixture()
        with world_db_scope(self.a):
            UserExpertiseScore.objects.create(user_id=self.owner.pk,category=category,
                                              raw_score='1.2',weighted_score='0.4321')
        self.assertEqual(self.lens_read().data['state'],'no_eligible_input')
        for purpose, recipient, fields in [('discovery',self.recipient,['kind','uri']),
                ('consultation',self.recipient,['kind','uri','valuations']),
                ('smart_vote',self.owner,['kind','uri','valuations'])]:
            self.assertEqual(self.issue(uuid4(),self.terms(purpose=purpose,recipient=recipient,fields=fields)).status_code,201)
        self.assertEqual(self.lens_read().data['domains'],[])
        gid=uuid4(); self.assertEqual(self.issue(gid,self.terms(purpose='calculation',recipient=self.owner)).status_code,201)
        self.assertTrue(self.consent(record_id=gid).data['state']=='active')
        self.assertTrue(self.consent(record_id=gid).data['processing_activated'])
        r=self.lens_read(); self.assertEqual(r.status_code,200,r.data)
        self.assertEqual(r.data['domains'][0]['score'],'0.6200')
        self.assertEqual(r.data['inputs'][0]['competence_id'],str(self.id))
        self.assertEqual(r.data['inputs'][0]['grant_id'],str(gid))
        self.assertEqual(r.data['qualification'],'self_assessed_interpretation')
        self.assertFalse(r.data['score_eligible']); self.assertFalse(r.data['smart_vote_eligible'])
        self.assertFalse(r.data['persisted']); self.assertFalse(r.data['native_admission'])
        self.assertEqual(r.data['reading_sha256'],self.lens_read().data['reading_sha256'])
        cfg=lens_config(); cfg['weights']=dict(quality=0,expertise=100,frequency=0)
        other=self.lens_read(cfg).data; self.assertEqual(other['domains'][0]['score'],'0.6000')
        self.assertNotEqual(r.data['lens_sha256'],other['lens_sha256'])
        self.assertEqual(self.comp().data['declaration']['valuations'],d['valuations'])
        with world_db_scope(self.a):
            self.assertEqual(UserExpertiseScore.objects.count(),1)
            self.assertEqual(str(UserExpertiseScore.objects.get().weighted_score),'0.4321')

    def test_lens_revocation_and_revision_invalidation(self):
        category,d=self.lens_fixture(linked=True)
        gids=[uuid4(),uuid4()]
        for gid in gids:
            self.assertEqual(self.issue(gid,self.terms(purpose='calculation',recipient=self.owner)).status_code,201)
        self.assertEqual(len(self.lens_read().data['domains'][0]['competence_uris']),1)
        self.assertEqual(self.consent('delete',record_id=gids[0]).status_code,200)
        self.assertEqual(self.lens_read().data['domains'][0]['score'],'0.6200')
        self.assertEqual(self.consent('delete',record_id=gids[1]).status_code,200)
        self.assertEqual(self.lens_read().data['state'],'no_eligible_input')
        self.assertEqual(self.issue(uuid4(),self.terms(purpose='calculation',recipient=self.owner)).status_code,201)
        self.assertEqual(self.lens_read().data['domains'][0]['score'],'0.6200')
        self.assertEqual(self.put(2).status_code,200)
        self.assertEqual(self.lens_read().data['domains'],[])
        d['experience']['revision']=2
        self.assertEqual(self.comp_put(2,d).status_code,200)
        self.assertEqual(self.lens_read().data['domains'],[])
        self.assertEqual(self.issue(uuid4(),self.terms(purpose='calculation',recipient=self.owner,revision=2)).status_code,201)
        self.assertEqual(self.lens_read().data['domains'][0]['score'],'0.6200')
        self.assertEqual(self.comp('put',command={'revision':3,'withdrawn':True}).status_code,200)
        self.assertEqual(self.lens_read().data['domains'],[])

    def test_lens_missing_fields_expiration_scope_and_no_fallback(self):
        from .test_expertise_lens import lens_config
        self.lens_fixture()
        gid=uuid4(); terms=self.terms(purpose='calculation',recipient=self.owner,fields=['kind','uri'])
        self.assertEqual(self.issue(gid,terms).status_code,201)
        self.assertEqual(self.lens_read().data['state'],'no_complete_input')
        self.assertNotIn('valuations',self.lens_read().data['inputs'][0]['content'])
        gid2=uuid4(); terms=self.terms(purpose='calculation',recipient=self.owner)
        self.assertEqual(self.issue(gid2,terms).status_code,201)
        self.assertEqual(self.lens_read().data['domains'][0]['score'],'0.6200')
        self.assertEqual(self.lens_read(user=self.recipient).data['domains'],[])
        self.assertEqual(self.lens_read(runtime=self.b).data['domains'],[])
        self.assertEqual(self.lens_read(actor=self.staff).status_code,403)
        self.assertEqual(self.lens_read(anonymous=True).status_code,403)
        self.assertEqual(self.lens_read(runtime=None).status_code,403)
        self.assertEqual(self.lens_read({**lens_config(),'subject_id':self.owner.pk}).status_code,400)
        with patch('konnaxion.ekoh.services.expertise_reading.timezone.now',return_value=timezone.now()+timedelta(hours=2)):
            self.assertEqual(self.lens_read().data['domains'],[])
        with connection.cursor() as cursor:
            cursor.execute('DROP TABLE gc2a_aux_b.ekoh_experience_consent')
            cursor.execute('CREATE TABLE gc2a_domain_b.ekoh_experience_consent (id bigint)')
        self.assertEqual(self.lens_read(runtime=self.b).status_code,503)

    def discover(self, command, **kwargs):
        kwargs.setdefault('runtime',self.a)
        kwargs.setdefault('user',self.recipient)
        return self.call('post', collection='expertise-discovery', detail=False, command=command, **kwargs)

    def test_discovery_exact_combination_private_and_dedup(self):
        from .test_discovery_query import query
        from .test_source_contracts import ROLE, SKILL, KNOWLEDGE
        self.assertEqual(self.put().status_code,201)
        self.assertEqual(self.comp_put().status_code,201)
        q=query(occupation_refs=[ROLE],skill_refs=[SKILL],knowledge_refs=[KNOWLEDGE],limit=1)
        self.assertEqual(self.discover(q).data['total'],0)
        consultation=uuid4()
        self.assertEqual(self.issue(consultation,self.terms()).status_code,201)
        self.assertEqual(self.discover(q).data['total'],0)
        exp=uuid4(); terms=self.terms(kind='experience',purpose='discovery',fields=['semantic_refs'])
        self.assertEqual(self.issue(exp,terms).status_code,201)
        comp=uuid4(); self.assertEqual(self.issue(comp,self.terms(purpose='discovery',fields=['kind','uri'])).status_code,201)
        self.assertEqual(self.issue(uuid4(),self.terms(purpose='discovery',fields=['kind','uri'])).status_code,201)
        result=self.discover(q); self.assertEqual(result.status_code,200,result.data)
        self.assertEqual(result.data['total'],1); self.assertIsNone(result.data['next_offset'])
        person=result.data['results'][0]
        self.assertEqual(person['identity']['user_id'],self.owner.pk)
        skill=next(m for m in person['matches'] if m['kind']=='know-how')
        self.assertEqual(len(skill['sources']),3)
        self.assertNotIn('valuations',str(result.data)); self.assertNotIn('Maintain equipment',str(result.data))
        self.assertEqual(self.discover({**q,'offset':1}).data['results'],[])
        self.assertEqual(self.discover(q,user=self.staff).data['total'],0)
        self.assertEqual(self.discover(q,runtime=self.b).data['total'],0)
        self.assertEqual(self.consent('delete',record_id=exp).status_code,200)
        self.assertEqual(self.discover(q).data['total'],0)
        self.assertEqual(self.discover(query(skill_refs=[SKILL])).data['total'],1)
        self.assertEqual(self.discover(query(skill_refs=[KNOWLEDGE])).status_code,400)

    def test_discovery_dual_consent_and_lens_threshold(self):
        from .test_discovery_query import query
        from .test_expertise_lens import lens_config
        self.lens_fixture()
        q=query(domain_codes=['0715'],lens=lens_config(),min_score=.6)
        calc=uuid4(); disc=uuid4()
        self.assertEqual(self.issue(calc,self.terms(purpose='calculation')).status_code,201)
        self.assertEqual(self.discover(q).data['total'],0)
        self.assertEqual(self.lens_read(user=self.recipient).data['domains'],[])
        self.assertEqual(self.issue(disc,self.terms(purpose='discovery',fields=['kind','uri'])).status_code,201)
        r=self.discover(q); self.assertEqual(r.status_code,200,r.data)
        self.assertEqual(r.data['total'],1)
        domain=r.data['results'][0]['domains'][0]
        self.assertEqual(domain['score'],'0.6200')
        self.assertEqual(domain['sources'][0]['calculation_grant_ids'],[str(calc)])
        self.assertEqual(domain['sources'][0]['discovery_grant_ids'],[str(disc)])
        self.assertNotIn('valuations',str(r.data)); self.assertFalse(r.data['smart_vote_eligible'])
        self.assertEqual(self.discover({**q,'min_score':.7}).data['total'],0)
        cfg=lens_config(); cfg['weights']=dict(quality=100,expertise=0,frequency=0)
        self.assertEqual(self.discover({**q,'lens':cfg,'min_score':.7}).data['results'][0]['domains'][0]['score'],'0.8000')
        self.assertEqual(self.consent('delete',record_id=calc).status_code,200)
        self.assertEqual(self.discover(q).data['total'],0)
        self.assertEqual(self.discover(query(knowledge_refs=[KNOWLEDGE])).data['total'],1)
        with world_db_scope(self.a): self.assertEqual(UserExpertiseScore.objects.count(),0)

    def test_discovery_identity_scope_and_revision_live(self):
        from .test_discovery_query import query
        from .test_expertise_lens import lens_config
        self.lens_fixture(linked=True)
        with world_db_scope(self.a):
            org=RatingAccessScope.objects.create(key='discovery-maintenance',name='Maintenance')
            RatingScopeSubject.objects.create(scope=org,user=self.owner)
            membership=RatingScopeSubject.objects.create(scope=org,user=self.recipient)
        d=uuid4(); c=uuid4()
        terms=self.terms(purpose='discovery',fields=['kind','uri']); terms['organization_scope_id']=org.pk
        self.assertEqual(self.issue(d,terms).status_code,201)
        self.assertEqual(self.issue(c,self.terms(purpose='calculation')).status_code,201)
        q=query(domain_codes=['0715'],lens=lens_config())
        self.assertEqual(self.discover(q).data['total'],0) # do not bridge contexts
        calc=self.terms(purpose='calculation'); calc['organization_scope_id']=org.pk
        self.assertEqual(self.issue(uuid4(),calc).status_code,201)
        q['organization_scope_id']=org.pk
        self.assertEqual(self.discover(q).data['total'],1)
        with world_db_scope(self.a):
            ConfidentialitySetting.objects.create(user=self.owner,level='pseudonym')
        r=self.discover(q).data['results'][0]
        self.assertEqual(r['identity']['level'],'pseudonym'); self.assertNotIn('user_id',r['identity'])
        self.assertNotIn('fixture-owner',str(r)); self.assertEqual(r['person_key'],self.discover(q).data['results'][0]['person_key'])
        with world_db_scope(self.a): ConfidentialitySetting.objects.filter(user=self.owner).update(level='anonymous')
        self.assertEqual(self.discover(q).data['total'],0)
        with world_db_scope(self.a):
            ConfidentialitySetting.objects.filter(user=self.owner).update(level='public')
            RatingScopeSubject.objects.filter(pk=membership.pk).update(active=False)
        self.assertEqual(self.discover(q).data['total'],0)
        with world_db_scope(self.a): RatingScopeSubject.objects.filter(pk=membership.pk).update(active=True)
        self.assertEqual(self.discover(q).data['total'],1)
        self.assertEqual(self.put(2).status_code,200)
        self.assertEqual(self.discover(q).data['total'],0)
        self.assertEqual(self.discover(q,actor=self.staff).status_code,403)
        self.assertEqual(self.discover(q,anonymous=True).status_code,403)
        self.assertEqual(self.discover(q,runtime=None).status_code,403)

    def test_discovery_rank_count_page_after_permissions(self):
        from .test_discovery_query import query
        from .test_expertise_lens import lens_config
        _,data=self.lens_fixture()
        high=uuid4(); data['valuations']=[{**v,'value':100} for v in data['valuations']]
        self.assertEqual(self.comp_put(data=data,user=self.staff,record_id=high).status_code,201)
        low_d=uuid4(); low_c=uuid4()
        self.assertEqual(self.issue(low_d,self.terms(purpose='discovery',fields=['kind','uri'])).status_code,201)
        self.assertEqual(self.issue(low_c,self.terms(purpose='calculation')).status_code,201)
        high_d,high_c=uuid4(),uuid4()
        t=self.terms(purpose='calculation'); t['resource_id']=str(high)
        self.assertEqual(self.consent('put',record_id=high_c,command=t,user=self.staff).status_code,201)
        q=query(domain_codes=['0715'],lens=lens_config(),limit=1)
        r=self.discover(q).data
        self.assertEqual(r['total'],1); self.assertEqual(r['results'][0]['identity']['user_id'],self.owner.pk)
        t=self.terms(purpose='discovery',fields=['kind','uri']); t['resource_id']=str(high)
        self.assertEqual(self.consent('put',record_id=high_d,command=t,user=self.staff).status_code,201)
        r=self.discover(q).data
        self.assertEqual(r['total'],2); self.assertEqual(r['next_offset'],1)
        self.assertEqual(r['results'][0]['identity']['user_id'],self.staff.pk)
        self.assertEqual(r['results'][0]['domains'][0]['score'],'1.0000')
        r2=self.discover({**q,'offset':1}).data
        self.assertEqual(r2['total'],2); self.assertEqual(r2['results'][0]['identity']['user_id'],self.owner.pk)
        self.assertIsNone(r2['next_offset'])
        self.assertEqual(self.consent('delete',record_id=high_d,user=self.staff).status_code,200)
        r=self.discover(q).data
        self.assertEqual(r['total'],1); self.assertEqual(r['results'][0]['identity']['user_id'],self.owner.pk)
        with patch('konnaxion.ekoh.services.expertise_discovery.timezone.now',return_value=timezone.now()+timedelta(hours=2)):
            self.assertEqual(self.discover(q).data['total'],0)
        with world_db_scope(self.a): self.assertEqual(UserExpertiseScore.objects.count(),0)

    def test_dossier_context_own_identity_and_world(self):
        reply = self.call(runtime=self.a, collection='context', detail=False)
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(reply.data, {'owner_id': self.owner.pk, 'world_id': self.a.world_id, 'release_id': self.a.release_id})
        other = self.call(runtime=self.b, user=self.recipient, collection='context', detail=False)
        self.assertEqual(other.status_code, 200)
        self.assertEqual(other.data['owner_id'], self.recipient.pk)
        self.assertEqual(other.data['release_id'], self.b.release_id)
        self.assertEqual(self.call(collection='context', detail=False).status_code, 403)
        self.assertEqual(self.call(runtime=self.a, collection='context', detail=False, actor=self.recipient).status_code, 403)
        self.assertIn(self.call(runtime=self.a, collection='context', detail=False, anonymous=True).status_code, (401, 403))
