import unittest
from copy import deepcopy
from datetime import date
from decimal import Decimal
from konnaxion.ekoh.services.expertise_lens import (FORMAT, validate_lens, measure,
    select_domain, read_profile, digest)
from konnaxion.ekoh.services.source_contracts import ContractError
from konnaxion.ekoh.services.score_math import combine_normalized_axes

AS_OF = date(2026, 12, 7)


def lens_config():
    return {'format': FORMAT, 'name': 'Personal interpretation', 'basis': 'self_assessed',
            'mapping': 'published_direct', 'max_age_days': None,
            'weights': {'quality': 30, 'expertise': 50, 'frequency': 20},
            'scales': {axis: {'method':'self-report', 'scale':f'urn:scale:{axis}',
                             'semantics':'scalar','min':0,'max':100}
                       for axis in ('quality','expertise','frequency')}}


def measurements(day='2026-12-07'):
    return [{'dimension': dim, 'basis':'self_assessed','value_state':'known', 'value_semantics':'scalar',
             'method':'self-report','scale':f'urn:scale:{axis}', 'value':v, 'assessed_on':day, 'context':'Declared'}
            for axis,dim,v in [('quality','quality',80),('expertise','mastery',60),('frequency','frequency',40)]]


def projection(uri='u', gid='a', values=None):
    return {'grant_id':gid,'resource_type':'competence','purpose':'calculation','revision':1,
            'content':{'uri':uri,'kind':'knowledge','esco_release':'1.2.1',
                       'valuations':measurements() if values is None else values}}


def direct(code='0715'):
    return {'status':'released','state':'direct_candidate','paths':[{'code':code,'in_bundled_taxonomy':True}], 'score_eligible':False}


class ExpertiseLensTests(unittest.TestCase):
    def read(self, rows, lens=None, mappings=None):
        return read_profile(validate_lens(lens or lens_config()), rows, mappings or {p['content']['uri']:direct() for p in rows}, {'0715'}, AS_OF)

    def test_explicit_policy_validation(self):
        cfg=lens_config(); self.assertEqual(validate_lens(cfg),cfg)
        for updates in ({'basis':'attested'}, {'subject_id':1}, {'weights':{'quality':True,'expertise':50,'frequency':20}},
                        {'weights':dict(quality=0,expertise=0,frequency=0)}, {'mapping':'guess'}, {'max_age_days':True}):
            with self.subTest(updates=updates), self.assertRaises(ContractError): validate_lens({**cfg,**updates})
        for change in ({'min':100}, {'max':float('inf')}, {'max':True}, {'method':' '}, {'scale':'bad'}):
            cfg=lens_config(); cfg['scales']['quality'].update(change)
            with self.subTest(change=change), self.assertRaises(ContractError): validate_lens(cfg)

    def test_adjust_weights_shared_arithmetic(self):
        rows=[projection()]; before=deepcopy(rows)
        result=self.read(rows); self.assertEqual(result['domains'][0]['score'],'0.6200')
        cfg=lens_config(); cfg['weights']=dict(quality=0,expertise=100,frequency=0)
        other=self.read(rows,cfg); self.assertEqual(other['domains'][0]['score'],'0.6000')
        self.assertEqual(rows,before); self.assertNotEqual(digest(lens_config()),digest(cfg))
        self.assertEqual(combine_normalized_axes(dict(quality=Decimal('.8'),expertise=Decimal('.6'),frequency=Decimal('.4')),
            dict(quality=Decimal('.3'),expertise=Decimal('.5'),frequency=Decimal('.2'))),Decimal('.6200'))

    def test_unknown_zero_and_complexity_are_distinct(self):
        v=measurements(); v[1]['dimension']='complexity'
        self.assertEqual(self.read([projection(values=v)])['state'],'no_complete_input')
        v=measurements(); v[1]['value_state']='unknown'; del v[1]['value']
        self.assertEqual(self.read([projection(values=v)])['domains'],[])
        v=measurements(); v[1]['value']=0
        self.assertEqual(self.read([projection(values=v)])['domains'][0]['metrics']['expertise'],'0')
        self.assertEqual(self.read([])['state'],'no_eligible_input')

    def test_scale_unit_and_ordinal_policy(self):
        cfg=lens_config(); cfg['scales']['expertise']={'method':'self-report','scale':'urn:scale:expertise','semantics':'ordinal','values':{'autonomous':.75}}
        v=measurements()[1]; v.update(value_semantics='ordinal',value='autonomous')
        self.assertEqual(measure(v,'expertise',validate_lens(cfg),AS_OF)[1],Decimal('.75'))
        for change in ({'value':'unknown'},{'basis':'observed'},{'method':'other'},{'scale':'urn:other'},{'unit':'%'},{'assessed_on':'2026-12-08'}):
            self.assertIsNone(measure({**v,**change},'expertise',validate_lens(cfg),AS_OF))
        cfg['scales']['expertise']['unit']='level'; self.assertIsNotNone(measure({**v,'unit':'level'},'expertise',validate_lens(cfg),AS_OF))
        cfg['max_age_days']=1
        self.assertIsNone(measure({**v,'unit':'level','assessed_on':'2026-12-05'},'expertise',validate_lens(cfg),AS_OF))

    def test_dedup_latest_conflict_and_reproducibility(self):
        p=projection(); same=projection(gid='b')
        one=self.read([p]); two=self.read([p,same]); self.assertEqual(one['domains'],two['domains'])
        self.assertEqual(two,self.read([same,p]))
        self.assertEqual(two['explanations'][0]['grants'],['a','b'])
        v=measurements(); v[1]['value']=90
        conflict=self.read([p,projection(gid='b',values=v)])
        self.assertEqual(conflict['explanations'][0]['axis_states']['expertise'],'conflicting_latest')
        self.assertEqual(conflict['domains'],[])
        v=measurements('2026-12-06'); v[1]['value']=90
        self.assertEqual(self.read([p,projection(gid='b',values=v)])['domains'],one['domains'])

    def test_no_ancestor_or_ambiguous_mapping(self):
        d=direct(); self.assertEqual(select_domain(d,'published_direct',{'0715'}),'0715')
        self.assertIsNone(select_domain(d,'published_direct',{'071'}))
        self.assertIsNone(select_domain({**d,'state':'multiple_direct_domains'},'published_direct',{'0715'}))
        indirect={'status':'released','state':'not_unambiguous_knowledge','indirect':{'state':'indirect_candidate','candidate_codes':['0715'],'unresolved_codes':[],'knowledge_without_direct_path':[]}}
        self.assertIsNone(select_domain(indirect,'published_direct',{'0715'}))
        self.assertEqual(select_domain(indirect,'published_expanded',{'0715'}),'0715')
        enriched={'status':'released','state':'ai_family_candidate','candidate_codes':['0715'],'bundled_codes':['0715'],'reference_only_codes':[]}
        self.assertEqual(select_domain(enriched,'enriched_single',{'0715'}),'0715')
        self.assertIsNone(select_domain({**enriched,'reference_only_codes':['9999']},'enriched_single',{'0715'}))

    def test_domain_mean_one_competence_not_one_grant(self):
        values=measurements(); values[0]['value']=20
        rows=[projection(),projection(gid='b'),projection(uri='v',gid='c',values=values)]
        result=self.read(rows)
        self.assertEqual(result['domains'][0]['metrics']['quality'],'0.5')
        self.assertEqual(result['domains'][0]['competence_uris'],['u','v'])
        self.assertEqual(result['domains'][0]['score'],'0.5300')
