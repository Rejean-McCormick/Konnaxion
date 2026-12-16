"""FakePlant-only IK draft transport; not production identity/admission."""
import hashlib,hmac,json,os,sys,time
from pathlib import Path
from datetime import datetime,timezone
from uuid import uuid4

SCOPE={"universe":"fakeplant","world":"fp-electromecanique-informatique","release_id":132,"project_id":"4"}
VIDEO_SCOPE={**SCOPE,"project_id":"7"}
def allowed_scope(value):
    return value in (SCOPE,VIDEO_SCOPE)
def scope():
    return dict(config()["scope"])
VERSION="1.0.0-draft.1"
KINDS={"katalyse.context.intake":"project-work-mandate","katalyse.return.submit":"project-return-mandate","katalyse.feedback.submit":"project-feedback-mandate"}
EFFECTS={"katalyse.context.intake":"cycle_intake_registered","katalyse.return.submit":"proposal_registered","katalyse.feedback.submit":"feedback_registered"}
def need(ok,msg):
    if not ok:raise ValueError(msg)
def canon(v):return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)
def digest(v):return "sha256:"+hashlib.sha256(canon(v).encode()).hexdigest()
def config_path():return Path(os.environ["LOCALAPPDATA"])/"Katalyse-IK-dev"/"transport.json"
def config():
    data=json.loads(config_path().read_text(encoding="utf-8-sig"))
    need(allowed_scope(data["scope"]) and time.time()<data["expires_at"] and isinstance(data["lane"],str),"Development lane inactive")
    for key in ("konnaxion","katalyse"):need(len(bytes.fromhex(data[key]))==32,"Invalid transport key")
    return data
def validator():
    root=Path(os.getenv("KATALYSE_IK_ROOT",r"C:\mycode\Interaction-Kernel\interaction_kernel"))
    for rel,expected in PINS.items():
        need(hashlib.sha256((root/rel).read_bytes()).hexdigest()==expected,"IK pin mismatch: "+rel)
    src=root/"runtime/python/src"
    if str(src) not in sys.path:sys.path.insert(0,str(src))
    from interaction_kernel.katalyse_profiles import KatalyseDraftValidator
    import interaction_kernel
    need(Path(interaction_kernel.__file__).resolve().is_relative_to(src.resolve()),"Unexpected IK runtime")
    return KatalyseDraftValidator(root/"contracts")
def fingerprint(e):
    from interaction_kernel.fingerprint import request_fingerprint
    return request_fingerprint(e)
def check(e):
    v=validator()
    try:v.validate_envelope(e)
    except Exception as exc:raise ValueError("IK envelope rejected") from exc
    need(e["data"]["scope"]==scope(),"Denied scope")
    return v
def endpoint(name):return {"system":name,**({"world":scope()["world"],"release":str(scope()["release_id"])} if name=="konnaxion" else {})}
def envelope(profile,data,mandate,correlation,key):
    source="katalyse" if profile=="katalyse.return.submit" else "konnaxion"
    e={"specversion":"ik/1.1","id":str(uuid4()),"time":datetime.now(timezone.utc).isoformat(),"class":"command","profile":{"id":profile,"version":VERSION},"source":endpoint(source),"target":endpoint("konnaxion" if source=="katalyse" else "katalyse"),"subject":{"type":"konnaxion.project","id":scope()["project_id"]},"authority":{"kind":KINDS[profile],"claims":[mandate]},"correlation_id":correlation,"idempotency_key":key,"data":{"scope":scope(),**data}}
    check(e);return e
def sign(owner,body):
    c=config();p={"lane":c["lane"],"issuer":owner,"body":body}
    return {**p,"mac":hmac.new(bytes.fromhex(c[owner]),canon(p).encode(),hashlib.sha256).hexdigest()}
def verify(packet,owner):
    c=config()
    need(isinstance(packet,dict) and set(packet)=={"lane","issuer","body","mac"} and packet["issuer"]==owner and packet["lane"]==c["lane"],"Invalid development packet")
    p={k:packet[k] for k in ("lane","issuer","body")}
    need(isinstance(packet["mac"],str) and hmac.compare_digest(packet["mac"],hmac.new(bytes.fromhex(c[owner]),canon(p).encode(),hashlib.sha256).hexdigest()),"Invalid peer MAC")
    return packet["body"]
def receipts(e,ref):
    v=check(e)
    from interaction_kernel.models import new_receipt
    base={"scope":scope(),"request_fingerprint":fingerprint(e)}
    result=[]
    for status,phase,effect,record in [("accepted","acceptance","none",None),("succeeded","final",EFFECTS[e["profile"]["id"]],ref)]:
        r=new_receipt(interaction_id=e["id"],source=e["target"],target=e["source"],status=status,correlation_id=e["correlation_id"],data={**base,"phase":phase,"effect":effect,"owner_record_ref":record})
        v.validate_bound_receipt(e,r);result.append(r)
    return result
def verify_receipts(e,packet,owner):
    body=verify(packet,owner)
    need(body["envelope"]==e and len(body["receipts"])==2,"Receipt set mismatch")
    v=check(e)
    for r,status in zip(body["receipts"],("accepted","succeeded")):
        try:v.validate_bound_receipt(e,r)
        except Exception as exc:raise ValueError("Invalid bound receipt") from exc
        need(r["status"]==status,"Unexpected receipt status")
    return body

PINS = {'contracts/profiles/konnaxion-katalyse/katalyse.feedback.submit/1.0.0-draft.1/profile.json': '0fa891f9f76a6d0b93005b5b8bfd22db22a6951df7a1fc35916d19060ed73c0a', 'contracts/profiles/konnaxion-katalyse/katalyse.feedback.submit/1.0.0-draft.1/payload.schema.json': '30292f27b4b24fd5e942505c24ca4e2cc09eaf826e8a8f62182826d906202b88', 'contracts/profiles/konnaxion-katalyse/katalyse.context.intake/1.0.0-draft.1/profile.json': 'ad5454f814083e6b01fbd20087dfc767674db11ea583e800e05c7ca87c3c510e', 'contracts/profiles/konnaxion-katalyse/katalyse.context.intake/1.0.0-draft.1/payload.schema.json': '6d72cb68314b6a57bb021e6f5385dd92ac970876c9b85fa000810917141df014', 'contracts/profiles/konnaxion-katalyse/katalyse.return.submit/1.0.0-draft.1/profile.json': '83dcac01bf8077aa42c17871cd3144815f4cd28ed825f29773c9dc4ae177cdd1', 'contracts/profiles/konnaxion-katalyse/katalyse.return.submit/1.0.0-draft.1/payload.schema.json': '4e600dfa7e6846ce9c5fbe9d9dc81dd5671c06dcf85a68bc401240d95de14828', 'contracts/schemas/envelope.schema.json': '1584ab44ec27e8a99fa64927a0cd72d520d0fe6a12df3ceac43001cf818b7d9e', 'contracts/schemas/receipt.schema.json': 'f3abe499b1cc5cb847afab55adb05966693d3cd230f6450727b9ed0a0ee39e26', 'contracts/schemas/query-result.schema.json': '749f9707d820870d52ab2ad17ea7c077e33183d685308ead28b39127af96f47e', 'contracts/schemas/profile.schema.json': '5d0e1a7edb62eb8020683b3789bfe3f96c14db80edcf796f67b31005b20187af', 'contracts/schemas/artifact-ref.schema.json': 'e423bbf0cb20c7c464f41cb22308bfd23a231c251a4c276ad10b0b2649c82369', 'contracts/schemas/export-manifest.schema.json': 'd49729d03fbf4d8d16f4ef25e3a0595be3d0acc7664c3eb767ea462d70dba789', 'runtime/python/src/interaction_kernel/katalyse_profiles.py': '89938836c861e3e46e9d7afc2c876830ddb3e407e66060e544779adf721467c4', 'runtime/python/src/interaction_kernel/models.py': '8cbb71fa986cfe070c8927e05036b3eb914dab599f54f9f1cc4addd814750497', 'runtime/python/src/interaction_kernel/validator.py': '3e9167ff1c1f6f853c8eee87d82611e131abab0a5fdf463765d49931c7a936fb', 'runtime/python/src/interaction_kernel/fingerprint.py': '98bb32d1aba0ede9f23494790709b2f0ec4fa75b90c6e4fe2820786c10f7f1fc', 'runtime/python/src/interaction_kernel/profile_registry.py': 'a05b0243b87084dbeebfa72a0958c51b9d9da7101c81f84a2796f77452586fcb', 'runtime/python/src/interaction_kernel/__init__.py': '96a9423feb96b2f2c9f16906b50272330ab57d162238db8fc095cccc867a50b4', 'runtime/python/src/interaction_kernel/jcs.py': '6deaa38033e2de72cd459f97b04fbeacc96fa7dd22d1744adb80cf2d9e9e1417', 'runtime/python/src/interaction_kernel/admission.py': '99938a992866fc740d5e06a544a1d6a11428b64310fd63db7475268119371301', 'runtime/python/src/interaction_kernel/errors.py': '279e92b9a42c9839c836f6a96e4c0645045d3790b3b4b1ce5cbb7fe6705b8bae'}

if __name__=="__main__":
    packet=json.load(sys.stdin)
    print(canon(verify_receipts(packet["envelope"],packet["packet"],packet["issuer"])))
