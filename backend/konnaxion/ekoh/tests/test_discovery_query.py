"""Pure query/matching tests: no raw private rows are accepted by the service."""
import unittest
from types import SimpleNamespace
from konnaxion.ekoh.services.discovery_query import (FORMAT, validate_query, reference_matches,
    domain_matches, paginate, pair_key)
from konnaxion.ekoh.services.source_contracts import ContractError
from .test_source_contracts import ROLE, SKILL, KNOWLEDGE
from .test_expertise_lens import lens_config


def query(**kwargs):
    return {'format': FORMAT, 'esco_release': '1.2.1', **kwargs}


def discovery(gid, kind='knowledge', uri=KNOWLEDGE):
    return {'grant_id':gid, 'revision':1, 'resource_type':'competence',
            'content':{'esco_release':'1.2.1', 'kind':kind, 'uri':uri}}


class DiscoveryQueryTests(unittest.TestCase):
    def test_strict_query_and_explicit_lens(self):
        good = query(knowledge_refs=[KNOWLEDGE], locale='fr-CA', limit=1)
        self.assertEqual(validate_query(good)['locale'], 'fr-ca')
        for q in (query(), query(knowledge_refs=[KNOWLEDGE], owner_id=1),
                  query(occupation_refs=[SKILL]), query(knowledge_refs=[KNOWLEDGE,KNOWLEDGE]),
                  query(domain_codes=['0715']), query(domain_codes=[715],lens=lens_config()),
                  query(knowledge_refs=[KNOWLEDGE],lens=lens_config()),
                  query(domain_codes=['0715'],lens=lens_config(),min_score=1.01),
                  {**good,'limit':True}, {**good,'locale':[]}, {**good,'esco_release':'other'}):
            with self.subTest(q=q), self.assertRaises(ContractError): validate_query(q)

    def test_and_exact_typed_refs_preserve_grants(self):
        q = validate_query(query(knowledge_refs=[KNOWLEDGE],occupation_refs=[ROLE]))
        experience = {'grant_id':'z','revision':1,'resource_type':'experience','content':{
            'esco_release':'1.2.1','semantic_refs':{'occupation_refs':[ROLE],'skill_refs':[SKILL],'knowledge_refs':[KNOWLEDGE]}}}
        self.assertIsNone(reference_matches(q,[discovery('a')]))
        rows=reference_matches(q,[discovery('b'),discovery('a'),experience])
        self.assertEqual(len(rows),2)
        k=next(r for r in rows if r['kind']=='knowledge')
        self.assertEqual([s['grant_id'] for s in k['sources']],['a','b','z'])
        self.assertNotIn(SKILL,str(rows))
        wrong=validate_query(query(skill_refs=[KNOWLEDGE]))
        self.assertIsNone(reference_matches(wrong,[discovery('a')]))

    def test_pair_exact_owner_revision_resource_and_scope(self):
        g=dict(owner_id=1, resource_type='competence', resource_id='a',resource_revision=1,organization_scope_id=None)
        self.assertEqual(pair_key(SimpleNamespace(**g)),pair_key(SimpleNamespace(**g)))
        for k,v in [('owner_id',2),('resource_id','b'),('resource_revision',2),('organization_scope_id',1),('resource_type','experience')]:
            self.assertNotEqual(pair_key(SimpleNamespace(**g)),pair_key(SimpleNamespace(**{**g,k:v})))

    def test_domain_result_no_raw_measurements_and_threshold(self):
        q=validate_query(query(domain_codes=['0715'],lens=lens_config(),min_score=.6))
        reading={'domains':[{'code':'0715','score':'0.6200'},{'code':'0713','score':'0.8000'}],
                 'explanations':[{'state':'interpreted','domain_code':'0715','uri':KNOWLEDGE,
                                  'mapping':{'state':'direct_candidate'},
                                  'measurements':{'quality':[{'grant_id':'c','valuation':{'context':'secret'}}]}}]}
        key=(1,'competence','a',1,None)
        r=domain_matches(q,reading,{key:['d']},{'c':key})
        self.assertEqual(r[0]['sources'],[{'uri':KNOWLEDGE,'calculation_grant_ids':['c'],'discovery_grant_ids':['d'],
            'mapping':{'state':'direct_candidate'},'revisions':[{'calculation_grant_id':'c','revision':1}]}])
        self.assertNotIn('secret',str(r)); self.assertNotIn('0713',str(r))
        self.assertIsNone(domain_matches({**q,'min_score':.7},reading,{'pair':['d']},{'c':'pair'}))
        self.assertIsNone(domain_matches(q,{'domains':[]}, {}, {}))

    def test_page_after_ranking_deduplicated_people(self):
        q=validate_query(query(domain_codes=['0715'],lens=lens_config(),limit=1))
        rows=[{'person_key':p,'domains':[{'score':s}]} for p,s in [('z','0.6'),('b','0.8'),('a','0.8')]]
        a=paginate(q,rows); self.assertEqual(a['total'],3); self.assertEqual(a['next_offset'],1)
        self.assertEqual(a['results'][0]['person_key'],'a')
        self.assertEqual(paginate({**q,'offset':1},rows)['results'][0]['person_key'],'b')
        self.assertEqual(paginate({**q,'offset':2},rows)['next_offset'],None)
