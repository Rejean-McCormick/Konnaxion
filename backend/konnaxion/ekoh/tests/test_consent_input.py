from datetime import datetime, timezone, timedelta
from copy import deepcopy
from uuid import uuid4
import unittest
from konnaxion.ekoh.services.consent_input import normalize_terms, temporal_state, project
from konnaxion.ekoh.services.source_contracts import ContractError
from .test_competence_input import competence
from .test_experience_input import declaration


def terms():
    return {'format':'ekoh.consent/1','resource_type':'competence','resource_id':str(uuid4()),
            'revision':1,'recipient_id':123,'purpose':'consultation','fields':['uri','kind','valuations'],
            'starts_at':'2026-12-07T10:00:00-05:00','expires_at':'2026-12-07T17:00:00Z'}


class ConsentInputTests(unittest.TestCase):
    def test_canonical_time_and_fields(self):
        d=terms(); result=normalize_terms(d)
        self.assertEqual(result['starts_at'],datetime(2026,12,7,15,tzinfo=timezone.utc))
        self.assertEqual(result['fields'],['kind','uri','valuations'])
        d['starts_at']='2026-12-07T15:00:00Z'; d['fields'].reverse()
        self.assertEqual(normalize_terms(d),result)
        d['organization_scope_id']=1
        self.assertEqual(normalize_terms(d)['organization_scope_id'],1)

    def test_explicit_no_client_scope_or_authority(self):
        for k,v in [('owner_id',1),('world_id',1),('release_id',1),('verified',True),('active',True),('native_admission',True),('score_eligible',True)]:
            with self.subTest(k=k), self.assertRaises(ContractError): normalize_terms({**terms(),k:v})
        for k,v in [('recipient_id',True),('recipient_id',0),('organization_scope_id',None),('revision',0),('resource_id','*'),('purpose','all'),('resource_type',[])]:
            with self.subTest(k=k,v=v), self.assertRaises(ContractError): normalize_terms({**terms(),k:v})

    def test_distinct_purpose_allowlists(self):
        d=terms(); d['purpose']='discovery'
        with self.assertRaises(ContractError): normalize_terms(d)
        d['fields']=['kind','uri']; normalize_terms(d)
        for f in ('note','valuations','evidence_refs','assertion_refs','experience','candidate_citation'):
            with self.subTest(f=f), self.assertRaises(ContractError): normalize_terms({**d,'fields':['kind','uri',f]})
        for p in ('calculation','smart_vote'):
            normalize_terms({**d,'purpose':p,'fields':['kind','uri','valuations']})
            with self.assertRaises(ContractError): normalize_terms({**d,'purpose':p,'fields':['kind','uri','note']})
        for f in ([],['uri'],['kind','uri','uri'],['kind','uri',{}],['kind','uri','evidence_refs']):
            with self.assertRaises(ContractError): normalize_terms({**terms(),'fields':f})

    def test_inclusive_start_exclusive_expiration_revocation(self):
        d=normalize_terms(terms()); start,end=d['starts_at'],d['expires_at']
        self.assertEqual(temporal_state(start,end,None,start-timedelta(microseconds=1)),'pending')
        self.assertEqual(temporal_state(start,end,None,start),'active')
        self.assertEqual(temporal_state(start,end,None,end-timedelta(microseconds=1)),'active')
        self.assertEqual(temporal_state(start,end,None,end),'expired')
        self.assertEqual(temporal_state(start,end,start,end),'revoked')
        for v in ('2026-12-07','2026-12-07T16:00:00','2026-13-01T16:00:00Z','2026-12-07T17:00:00Z'):
            with self.assertRaises(ContractError): normalize_terms({**terms(),'starts_at':v})

    def test_minimal_projection_and_no_nested_proof_refs(self):
        d=competence(); d['candidate_citation']={'state_ref':'urn:private'}; d['note']='private'; d['experience']={'experience_id':'hidden'}
        d['valuations'][0]['evidence_refs']=['urn:private:proof']; d['valuations'][0]['validation_refs']=['urn:private:validator']
        before=deepcopy(d)
        self.assertEqual(set(project(d,'competence',['kind','uri'])),{'esco_release','kind','uri'})
        p=project(d,'competence',['kind','uri','valuations','evidence_refs'])
        self.assertNotIn('evidence_refs',p); self.assertNotIn('validation_refs',p['valuations'][0]); self.assertNotIn('evidence_refs',p['valuations'][0]); self.assertEqual(d,before)
        e=declaration(); e['orgo_task']={'task_id':'private'}
        p=project(e,'experience',['semantic_refs','task','orgo_task'])
        self.assertEqual(set(p),{'esco_release','semantic_refs','task'})
