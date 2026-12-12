"""Deterministic private projection. No consent, score or external verification."""
import json
from uuid import uuid5, NAMESPACE_URL
from .source_contracts import ContractError
from .experience_input import validate_command as experience_command
from .competence_input import validate_command as competence_command

def resource_id(doc, exp_ref, kind, uri=""):
    # Scoped database identity also includes the authenticated owner and release.
    basis=json.dumps([doc["subject_ref"],doc["state_ref"],exp_ref,kind,uri],ensure_ascii=False,separators=(",",":"))
    return str(uuid5(NAMESPACE_URL,"konnaxion:ekoh:native-projection:1:"+basis))

def projection(doc):
    experience_rows=[]; competence_rows=[]
    for ref,e in sorted(doc["experiences"].items()):
        if e["asserted_by"]!=doc["subject_ref"]:
            raise ContractError("native_nonself_assertion_requires_review")
        context={k:v for k,v in e["context"].items() if k not in ("organization_ref","role_ref")}
        if context["kind"]=="employment" and "organization_label" not in context:
            # Preserve the cited organization reference, not an invented label.
            context["organization_label"]=e["context"]["organization_ref"]
        exp={k:e[k] for k in ("task","contribution","performance_state","semantic_refs","outcome","orgo_task") if k in e}
        exp.update(format="ekoh.personal-declaration/1",esco_release=doc["esco_release"],context=context)
        _,_,exp=experience_command({"revision":1,"declaration":exp})
        eid=resource_id(doc,ref,"experience")
        experience_rows.append({"type":"experience","id":eid,"declaration":exp})
        for field,kind in (("skill_refs","know-how"),("knowledge_refs","knowledge")):
            for uri in sorted(e["semantic_refs"][field]):
                # GA valuations assess the experience as a whole. Never attribute
                # them to every skill. The exact source document keeps them.
                data={"format":"ekoh.competence-declaration/1","esco_release":doc["esco_release"],
                      "kind":kind,"uri":uri,"experience":{"experience_id":eid,"revision":1},
                      "candidate_citation":{"state_ref":doc["state_ref"],"state_revision":doc["revision"],
                          "experience_ref":ref,"experience_revision":e["revision"]},
                      "provenance_refs":e["provenance_refs"],"evidence_refs":e["evidence_refs"],
                      "validation_refs":e["validation_refs"]}
                _,_,data=competence_command({"revision":1,"declaration":data})
                competence_rows.append({"type":"competence","id":resource_id(doc,ref,kind,uri),"declaration":data})
    result=experience_rows+competence_rows
    if len(result)>512:raise ContractError("native_projection_limit")
    if len({(p["type"],p["id"]) for p in result})!=len(result):raise ContractError("native_projection_duplicate")
    return result

def next_revisions(rows, previous):
    """No implicit removal. Every accepted revision supersedes previous grants."""
    old={(r["type"],r["id"]):r for r in previous}
    new={(r["type"],r["id"]):r for r in rows}
    if set(old)-set(new):raise ContractError("native_explicit_withdrawal_required")
    revisions={k:(old[k]["revision"]+1 if k in old else 1) for k in new}
    result=[]
    for row in rows:
        k=row["type"],row["id"];data=dict(row["declaration"])
        if row["type"]=="competence":
            link=dict(data["experience"])
            link["revision"]=revisions[("experience",link["experience_id"])]
            data["experience"]=link
        result.append({**row,"revision":revisions[k],"declaration":data})
    return result
