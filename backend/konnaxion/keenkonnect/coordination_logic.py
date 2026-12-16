"""Owner-side development receipt projections. No personal dossier data."""
import json
from .orgo_work_contract import digest,receipt,need
PREFIX="EkoH-Orgo-work-v1:"
IK_PREFIX="Katalyse-IK-dev-v1:"
FORMAT="keenkonnect.project-coordination/1"
STATUSES={"PENDING","IN_PROGRESS","ON_HOLD","COMPLETED","FAILED","ESCALATED","CANCELLED"}

def reserved(value):
    return isinstance(value,str) and value.startswith(PREFIX)

def scope_for(runtime,pid):
    return {"universe":runtime.universe_key,"world":runtime.world_key,"world_id":runtime.world_id,"release_id":runtime.release_id,"project_id":pid}

def is_dev_scope(s):
    return (s["universe"],s["world"],s["world_id"],s["release_id"])==("fakeplant","fp-electromecanique-informatique",58,132)

def validate_command(body,scope):
    need(isinstance(body,dict) and set(body)=={"format","scope","task_ids"} and body["format"]==FORMAT and body["scope"]==scope,"coordination_scope_changed")
    ids=body["task_ids"]
    need(isinstance(ids,list) and 1<=len(ids)<=6 and all(type(x) is int and x>0 for x in ids) and len(set(ids))==len(ids),"invalid_task_selection")
    return ids

def verify_readback(row,item):
    r=receipt(row,item)
    need(r["status"] in STATUSES,"Unknown Orgo status")
    need(row.get("title")==item["body"]["title"] and row["metadata"].get("semantic_refs")==item["body"]["metadata"]["semantic_refs"],"Orgo content diverged")
    return r

def receipt_scope(rec,scope,task_id):
    expected={"format":"keenkonnect.orgo-work-source/1",**scope,"project_task_id":task_id}
    need(rec.get("source")==expected and rec.get("source_task_id")==task_id,"Stored receipt wrong scope")
    return True

def historical_proposal(return_description,feedback_description,scope,resource_id,received_at):
    """Reverify stored digest and bound decision, not expired transport MACs."""
    need(return_description.startswith(IK_PREFIX),"Invalid return record")
    saved=json.loads(return_description[len(IK_PREFIX):])
    submission=saved["submission"];e=submission["envelope"];candidate=submission["candidate"]
    expected={k:v for k,v in scope.items() if k!="world_id"}
    expected["project_id"]=str(expected["project_id"])
    need(e["data"]["scope"]==expected and e["subject"]=={"type":"konnaxion.project","id":expected["project_id"]},"Return scope mismatch")
    need(e["profile"]["id"]=="katalyse.return.submit","Wrong return profile")
    p=candidate["projection"];d="sha256:"+digest(p)
    need(d==candidate["projection_digest"]==e["data"]["projection_digest"]==candidate["review"]["projection_digest"],"Return digest mismatch")
    need(candidate["review"]["decision"]=="approve" and candidate["owner_acceptance"] is False and candidate["canonical_artifact"] is False and p["owner_acceptance"] is False,"Return not a draft")
    final=saved["reply"]["receipts"][1]
    need(saved["reply"]["envelope"]==e and final["status"]=="succeeded" and final["data"]["owner_record_ref"]=="resource:"+str(resource_id),"Return receipt mismatch")
    decision=None
    if feedback_description:
        need(feedback_description.startswith(IK_PREFIX),"Invalid feedback record")
        f=json.loads(feedback_description[len(IK_PREFIX):])
        fe=f["envelope"];de=f["decision"]
        need(fe["profile"]["id"]=="katalyse.feedback.submit" and fe["data"]["scope"]==expected and fe["correlation_id"]==e["correlation_id"],"Feedback scope mismatch")
        need(de["proposal_interaction_id"]==e["id"] and de["projection_digest"]==d and de["decision"] in ("accepted","rejected","changes_requested") and fe["data"]["decision"]==de["decision"] and fe["data"]["decision_digest"]=="sha256:"+digest(de),"Feedback binding mismatch")
        need(fe["data"]["owner_receipt_ref"]==final["id"],"Feedback receipt mismatch")
        decision=de["decision"]
    return {"resource_id":resource_id,"received_at":received_at,"projection_digest":d,
            "summary":p["summary"][:1200],"recommendations":[x["statement"][:1000] for x in p["findings"] if x["classification"]=="recommendation"][:8],
            "decision":decision,"owner_acceptance":False,"canonical_artifact":False,"historical":True}
