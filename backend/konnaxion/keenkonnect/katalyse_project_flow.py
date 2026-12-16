"""Local FakePlant owner UI orchestrates native Katalyse APIs, never production.
Each explicit action starts an isolated service against the same per-lane SQLite.
Researcher/reviewer are configured demo principals, not independent human identities.
"""
import contextlib
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import time
import uuid
from django.conf import settings
from django.db import transaction
from rest_framework.exceptions import PermissionDenied,ValidationError
from rest_framework.response import Response
from .models import Project
from .project_coordination import scope_guard,snapshot
from .katalyse_ik import endpoint_action as owner_exchange
from .katalyse_ik_common import config_path,config,canon,digest,verify,verify_receipts,VIDEO_SCOPE
from .katalyse_flow_contract import FORMAT,command,need,TERMINAL

def root():
    return Path(os.environ["LOCALAPPDATA"])/"EkoH-Katalyse-Flow"
def state_file():
    return root()/"video-p7.json"
def read_state(scope,uid):
    p=state_file()
    if not p.is_file():return None
    s=json.loads(p.read_text(encoding="utf-8"))
    need(s["scope"]==scope and s["owner_id"]==uid and re.fullmatch("[0-9a-f]{32}",s["lane"]),"analysis_state_scope_mismatch")
    if s["state"] not in TERMINAL and time.time()>=s["expires_at"]:s["state"]="expired"
    return s
def write_state(s):
    p=state_file();p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix("."+uuid.uuid4().hex+".tmp")
    try:tmp.write_text(json.dumps(s,ensure_ascii=False),encoding="utf-8");os.replace(tmp,p)
    finally:tmp.unlink(missing_ok=True)
def close_lane(s):
    p=config_path()
    if p.is_file():
        data=json.loads(p.read_text(encoding="utf-8-sig"))
        if data.get("lane")==s["lane"] and data.get("scope")==VIDEO_SCOPE:p.unlink()
def start_lane(scope,uid,intention):
    p=config_path();p.parent.mkdir(parents=True,exist_ok=True)
    lane=secrets.token_hex(16);expiry=time.time()+3600
    # Existing lane, even a different expired lane, is not overwritten.
    try:
        with p.open("x",encoding="utf-8") as f:
            json.dump({"scope":VIDEO_SCOPE,"lane":lane,"expires_at":expiry,"konnaxion":secrets.token_hex(32),"katalyse":secrets.token_hex(32)},f)
    except FileExistsError:raise ValueError("another_analysis_lane_active") from None
    s={"format":FORMAT,"scope":scope,"owner_id":uid,"lane":lane,"expires_at":expiry,"state":"starting","intention":intention}
    try:write_state(s)
    except BaseException:close_lane(s);raise
    return s

def public(s,scope):
    if not s:return {"format":FORMAT,"scope":scope,"state":"idle","production_admitted":False}
    return {"format":FORMAT,"scope":scope,**{k:s[k] for k in ("state","expires_at","intention","summary","recommendation","snapshot_digest","projection_digest","resource_ref","decision","review_decision","error") if k in s},
            "production_admitted":False,"demo_review":True,"canonical_artifact":False}
def peer(s,request,view,body):
    need(config()["lane"]==s["lane"],"analysis_lane_mismatch")
    r=owner_exchange(request,view,command=body)
    need(r.status_code==200,"owner_exchange_refused")
    return r.data

class Native:
    def __init__(self,s):
        self.s=s
        self.repo=Path(os.environ.get("KONNAXION_KATALYSE_ROOT",str(Path(settings.BASE_DIR).parents[2]/"Katalyse"/"Katalyse")))
        self.python=self.repo/".venv"/"Scripts"/"python.exe"
        self.dir=root()/s["lane"];self.dir.mkdir(parents=True,exist_ok=True)
        self.author=secrets.token_urlsafe(32);self.reviewer=secrets.token_urlsafe(32)
        # Only required Windows runtime variables; do not forward host credentials.
        keep={"PATH","PATHEXT","SYSTEMROOT","WINDIR","TEMP","TMP","LOCALAPPDATA","APPDATA","USERPROFILE","HOME","COMSPEC","SYSTEMDRIVE","PROGRAMFILES","PROGRAMFILES(X86)"}
        self.env={k:v for k,v in os.environ.items() if k.upper() in keep}
        self.env.update(KATALYSE_MODE="demo",KATALYSE_DEMO_TOKEN=self.author,KATALYSE_REVIEWER_TOKEN=self.reviewer,KATALYSE_OTHER_TOKEN="",
            KATALYSE_IK_DEV="1",KATALYSE_ALLOW_PUBLIC_SEARCH="0",KATALYSE_DATABASE_URL="sqlite:///"+(self.dir/"atelier.sqlite").as_posix(),
            KATALYSE_IK_ROOT=os.getenv("KATALYSE_IK_ROOT",r"C:\mycode\Interaction-Kernel\interaction_kernel"),
            PYTHONPATH=str(self.repo/"backend"),PYTHONUTF8="1")
        self.proc=None;self.log=None
    def __enter__(self):
        need(self.python.is_file(),"katalyse_runtime_missing")
        with socket.socket() as sk:
            sk.bind(("127.0.0.1",0));self.port=sk.getsockname()[1]
        self.log=(self.dir/"katalyse.log").open("a",encoding="utf-8")
        try:
            self.proc=subprocess.Popen([str(self.python),"-B","-m","uvicorn","katalyse.api:app","--host","127.0.0.1","--port",str(self.port)],cwd=self.repo,env=self.env,stdout=self.log,stderr=subprocess.STDOUT)
            for _ in range(100):
                need(self.proc.poll() is None,"katalyse_start_failed")
                try:
                    self.call("GET","/healthz",timeout=1)
                    return self
                except (OSError,ValueError,http.client.HTTPException):time.sleep(.2)
            raise ValueError("katalyse_start_timeout")
        except BaseException:self.__exit__(None,None,None);raise
    def __exit__(self,*_):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
        if self.log:self.log.close()
    def call(self,method,path,payload=None,revision=None,reviewer=False,expect=200,timeout=30):
        headers={"Authorization":"Bearer "+(self.reviewer if reviewer else self.author),"Idempotency-Key":secrets.token_hex(24)}
        if payload is not None:headers["Content-Type"]="application/json"
        if revision is not None:headers["If-Match"]=f'"{revision}"'
        c=http.client.HTTPConnection("127.0.0.1",self.port,timeout=timeout)
        try:
            c.request(method,path,body=canon(payload).encode() if payload is not None else None,headers=headers)
            r=c.getresponse()
            need(r.status==expect,"katalyse_http_"+str(r.status))
            data=r.read(2_000_001);need(len(data)<=2_000_000,"katalyse_response_limit")
            return json.loads(data)
        finally:c.close()
    def worker(self):
        subprocess.run([str(self.python),"-B","-m","katalyse.worker","--once"],cwd=self.repo,env=self.env,stdout=self.log,stderr=subprocess.STDOUT,timeout=100,check=True)

IK="/api/integrations/v1/katalyse-ik-dev"
def base(s):return "/api/workbench/v1/workspaces/"+s["workspace"]
def cycle(s):return base(s)+"/cycles/"+s["cycle"]
def minimal_snapshot(project,scope):
    v=snapshot(project,scope)
    need(v["orgo_state"]=="live" and len(v["tasks"])>0 and all(t["orgo"] for t in v["tasks"]),"link_and_verify_tasks_first")
    # No people, private profiles or credentials.
    return {"tasks":[{"id":t["id"],"status":t["status"],"orgo_task_id":t["orgo"]["orgo_task_id"],"orgo_status":t["orgo"]["status"],"orgo_revision":t["orgo"]["revision"]} for t in v["tasks"]]}
def prepare(s,request,view,snap):
    intake=peer(s,request,view,{"op":"intake","intention":s["intention"]})
    e=verify(intake,"konnaxion")["envelope"];ctx=e["data"]["context_digest"]
    snap={"context_digest":ctx,**snap};s["snapshot_digest"]=digest(snap)
    with Native(s) as n:
        ir=n.call("POST",IK,{"op":"intake","packet":intake})
        verify_receipts(e,ir,"katalyse")
        def ref(kind,identifier):return {"owner":"demo-konnaxion","kind":kind,"id":identifier,"scope":"demo-lab","binding":"live"}
        w=n.call("POST","/api/v1/workspaces",{"project_ref":ref("project","fakeplant-video-p7"),"context_ref":ref("context","fakeplant-video-r132-p7"),"enabled_studios":["research","data"],"preferences":{"operator_imported_context_digest":ctx,"pilot_only":True,"ik_dev_lane":s["lane"]}},expect=201)
        s["workspace"]=w["id"]
        note=n.call("POST",base(s)+"/notes/research",{"title":"État opérationnel du projet","markdown":canon(snap),"export_allowed":True},expect=201)
        tasks=snap["tasks"];count=len(tasks);done=sum(t["status"]=="done" for t in tasks)
        job=n.call("POST",base(s)+"/jobs",{"tool":"data.describe","input":{"values":[int(t["status"]=="done") for t in tasks]}},expect=202)
        n.worker();result=n.call("GET",base(s)+"/jobs/"+job["id"])
        need(result["state"]=="succeeded" and result["output"]["value"]["n"]==count and abs(result["output"]["value"]["mean"]-done/count)<1e-9,"analysis_calculation_mismatch")
        c=n.call("POST",base(s)+"/cycles",{"intention":s["intention"],"success_criteria":["Vérifier les états et proposer une prochaine revue de travail."]},expect=201)
        s["cycle"]=c["id"]
        summary=f"{done} sur {count} tâches terminées dans KeenKonnect; {count} références Orgo vérifiées. Les états des deux systèmes restent distincts."
        advice="Vérifier les tâches restantes, confirmer les disponibilités et convenir de la prochaine étape de travail."
        keys=["source","calculation"]
        prepared=n.call("POST",cycle(s)+"/prepare",{"summary":summary,"findings":[{"classification":"observation","statement":summary,"uncertainty":"États administratifs à un instant donné.","evidence_keys":keys},{"classification":"recommendation","statement":advice,"uncertainty":"La qualité du livrable n’a pas été évaluée.","evidence_keys":keys}],"limitations":["Aucune validation scientifique ni évaluation personnelle."],"contradictions":[],"evidence":[{"key":"source","type":"note","id":note["id"],"revision":1},{"key":"calculation","type":"job","id":job["id"]}],"konstruct":[{"title":"Prochaine revue","description":advice,"evidence_keys":keys}],"stockage":[],"kompendio":[],"disclosure_reviewed":True},revision=1)
        s.update(state="prepared",summary=summary,recommendation=advice,projection_digest=prepared["projection_digest"],intake_receipt=ir)

def review(s,body):
    with Native(s) as n:
        c=n.call("GET",cycle(s))
        need(c["projection_digest"]==s["projection_digest"],"projection_changed")
        decision=body["decision"]
        if c["state"]=="prepared":
            c=n.call("POST",cycle(s)+"/review",{"decision":decision,"comment":body["comment"],"projection_digest":s["projection_digest"]},revision=c["revision"],reviewer=True)
        need(c["review"]["decision"]==decision and c["review"]["comment"]==body["comment"] and c["review"]["projection_digest"]==s["projection_digest"],"review_mismatch")
        s.update(state="reviewed" if decision=="approve" else "changes_requested",review_decision=decision)

def return_candidate(s,request,view):
    with Native(s) as n:
        packet=n.call("POST",IK,{"op":"return","workspace_id":s["workspace"],"cycle_id":s["cycle"]})
        e=verify(packet,"katalyse")["envelope"]
        need(e["data"]["projection_digest"]==s["projection_digest"],"return_projection_changed")
        reply=peer(s,request,view,{"op":"return","packet":packet,"intake_receipt":s["intake_receipt"]})
        body=verify_receipts(e,reply,"konnaxion")
        s.update(state="returned",resource_ref=body["receipts"][1]["data"]["owner_record_ref"])

def feedback(s,request,view,decision):
    with Native(s) as n:
        packet=peer(s,request,view,{"op":"feedback","decision":decision})
        e=verify(packet,"konnaxion")["envelope"]
        need(e["data"]["decision"]==decision and e["data"]["projection_digest"]==s["projection_digest"],"feedback_changed")
        reply=n.call("POST",IK,{"op":"feedback","packet":packet})
        verify_receipts(e,reply,"katalyse")
        s.update(state="feedback",decision=decision)

def action(request,view):
    err,p,scope=scope_guard(request,view)
    if err is not None:return err
    if p.pk!=7:raise PermissionDenied("Video qualification project only.")
    try:
        s=read_state(scope,request.user.pk)
        if request.method=="GET":return Response(public(s,scope),headers={"Cache-Control":"private, no-store"})
        with transaction.atomic():
            p=Project.objects.select_for_update().get(pk=p.pk)
            if p.creator_id!=request.user.pk:raise PermissionDenied("Project owner changed.")
            s=read_state(scope,request.user.pk)
            op=command(request.data,scope,s["state"] if s else None)
            if op=="start":
                need(p.status in ("idea","progress"),"project_not_open")
                snap=minimal_snapshot(p,scope)
                if s:close_lane(s)
                s=start_lane(scope,request.user.pk,request.data["intention"].strip())
                try:prepare(s,request,view,snap)
                except BaseException:
                    s["state"]="failed";s["error"]="analysis_prepare_failed";write_state(s)
                    raise
            elif op=="cancel":
                close_lane(s);s["state"]="cancelled"
            elif op=="review":review(s,request.data)
            elif op=="return":return_candidate(s,request,view)
            elif op=="feedback":feedback(s,request,view,request.data["decision"])
            write_state(s)
        if s["state"]=="feedback":close_lane(s)
        return Response(public(s,scope),headers={"Cache-Control":"private, no-store"})
    except ValueError as e:
        message=str(e)
        return Response({"code":message if re.fullmatch("[a-z0-9_]{1,80}",message) else "analysis_conflict"},status=409)
    except (OSError,subprocess.SubprocessError,http.client.HTTPException,KeyError,TypeError):
        return Response({"code":"analysis_unavailable"},status=503)
