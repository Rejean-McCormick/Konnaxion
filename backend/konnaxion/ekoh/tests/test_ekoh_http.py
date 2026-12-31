"""GC3b: HTTP request/response integration, real sessions/CSRF/World resolver.

No force_authenticate, runtime injection, bypass of schema readiness, or real
personal data. The Django test client executes actual middleware, but does not
exercise a live browser, reverse proxy, OIDC/MFA, or the full host router.
"""
import json
from datetime import timedelta
from decimal import Decimal
from unittest import skipUnless
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection, transaction
from django.test import Client, TransactionTestCase
from django.utils import timezone

from konnaxion.ekoh.catalog.domains import BROADER, ISCED, TYPE
from konnaxion.ekoh.catalog.models import Release, Concept, Edge
from konnaxion.ekoh.models.experience import ExperienceRevision
from konnaxion.ekoh.models.scores import UserExpertiseScore
from konnaxion.ekoh.models.taxonomy import ExpertiseCategory
from konnaxion.ekoh.services.source_contracts import MAX_BYTES
from konnaxion.worlds.db import world_db_scope
from konnaxion.worlds.models import Universe, World, WorldMembership, WorldRelease, WorldPersona, WorldPersonaBridge
from konnaxion.worlds.resolver import runtime_from_release
from konnaxion.worlds.runtime import get_world_runtime
from konnaxion.worlds.services.schema import provision_release_schemas, validate_release_schemas, _runtime_guard_cached
from .test_source_contracts import sample_rows, KNOWLEDGE
from .test_experience_input import declaration
from .test_competence_input import competence
from .test_expertise_lens import lens_config, measurements
from .test_discovery_query import query


@skipUnless(getattr(settings, 'EKOH_HTTP_QUALIFICATION', False), 'isolated HTTP settings only')
class EkoHHTTPTests(TransactionTestCase):
    schemas = ('gc3b_domain_a', 'gc3b_aux_a', 'gc3b_domain_b', 'gc3b_aux_b')
    password = 'gc3b-fixture-password'

    def setUp(self):
        self.assertEqual(settings.AUTH_USER_MODEL, 'users.User')
        self.assertEqual(connection.settings_dict['NAME'], 'test_ekoh_lot02')
        self.addCleanup(self.drop_schemas)
        _runtime_guard_cached.cache_clear()
        User = get_user_model()
        self.owner = User.objects.create_user(username='http-owner', password=self.password)
        self.reader = User.objects.create_user(username='http-reader', password=self.password)
        self.staff = User.objects.create_user(username='http-staff', password=self.password,
                                             is_staff=True, is_superuser=True)
        self.klone = User.objects.create_user(username='http-klone', password=self.password, is_klone=True)
        self.service = User.objects.create_user(username='http-service', password=self.password, account_type='service')
        universe = Universe.objects.create(key='fixture', title='HTTP fixture', visibility='public', created_by=self.owner)
        self.releases = {}
        for key in ('a', 'b'):
            world = World.objects.create(universe=universe, key=key, title=key, visibility='private', created_by=self.owner)
            release = WorldRelease.objects.create(world=world, release_number=1, status='building',
                         domain_schema=f'gc3b_domain_{key}', ekoh_schema=f'gc3b_aux_{key}')
            report = provision_release_schemas(release)
            release.domain_migration_fingerprint = report.domain_migration_fingerprint
            release.ekoh_migration_fingerprint = report.auxiliary_migration_fingerprint
            release.fixture_checksum = report.fixture_checksum
            release.status = 'current'
            release.save()
            world.current_release = release
            world.save(update_fields=['current_release'])
            checks = validate_release_schemas(release)
            self.assertTrue(checks['ok'], checks)
            self.releases[key] = release
            for user in (self.reader, self.klone, self.service):
                WorldMembership.objects.create(world=world, user=user, role='viewer')
        release = Release.objects.create(version='1.2.1', archive_sha256='a'*64, turtle_sha256='b'*64,
            ontology_sha256='c'*64, projection_format='test', report={}, active=True)
        for uri, (kind, status, types) in sample_rows().items():
            concept = Concept.objects.create(release=release, uri=uri, kind=kind, status=status)
            for typ in types:
                Edge.objects.create(concept=concept, predicate=TYPE, target=typ)
        Edge.objects.create(concept=Concept.objects.get(release=release, uri=KNOWLEDGE), predicate=BROADER, target=ISCED+'0715')
        with world_db_scope(runtime_from_release(self.releases['a'])):
            self.category = ExpertiseCategory.objects.create(code='0715', name='Fixture mechanics', depth=3, path='07.071.0715')
        self.id = uuid4()
        self.owner_client = self.login(self.owner)
        self.reader_client = self.login(self.reader)
        self.staff_client = self.login(self.staff)

    def drop_schemas(self):
        _runtime_guard_cached.cache_clear()
        with connection.cursor() as cursor:
            for schema in self.schemas:
                cursor.execute(f'DROP SCHEMA IF EXISTS {schema} CASCADE')

    def tearDown(self):
        self.drop_schemas()

    def _fixture_teardown(self):
        self.drop_schemas()
        # Legacy global migration tables reference the real public users_user.
        # Expose both sides of the FK only during test cleanup, as in GC2a-Fix01.
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('SET LOCAL search_path TO ekoh_smartvote, public')
            tables = set(connection.introspection.django_table_names(only_existing=True))
            required = {'users_user', 'confidentiality_setting', 'ekoh_experience_revision',
                        'ekoh_competence_revision', 'ekoh_experience_consent', 'vote', 'consultation'}
            self.assertTrue(required <= tables, sorted(required - tables))
            super()._fixture_teardown()

    def login(self, user):
        client = Client(enforce_csrf_checks=True)
        self.assertTrue(client.login(username=user.username, password=self.password))
        self.assertEqual(client.get('/_fixture/csrf/').status_code, 200)
        self.assertIn(settings.CSRF_COOKIE_NAME, client.cookies)
        return client

    def api(self, client, method, endpoint, *, world='a', payload=None, raw=None, csrf=True,
            status=200, content_type='application/json', scoped=True):
        base = f'/api/u/fixture/w/{world}/v1/ekoh/' if scoped else '/api/v1/ekoh/'
        headers = {'HTTP_X_CSRFTOKEN': client.cookies[settings.CSRF_COOKIE_NAME].value} if csrf and method != 'get' else {}
        if method in ('put', 'post'):
            response = getattr(client, method)(base+endpoint, raw if raw is not None else json.dumps(payload),
                                                content_type=content_type, **headers)
        else:
            response = getattr(client, method)(base+endpoint, **headers)
        self.assertEqual(response.status_code, status, response.content[:1000])
        self.assertIsNone(get_world_runtime(), 'runtime escaped the HTTP request')
        # Successful/handler responses must remain private and pinned to the real URL scope.
        if 200 <= status < 300:
            self.assertIn('X-Konnaxion-World', response)
        if 'X-Konnaxion-World' in response:
            self.assertEqual(response['X-Konnaxion-World'], world)
            self.assertEqual(response['X-Konnaxion-World-Release-Id'], str(self.releases[world].pk))
            self.assertEqual(response['Cache-Control'], 'private, no-store')
        return response.json()

    def create_experience(self):
        return self.api(self.owner_client, 'put', f'me/experiences/{self.id}/', status=201,
                        payload={'revision':1,'declaration':declaration()})

    def grant(self, purpose, recipient, fields):
        gid = uuid4(); now = timezone.now()
        self.api(self.owner_client, 'put', f'me/consents/{gid}/', status=201,
                 payload={'format':'ekoh.consent/1', 'resource_type':'competence','resource_id':str(self.id),
                    'revision':1,'recipient_id':recipient.pk,'purpose':purpose,'fields':fields,
                    'starts_at':(now-timedelta(minutes=1)).isoformat(), 'expires_at':(now+timedelta(hours=1)).isoformat()})
        return gid

    def test_http_session_csrf_and_scope(self):
        endpoint = f'me/experiences/{self.id}/'
        cmd = {'revision':1,'declaration':declaration()}
        anon = Client(enforce_csrf_checks=True)
        self.api(anon, 'get', 'me/context/', status=403)
        self.api(self.owner_client, 'get', 'me/context/', status=400, scoped=False)
        context = self.api(self.owner_client, 'get', 'me/context/')
        self.assertEqual(context['owner_id'], self.owner.pk)
        legacy = self.owner_client.get('/api/w/a/v1/ekoh/me/context/')
        self.assertEqual(legacy.status_code, 200, legacy.content[:1000])
        self.assertEqual(legacy.json(), context)
        self.assertEqual(legacy['Cache-Control'], 'private, no-store')
        self.assertEqual(legacy['X-Konnaxion-World-Release-Id'], str(self.releases['a'].pk))
        self.api(self.owner_client, 'put', endpoint, payload=cmd, csrf=False, status=403)
        self.api(self.owner_client, 'get', endpoint, status=404)
        self.api(self.owner_client, 'put', endpoint, raw='{"revision":1,"revision":2}', status=400)
        self.api(self.owner_client, 'put', endpoint, raw='bad', content_type='text/plain', status=415)
        self.api(self.owner_client, 'put', endpoint, payload={**cmd, 'owner_id':self.reader.pk}, status=400)
        self.create_experience()
        self.assertEqual(self.api(self.owner_client, 'put', endpoint, payload=cmd)['operation'], 'replay')
        self.api(self.reader_client, 'get', endpoint, status=404)
        self.api(self.staff_client, 'get', endpoint, status=404)
        self.api(self.owner_client, 'get', endpoint, world='b', status=404)
        self.assertEqual(self.api(self.owner_client, 'get', 'me/experiences/', world='b')['results'], [])
        # Existing sessions for non-human/synthetic principals cannot gain dossier access.
        for user in (self.klone, self.service):
            client = Client(enforce_csrf_checks=True)
            client.force_login(user)  # deliberately simulate an already-established session, not login policy
            self.api(client, 'get', 'me/context/', status=403)
        # Actual View As endpoint and session state (no runtime/actor injection).
        persona = WorldPersona.objects.create(world=self.releases['a'].world, source_key='fixture-actor',
                      display_name='Fixture actor', bridge_user=self.klone)
        WorldPersonaBridge.objects.create(persona=persona, release=self.releases['a'], bridge_user=self.klone,
                                          display_name='Fixture actor')
        path = '/api/u/fixture/w/a/runtime/view-as/'
        token = self.owner_client.cookies[settings.CSRF_COOKIE_NAME].value
        response = self.owner_client.post(path, json.dumps({'persona_id':persona.pk}), content_type='application/json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200, response.content[:1000])
        self.api(self.owner_client, 'get', 'me/context/', status=403)
        response = self.owner_client.post(path, json.dumps({'persona_id':None}), content_type='application/json', HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200, response.content[:1000])
        self.assertEqual(self.api(self.owner_client, 'get', 'me/context/')['owner_id'], self.owner.pk)
        with world_db_scope(runtime_from_release(self.releases['a'])):
            self.assertEqual(ExperienceRevision.objects.count(), 1)

    def test_http_end_to_end_consent_lens_discovery_and_smart_vote_boundary(self):
        from konnaxion.smart_vote.models import Consultation, ConsultationRelevance, Vote, VoteResult
        from konnaxion.smart_vote.services.weight_calculator import get_weight, clear_weight_caches
        self.create_experience()
        d = competence(); d.update(kind='knowledge', uri=KNOWLEDGE, note='fixture-private-note',
            experience={'experience_id':str(self.id),'revision':1},
            valuations=measurements(timezone.now().date().isoformat()))
        self.api(self.owner_client, 'put', f'me/competences/{self.id}/', status=201,
                 payload={'revision':1,'declaration':d})
        with world_db_scope(runtime_from_release(self.releases['a'])):
            c = Consultation.objects.create(title='Fixture consultation')
            ConsultationRelevance.objects.create(consultation=c, category=self.category, weight='1.0')
            UserExpertiseScore.objects.create(user=self.owner, category=self.category, raw_score='0.2500',weighted_score='0.2500')
            clear_weight_caches()
            before = get_weight(self.owner.pk,c.pk)
            self.assertEqual(before, Decimal('1.2500'))
            votes = (Vote.objects.count(), VoteResult.objects.count())
        def read():
            return self.api(self.owner_client, 'post', 'me/expertise-reading/', payload=lens_config())
        def search():
            return self.api(self.reader_client, 'post', 'me/expertise-discovery/',
                            payload=query(domain_codes=['0715'], lens=lens_config(), min_score=.6))
        self.assertEqual(read()['domains'], [])
        self.assertEqual(search()['total'],0)
        gself = self.grant('calculation',self.owner,['kind','uri','valuations'])
        r = read(); self.assertEqual(r['domains'][0]['score'],'0.6200')
        self.assertEqual(r['reading_sha256'],read()['reading_sha256'])
        self.assertFalse(r['smart_vote_eligible'])
        calc = self.grant('calculation',self.reader,['kind','uri','valuations'])
        self.assertEqual(search()['total'],0)
        disc = self.grant('discovery',self.reader,['kind','uri'])
        result = search(); self.assertEqual(result['total'],1)
        self.assertEqual(result['results'][0]['domains'][0]['score'],'0.6200')
        self.assertNotIn('valuations',json.dumps(result))
        self.assertNotIn('fixture-private-note',json.dumps(result))
        self.api(self.reader_client,'get',f'me/competences/{self.id}/',status=404)
        consult = self.grant('consultation',self.reader,['kind','uri','valuations'])
        shared = self.api(self.reader_client,'get',f'shared/consultation/{consult}/')
        self.assertEqual(set(shared['content']),{'esco_release','kind','uri','valuations'})
        self.assertNotIn('evidence_refs',json.dumps(shared))
        self.api(self.staff_client,'get',f'shared/consultation/{consult}/',status=404)
        self.api(self.reader_client,'get',f'shared/discovery/{consult}/',status=404)
        self.api(self.reader_client,'delete',f'me/consents/{consult}/',status=404)
        self.api(self.owner_client,'delete',f'me/consents/{consult}/',csrf=False,status=403)
        self.api(self.owner_client,'delete',f'me/consents/{consult}/')
        self.api(self.reader_client,'get',f'shared/consultation/{consult}/',status=404)
        WorldMembership.objects.filter(world=self.releases['a'].world,user=self.reader).update(is_active=False)
        self.api(self.reader_client,'get',f'shared/discovery/{disc}/',status=403)
        WorldMembership.objects.filter(world=self.releases['a'].world,user=self.reader).update(is_active=True)
        self.assertEqual(search()['total'],1)
        self.api(self.owner_client,'delete',f'me/consents/{calc}/')
        self.assertEqual(search()['total'],0)
        self.api(self.owner_client,'put',f'me/experiences/{self.id}/',payload={'revision':2,'withdrawn':True})
        self.assertEqual(read()['domains'],[])
        self.api(self.reader_client,'get',f'shared/discovery/{disc}/',status=404)
        self.api(self.owner_client,'delete',f'me/consents/{gself}/')
        with world_db_scope(runtime_from_release(self.releases['a'])):
            clear_weight_caches()
            self.assertEqual(get_weight(self.owner.pk,c.pk),before)
            self.assertEqual(UserExpertiseScore.objects.count(),1)
            self.assertEqual(UserExpertiseScore.objects.get().weighted_score,Decimal('0.2500'))
            self.assertEqual((Vote.objects.count(),VoteResult.objects.count()),votes)

    def test_fakeplant_training_video_camera_discovery_and_revocation(self):
        camera = 'http://data.europa.eu/esco/skill/10cade4f-df4d-4408-8924-5994976fc798'
        self.owner.name = 'Karim'
        self.owner.save(update_fields=['name'])
        WorldMembership.objects.create(world=self.releases['a'].world, user=self.staff, role='viewer')

        vocabulary = self.reader_client.get(
            '/api/u/fixture/w/a/v1/ekoh/catalogue/',
            {'q': camera, 'kind': 'know-how', 'version': '1.2.1'},
        )
        self.assertEqual(vocabulary.status_code, 200, vocabulary.content[:1000])
        self.assertEqual(vocabulary['X-Konnaxion-World'], 'a')
        self.assertEqual(vocabulary['X-Konnaxion-World-Release-Id'], str(self.releases['a'].pk))
        self.assertIsNone(get_world_runtime())
        selected = next(row for row in vocabulary.json()['results'] if row['uri'] == camera)
        self.assertEqual(selected['status'], 'released')

        experience = declaration()
        experience.update(
            context={'kind': 'volunteering', 'organization_label': 'Club sportif de quartier'},
            task='Filmer un match de quartier',
            contribution='Cadrage et suivi du jeu au bord du terrain',
            outcome='Match enregistré depuis le bord du terrain',
            semantic_refs={'occupation_refs': [], 'skill_refs': [camera], 'knowledge_refs': []},
        )
        self.api(self.owner_client, 'put', f'me/experiences/{self.id}/', status=201,
                 payload={'revision': 1, 'declaration': experience})
        skill = competence()
        skill.pop('evidence_refs')
        skill.update(uri=camera, experience={'experience_id': str(self.id), 'revision': 1})
        skill['valuations'][0]['context'] = 'Match en extérieur avec une caméra sur trépied'
        self.api(self.owner_client, 'put', f'me/competences/{self.id}/', status=201,
                 payload={'revision': 1, 'declaration': skill})

        def search(client):
            return self.api(client, 'post', 'me/expertise-discovery/',
                            payload=query(skill_refs=[camera], locale='fr'))

        self.assertEqual(search(self.reader_client)['total'], 0)
        grant = self.grant('discovery', self.reader, ['kind', 'uri'])
        result = search(self.reader_client)
        self.assertEqual(result['total'], 1)
        self.assertEqual(result['results'][0]['identity']['display_name'], 'Karim')
        self.assertEqual(result['results'][0]['matches'][0]['uri'], camera)
        self.assertNotIn('Club sportif', json.dumps(result))
        self.assertNotIn('trépied', json.dumps(result, ensure_ascii=False))
        self.assertEqual(search(self.staff_client)['total'], 0)
        self.api(self.staff_client, 'get', f'shared/discovery/{grant}/', status=404)

        self.api(self.owner_client, 'delete', f'me/consents/{grant}/')
        self.assertEqual(search(self.reader_client)['total'], 0)
        self.api(self.reader_client, 'get', f'shared/discovery/{grant}/', status=404)

    def test_http_post_strict_json_and_session_csrf(self):
        # SessionAuthentication accesses request.POST on POST while checking
        # CSRF. Both endpoints must reuse the same strict DRF parse, without
        # falling back to permissive JSON or rereading the consumed stream.
        cases = (
            ('me/expertise-reading/', lens_config(), 'domains', []),
            ('me/expertise-discovery/', query(domain_codes=['0715'], lens=lens_config()), 'total', 0),
        )
        for endpoint, payload, key, expected in cases:
            with self.subTest(endpoint=endpoint):
                self.assertEqual(self.api(self.owner_client, 'post', endpoint, payload=payload)[key], expected)
                self.api(self.owner_client, 'post', endpoint, payload=payload, csrf=False, status=403)
                for raw, code in (
                    ('{"format":1,"format":2}', 'duplicate_json_key'),
                    ('{"x":NaN}', 'nonfinite_json_number'),
                    ('{"x":1e999}', 'nonfinite_json_number'),
                    (' ' * (MAX_BYTES + 1), 'json_size_limit'),
                ):
                    with self.subTest(code=code):
                        result = self.api(self.owner_client, 'post', endpoint, raw=raw, status=400)
                        self.assertEqual(result['code'], code)
                self.api(self.owner_client, 'post', endpoint, raw='bad', content_type='text/plain', status=415)
                self.assertEqual(self.api(self.owner_client, 'post', endpoint, payload=payload)[key], expected)

    def test_legacy_private_schema_recovery_creates_new_release_only(self):
        # This fixture is guarded by EKOH_HTTP_QUALIFICATION and the isolated
        # test_ekoh_lot02 database assertion in setUp. Never run against live DB.
        from konnaxion.worlds.services.builder import recover_legacy_private_release, clone_release_state, WorldBuildError
        from konnaxion.worlds.services.naming import release_schema_names
        from konnaxion.worlds.services.provisioning import migration_fingerprint, AUXILIARY_MIGRATION_APPS
        from konnaxion.worlds.services.schema import write_canary, assert_non_clonable_tables_empty
        from config import worlds_recovery_personas as adapter
        from konnaxion.ethikos.models_demo import DemoScenarioImport
        from konnaxion.ekoh.models.scores import UserEthicsScore
        from konnaxion.ekoh.models.access import RatingVisibilitySetting
        from konnaxion.ethikos.models import EthikosCategory, EthikosTopic, EthikosArgument
        source = self.releases['a']
        user = get_user_model().objects.create_user(username='recovery-bridge', is_klone=True)
        persona = WorldPersona.objects.create(world=source.world,source_key='recovery-actor',bridge_user=user,display_name='Recovery fixture')
        WorldPersonaBridge.objects.create(persona=persona,release=source,bridge_user=user,display_name=persona.display_name)
        with world_db_scope(runtime_from_release(source)):
            UserEthicsScore.objects.create(user=user,ethical_score=Decimal('0.5'))
            UserExpertiseScore.objects.create(user=user,category=self.category,raw_score=1,weighted_score=1)
            RatingVisibilitySetting.objects.create(user=user,visibility='private')
            category = EthikosCategory.objects.create(name='Recovery category')
            topic = EthikosTopic.objects.create(title='Recovery topic',description='Fixture',category=category,created_by=user)
            EthikosArgument.objects.create(topic=topic,user=user,content='Recovery argument')
            for kind in ('user','ekoh_ethics_score'):
                DemoScenarioImport.objects.create(scenario_key='recovery-fixture',object_type=kind,object_id=user.pk,source_key='recovery-actor')
        tables = frozenset({
            'ekoh_competence_revision', 'ekoh_experience_consent',
            'ekoh_experience_revision', 'ekoh_native_dossier_revision',
        })
        leaf = frozenset({'ekoh.0007_native_dossier_revision'})
        self.schemas += release_schema_names(source.world.key, 2)
        q = connection.ops.quote_name
        with connection.cursor() as cursor:
            for table in sorted(tables):
                cursor.execute(f'DROP TABLE {q(source.ekoh_schema)}.{q(table)}')
            cursor.execute(f'DELETE FROM {q(source.ekoh_schema)}.django_migrations WHERE app=%s AND name=ANY(%s)',
                           ['ekoh', ['0004_experience_revision', '0005_competence_revision',
                                     '0006_experience_consent', '0007_native_dossier_revision']])
        source.ekoh_migration_fingerprint = migration_fingerprint(schema=source.ekoh_schema, app_labels=AUXILIARY_MIGRATION_APPS)
        source.save(update_fields=['ekoh_migration_fingerprint'])
        write_canary(schema=source.ekoh_schema,world_id=source.world_id,release_id=source.id,
                     schema_kind='auxiliary',seed_checksum=source.seed_checksum,
                     migration_fingerprint=source.ekoh_migration_fingerprint)
        gap = validate_release_schemas(source)
        self.assertFalse(gap['ok'])
        self.assertEqual(frozenset(gap['auxiliary_missing_tables']), tables)
        self.assertEqual(frozenset(gap['auxiliary_missing_migrations']), leaf)
        with self.assertRaises(WorldBuildError):
            clone_release_state(source=source,target_world=source.world)
        with self.assertRaises(WorldBuildError):
            recover_legacy_private_release(source=source,expected_tables=tables,expected_migrations=leaf)
        expected = adapter.inspect_source(source)
        target = recover_legacy_private_release(source=source,expected_tables=tables,expected_migrations=leaf,
                                                persona_adapter=adapter.remap_recovery)
        self.assertEqual(adapter.verify_alignment(source,target,expected), {'bridges':1,'references':7})
        new_user = WorldPersonaBridge.objects.get(persona=persona,release=target).bridge_user
        self.assertNotEqual(new_user.pk,user.pk)
        persona.refresh_from_db()
        self.assertEqual(persona.bridge_user_id,user.pk)
        with world_db_scope(runtime_from_release(target)):
            self.assertTrue(UserEthicsScore.objects.filter(user=new_user).exists())
            self.assertFalse(UserEthicsScore.objects.filter(user=user).exists())
            self.assertTrue(UserExpertiseScore.objects.filter(user=new_user).exists())
            self.assertTrue(RatingVisibilitySetting.objects.filter(user=new_user,visibility='private').exists())
            self.assertTrue(EthikosTopic.objects.filter(created_by=new_user,title='Recovery topic').exists())
            self.assertTrue(EthikosArgument.objects.filter(user=new_user,content='Recovery argument').exists())
            self.assertEqual(set(DemoScenarioImport.objects.values_list('object_id',flat=True)),{new_user.pk})
        with world_db_scope(runtime_from_release(source)):
            self.assertTrue(UserEthicsScore.objects.filter(user=user).exists())
            self.assertTrue(UserExpertiseScore.objects.filter(user=user).exists())
            self.assertTrue(RatingVisibilitySetting.objects.filter(user=user,visibility='private').exists())
            self.assertTrue(EthikosTopic.objects.filter(created_by=user,title='Recovery topic').exists())
            self.assertTrue(EthikosArgument.objects.filter(user=user,content='Recovery argument').exists())
            self.assertEqual(set(DemoScenarioImport.objects.values_list('object_id',flat=True)),{user.pk})
        self.assertNotEqual(source.id,target.id)
        self.assertEqual(target.parent_release_id,source.id)
        self.assertEqual(target.status,WorldRelease.STATUS_READY)
        self.assertEqual(World.objects.get(pk=source.world_id).current_release_id,source.id)
        self.assertFalse(validate_release_schemas(source)['ok'])
        self.assertTrue(validate_release_schemas(target)['ok'])
        assert_non_clonable_tables_empty(target.ekoh_schema)
        with world_db_scope(runtime_from_release(target)):
            self.assertTrue(ExpertiseCategory.objects.filter(code='0715').exists())

    def test_clone_private_rows_never_transferred(self):
        from konnaxion.ekoh.models.competence import CompetenceRevision
        from konnaxion.ekoh.models.consent import ExperienceConsent
        from konnaxion.worlds.services.builder import clone_release_state, promote_release
        from konnaxion.worlds.services.naming import release_schema_names
        from konnaxion.worlds.services.snapshots import create_snapshot, restore_snapshot
        from konnaxion.worlds.services.schema import non_clonable_tables

        source = self.releases['a']
        models = (ExperienceRevision, CompetenceRevision, ExperienceConsent)
        tables = {m._meta.db_table for m in models}
        self.assertTrue(tables <= non_clonable_tables())
        self.create_experience()
        d = competence(); d.update(kind='knowledge', uri=KNOWLEDGE,
            note='private clone sentinel', experience={'experience_id':str(self.id),'revision':1},
            valuations=measurements(timezone.now().date().isoformat()))
        self.api(self.owner_client, 'put', f'me/competences/{self.id}/', status=201,
                 payload={'revision':1,'declaration':d})
        active = self.grant('discovery', self.reader, ['kind','uri'])
        revoked = self.grant('consultation', self.reader, ['kind','uri','valuations'])
        self.api(self.owner_client, 'delete', f'me/consents/{revoked}/')
        self.api(self.reader_client, 'get', f'shared/discovery/{active}/')
        self.api(self.owner_client, 'put', f'me/experiences/{self.id}/',
                 payload={'revision':2,'withdrawn':True})
        # Direct physical reads deliberately ignore owner/world/release filters.
        def counts(release):
            with connection.cursor() as cursor:
                result = []
                for model in models:
                    cursor.execute(f'SELECT count(*) FROM {connection.ops.quote_name(release.ekoh_schema)}.'
                                   f'{connection.ops.quote_name(model._meta.db_table)}')
                    result.append(cursor.fetchone()[0])
                return result
        self.assertEqual(counts(source), [2,1,2])
        target = World.objects.create(universe=source.world.universe, key='gc3c-fork',
                   title='Public fork fixture', visibility='public', created_by=self.owner)
        self.schemas += release_schema_names(target.key, 1)
        self.schemas += tuple(schema for number in (2,3,4) for schema in release_schema_names(source.world.key, number))
        fork = clone_release_state(source=source, target_world=target, actor=self.owner, reason='fork')
        promote_release(world=target, release=fork, actor=self.owner)
        # Refresh to avoid a stale current_release cache in the snapshot input.
        world = World.objects.get(pk=source.world_id)
        snapshot = create_snapshot(world=world, label='no private data', actor=self.owner)
        restored = restore_snapshot(snapshot=snapshot, actor=self.owner)
        rollback = clone_release_state(source=source, target_world=world, actor=self.owner, reason='rollback')
        for release in (fork,snapshot.frozen_release,restored,rollback):
            self.assertEqual(counts(release), [0,0,0])
            self.assertTrue(validate_release_schemas(release)['ok'])
            with world_db_scope(runtime_from_release(release)):
                self.assertTrue(ExpertiseCategory.objects.filter(code='0715').exists())
        self.assertEqual(counts(source), [2,1,2])

    def test_clone_policy_rejects_dirty_target_and_cross_plane_dependency(self):
        from konnaxion.worlds.services.schema import (
            copy_schema_data, validate_clone_row_policy, WorldSchemaNotReady,
        )
        source, target = self.releases['a'], self.releases['b']
        self.create_experience()
        self.api(self.owner_client, 'put', f'me/experiences/{self.id}/', world='b', status=201,
                 payload={'revision':1,'declaration':declaration()})
        with self.assertRaisesRegex(WorldSchemaNotReady, 'non-clonable rows'):
            copy_schema_data(source.ekoh_schema, target.ekoh_schema)
        with world_db_scope(runtime_from_release(target)):
            self.assertEqual(ExperienceRevision.objects.count(), 1)
            self.assertFalse(ExpertiseCategory.objects.filter(code='0715').exists())
        with connection.cursor() as cursor:
            cursor.execute(f'CREATE TABLE {source.domain_schema}.clone_dependency ('
                           f'private_id bigint REFERENCES {source.ekoh_schema}.ekoh_experience_revision(id))')
        with self.assertRaisesRegex(WorldSchemaNotReady, 'retained table references'):
            validate_clone_row_policy((source.domain_schema, source.ekoh_schema))
        with connection.cursor() as cursor:
            cursor.execute(f'DROP TABLE {source.domain_schema}.clone_dependency')

    def test_http_schema_guard_and_no_fallback(self):
        self.create_experience()
        self.api(self.owner_client,'get','me/context/',world='b')
        with connection.cursor() as cursor:
            cursor.execute('DROP TABLE gc3b_aux_b.ekoh_experience_revision')
        # Cached Worlds readiness may still be positive; EkoH guard remains live.
        self.api(self.owner_client,'get','me/experiences/',world='b',status=503)
        _runtime_guard_cached.cache_clear()
        result = self.api(self.owner_client,'get','me/experiences/',world='b',status=503)
        self.assertEqual(result['error'],'WORLD_SCHEMA_NOT_READY')
        # Other World stays healthy; no leak across request contexts.
        self.assertEqual(self.api(self.owner_client,'get',f'me/experiences/{self.id}/')['revision'],1)
