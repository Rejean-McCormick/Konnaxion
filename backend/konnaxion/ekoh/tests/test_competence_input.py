from copy import deepcopy
import unittest
from konnaxion.ekoh.services.competence_input import (
    FORMAT, validate_command, check_catalogue, inspect_candidate_citation,
)
from konnaxion.ekoh.services.source_contracts import ContractError
from konnaxion.ekoh.services.experience_input import content_digest
from .test_source_contracts import SKILL, KNOWLEDGE, ROLE, ORIGINAL, WIRING, RAW, encoded, fake_lookup


def valuation():
    return {'dimension': 'mastery', 'value_semantics': 'ordinal', 'value_state': 'known',
            'value': 'autonomous', 'method': 'self-report', 'scale': 'urn:example:scale:mastery',
            'assessed_on': '2026-12-07', 'basis': 'self_assessed', 'context': 'Routine maintenance'}


def competence():
    return {'format': FORMAT, 'esco_release': '1.2.1', 'kind': 'know-how', 'uri': SKILL,
            'valuations': [valuation()], 'evidence_refs': ['urn:example:proof:1']}


def normalized(data):
    return validate_command({'revision': 1, 'declaration': data})[2]


class CompetenceInputTests(unittest.TestCase):
    def test_standalone_and_catalogue_exact_kind(self):
        d = competence(); result = normalized(d)
        check_catalogue(result, fake_lookup)
        self.assertNotIn('experience', result)
        self.assertEqual(result['valuations'][0], valuation())
        for uri in (KNOWLEDGE, ROLE, 'http://data.europa.eu/esco/skill/00000000-0000-0000-0000-000000000000'):
            d['uri'] = uri
            with self.subTest(uri=uri), self.assertRaises(ContractError):
                check_catalogue(normalized(d), fake_lookup)
        d.update(kind='knowledge',uri=KNOWLEDGE)
        check_catalogue(normalized(d), fake_lookup)

    def test_unknown_distinct_from_zero_and_dimensions(self):
        d=competence(); v=valuation(); v.update(value_state='not_measured',dimension='quality'); del v['value']
        v2=valuation(); v2.update(dimension='complexity',value_semantics='scalar',value=0)
        v3=valuation(); v3.update(dimension='ability_to_teach',value_semantics='boolean',value=False)
        d['valuations']=[v,v2,v3]; result=normalized(d)['valuations']
        self.assertNotIn('value',result[0]); self.assertEqual(result[1]['value'],0); self.assertIs(result[2]['value'],False)
        v['value']=0
        with self.assertRaises(ContractError): normalized(d)

    def test_no_self_promoted_authority(self):
        for k in ('owner_id','assessed_by','verified','qualification','score_eligible','lens','native_admission'):
            d=competence(); d[k]=True
            with self.subTest(k=k), self.assertRaises(ContractError): normalized(d)
        for change in ({'basis':'attested'}, {'basis':'observed'}, {'assessed_by':'urn:someone:else'}, {'score':99}):
            d=competence(); d['valuations'][0].update(change)
            with self.subTest(change=change), self.assertRaises(ContractError): normalized(d)

    def test_strict_valuation_semantics(self):
        for change in ({'value_semantics':'scalar','value':True}, {'value_semantics':'scalar','value':float('nan')},
                       {'value_semantics':'scalar','value':10**13}, {'dimension':'ability_to_teach'},
                       {'scale':'urn:bad\n'}, {'assessed_on':'2026-02-30'}, {'method':'  '}):
            d=competence(); d['valuations'][0].update(change)
            with self.subTest(change=change), self.assertRaises(ContractError): normalized(d)
        d=competence(); del d['valuations'][0]['scale']
        with self.assertRaises(ContractError): normalized(d)

    def test_reference_and_replay_canonicalization(self):
        d=competence(); d['assertion_refs']=['urn:example:b','urn:example:a']; first=normalized(d)
        d['assertion_refs'].reverse(); d['valuations'][0]['context']+='  '
        self.assertEqual(content_digest(False,first),content_digest(False,normalized(d)))
        d['assertion_refs'].append('urn:example:a')
        with self.assertRaises(ContractError): normalized(d)
        d=competence(); d['valuations']*=2
        with self.assertRaises(ContractError): normalized(d)
        self.assertEqual(validate_command({'revision':2,'withdrawn':True}),(2,True,{}))

    def test_candidate_reference_exact_subject_revision_and_competence(self):
        d=competence(); d['uri']=ORIGINAL['experiences'][WIRING]['semantic_refs']['skill_refs'][0]
        d['candidate_citation']={'state_ref':ORIGINAL['state_ref'],'state_revision':1,
                                 'experience_ref':WIRING,'experience_revision':1}
        d=normalized(d); subject=ORIGINAL['subject_ref']
        with self.assertRaisesRegex(ContractError,'synthetic_candidate_not_admissible'):
            inspect_candidate_citation(d,RAW,bound_subject_ref=subject,lookup=fake_lookup)
        # A test-only variant exercises the non-synthetic branch; no real issuer.
        candidate=deepcopy(ORIGINAL); candidate['synthetic']=False; raw=encoded(candidate)
        result=inspect_candidate_citation(d,raw,bound_subject_ref=subject,lookup=fake_lookup)
        self.assertFalse(result['issuer_verified']); self.assertFalse(result['score_eligible'])
        with self.assertRaisesRegex(ContractError,'subject_binding_mismatch'):
            inspect_candidate_citation(d,raw,bound_subject_ref='urn:other:person',lookup=fake_lookup)
        wrong=deepcopy(d); wrong['candidate_citation']['experience_revision']=2
        with self.assertRaisesRegex(ContractError,'candidate_citation_mismatch'):
            inspect_candidate_citation(wrong,raw,bound_subject_ref=subject,lookup=fake_lookup)
        wrong=deepcopy(d); wrong['kind']='knowledge'
        with self.assertRaisesRegex(ContractError,'candidate_competence_mismatch'):
            inspect_candidate_citation(wrong,raw,bound_subject_ref=subject,lookup=fake_lookup)

    def test_link_and_candidate_citation_reject_extra_authority(self):
        d=competence(); d['experience']={'experience_id':'bad','revision':1}
        with self.assertRaises(ContractError): normalized(d)
        d['experience']={'experience_id':'8ae6c935-7042-4cce-990f-5a2613eaf663','revision':True}
        with self.assertRaises(ContractError): normalized(d)
        del d['experience']; d['candidate_citation']={'state_ref':'urn:state:a','state_revision':1,
            'experience_ref':'urn:experience:b','experience_revision':1,'verified':True}
        with self.assertRaises(ContractError): normalized(d)
