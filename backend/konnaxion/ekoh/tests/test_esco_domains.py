"""Pure tests for the reference classifier, independent from Django and Worlds."""
import unittest

from konnaxion.ekoh.catalog.domains import BASE, ISCED, KNOWLEDGE, direct_domains, taxonomy_codes


class DomainTests(unittest.TestCase):
    def resolve(self, targets, *, kind='skill', status='released', types=(KNOWLEDGE,)):
        return direct_domains(BASE+'skill/test',kind,status,types,targets,taxonomy_codes())

    def test_exact_code_and_provenance(self):
        result = self.resolve([ISCED+'0413', ISCED+'0413'])
        self.assertEqual(result['state'], 'direct_candidate')
        self.assertEqual(len(result['paths']), 1)
        self.assertEqual(result['paths'][0]['code'], '0413')
        self.assertFalse(result['score_eligible'])

    def test_missing_not_guessed(self):
        self.assertEqual(self.resolve([ISCED+'0419'])['state'], 'unresolved_taxonomy_code')
        self.assertEqual(self.resolve([BASE+'skill/0413'])['state'], 'no_direct_path')
        self.assertEqual(self.resolve([ISCED+'413'])['state'], 'unresolved_taxonomy_code')

    def test_multiple_paths(self):
        result = self.resolve([ISCED+'0413',ISCED+'0713'])
        self.assertEqual(result['state'], 'multiple_direct_domains')
        self.assertFalse(result['score_eligible'])

    def test_historical_and_wrong_type(self):
        for kwargs, state in [({'status':'obsolete'},'historical_or_unreleased'),
                              ({'kind':'occupation'},'not_skill'),
                              ({'types':()},'not_unambiguous_knowledge'),
                              ({'types':(KNOWLEDGE,BASE+'skill-type/skill')},'not_unambiguous_knowledge')]:
            result = self.resolve([ISCED+'0413'], **kwargs)
            self.assertEqual(result['state'],state)
            self.assertFalse(result['score_eligible'])
