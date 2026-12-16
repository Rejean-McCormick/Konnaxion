"""Native development readback. No business mutation, consent creation or replay."""
import json, os, subprocess, sys, time, uuid
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:21131"
WORLD = "fp-electromecanique-informatique"
API = BASE + f"/api/u/fakeplant/w/{WORLD}/"
SCOPE = {"universe":"fakeplant","world":WORLD,"world_id":58,"release_id":132}
FIXTURE = Path(__file__).with_name("fakeplant-ekoh-qualification-fixtures.json")
MARK = "FAKEPLANT_EKOH_READBACK_PASS:"
PROJECTS = {
    7: ("FakePlant — Tournage vidéo de formation (qualification)", 3, {
        19:"8ed8b81a-4406-48a0-8d7f-b28d0b074674",
        20:"286cfad5-fa2f-46a3-8738-939c8946b89e",
        21:"82d0c5e5-5d6f-4eea-b276-8bfcb7105e3d"}),
    8: ("FakePlant — Réorganisation du stock de maintenance (qualification)", 2, {
        22:"15500867-0000-486f-b610-40f0eb3d085c",
        23:"03490728-72f2-4290-aff8-d754ad77132b"})}

def need(value, reason):
    if not value: raise ValueError(reason)

def read_json(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))

def identities(result, expected):
    need(result.get("next_offset") is None and result["total"] == len(result["results"])
         and result["score_eligible"] is False,"Incomplete or score-eligible discovery")
    values = [r["identity"] for r in result["results"]]
    need(all(v["level"] == "public" and type(v["user_id"]) is int and v["user_id"]>0 for v in values),"Unexpected discovery identity")
    need(len({v["user_id"] for v in values})==len(values),"Duplicate discovery identity")
    need({v["display_name"] for v in values}==expected and len(values)==len(expected),
         "Current shared fixture set differs (possibly expired or revoked grants)")
    return {v["display_name"]:v["user_id"] for v in values}

def projection(v,pid,expected):
    title,members,links=expected
    need(v["scope"]=={**SCOPE,"project_id":pid} and v["production_admitted"] is False,"Coordination scope changed")
    need(len(v["members"])==members and len({m["id"] for m in v["members"]})==members,"Project member inventory changed")
    need(v["orgo_state"]=="live","Orgo readback unavailable; check local token and service")
    actual={}
    for t in v["tasks"]:
        x=t.get("orgo")
        need(x and t.get("link_exists") is True,"Missing verified Orgo link")
        source=x["source"]
        need(source=={**SCOPE,"format":"keenkonnect.orgo-work-source/1","project_id":pid,"project_task_id":t["id"]},"Orgo source mismatch")
        need(x["source_task_id"]==t["id"] and t["id"] not in actual,"Duplicate or wrong task")
        actual[t["id"]]=str(uuid.UUID(x["orgo_task_id"]))
    need(actual==links,"Canonical Orgo links changed")
    if pid==7:
        a=v["analysis"]
        need(v["analysis_state"]=="historical" and a["resource_id"]==35
             and a["projection_digest"]=="sha256:fe9f9509b34877488bc2df5fd2a5257d353d6c5aa7d2a964c02cef71ce6ed0cf"
             and a["decision"]=="changes_requested" and a["owner_acceptance"] is False
             and a["canonical_artifact"] is False and a["historical"] is True,"Katalyse draft readback changed")
    return {"members":members,"verified_orgo_links":len(actual),"analysis_state":v["analysis_state"]}

def live():
    from playwright.sync_api import sync_playwright
    f=read_json(FIXTURE)
    need(f["esco_release"]=="1.2.1" and len(f["profiles"])==12,"Fixture inventory invalid")
    report={"scope":"current local development readback only","world":WORLD,"release":132,
            "discovery_counts":{},"discovery_ms":{},"projects":{},"production_admitted":False}
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True)
        try:
            ctx=browser.new_context()
            state=Path(os.environ["LOCALAPPDATA"])/"FakePlant-Qualification/session.json"
            if state.is_file():
                ctx.add_cookies([x for x in read_json(state).get("cookies",[])
                    if x.get("domain")=="127.0.0.1" and x.get("name") in ("sessionid","csrftoken")])
            def request(path, body=None, authenticated=True):
                target=ctx if authenticated else anonymous
                args={"timeout":90000,"max_redirects":0}
                if body is not None:
                    csrf=next((c["value"] for c in ctx.cookies(BASE) if c["name"]=="csrftoken"),None)
                    need(csrf,"Missing CSRF for read-only discovery")
                    args.update(method="POST",data=body,headers={"X-CSRFToken":csrf,"Referer":BASE+"/"})
                r=target.request.fetch(path,**args)
                if not authenticated:
                    need(r.status in (401,403,404),"Anonymous request not denied")
                    return
                need(r.status==200,"Local owner API HTTP "+str(r.status))
                return r.json()
            if ctx.request.get(BASE+"/api/users/me/",timeout=10000,max_redirects=0).status!=200:
                # Previously authorized development login only; never change credentials.
                ctx.clear_cookies()
                u=os.getenv("E2E_USERNAME") or os.getenv("ETHIKOS_TEST_USERNAME")
                pw=os.getenv("E2E_PASSWORD") or os.getenv("ETHIKOS_TEST_PASSWORD")
                if not u and not pw: u,pw="ethikos_seed_user","test-password"
                need(u and pw,"Incomplete local development credentials")
                page=ctx.new_page()
                page.goto(BASE+"/accounts/login/",wait_until="domcontentloaded",timeout=60000)
                page.locator('input[name="login"]').first.fill(u)
                page.locator('input[name="password"]').first.fill(pw)
                page.locator('button[type="submit"],input[type="submit"]').first.click(timeout=15000)
                page.wait_for_load_state("domcontentloaded")
                page.close()
            request(BASE+"/api/users/me/")
            listing=request(API+"v1/keenkonnect/ekoh-team/")
            need(listing["format"]=="keenkonnect.ekoh-team/1"
                 and listing["scope"]["world_id"]==58 and listing["scope"]["release_id"]==132,"Local scope changed")
            for pid,(title,_,__) in PROJECTS.items():
                need(any(x["id"]==pid and x["title"]==title for x in listing["projects"]),"Project ownership changed")
            anonymous=browser.new_context()
            request(API+"keenkonnect/projects/7/coordination/",authenticated=False)
            anonymous.close()
            report["anonymous_denied"]=True
            seen={}
            for key,s in f["skills"].items():
                expected={x["name"] for x in f["profiles"] if x["share"] and any(e["skill"]==key for e in x["experiences"])}
                t=time.perf_counter()
                result=request(API+"v1/ekoh/me/expertise-discovery/",{"format":"ekoh.expertise-discovery/1","esco_release":"1.2.1","skill_refs":[s["uri"]],"locale":"fr","limit":50,"offset":0})
                report["discovery_ms"][key]=round((time.perf_counter()-t)*1000)
                found=identities(result,expected)
                need(all(n not in seen or seen[n]==i for n,i in found.items()),"Inconsistent identity across searches")
                seen.update(found)
                report["discovery_counts"][key]=len(found)
            need(len(set(seen.values()))==len(seen)==11,"Unexpected shared fixture identity inventory")
            report["withheld_excluded"]=True
            for pid,expect in PROJECTS.items():
                report["projects"][str(pid)]=projection(request(API+f"keenkonnect/projects/{pid}/coordination/"),pid,expect)
            print(json.dumps(report,ensure_ascii=True))
            print(MARK,"6 current searches, 2 existing teams, 5 verified Orgo links, historical Katalyse return; no production admission")
        finally:browser.close()

def main():
    try:
        if "--studio" not in sys.argv:
            studio=ROOT.parent.parent/"VISITE_STUDIO/.venv/Scripts/python.exe"
            need(studio.is_file(),"Existing VISITE_STUDIO Python missing")
            return subprocess.run([str(studio),"-B","-u",str(Path(__file__).resolve()),"--studio"],timeout=660).returncode
        live();return 0
    except Exception as e:
        print("FAKEPLANT_EKOH_READBACK_FAIL:",str(e) if type(e) is ValueError else type(e).__name__)
        return 1
if __name__=="__main__":raise SystemExit(main())
