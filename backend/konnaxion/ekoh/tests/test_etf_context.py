from collections import Counter
import unittest
from unittest.mock import patch
from konnaxion.ekoh.catalog.etf import ISCO, load_rows, resolve_isco, occupation_result
from konnaxion.ekoh.catalog.domains import taxonomy_codes


class EtfTests(unittest.TestCase):
    def setUp(self):
        self.rows=load_rows(); self.codes=taxonomy_codes()

    def resolve(self, code):
        return resolve_isco(code,rows=self.rows,codes=self.codes)

    def test_source_counts_and_exclusions(self):
        self.assertEqual(Counter(r['table'] for r in self.rows), {'C3':147,'C5':69,'C7':34})
        self.assertEqual(len({tuple(r.values()) for r in self.rows}),250)
        self.assertTrue(all(r['disposition']=='excluded_version_conflict' for r in self.rows if r['table']=='C7'))
        self.assertEqual(self.resolve('0110')['state'],'not_listed')

    def test_exact_broad_multiple_and_no_score(self):
        self.assertEqual(self.resolve('7411')['broad_candidate_codes'],['07'])
        self.assertEqual(self.resolve('2320')['broad_candidate_codes'],['01','02','03','05'])
        self.assertEqual(self.resolve('7411')['matched_level'],3)
        self.assertFalse(self.resolve('7411')['score_eligible'])

    def test_conflict_and_negative(self):
        self.assertEqual(self.resolve('9121')['state'],'source_conflict')
        self.assertEqual(self.resolve('9121')['published_positive_codes'],['10'])
        self.assertEqual(self.resolve('9121')['broad_candidate_codes'],[])
        self.assertEqual(self.resolve('9321')['state'],'explicit_no_correspondence')
        self.assertEqual(self.resolve('2199')['state'],'source_conflict')
        self.assertEqual(self.resolve('2111')['state'],'context_candidate')
        self.assertTrue(self.resolve('2111')['coarser_rows_not_selected'])

    def test_coarse_fallback_and_unresolved(self):
        r=self.resolve('2499')
        self.assertEqual(r['matched_level'],2)
        self.assertEqual(r['broad_candidate_codes'],['04','10'])
        self.assertEqual(resolve_isco('7411',rows=self.rows,codes=set())['state'],'unresolved_taxonomy_code')
        with self.assertRaises(ValueError): self.resolve('741')

    def test_occupation_scope(self):
        def result(status,edges):
            return occupation_result('occupation',status,edges,rows=self.rows,codes=self.codes)
        self.assertEqual(result('released',[(ISCO+'7411',True)])['broad_candidate_codes'],['07'])
        self.assertEqual(result('obsolete',[(ISCO+'7411',True)])['broad_candidate_codes'],[])
        self.assertEqual(result('released',[(ISCO+'7411',False)])['state'],'no_usable_isco_link')
        self.assertEqual(result('released',[(ISCO+'7411',True),(ISCO+'7412',True)])['state'],'ambiguous_isco_link')
