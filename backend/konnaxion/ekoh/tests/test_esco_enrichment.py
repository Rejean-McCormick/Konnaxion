"""Pure tests: no Django, PostgreSQL or external model required."""
from collections import Counter
from pathlib import Path
import gzip
import hashlib
import json
import unittest

from konnaxion.ekoh.catalog.domains import BASE, BROADER, TYPE, KNOWLEDGE, taxonomy_codes
from konnaxion.ekoh.catalog.etf import ISCO, TRANSITIVE, load_rows, occupation_result
from konnaxion.ekoh.catalog.indirect import KNOW_HOW, FORWARD, ASSOCIATIONS
from konnaxion.ekoh.catalog.semantic_enrichment import build, load_proposals, REUSE, short


class EnrichmentTests(unittest.TestCase):
    def test_isco_transitive_and_conflict(self):
        args={'rows':load_rows(),'codes':taxonomy_codes()}
        direct=(BROADER,ISCO+'7411',True)
        transit=(TRANSITIVE,ISCO+'7411',True)
        result=occupation_result('o','released',[transit],**args)
        self.assertEqual(result['isco_link_kind'],'transitive')
        self.assertEqual(result['broad_candidate_codes'],['07'])
        result=occupation_result('o','released',[direct,transit],**args)
        self.assertEqual(result['isco_link_kind'],'direct')
        self.assertEqual(len(result['isco_paths']),2)
        self.assertEqual(occupation_result('o','released',[direct,(TRANSITIVE,ISCO+'7412',True)],**args)['state'],'ambiguous_isco_link')
        self.assertFalse(occupation_result('o','released',[(TRANSITIVE,ISCO+'7411',False)],**args)['broad_candidate_codes'])

    def graph(self):
        concepts={u:('skill','released') for u in ('skill/k','skill/k2','skill/h','skill/x','skill/t','skill/lang','skill/ling','skill/generic','skill/amb','skill/child')}
        concepts.update({u:('skill_category','released') for u in ('skill/family','skill/language')})
        concepts.update({u:('occupation','released') for u in ('occupation/a','occupation/b')})
        concepts.update({'isco/C7411':('isco_category','released')})
        concepts.update({'isced-f/'+c:('isced-f_category','released') for c in ('07','0713','0719','0231')})
        edges=[(u,TYPE,short(KNOWLEDGE)) for u in ('skill/k','skill/k2','skill/lang')]
        edges += [(u,TYPE,short(KNOW_HOW)) for u in ('skill/h','skill/x','skill/t','skill/ling','skill/generic','skill/child')]
        fwd=next(p for p,r in FORWARD.items() if r=='essential')
        edges += [('skill/k',BROADER,'isced-f/0713'),('skill/k2',BROADER,'isced-f/0719'),
                  ('skill/h',fwd,'skill/k2'),('skill/child',BROADER,'skill/h'),('skill/t',BROADER,'skill/family'),
                  ('skill/lang',BROADER,'skill/language'),('skill/ling',BROADER,'skill/lang'),
                  ('skill/x',REUSE,'skill-reuse-level/sector-specific')]
        for o in ('occupation/a','occupation/b'):
            edges += [(o,TRANSITIVE,'isco/C7411'),(o,fwd,'skill/k'),(o,fwd,'skill/x')]
        rules={'skill/family':{'codes':['0713'],'label_en':'electrical tasks','origin':'ai_family_proposal'},
               'skill/language':{'codes':['0231'],'label_en':'languages','origin':'ai_family_proposal','language_descendants':True}}
        return concepts,edges,rules

    def test_reference_only_and_primary_precedence(self):
        c,e,r=self.graph(); data=build(c,e,[],bundled={'07','0713','0231'},proposals=r)
        result=data['skills']
        self.assertEqual(result['skill/k2']['reference_only_codes'],['0719'])
        self.assertEqual(result['skill/h']['state'],'published_indirect_candidate')
        self.assertEqual(result['skill/h']['candidate_codes'],['0719'])
        self.assertEqual(result['skill/child']['state'],'hierarchy_candidate')
        self.assertEqual(result['skill/child']['candidate_codes'],['0719'])
        self.assertFalse(data['score_eligible'])

    def test_role_consensus_and_no_context_invention(self):
        c,e,r=self.graph(); data=build(c,e,[],bundled={'07','0713','0231'},proposals=r)
        result=data['skills']
        self.assertEqual(result['skill/x']['state'],'occupation_derived_candidate')
        self.assertEqual(result['skill/x']['candidate_codes'],['0713'])
        self.assertEqual(result['skill/generic']['state'],'requires_task_context')
        self.assertEqual(result['skill/amb']['state'],'ambiguous_type')
        self.assertEqual(result['skill/ling']['state'],'ai_family_candidate')
        self.assertEqual(result['skill/lang']['candidate_codes'],['0231'])
        self.assertTrue(result['skill/ling']['family_proposals'][0]['via']=='skill/lang')
        self.assertEqual(result['skill/t']['state'],'ai_family_candidate')
        # Inferred family/hierarchy results must not become signature anchors.
        self.assertNotIn('skill/x',data['occupations']['occupation/a']['signature'][0]['essential'])
        e.append(('skill/x',REUSE,'skill-reuse-level/transversal'))
        result=build(c,e,[],bundled={'07','0713','0231'},proposals=r)['skills']['skill/x']
        self.assertEqual(result['state'],'context_required')
        self.assertFalse(result['candidate_codes'])

    def test_deterministic_and_reject_unknown_rule(self):
        c,e,r=self.graph(); args={'bundled':{'07','0713','0231'},'proposals':r}
        self.assertEqual(build(c,e,[],**args),build(dict(reversed(list(c.items()))),list(reversed(e)),[],**args))
        r['skill/missing']={'codes':['0713']}
        with self.assertRaises(ValueError): build(c,e,[],**args)

    def test_bundled_reference_counts_and_provenance(self):
        root=Path(__file__).resolve().parents[1]/'catalog'
        with gzip.open(root/'enrichment_1_2_1.json.gz','rb') as f: raw=f.read()
        data=json.loads(raw); coverage=data['coverage']
        self.assertEqual(len(data['skills']),13939)
        self.assertEqual(len(data['occupations']),3039)
        self.assertEqual(coverage['baseline_gc1'],6658)
        self.assertEqual(coverage['with_candidates'],12004)
        self.assertEqual(coverage['with_context_only'],1928)
        self.assertEqual(coverage['without_candidate_or_context'],7)
        self.assertEqual(sum(coverage['states'].values()),13939)
        self.assertEqual(coverage['occupation_isco_states'],{'direct':1791,'transitive':1248})
        self.assertEqual(coverage['occupation_etf_states']['context_candidate'],2965)
        self.assertEqual(len(load_proposals()),429)
        # A language formerly without a path is now an explicit AI proposal.
        lang=data['skills']['skill/3993c87c-7719-4186-811b-8ddfb40e76be']
        self.assertEqual(lang['candidate_codes'],['0231'])
        self.assertTrue(lang['family_proposals'])
        self.assertFalse(data['score_eligible'])
        self.assertTrue(all(set(s['candidate_codes'])<=set(data['reference_codes']) for s in data['skills'].values()))
        self.assertIn(hashlib.sha256(raw).hexdigest(),(root/'enrichment_service.py').read_text(encoding='utf-8'))
