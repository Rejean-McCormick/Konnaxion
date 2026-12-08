"""Disposable SQL consumer contract tests, no personal tables or real user data."""
from unittest import skipUnless

from django.conf import settings
from django.db import connection, transaction
from django.test import TransactionTestCase

from .catalogue_refs import lookup_reference_types
from .domains import BASE, TYPE
from .models import Concept, Edge, Release
from .storage import UnknownCatalogueVersion
from konnaxion.ekoh.services.source_contracts import inspect_candidate, inspect_orgo_annotation
from konnaxion.ekoh.tests.test_source_contracts import (
    RAW, GB_BLOCK, SKILL, KNOWLEDGE, ROLE, sample_rows, qualify_real_contracts,
)


@skipUnless(getattr(settings, 'EKOH_DISPOSABLE_QUALIFICATION', False), 'Isolated ESCO PostgreSQL only')
class SourceContractsSQLTests(TransactionTestCase):
    def setUp(self):
        release = Release.objects.create(version='1.2.1', archive_sha256='a'*64,
            turtle_sha256='b'*64, ontology_sha256='c'*64, projection_format='test', report={}, active=False)
        for uri, (kind, status, types) in sample_rows().items():
            c = Concept.objects.create(release=release, uri=uri, kind=kind, status=status)
            for typ in types:
                Edge.objects.create(concept=c, predicate=TYPE, target=typ)
        other = Release.objects.create(version='9.9.9', archive_sha256='d'*64,
            turtle_sha256='e'*64, ontology_sha256='f'*64, projection_format='test', report={}, active=True)
        Concept.objects.create(release=other, uri=SKILL, kind='skill', status='obsolete')

    def test_ga_gb_exact_release_and_schema_shadowing(self):
        result=qualify_real_contracts(lookup_reference_types)
        self.assertEqual(result['ga_resolved_uris'],6)
        self.assertEqual(result['gb_resolved_uris'],3)
        self.assertFalse(result['native_admission'])
        with self.assertRaises(UnknownCatalogueVersion): lookup_reference_types('7.7.7', [])
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute('CREATE SCHEMA gc2_contract_shadow')
            cursor.execute('CREATE TABLE gc2_contract_shadow.ekoh_catalog_concept(uri text)')
            cursor.execute('CREATE TABLE gc2_contract_shadow.ekoh_catalog_edge(target text)')
            cursor.execute('CREATE TABLE gc2_contract_shadow.ekoh_catalog_release(version text)')
            cursor.execute('SET LOCAL search_path TO gc2_contract_shadow,public')
            self.assertEqual(qualify_real_contracts(lookup_reference_types), result)
            cursor.execute('DROP SCHEMA gc2_contract_shadow CASCADE')

    def test_sql_type_status_and_missing_reference(self):
        c = Concept.objects.get(release_id='1.2.1',uri=SKILL)
        Edge.objects.create(concept=c,predicate=TYPE,target=BASE+'skill-type/knowledge')
        Concept.objects.filter(release_id='1.2.1',uri=KNOWLEDGE).update(status='obsolete')
        Concept.objects.filter(release_id='1.2.1',uri=ROLE).delete()
        r=inspect_orgo_annotation(GB_BLOCK,lookup_reference_types)
        self.assertEqual(r['state'],'catalogue_unresolved')
        self.assertEqual({x['state'] for x in r['resolutions']},{'ambiguous_type','historical_or_unreleased','unknown'})
        self.assertFalse(r['score_eligible'])
        self.assertTrue(inspect_candidate(RAW,lookup_reference_types).catalogue_resolved)
