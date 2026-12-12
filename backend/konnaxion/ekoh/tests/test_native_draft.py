from copy import deepcopy
import unittest
from .test_source_contracts import fake_lookup,SKILL,KNOWLEDGE
from konnaxion.ekoh.services.native_draft import draft
from konnaxion.ekoh.services.native_projection import projection,next_revisions
from konnaxion.ekoh.services.source_contracts import ContractError
HOLDER="urn:ekoh:holder:fixture"
def run(current,command,prior=()):
    return draft(current,HOLDER,command,fake_lookup,today="2026-12-12",previous_projection=prior)
def source(result):return result["capsule"]["artifact"]["payload"]["document"]
def exp():
    return {"kind":"practice","conditions":"Fixture context","task":"Test","contribution":"Self declared",
        "performance_state":"performed_claimed","semantic_refs":{"occupation_refs":[],"skill_refs":[SKILL],"knowledge_refs":[]},"level":"autonomous"}
def cmd(data,revision=0,ref=None):return {"expected_previous_revision":revision,"operation":"upsert_experience","experience_ref":ref,"experience":data}
class NativeDraftTests(unittest.TestCase):
    def test_blank_and_first_experience(self):
        blank=source(run(None,{"operation":"create_blank","expected_previous_revision":0}))
        self.assertEqual(blank["experiences"],{})
        result=run(None,cmd(exp()));d=source(result)
        self.assertEqual(d["revision"],1)
        e=next(iter(d["experiences"].values()))
        self.assertEqual(e["valuations"][0]["basis"],"self_assessed")
        self.assertFalse(result["preview"]["native_admission"])
        self.assertEqual(len(projection(d)),2)
    def test_update_preserves_lineage_and_reference(self):
        d=source(run(None,cmd(exp())));prior=next_revisions(projection(d),[])
        old=deepcopy(d)
        ref=next(iter(d["experiences"]));v=exp();v.pop("kind");v["task"]="Revised";v["level"]="";v["semantic_refs"]={"occupation_refs":[],"skill_refs":[],"knowledge_refs":[KNOWLEDGE]}
        new=source(run(d,cmd(v,1,ref),prior))
        self.assertEqual(d,old);self.assertEqual(new["revision"],2)
        e=new["experiences"][ref];self.assertEqual(e["revision"],2);self.assertEqual(e["supersedes_revision"],1)
        self.assertIn(SKILL,e["semantic_refs"]["skill_refs"]);self.assertIn(KNOWLEDGE,e["semantic_refs"]["knowledge_refs"])
        self.assertEqual(e["valuations"],old["experiences"][ref]["valuations"])
    def test_invalid_or_foreign_and_stale(self):
        for data in ({**exp(),"asserted_by":"urn:other:person"},{**exp(),"level":"certified"},{**exp(),"kind":"employment"}):
            with self.assertRaises(ContractError):run(None,cmd(data))
        with self.assertRaises(ContractError):run(None,cmd(exp(),1))
    def test_employment_self_declared_org_not_authoritative(self):
        data={**exp(),"kind":"employment","organization_label":"Fixture","role_title":"Technician"}
        e=next(iter(source(run(None,cmd(data)))["experiences"].values()))
        self.assertTrue(e["context"]["organization_ref"].startswith("urn:ekoh:self-declared-organization:"))
        self.assertIn(e["context"]["organization_ref"],e["provenance_refs"])
