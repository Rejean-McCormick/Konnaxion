"""GA/GB handoff contract fixtures. Offline lookup is explicitly a test double."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from konnaxion.ekoh.services.source_contracts import (
    ContractError, OrgoTaskBinding, check_subject, inspect_candidate,
    inspect_excerpt, inspect_orgo_annotation, inspect_orgo_task, plan_revision,
)

HERE = Path(__file__).parent
RAW = (HERE/'ga_fakeplant_experience.json').read_bytes()
EXCERPT = (HERE/'ga_fakeplant_excerpt.json').read_bytes()
ORIGINAL = json.loads(RAW)
BASE = 'http://data.europa.eu/esco/'
WIRING = 'urn:fakeplant:demo:experience:wiring'
ROLE = BASE+'occupation/4910419f-b4af-4f59-b544-9dbebc8a74f0'
SKILL = BASE+'skill/8efb6150-2c43-4109-b3cd-41c3451698ea'
KNOWLEDGE = BASE+'skill/97902800-f9e0-4a73-8826-6cc42f874a18'
GB_BLOCK = {'esco_release': '1.2.1', 'occupation_refs': [ROLE],
            'skill_refs': [SKILL], 'knowledge_refs': [KNOWLEDGE], 'resolution_status': 'unverified'}
RECEIPT = json.loads((HERE/'ga_fakeplant_esco_receipt.json').read_bytes())


def catalogue_row(kind, status='released'):
    return ('occupation',status,set()) if kind == 'occupation' else (
        'skill', status, {BASE+'skill-type/'+kind})


def sample_rows():
    return {**{r['uri']: catalogue_row(r['type']) for r in RECEIPT['concepts']},
            ROLE: catalogue_row('occupation'), SKILL: catalogue_row('skill'), KNOWLEDGE: catalogue_row('knowledge')}


def fake_lookup(version, uris):
    assert version == '1.2.1'
    rows = sample_rows()
    return {u: rows[u] for u in uris if u in rows}


def encoded(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True).encode()


def inspect(obj):
    return inspect_candidate(encoded(obj), fake_lookup)


class SourceContractTests(unittest.TestCase):
    def test_exact_ga_handoff_and_distinct_experiences(self):
        doc = inspect_candidate(RAW, fake_lookup)
        self.assertTrue(doc.catalogue_resolved)
        self.assertEqual(len(doc.data['experiences']), 5)
        self.assertEqual(len(doc.resolutions), 6)
        inventory = [v for v in doc.data['experiences'].values() if BASE+'skill/ab6265f2-a9bf-49e8-a9a5-67cbab4de38b' in v['semantic_refs']['skill_refs']]
        self.assertEqual({v['context']['kind'] for v in inventory}, {'employment','volunteering'})
        self.assertEqual(doc.data['experiences']['urn:fakeplant:demo:experience:team']['performance_state'], 'contribution_unknown')
        result = inspect_excerpt(EXCERPT, doc)
        self.assertEqual(result['selected_count'], 1)
        self.assertFalse(result['share_authorized'])
        self.assertFalse(result['score_eligible'])

    def test_wrong_legacy_native_or_preview_format_refused(self):
        for fmt in ('arketype.kristal-ekoh.candidate/0.1', 'kristal_state', 'arketype.kristal-ekoh.excerpt-preview/0.1'):
            obj = deepcopy(ORIGINAL); obj['format'] = fmt
            with self.assertRaisesRegex(ContractError, 'unsupported_candidate_format'):
                inspect(obj)
        with self.assertRaises(ContractError):
            inspect_candidate(EXCERPT, fake_lookup)

    def test_json_duplicate_nonfinite_and_size_limits(self):
        for raw in (b'{"format":1,"format":2}', b'{"x":NaN}', b'{"x":1e999}', b' '*1048577, b'{"x":"\\ud800"}', b'{"x":1} trailing'):
            with self.subTest(raw=raw[:40]), self.assertRaises(ContractError):
                inspect_candidate(raw, fake_lookup)

    def test_schema_and_local_invariants(self):
        edits = [
            ('date', lambda x: x['experiences'][WIRING].update(asserted_on='2026-02-30')),
            ('unknown_zero', lambda x: x['experiences'][WIRING]['valuations'][1].update(value=0)),
            ('attestation', lambda x: x['experiences'][WIRING]['valuations'][0].update(basis='attested')),
            ('self_assessor', lambda x: x['experiences'][WIRING]['valuations'][0].update(assessed_by='urn:other:person')),
            ('teaching', lambda x: x['experiences'][WIRING]['valuations'][2].update(value_semantics='ordinal')),
            ('period', lambda x: x['experiences'][WIRING]['context'].update(start='2026-12-01',end='2026-11-01')),
            ('source', lambda x: x['experiences'][WIRING].update(provenance_refs=[])),
            ('lineage', lambda x: x['experiences'][WIRING].update(revision=2,supersedes_revision=2)),
            ('float_revision', lambda x: x.update(revision=1.0)),
            ('trailing_uri', lambda x: x['experiences'][WIRING]['semantic_refs']['occupation_refs'].__setitem__(0, ROLE+'\n')),
            ('unadopted_release', lambda x: x.update(esco_release='1.2.2')),
            ('forged_authorization', lambda x: x.update(authorized=True)),
        ]
        for name, edit in edits:
            obj = deepcopy(ORIGINAL); edit(obj)
            with self.subTest(name=name), self.assertRaises(ContractError): inspect(obj)

    def test_catalogue_mismatch_historical_unknown_ambiguous(self):
        rows = sample_rows()
        refs = list(ORIGINAL['experiences'][WIRING]['semantic_refs'].values())
        occ, skill, knowledge = [r[0] for r in refs]
        rows[occ] = catalogue_row('occupation', 'obsolete')
        rows[skill] = ('skill','released',{BASE+'skill-type/skill',BASE+'skill-type/knowledge'})
        rows[knowledge] = catalogue_row('skill')
        del rows[BASE+'skill/10cade4f-df4d-4408-8924-5994976fc798']
        doc = inspect_candidate(RAW, lambda version, uris: rows)
        self.assertFalse(doc.catalogue_resolved)
        self.assertEqual({r['state'] for r in doc.resolutions}, {'resolved','unknown','historical_or_unreleased','ambiguous_type','type_mismatch'})
        with self.assertRaisesRegex(ContractError, 'unresolved_esco_references'):
            check_subject(doc, bound_subject_ref=ORIGINAL['subject_ref'], qualification=True)

    def test_explicit_subject_and_synthetic_boundary(self):
        doc = inspect_candidate(RAW, fake_lookup)
        with self.assertRaisesRegex(ContractError,'subject_binding_mismatch'):
            check_subject(doc, bound_subject_ref='urn:other:person', qualification=True)
        with self.assertRaisesRegex(ContractError,'synthetic_candidate_not_admissible'):
            check_subject(doc, bound_subject_ref=ORIGINAL['subject_ref'])
        check_subject(doc, bound_subject_ref=ORIGINAL['subject_ref'], qualification=True)

    def test_excerpt_different_subject_revision_or_content(self):
        doc = inspect_candidate(RAW, fake_lookup)
        for key,value in [('subject_ref','urn:other:person'), ('revision',2), ('synthetic',False)]:
            ex=json.loads(EXCERPT); ex[key]=value
            with self.assertRaises(ContractError): inspect_excerpt(encoded(ex),doc)
        ex=json.loads(EXCERPT); ex['experiences'][0]['performance_state']='assigned'
        with self.assertRaisesRegex(ContractError,'excerpt_experience_mismatch'): inspect_excerpt(encoded(ex),doc)
        ex=json.loads(EXCERPT); ex['experiences'].append(dict(ex['experiences'][0], revision=2))
        with self.assertRaises(ContractError): inspect_excerpt(encoded(ex),doc)

    def test_revision_replay_conflict_advance_and_withdrawal(self):
        current=inspect_candidate(RAW,fake_lookup)
        self.assertEqual(plan_revision(None,current),'new')
        self.assertEqual(plan_revision(current,current),'replay')
        with self.assertRaisesRegex(ContractError,'state_revision_conflict'):
            plan_revision(current,inspect(ORIGINAL))  # same state, distinct raw bytes
        obj=deepcopy(ORIGINAL); obj['revision']=2; obj['experiences'][WIRING].update(task='new task text')
        with self.assertRaisesRegex(ContractError,'experience_revision_conflict'): plan_revision(current,inspect(obj))
        obj['experiences'][WIRING].update(revision=2,supersedes_revision=1)
        next_doc=inspect(obj)
        self.assertEqual(plan_revision(current,next_doc),'advance')
        with self.assertRaisesRegex(ContractError,'older_state_revision'): plan_revision(next_doc,current)
        obj['revision']=3; del obj['experiences'][WIRING]
        with self.assertRaisesRegex(ContractError,'explicit_withdrawal_required'): plan_revision(next_doc,inspect(obj))

    def test_gb_reference_contract(self):
        result=inspect_orgo_annotation(GB_BLOCK, fake_lookup)
        self.assertEqual(result['state'],'catalogue_resolved')
        self.assertEqual(result['resolution_status'],'unverified')
        self.assertFalse(result['score_eligible'])
        self.assertEqual(inspect_orgo_annotation(None,fake_lookup)['state'],'absent')
        empty=dict(GB_BLOCK,occupation_refs=[],skill_refs=[],knowledge_refs=[])
        self.assertEqual(inspect_orgo_annotation(empty,fake_lookup)['state'],'unclassified')
        self.assertEqual(inspect_orgo_annotation(dict(GB_BLOCK,skill_refs=[],knowledge_refs=[]),fake_lookup,role=True)['state'],'catalogue_resolved')
        with self.assertRaises(ContractError): inspect_orgo_annotation(GB_BLOCK,fake_lookup,role=True)
        for block in [dict(GB_BLOCK,resolution_status='verified'),dict(GB_BLOCK,skill_refs=[SKILL,SKILL]),dict(GB_BLOCK,knowledge_refs=[SKILL]),dict(GB_BLOCK,skill_refs=[SKILL.replace('http:','https:')]),dict(GB_BLOCK,skill_refs=[str(i) for i in range(65)])]:
            with self.assertRaises(ContractError): inspect_orgo_annotation(block,fake_lookup)
        swapped=dict(GB_BLOCK,skill_refs=[KNOWLEDGE],knowledge_refs=[SKILL])
        self.assertEqual(inspect_orgo_annotation(swapped,fake_lookup)['state'],'catalogue_unresolved')

    def test_orgo_scope_exact_revision_and_no_contribution_inference(self):
        ref={'owner_ref':'urn:owner:orgo','world_ref':'urn:world:a','organization_ref':'urn:org:a','task_ref':'urn:task:a','revision':3,'event_ref':'urn:event:a'}
        binding=OrgoTaskBinding(ref,'native-org-a','native-task-a')
        read={'organization_id':'native-org-a','task_id':'native-task-a','revision':3,'status':'completed','metadata':{'semantic_refs':GB_BLOCK},'timeline':[{'secret':'must not be copied'}]}
        result=inspect_orgo_task(ref,binding,read,fake_lookup)
        self.assertEqual(result['state'],'exact_task_revision_read')
        self.assertEqual(result['contribution_state'],'not_established')
        self.assertEqual(result['event_state'],'cited_unverified')
        self.assertNotIn('secret',json.dumps(result))
        self.assertFalse(result['score_eligible'])
        self.assertEqual(inspect_orgo_task(ref,binding,None,fake_lookup)['state'],'source_unavailable')
        self.assertEqual(inspect_orgo_task(ref,binding,dict(read,revision=4),fake_lookup)['state'],'exact_revision_unavailable')
        for bad in (dict(read,organization_id='native-org-b'),dict(read,task_id='native-task-b')):
            with self.assertRaisesRegex(ContractError,'orgo_source_scope_mismatch'): inspect_orgo_task(ref,binding,bad,fake_lookup)
        with self.assertRaisesRegex(ContractError,'orgo_binding_mismatch'): inspect_orgo_task(dict(ref,world_ref='urn:world:b'),binding,read,fake_lookup)


def qualify_real_contracts(lookup):
    """Synthetic documents, actual local official catalogue. No personal writes."""
    doc=inspect_candidate(RAW, lookup)
    assert doc.catalogue_resolved and len(doc.resolutions)==6
    excerpt=inspect_excerpt(EXCERPT,doc)
    gb=inspect_orgo_annotation(GB_BLOCK,lookup)
    assert gb['state']=='catalogue_resolved' and len(gb['resolutions'])==3
    check_subject(doc,bound_subject_ref=ORIGINAL['subject_ref'],qualification=True)
    assert plan_revision(None,doc)=='new' and plan_revision(doc,doc)=='replay'
    return {'ga_experiences':len(doc.data['experiences']), 'ga_resolved_uris':len(doc.resolutions),
            'gb_resolved_uris':len(gb['resolutions']), 'excerpt_selected':excerpt['selected_count'],
            'catalogue':'1.2.1', 'synthetic':True,'native_admission':False,'share_authorized':False,'score_eligible':False}
