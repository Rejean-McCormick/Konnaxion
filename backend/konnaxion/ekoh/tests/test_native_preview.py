from copy import deepcopy
import unittest
from .test_source_contracts import ORIGINAL, fake_lookup, WIRING
from konnaxion.ekoh.services.native_preview import capsule, bind_blank, holder_preview, inspect_native
from konnaxion.ekoh.services.source_contracts import ContractError

HOLDER = "urn:konnaxion:ekoh:holder:" + "a"*64

def personal():
    d=deepcopy(ORIGINAL)
    old=d["subject_ref"]; d["synthetic"]=False; d["subject_ref"]=HOLDER
    for e in d["experiences"].values():
        if e["asserted_by"]==old: e["asserted_by"]=HOLDER
        for v in e["valuations"]:
            if v["assessed_by"]==old: v["assessed_by"]=HOLDER
    return d

def blank():
    return {**personal(),"state_ref":"urn:kristal:state:blank","subject_ref":"urn:kristal:unbound:blank","experiences":{}}

class NativePreviewTests(unittest.TestCase):
    def test_blank_explicit_binding_and_readback(self):
        source=capsule(blank()); copy=deepcopy(source)
        result=bind_blank(source,holder_ref=HOLDER,lookup=fake_lookup)
        self.assertEqual(source,copy)
        bound=result["capsule"]; self.assertEqual(bound["artifact"]["payload"]["document"]["subject_ref"],HOLDER)
        self.assertEqual(result["preview"],holder_preview(bound,holder_ref=HOLDER,lookup=fake_lookup))
        self.assertFalse(result["preview"]["native_admission"])
        self.assertEqual(result["preview"]["experience_count"],0)

    def test_populated_self_and_replay(self):
        obj=capsule(personal())
        result=holder_preview(obj,holder_ref=HOLDER,lookup=fake_lookup)
        self.assertEqual(result["experience_count"],5)
        self.assertEqual(result,holder_preview(obj,holder_ref=HOLDER,lookup=fake_lookup))
        for key in ("issuer_verified","native_admission","share_authorized","score_eligible"):
            self.assertFalse(result[key])

    def test_bound_synthetic_and_foreign_rejected(self):
        for d, holder in [(personal(),"urn:other:person"),({**personal(),"synthetic":True},HOLDER),(blank(),HOLDER)]:
            with self.assertRaises(ContractError):
                holder_preview(capsule(d),holder_ref=holder,lookup=fake_lookup)
        with self.assertRaisesRegex(ContractError,"unbound_blank_required"):
            bind_blank(capsule(personal()),holder_ref=HOLDER,lookup=fake_lookup)

    def test_tamper_and_extra_members(self):
        for edit in (lambda n:n["artifact"]["payload"]["document"].update(revision=3),
                     lambda n:n["state"]["references"].append("unexpected"),
                     lambda n:n["artifact"].update(issuer="fake"),
                     lambda n:n["state"].update(state_ref="urn:kristal:state:other")):
            obj=capsule(personal()); edit(obj)
            with self.assertRaises(ContractError): inspect_native(obj,fake_lookup)

    def test_catalogue_failure(self):
        with self.assertRaisesRegex(ContractError,"unresolved_esco_references"):
            holder_preview(capsule(personal()),holder_ref=HOLDER,lookup=lambda *_:{})

    def test_later_revision_is_not_admission_ready(self):
        d=personal(); d["revision"]=2
        result=holder_preview(capsule(d),holder_ref=HOLDER,lookup=fake_lookup)
        self.assertEqual(result["lineage"],"predecessor_required")
