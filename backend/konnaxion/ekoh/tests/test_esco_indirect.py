import unittest

from konnaxion.ekoh.catalog.domains import BASE, ISCED, TYPE, KNOWLEDGE, BROADER, taxonomy_codes
from konnaxion.ekoh.catalog.indirect import MODEL, RELATION, KNOW_HOW, assemble_bulk_rows, indirect_domains, coverage_from_rows

S = BASE+'skill/s'
K = BASE+'skill/k'
K2 = BASE+'skill/k2'


def row(k=K, pred=MODEL+'relatedEssentialSkill', rep='forward', association=None, code='0715'):
    return S,k,pred,rep,association,ISCED+code if code is not None else None


class IndirectTests(unittest.TestCase):
    def test_deduplicate_semantic_link_preserve_source_forms(self):
        rows = [row(), row(), row(pred=MODEL+'isEssentialSkillFor', rep='inverse'),
                row(pred=RELATION+'essential-skill',rep='association',association=BASE+'relation/a')]
        result = indirect_domains(S, rows, taxonomy_codes())
        self.assertEqual(result['candidate_codes'], ['0715'])
        self.assertEqual(len(result['paths']), 1)
        self.assertEqual(len(result['paths'][0]['links']), 3)
        self.assertIn({'source':K,'predicate':MODEL+'isEssentialSkillFor','target':S,'association_uri':None}, result['paths'][0]['links'])
        self.assertFalse(result['score_eligible'])
        self.assertEqual(result, indirect_domains(S, reversed(rows), taxonomy_codes()))

    def test_multiple_domains_optional_not_credit(self):
        result = indirect_domains(S, [row(), row(k=K2,pred=MODEL+'relatedOptionalSkill',code='0413')], taxonomy_codes())
        self.assertEqual(result['state'], 'multiple_indirect_domains')
        self.assertEqual(result['candidate_codes'], ['0413','0715'])
        self.assertFalse(result['score_eligible'])

    def test_missing_and_unresolved_not_guessed(self):
        result = indirect_domains(S,[row(code='0719'),row(k=K2,code=None)],taxonomy_codes())
        self.assertEqual(result['state'],'unresolved_indirect_path')
        self.assertEqual(result['candidate_codes'],[])
        self.assertEqual(result['unresolved_codes'],['0719'])
        self.assertEqual(result['knowledge_without_direct_path'],[K2])
        self.assertEqual(indirect_domains(S,[],taxonomy_codes())['state'],'no_indirect_path')

    def test_coverage_counts_concepts_not_paths(self):
        result = coverage_from_rows([row(),row(code='0719'),row(k=K2,code=None)],2,taxonomy_codes())
        self.assertEqual(result['with_compatible_path'],1)
        self.assertEqual(result['with_unresolved_code'],1)
        self.assertEqual(result['with_knowledge_without_direct_path'],1)
        self.assertEqual(result['semantic_links_by_relation'],{'essential':2})
        self.assertEqual(result['states'],{'indirect_candidate':1,'no_indirect_path':1})

    def test_bulk_equivalence_and_missing_domain(self):
        edges = [(S,TYPE,KNOW_HOW),(K,TYPE,KNOWLEDGE),(K2,TYPE,KNOWLEDGE),
                 (S,MODEL+'relatedEssentialSkill',K),
                 (K,MODEL+'isEssentialSkillFor',S),
                 (S,MODEL+'relatedOptionalSkill',K2),
                 (K,BROADER,ISCED+'0715'),(K,BROADER,ISCED+'0719'),
                 (K2,BROADER,BASE+'skill/not-a-domain')]
        a = BASE+'relation/a'
        rows = assemble_bulk_rows(edges,[(a,S,K,RELATION+'essential-skill')])
        expected = [row(pred=p,rep=rep,association=aid,code=c)
                    for p,rep,aid in [(MODEL+'relatedEssentialSkill','forward',None),
                       (MODEL+'isEssentialSkillFor','inverse',None),
                       (RELATION+'essential-skill','association',a)] for c in ('0715','0719')]
        expected.append(row(k=K2,pred=MODEL+'relatedOptionalSkill',code=None))
        self.assertCountEqual(rows,expected)
        self.assertEqual(indirect_domains(S,rows,taxonomy_codes()),
                         indirect_domains(S,expected,taxonomy_codes()))

    def test_bulk_rejects_ambiguous_untyped_and_wrong_direction(self):
        edges = [(S,TYPE,KNOW_HOW),(K,TYPE,KNOWLEDGE),(K,TYPE,KNOW_HOW),
                 (S,MODEL+'relatedEssentialSkill',K),
                 (S,MODEL+'relatedEssentialSkill',K2),
                 (K2,MODEL+'relatedEssentialSkill',S)]
        self.assertEqual(assemble_bulk_rows(edges,[]),[])
        self.assertEqual(assemble_bulk_rows(edges,[(BASE+'relation/a',S,K,RELATION+'optional-skill')]),[])
