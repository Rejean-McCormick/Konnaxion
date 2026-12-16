"""Owner-operated local FakePlant coordination. Not an adopted production connector."""
import http.client
import json
import os
from pathlib import Path
import subprocess
import uuid
from django.conf import settings
from django.db import connection,transaction
from rest_framework.exceptions import PermissionDenied,ValidationError
from rest_framework.response import Response
from konnaxion.worlds.runtime import get_world_runtime
from .katalyse_context import project_context
from .models import Project,ProjectTask,ProjectTeam,ProjectResource
from .school_access import is_school_project
from .orgo_work_contract import plan,orgo_context,ORG,WORLD,digest
from .coordination_logic import PREFIX,IK_PREFIX,FORMAT,scope_for,is_dev_scope,validate_command,verify_readback,receipt_scope,historical_proposal

class OrgoUnavailable(RuntimeError):pass

def credential():
    # Local debugging only; fixed operator-owned DPAPI file, no HTTP-supplied path.
    if not settings.DEBUG or os.name!="nt":raise OrgoUnavailable("orgo_local_access_unavailable")
    file=Path(settings.BASE_DIR).parent.parent/"Tandem_Local"/"fakeplant-orgo-ekoh-work-token.DPAPI.txt"
    if not file.is_file():raise OrgoUnavailable("orgo_credential_missing")
    env=os.environ.copy();env["KOA_COORDINATION_TOKEN_FILE"]=str(file)
    command="$ErrorActionPreference='Stop';$s=Get-Content -LiteralPath $env:KOA_COORDINATION_TOKEN_FILE -Raw | ConvertTo-SecureString; [Console]::Write([Net.NetworkCredential]::new('', $s).Password)"
    try:
        result=subprocess.run(["pwsh.exe","-NoProfile","-NonInteractive","-Command",command],env=env,capture_output=True,timeout=12,check=True)
        token=result.stdout.decode("ascii").strip()
        if not 40<=len(token)<=100 or not all(c.isalnum() or c in "-_" for c in token):raise ValueError()
        return token
    except (OSError,subprocess.SubprocessError,ValueError,UnicodeError):raise OrgoUnavailable("orgo_credential_unavailable") from None

class OrgoClient:
    def __init__(self,token):self.token=token
    def call(self,method,path,body=None,key=None):
        # Fixed loopback peer; HTTPConnection never follows redirects.
        h={"Authorization":"Bearer "+self.token,"X-Organization-ID":ORG,"X-Orgo-World-Key":WORLD}
        if key:h["Idempotency-Key"]=key
        data=None
        if body is not None:h["Content-Type"]="application/json";data=json.dumps(body,ensure_ascii=False).encode()
        c=http.client.HTTPConnection("127.0.0.1",21111,timeout=12)
        try:
            c.request(method,"/api/v3/"+path,body=data,headers=h);r=c.getresponse()
            if r.status not in (200,201):raise OrgoUnavailable("orgo_http_"+str(r.status))
            raw=r.read(2_000_001)
            if len(raw)>2_000_000:raise OrgoUnavailable("orgo_response_limit")
            obj=json.loads(raw)
            if obj.get("ok") is not True or not isinstance(obj.get("data"),dict):raise OrgoUnavailable("orgo_invalid_response")
            return obj["data"]
        except (OSError,http.client.HTTPException,ValueError,AttributeError):raise OrgoUnavailable("orgo_unavailable") from None
        finally:c.close()
    def check(self):
        try:orgo_context(self.call("GET","auth/me"))
        except ValueError:raise OrgoUnavailable("orgo_scope_mismatch") from None
    def task(self,task_id):
        return self.call("GET","tasks/"+str(uuid.UUID(task_id)))

def scope_guard(request,view):
    if not settings.DEBUG or request.META.get("REMOTE_ADDR") not in ("127.0.0.1","::1"):
        raise PermissionDenied("Local development coordination only.")
    packet=project_context(request,view)
    if packet.status_code!=200:return packet,None,None
    p=view.get_object();runtime=get_world_runtime();scope=scope_for(runtime,p.pk)
    if not is_dev_scope(scope) or p.creator_id!=request.user.pk or is_school_project(p):
        raise PermissionDenied("Exact FakePlant project creator required.")
    with connection.cursor() as cur:
        for m in (ProjectTask,ProjectResource):
            cur.execute("SELECT n.nspname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE c.oid=to_regclass(%s)",[m._meta.db_table])
            if cur.fetchone()!=(runtime.domain_schema,):return Response({"code":"WORLD_CONTEXT_UNAVAILABLE"},status=503),None,None
    return None,p,scope

def stored_receipts(p,scope):
    result={}
    for r in ProjectResource.objects.filter(project=p,title__startswith=PREFIX).order_by("pk")[:101]:
        if len(result)>=100:raise ValidationError("Too many coordination links")
        try:
            tid=int(r.title[len(PREFIX):]);rec=json.loads(r.description[len(PREFIX):])
            if not r.description.startswith(PREFIX) or tid in result:raise ValueError()
            receipt_scope(rec,scope,tid);uuid.UUID(rec["orgo_task_id"])
        except (ValueError,KeyError,TypeError,AttributeError):raise ValidationError("Invalid stored work receipt") from None
        result[tid]=rec
    return result

def task_rows(p):
    rows=list(ProjectTask.objects.filter(project=p).order_by("order","pk").values("id","project_id","title","status","due_date")[:101])
    if len(rows)>100:raise ValidationError("Project task limit")
    return rows

def latest_analysis(p,scope):
    r=ProjectResource.objects.filter(project=p,title__startswith=IK_PREFIX,title__endswith=":return").order_by("-uploaded_at","-pk").first()
    if not r:return None,"absent"
    f=ProjectResource.objects.filter(project=p,title=r.title.removesuffix(":return")+":feedback").first()
    try:return historical_proposal(r.description,f.description if f else None,scope,r.pk,r.uploaded_at.isoformat()),"historical"
    except (ValueError,KeyError,TypeError,AttributeError,IndexError):return None,"invalid"

def snapshot(p,scope,client=None):
    rows=task_rows(p);saved=stored_receipts(p,scope);live={}
    state="unlinked"
    if saved:
        try:
            if client is None:client=OrgoClient(credential());client.check()
            for t in rows:
                rec=saved.get(t["id"])
                if rec:
                    item=plan(scope,p.pk,[{"id":t["id"],"project":p.pk,"status":"todo","title":t["title"]}])[0]
                    if rec["payload_sha256"]!=item["payload_sha256"]:continue
                    current=verify_readback(client.task(rec["orgo_task_id"]),item)
                    if current["orgo_task_id"]!=rec["orgo_task_id"]:raise ValueError("canonical mismatch")
                    live[t["id"]]=current
            state="live"
        except (OrgoUnavailable,ValueError):state="unavailable";live={}
    proposal,analysis_state=latest_analysis(p,scope)
    memberships=list(ProjectTeam.objects.filter(project=p).select_related("user").order_by("pk")[:101])
    if len(memberships)>100:raise ValidationError("Project member limit")
    tasks=[{"id":t["id"],"title":t["title"],"status":t["status"],"due_date":t["due_date"],
            "orgo":live.get(t["id"]),"link_exists":t["id"] in saved} for t in rows]
    return {"format":FORMAT,"scope":scope,"tasks":tasks,
            "members":[{"id":m.pk,"name":(getattr(m.user,"name","") or "").strip() or m.user.get_username(),"role":m.role} for m in memberships],
            "orgo_state":state,"analysis":proposal,"analysis_state":analysis_state,
            "can_transfer":p.status in ("idea","progress"),"production_admitted":False}

def endpoint_action(request,view):
    error,p,scope=scope_guard(request,view)
    if error is not None:return error
    if request.method=="GET":return Response(snapshot(p,scope),headers={"Cache-Control":"private, no-store"})
    try:ids=validate_command(request.data,scope)
    except ValueError as e:raise ValidationError(str(e)) from None
    try:
        client=OrgoClient(credential());client.check()
        # Explicit local operator request, not production orchestration. Stable
        # Orgo idempotency permits recovery if remote success precedes local commit.
        with transaction.atomic():
            p=Project.objects.select_for_update().get(pk=p.pk)
            if p.creator_id!=request.user.pk or is_school_project(p) or p.status not in ("idea","progress"):
                raise PermissionDenied("Project no longer open for transfer.")
            rows=list(ProjectTask.objects.select_for_update().filter(project=p,pk__in=ids).values("id","project_id","title","status"))
            if len(rows)!=len(ids) or any(t["status"]!="todo" for t in rows):raise ValidationError("Selected tasks are no longer open.")
            saved=stored_receipts(p,scope)
            items=plan(scope,p.pk,[{**t,"project":p.pk} for t in rows])
            for item in items:
                tid=item["source"]["project_task_id"];old=saved.get(tid)
                if old:
                    if old["payload_sha256"]!=item["payload_sha256"]:raise ValidationError("Source changed; reconcile existing work first.")
                    current=verify_readback(client.task(old["orgo_task_id"]),item)
                    if current["orgo_task_id"]!=old["orgo_task_id"]:raise ValidationError("Canonical task changed.")
                    continue
                created=verify_readback(client.call("POST","tasks",item["body"],item["key"]),item)
                current=verify_readback(client.task(created["orgo_task_id"]),item)
                if current["orgo_task_id"]!=created["orgo_task_id"]:raise ValidationError("Canonical task changed.")
                ProjectResource.objects.create(project=p,title=PREFIX+str(tid),description=PREFIX+json.dumps(current,ensure_ascii=False,sort_keys=True,separators=(",",":")),file_type="other",uploaded_by=request.user)
        return Response(snapshot(p,scope,client),headers={"Cache-Control":"private, no-store"})
    except OrgoUnavailable as e:return Response({"code":str(e)},status=503)
    except ValueError:return Response({"code":"WORK_RECEIPT_CONFLICT"},status=409)
