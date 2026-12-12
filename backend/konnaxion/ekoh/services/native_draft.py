"""Create an owner-authored native candidate, without persisting it."""
from copy import deepcopy
from uuid import uuid4
from .source_contracts import ContractError, GA, RELEASE, semantic_refs, plan_revision
from .native_preview import capsule, holder_preview, inspect_native
from .native_projection import projection, next_revisions

KINDS={"practice","employment","training","mentoring","volunteering","other"}
PERFORMANCE={"declared","assigned","performed_claimed","contribution_unknown"}
LEVELS={"beginner","assisted","autonomous","advanced","expert"}
TEXT_FIELDS={"task","contribution","outcome","conditions","organization_label","role_title","department"}
def need(ok,code):
    if not ok:raise ContractError(code)
def string(value,required=False):
    need(isinstance(value,str) and len(value)<=2000 and (not required or bool(value.strip())),"native_draft_invalid_text")
    return value.strip()
def draft(current,holder,command,lookup,*,today,previous_projection=()):
    """Caller resolves the subject and admitted source through the trusted host."""
    need(isinstance(command,dict) and set(command) in ({"expected_previous_revision","operation"},{"expected_previous_revision","operation","experience_ref","experience"}),"native_draft_command_invalid")
    revision=command["expected_previous_revision"]
    need(type(revision) is int and revision==(current["revision"] if current else 0) and 0<=revision<2147483647,"native_draft_revision_changed")
    op=command["operation"]
    need(op in ("create_blank","upsert_experience"),"native_draft_operation_invalid")
    if current:
        need(current["subject_ref"]==holder and current["synthetic"] is False,"native_draft_holder_mismatch")
        result=deepcopy(current);result["revision"]+=1
    else:
        result={"format":GA,"state_ref":"urn:kristal:state:ekoh-"+uuid4().hex,"revision":1,
                "subject_ref":holder,"esco_release":RELEASE,"synthetic":False,"experiences":{}}
    if op=="create_blank":
        need(current is None and set(command)=={"expected_previous_revision","operation"},"native_draft_blank_exists")
    else:
        need(set(command)=={"expected_previous_revision","operation","experience_ref","experience"},"native_draft_command_invalid")
        ref=command["experience_ref"];data=command["experience"]
        need(ref is None or isinstance(ref,str) and ref in result["experiences"],"native_draft_experience_unknown")
        need(isinstance(data,dict) and set(data)<={"task","contribution","outcome","conditions","kind","organization_label","role_title","department","performance_state","semantic_refs","level"},"native_draft_experience_invalid")
        need({"task","contribution","conditions","performance_state","semantic_refs"}<=set(data),"native_draft_experience_invalid")
        for k in set(data)&TEXT_FIELDS:string(data[k],k in ("task","contribution","conditions"))
        need(isinstance(data["performance_state"],str) and data["performance_state"] in PERFORMANCE,"native_draft_performance_invalid")
        refs=semantic_refs(data["semantic_refs"])
        level=data.get("level","")
        need(isinstance(level,str) and (not level or level in LEVELS),"native_draft_level_invalid")
        if ref is None:
            need(isinstance(data.get("kind"),str) and data["kind"] in KINDS,"native_draft_context_invalid")
            ref="urn:ekoh:experience:"+uuid4().hex
            ctx={"kind":data["kind"],"conditions":string(data["conditions"],True)}
            for k in ("organization_label","role_title","department"):
                if data.get(k):ctx[k]=string(data[k])
            provenance=[]
            if ctx["kind"]=="employment":
                need(bool(ctx.get("organization_label")) and bool(ctx.get("role_title")),"native_draft_employment_context_required")
                # Local self-declared reference; NOT a resolved organization identity.
                ctx["organization_ref"]="urn:ekoh:self-declared-organization:"+uuid4().hex
                provenance=[ctx["organization_ref"]]
            exp={"revision":1,"asserted_by":holder,"asserted_on":today,"context":ctx,
                 "provenance_refs":provenance,"evidence_refs":[],"validation_refs":[],"valuations":[]}
        else:
            exp=deepcopy(result["experiences"][ref])
            need(exp["asserted_by"]==holder,"native_nonself_assertion_requires_review")
            need(not (set(data)&{"kind","organization_label","role_title","department"}),"native_draft_context_identity_immutable")
            old_rev=exp["revision"];exp.update(revision=old_rev+1,supersedes_revision=old_rev,asserted_on=today)
            exp["context"]["conditions"]=string(data["conditions"],True)
            # Additive only, preserve all prior references and citations.
            old=exp["semantic_refs"]
            refs={k:sorted(set(old[k])|set(refs[k])) for k in refs}
        exp.update(task=string(data["task"],True),contribution=string(data["contribution"],True),
                   performance_state=data["performance_state"],semantic_refs=refs)
        if "outcome" in data:
            outcome=string(data["outcome"])
            if outcome:exp["outcome"]=outcome
            else:exp.pop("outcome",None)
        if level:
            val={"dimension":"mastery","value_semantics":"ordinal","value_state":"known",
                 "value":level,"method":"ekoh-personal-self-assessment/1","scale":"urn:ekoh:scale:mastery-ordinal:1",
                 "assessed_by":holder,"assessed_on":today,"basis":"self_assessed","context":exp["context"]["conditions"]}
            if val not in exp["valuations"]:exp["valuations"].append(val)
        result["experiences"][ref]=exp
    native=capsule(result)
    preview=holder_preview(native,holder_ref=holder,lookup=lookup)
    incoming=inspect_native(native,lookup)
    before=inspect_native(capsule(current),lookup) if current else None
    plan_revision(before,incoming)
    next_revisions(projection(result),previous_projection)
    return {"capsule":native,"preview":preview}
