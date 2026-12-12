from copy import deepcopy
import unittest
from .test_native_preview import personal, HOLDER
from konnaxion.ekoh.services.native_projection import projection,next_revisions
from konnaxion.ekoh.services.source_contracts import ContractError

def draft():
    doc=personal()
    # The real fixture includes an assertion by a third party; this first
    # admission path accepts only explicit self declarations.
    for exp in doc["experiences"].values():exp["asserted_by"]=HOLDER
    return doc

class NativeProjectionTests(unittest.TestCase):
    def test_deterministic_preserves_source_and_links(self):
        doc=draft();before=deepcopy(doc)
        rows=projection(doc);self.assertEqual(rows,projection(doc));self.assertEqual(doc,before)
        self.assertEqual(sum(x["type"]=="experience" for x in rows),5)
        comps=[x for x in rows if x["type"]=="competence"]
        self.assertTrue(comps)
        self.assertTrue(all(not r["declaration"]["valuations"] for r in comps))
        self.assertTrue(all(r["declaration"]["candidate_citation"]["state_ref"]==doc["state_ref"] for r in comps))
        p=next_revisions(rows,[])
        self.assertTrue(all(r["revision"]==1 for r in p))
        doc["revision"]=2
        p2=next_revisions(projection(doc),p)
        self.assertTrue(all(r["revision"]==2 for r in p2))
        self.assertTrue(all(r["declaration"]["experience"]["revision"]==2 for r in p2 if r["type"]=="competence"))

    def test_third_party_assertion_not_promoted(self):
        d=draft();next(iter(d["experiences"].values()))["asserted_by"]="urn:other:person"
        with self.assertRaisesRegex(ContractError,"native_nonself_assertion_requires_review"):projection(d)

    def test_no_implicit_withdrawal(self):
        d=draft();p=next_revisions(projection(d),[])
        del d["experiences"][next(iter(d["experiences"]))]
        with self.assertRaisesRegex(ContractError,"native_explicit_withdrawal_required"):next_revisions(projection(d),p)
