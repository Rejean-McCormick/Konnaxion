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

    def test_typed_search_navigation_and_direct_domains(self):
        from .domains import BASE, BROADER, ISCED, KNOWLEDGE, TYPE
        from .navigation import UnknownConcept, domain_coverage, relations, resolve_domains
        from konnaxion.ekoh.tests.test_esco_projection import O1, A1

        storage.install_projection(self.stage, self.report, activate=True)
        with connection.cursor() as cursor:
            cursor.execute("UPDATE public.ekoh_catalog_concept SET status='released' WHERE uri=%s", [O1])
            for uri, predicate, target in ((S1, TYPE, KNOWLEDGE), (S2, TYPE, BASE+'skill-type/skill'),
                                           (S1, BROADER, ISCED+'0413')):
                cursor.execute('''INSERT INTO public.ekoh_catalog_edge(concept_id,predicate,target)
                    SELECT id,%s,%s FROM public.ekoh_catalog_concept WHERE release_id=%s AND uri=%s''',
                               [predicate,target,RELEASE,uri])
        for kind, query, expected in [('knowledge','equipement',S1), ('know-how','equipement',S2), ('occupation','métier',O1)]:
            self.assertEqual([r['uri'] for r in storage.search_catalogue(query=query,kind=kind)['results']], [expected])
        self.assertEqual(storage.search_catalogue(query=O1)['results'], [])
        self.assertEqual(storage.search_catalogue(query=O1,kind='occupation')['results'][0]['uri'], O1)
        with self.assertRaises(ValueError):
            storage.search_catalogue(query='test', kind='unknown')
        result = resolve_domains(uri=S1)
        self.assertEqual(result['state'], 'direct_candidate')
        self.assertEqual(result['paths'][0]['code'], '0413')
        self.assertFalse(result['score_eligible'])
        self.assertEqual(resolve_domains(uri=S2)['state'], 'not_unambiguous_knowledge')
        self.assertEqual(resolve_domains(uri=O1)['state'], 'not_skill')
        with self.assertRaises(UnknownConcept):
            resolve_domains(uri=BASE+'skill/unknown')
        r = relations(uri=O1)
        self.assertTrue(any(x['association_uri']==A1 and x['source']==O1 and x['target']==S1 for x in r['results']))
        r = relations(uri=S1, limit=1)
        self.assertEqual(r['next_offset'], 1)
        following = relations(uri=S1,version=RELEASE,limit=1,offset=1)
        self.assertNotEqual(r['results'],following['results'])
        with self.assertRaises(ValueError):
            relations(uri=S1, offset=1)
        groups = domain_coverage()['groups']
        self.assertEqual(sum(g['total'] for g in groups), 3)
        self.assertEqual(sum(g['with_compatible_path'] for g in groups), 1)
        with connection.cursor() as cursor:
            cursor.execute("UPDATE public.ekoh_catalog_concept SET status='obsolete' WHERE uri=%s", [S1])
        self.assertEqual(storage.search_catalogue(query=S1,kind='knowledge')['results'][0]['status'], 'obsolete')
        self.assertEqual(storage.search_catalogue(query='equipement',kind='knowledge')['results'], [])
        self.assertEqual(resolve_domains(uri=S1)['state'], 'historical_or_unreleased')
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute('CREATE SCHEMA ekoh_gc1_shadow')
            cursor.execute('CREATE TABLE ekoh_gc1_shadow.ekoh_catalog_edge (concept_id bigint,predicate text,target text)')
            cursor.execute('SET LOCAL search_path TO ekoh_gc1_shadow,public')
            self.assertEqual(resolve_domains(uri=S1)['paths'][0]['code'], '0413')
            self.assertEqual(storage.search_catalogue(query=S1,kind='knowledge')['results'][0]['uri'], S1)
            cursor.execute('SELECT current_schema()')
            self.assertEqual(cursor.fetchone()[0], 'ekoh_gc1_shadow')
            cursor.execute('DROP SCHEMA ekoh_gc1_shadow CASCADE')

    def test_indirect_domains_bounded_versioned_and_explainable(self):
        from .domains import BASE, BROADER, ISCED, KNOWLEDGE, TYPE
        from .indirect import MODEL, RELATION, KNOW_HOW
        from .navigation import indirect_coverage, resolve_domains
        from konnaxion.ekoh.tests.test_esco_projection import O1

        storage.install_projection(self.stage, self.report, activate=True)
        with connection.cursor() as cursor:
            def edge(uri, predicate, target):
                cursor.execute('''INSERT INTO public.ekoh_catalog_edge(concept_id,predicate,target)
                    SELECT id,%s,%s FROM public.ekoh_catalog_concept WHERE release_id=%s AND uri=%s''',
                               [predicate,target,RELEASE,uri])
            edge(S1, TYPE, KNOWLEDGE)
            edge(S2, TYPE, KNOW_HOW)
            edge(S1, BROADER, ISCED+'0413')
            # The synthetic S2 already has skos:broader S1: not a prerequisite.
            self.assertEqual(resolve_domains(uri=S2,mode='expanded')['indirect']['state'],'no_indirect_path')
            edge(S2, MODEL+'relatedEssentialSkill', S1)
            edge(S1, MODEL+'isEssentialSkillFor', S2)
            edge(S2, MODEL+'relatedOptionalSkill', O1)  # no occupation propagation
            cursor.execute('''INSERT INTO public.ekoh_catalog_association(release_id,uri,source,target,kind)
                VALUES(%s,%s,%s,%s,%s)''', [RELEASE,BASE+'relation/indirect',S2,S1,RELATION+'essential-skill'])
            # A same-URI knowledge in another release cannot supply a domain.
            cursor.execute('''INSERT INTO public.ekoh_catalog_release
                (version,archive_sha256,turtle_sha256,ontology_sha256,projection_format,report,active)
                SELECT 'other',archive_sha256,turtle_sha256,ontology_sha256,projection_format,report,false
                FROM public.ekoh_catalog_release WHERE version=%s''',[RELEASE])
            cursor.execute('''INSERT INTO public.ekoh_catalog_concept(release_id,uri,kind,status)
                VALUES('other',%s,'skill','released') RETURNING id''',[S1])
            other_id=cursor.fetchone()[0]
            cursor.execute('INSERT INTO public.ekoh_catalog_edge(concept_id,predicate,target) VALUES(%s,%s,%s),(%s,%s,%s)',
                           [other_id,TYPE,KNOWLEDGE,other_id,BROADER,ISCED+'0715'])
        direct = resolve_domains(uri=S2)
        self.assertNotIn('indirect',direct)
        result = resolve_domains(uri=S2,mode='expanded')['indirect']
        self.assertEqual(result['candidate_codes'],['0413'])
        self.assertEqual(len(result['paths']),1)
        self.assertEqual(len(result['paths'][0]['links']),3)
        self.assertFalse(result['score_eligible'])
        self.assertEqual(resolve_domains(uri=S1,mode='expanded')['indirect']['state'],'not_applicable')
        self.assertEqual(resolve_domains(uri=O1,mode='expanded')['indirect']['state'],'not_applicable')
        with self.assertRaises(ValueError):
            resolve_domains(uri=S2,mode='anything')
        from .indirect import fetch_indirect_rows
        with connection.cursor() as cursor:
            self.assertCountEqual(fetch_indirect_rows(cursor, RELEASE),
                                  fetch_indirect_rows(cursor, RELEASE, S2))
        coverage = indirect_coverage(version=RELEASE)
        self.assertEqual(coverage['released_know_how'],1)
        self.assertEqual(coverage['with_compatible_path'],1)
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute('CREATE SCHEMA ekoh_gc1b_shadow')
            cursor.execute('CREATE TABLE ekoh_gc1b_shadow.ekoh_catalog_association (uri text)')
            cursor.execute('SET LOCAL search_path TO ekoh_gc1b_shadow,public')
            self.assertEqual(resolve_domains(uri=S2,mode='expanded')['indirect'],result)
            cursor.execute('DROP SCHEMA ekoh_gc1b_shadow CASCADE')
        with connection.cursor() as cursor:
            cursor.execute("UPDATE public.ekoh_catalog_concept SET status='obsolete' WHERE release_id=%s AND uri=%s",[RELEASE,S1])
        self.assertEqual(resolve_domains(uri=S2,mode='expanded')['indirect']['state'],'no_indirect_path')
        self.assertEqual(indirect_coverage(version=RELEASE)['with_compatible_path'],0)
        with connection.cursor() as cursor:
            cursor.execute("UPDATE public.ekoh_catalog_concept SET status='released' WHERE release_id=%s AND uri=%s",[RELEASE,S1])
            edge_sql='INSERT INTO public.ekoh_catalog_edge(concept_id,predicate,target) SELECT id,%s,%s FROM public.ekoh_catalog_concept WHERE release_id=%s AND uri=%s'
            cursor.execute(edge_sql,[TYPE,KNOW_HOW,RELEASE,S1])
        self.assertEqual(resolve_domains(uri=S2,mode='expanded')['indirect']['state'],'no_indirect_path')

    def test_etf_occupation_context_and_coverage(self):
        from .domains import BROADER
        from .etf import ISCO
        from .navigation import resolve_domains
        from .occupation_context import etf_coverage
        from konnaxion.ekoh.tests.test_esco_projection import O1
        storage.install_projection(self.stage, self.report, activate=True)
        with connection.cursor() as cursor:
            cursor.execute("UPDATE public.ekoh_catalog_concept SET status='released' WHERE uri IN (%s,%s)", [O1,S2])
            cursor.execute("INSERT INTO public.ekoh_catalog_concept(release_id,uri,kind,status) VALUES(%s,%s,'isco_category','')",[RELEASE,ISCO+'7411'])
            cursor.execute("INSERT INTO public.ekoh_catalog_edge(concept_id,predicate,target) SELECT id,%s,%s FROM public.ekoh_catalog_concept WHERE release_id=%s AND uri=%s",[BROADER,ISCO+'7411',RELEASE,O1])
        result=resolve_domains(uri=O1,version=RELEASE,mode='occupation')
        self.assertEqual(result['broad_candidate_codes'],['07'])
        self.assertFalse(result['score_eligible'])
        self.assertEqual(resolve_domains(uri=O1)['state'],'not_skill')
        with self.assertRaises(ValueError): resolve_domains(uri=S1,mode='occupation')
        coverage=etf_coverage(version=RELEASE)
        self.assertEqual(coverage['occupations_with_context'],1)
        self.assertEqual(coverage['skills_linked_to_context_occupation'],1)
        self.assertEqual(coverage['skills_with_context_only'],1)
        self.assertEqual(coverage['skills_without_existing_path_or_etf_context'],1)
        self.assertFalse(coverage['score_eligible'])
        with connection.cursor() as cursor:
            cursor.execute("UPDATE public.ekoh_catalog_concept SET status='obsolete' WHERE uri=%s",[O1])
        self.assertEqual(etf_coverage(version=RELEASE)['occupations_with_context'],0)
        self.assertEqual(resolve_domains(uri=O1,mode='occupation')['state'],'historical_or_unreleased')

    def test_enrichment_sql_graph_and_transitive_isco(self):
        from .domains import BASE, BROADER, TYPE, KNOWLEDGE
        from .etf import ISCO, TRANSITIVE
        from .enrichment_service import build_from_catalogue
        from .navigation import resolve_domains
        from konnaxion.ekoh.tests.test_esco_projection import O1
        storage.install_projection(self.stage,self.report,activate=True)
        with connection.cursor() as cursor:
            cursor.execute("UPDATE public.ekoh_catalog_concept SET status='released' WHERE uri=%s",[O1])
            for uri,kind in [(ISCO+'7411','isco_category'),(BASE+'isced-f/07','isced-f_category'),(BASE+'isced-f/0713','isced-f_category')]:
                cursor.execute('INSERT INTO public.ekoh_catalog_concept(release_id,uri,kind,status) VALUES(%s,%s,%s,%s)',[RELEASE,uri,kind,'released'])
            edge_sql='INSERT INTO public.ekoh_catalog_edge(concept_id,predicate,target) SELECT id,%s,%s FROM public.ekoh_catalog_concept WHERE release_id=%s AND uri=%s'
            cursor.execute(edge_sql,[TRANSITIVE,ISCO+'7411',RELEASE,O1])
            cursor.execute(edge_sql,[TYPE,KNOWLEDGE,RELEASE,S1])
            cursor.execute(edge_sql,[BROADER,BASE+'isced-f/0713',RELEASE,S1])
            data=build_from_catalogue(cursor,RELEASE,bundled={'07','0713'},proposals={})
        self.assertEqual(data['coverage']['occupation_isco_states'],{'transitive':1})
        self.assertEqual(data['skills']['skill/a']['candidate_codes'],['0713'])
        self.assertEqual(data['occupations']['occupation/o']['signature'][0]['essential'],['skill/a'])
        self.assertEqual(resolve_domains(uri=O1,mode='occupation')['isco_link_kind'],'transitive')
        with self.assertRaises(storage.CatalogueUnavailable):
            resolve_domains(uri=S1,mode='enriched')  # fixture identity must never use real derived data
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute('CREATE SCHEMA ekoh_enrich_shadow')
            cursor.execute('CREATE TABLE ekoh_enrich_shadow.ekoh_catalog_concept (uri text)')
            cursor.execute('SET LOCAL search_path TO ekoh_enrich_shadow,public')
            self.assertEqual(build_from_catalogue(cursor,RELEASE,bundled={'07','0713'},proposals={}),data)
            cursor.execute('DROP SCHEMA ekoh_enrich_shadow CASCADE')
