"""Project-owner session API for the isolated FakePlant IK qualification."""
import json
from django.conf import settings
from django.db import connection,transaction
from rest_framework.exceptions import PermissionDenied,ValidationError
from rest_framework.response import Response
from konnaxion.security_controls import user_can_manage_project
from .models import Project,ProjectResource
from .katalyse_context import project_context
from .katalyse_ik_common import *

PREFIX="Katalyse-IK-dev-v1:"
def reserved(value):return isinstance(value,str) and value.startswith(PREFIX)
def endpoint_action(request,view,command=None):
    data=request.data if command is None else command
    if not settings.DEBUG:raise PermissionDenied("Development adapter disabled")
    try:
        packet=project_context(request,view)
        if packet.status_code!=200:return packet
        c=packet.data["context"]
        need({k:c[k] for k in scope()}==scope(),"Unexpected project scope")
        lane=config()["lane"];p=view.get_object()
        if not user_can_manage_project(request.user,p):raise PermissionDenied("Project manager required")
        # Ensure this is the same physical release table for the record.
        from konnaxion.worlds.runtime import get_world_runtime
        with connection.cursor() as cur:
            cur.execute("SELECT n.nspname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE c.oid=to_regclass(%s)",[ProjectResource._meta.db_table])
            need(cur.fetchone()==(get_world_runtime().domain_schema,),"Resource schema mismatch")
        op=data["op"]
        with transaction.atomic():
            p=Project.objects.select_for_update().get(pk=p.pk)
            need(user_can_manage_project(request.user,p),"Project manager required")
            def read(kind):
                r=ProjectResource.objects.filter(project=p,title=PREFIX+lane+":"+kind).first()
                return (r,json.loads(r.description[len(PREFIX):])) if r else (None,None)
            def store(kind,body):
                old,value=read(kind)
                if old:
                    need(value==body,"Divergent replay")
                    return old
                return ProjectResource.objects.create(project=p,title=PREFIX+lane+":"+kind,description=PREFIX+canon(body),file_type="other",uploaded_by=request.user)
            if op=="intake":
                need(set(data)=={"op","intention"},"Unexpected intake fields")
                intention=data["intention"];need(isinstance(intention,str) and 0<len(intention)<=4000,"Invalid intention")
                old,body=read("intake")
                if old:
                    need(body["intention"]==intention and body["context"]==packet.data,"Intake source changed")
                    return Response(sign("konnaxion",body))
                mandate="mandate:"+lane
                e=envelope("katalyse.context.intake",{"context_digest":packet.data["digest"],"context_ref":"context:"+lane,"intention_ref":"intention:"+lane,"intention_digest":digest(intention)},mandate,lane,"intake:"+lane)
                body={"envelope":e,"context":packet.data,"intention":intention}
                store("intake",body);return Response(sign("konnaxion",body))
            _,intake=read("intake");need(intake and intake["context"]==packet.data,"Mandate absent or stale")
            if op=="return":
                need(set(data)=={"op","packet","intake_receipt"},"Unexpected return fields")
                verify_receipts(intake["envelope"],data["intake_receipt"],"katalyse")
                body=verify(data["packet"],"katalyse");e=body["envelope"];check(e)
                need(e["profile"]["id"]=="katalyse.return.submit" and e["authority"]["claims"]==intake["envelope"]["authority"]["claims"] and e["correlation_id"]==lane and e["data"]["context_digest"]==packet.data["digest"],"Return mandate mismatch")
                proposal=body["candidate"];d=e["data"]
                need(d["destination"]=="konstruct" and proposal["owner_acceptance"] is False and proposal["canonical_artifact"] is False and proposal["projection_digest"]==d["projection_digest"]==digest(proposal["projection"]) and proposal["review"]["projection_digest"]==d["projection_digest"] and proposal["review"]["decision"]=="approve","Invalid reviewed proposal")
                need(proposal["projection"]["cycle_id"]==d["cycle_ref"] and proposal["projection"]["destinations"]["konstruct"],"Wrong cycle or destination")
                old,saved=read("return");need(not old or saved["submission"]==body,"Divergent replay")
                if old:return Response(sign("konnaxion",saved["reply"]))
                # Lock above serializes creation, and final receipt is persisted in the same transaction.
                item=ProjectResource.objects.create(project=p,title=PREFIX+lane+":return",description=PREFIX+"{}",file_type="other",uploaded_by=request.user)
                reply={"envelope":e,"receipts":receipts(e,"resource:"+str(item.pk))}
                item.description=PREFIX+canon({"submission":body,"reply":reply});item.save(update_fields=["description"])
                return Response(sign("konnaxion",reply))
            if op=="feedback":
                need(set(data)=={"op","decision"} and data["decision"] in ("accepted","rejected","changes_requested"),"Explicit bounded project feedback required")
                _,saved=read("return");need(saved,"No registered proposal")
                old,body=read("feedback")
                if old:
                    need(body["decision"]["decision"]==data["decision"],"Divergent feedback replay")
                    return Response(sign("konnaxion",body))
                e=saved["submission"]["envelope"];final=saved["reply"]["receipts"][1]
                decision={"decision":data["decision"],"proposal_interaction_id":e["id"],"projection_digest":e["data"]["projection_digest"],"destination":"konstruct"}
                f=envelope("katalyse.feedback.submit",{"context_digest":packet.data["digest"],"proposal_interaction_id":e["id"],"proposal_fingerprint":fingerprint(e),"projection_digest":e["data"]["projection_digest"],"destination":"konstruct","decision_ref":"decision:"+lane,"decision_digest":digest(decision),"decision":decision["decision"],"owner_receipt_ref":final["id"]},intake["envelope"]["authority"]["claims"][0],lane,"feedback:"+lane)
                body={"envelope":f,"decision":decision,"return_receipt":sign("konnaxion",saved["reply"])}
                store("feedback",body);return Response(sign("konnaxion",body))
            raise ValueError("Unknown operation")
    except (ValueError,KeyError,TypeError,FileNotFoundError) as exc:raise ValidationError("Invalid or unavailable IK development exchange") from exc
