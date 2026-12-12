"""Transactional source acceptance + existing private declaration services."""
from hashlib import sha256
from django.db import connection
from django.utils.crypto import salted_hmac
from konnaxion.worlds.models import World
from konnaxion.worlds.services.schema import non_clonable_tables
from konnaxion.ekoh.models.native_dossier import NativeDossierRevision
from konnaxion.ekoh.models.experience import ExperienceRevision
from konnaxion.ekoh.models.competence import CompetenceRevision
from konnaxion.ekoh.catalog.catalogue_refs import lookup_reference_types
from .experience_dossier import personal_scope, DossierUnavailable, lock_experience, write_experience
from .competence_dossier import lock_competence, write_competence
from .source_contracts import ContractError, check_subject, plan_revision, parse_json
from .native_preview import inspect_native, capsule
from .native_projection import projection, next_revisions

MODELS=(NativeDossierRevision,CompetenceRevision)
MAX_REVISION=2147483647

class AdmissionConflict(ContractError):pass

def guard():
    if NativeDossierRevision._meta.db_table not in non_clonable_tables():raise DossierUnavailable()

def latest(scope):
    return NativeDossierRevision.objects.filter(**scope).order_by("-revision").first()

def holder_ref(user,current=None):
    if current is not None:return current.holder_ref
    value=f"{user.pk}:{user.date_joined.isoformat()}"
    return "urn:konnaxion:ekoh:holder:"+salted_hmac("ekoh-native-holder-v1",value,algorithm="sha256").hexdigest()

def stored_document(row):
    raw=row.document.encode("utf-8")
    if sha256(raw).hexdigest()!=row.source_sha256:raise AdmissionConflict("native_stored_source_mismatch")
    d=parse_json(raw)
    if capsule(d)["state"]["logical_commitment"]!=row.state_commitment:raise AdmissionConflict("native_stored_state_mismatch")
    return d

def dto(row):
    return {"format":"ekoh.native-admission/1","revision":row.revision,"state_ref":row.state_ref,
            "source_candidate_sha256":row.source_sha256,"state_commitment":row.state_commitment,
            "projection":row.projection,"experience_count":len(stored_document(row)["experiences"]),
            "native_admission":True,"issuer_verified":False,"share_authorized":False,"score_eligible":False}

def lock_dossier(scope):
    key=int.from_bytes(sha256(f"ekoh-native:{scope['owner_id']}:{scope['world_id']}:{scope['release_id']}".encode()).digest()[:8],"big",signed=True)
    with connection.cursor() as cursor:cursor.execute("SELECT pg_advisory_xact_lock(%s::bigint)",[key])

def check_projection(scope,previous,planned):
    old={(p["type"],p["id"]):p for p in previous}
    all_keys=set(old)|{(p["type"],p["id"]) for p in planned}
    # Match the lock order of individual competence writes: competence before
    # linked experience. All locks last for the surrounding World transaction.
    for typ,rid in sorted(all_keys):
        (lock_competence if typ=="competence" else lock_experience)(scope,rid)
    for typ,rid in sorted(all_keys):
        model,field=(CompetenceRevision,"competence_id") if typ=="competence" else (ExperienceRevision,"experience_id")
        row=model.objects.filter(**scope,**{field:rid}).order_by("-revision").first()
        prior=old.get((typ,rid))
        if prior is None:
            if row is not None:raise AdmissionConflict("native_projection_collision")
        elif row is None or row.withdrawn or row.revision!=prior["revision"] or row.payload_sha256!=prior["payload_sha256"]:
            raise AdmissionConflict("native_projection_changed")

def current_dossier(request):
    guard()
    with personal_scope(request,additional_models=MODELS) as scope:
        row=latest(scope)
        return {"scope":{"world_id":scope["world_id"],"release_id":scope["release_id"]},
                "admission":dto(row) if row else None,
                "capsule":capsule(stored_document(row)) if row else None}

def accept_dossier(request,command):
    guard()
    with personal_scope(request,additional_models=MODELS) as scope:
        expected_scope={k:scope[k] for k in ("world_id","release_id")}
        if (not isinstance(command,dict) or set(command)!={"scope","capsule","accept","expected_previous_revision","preview_sha256"}
            or not isinstance(command["scope"],dict) or any(type(v) is not int for v in command["scope"].values())
            or command["scope"]!=expected_scope or command["accept"] is not True
            or type(command["expected_previous_revision"]) is not int or not 0<=command["expected_previous_revision"]<MAX_REVISION):
            raise ContractError("native_admission_command_invalid")
        # Prevent accepting into a release promoted away during this operation.
        world=World.objects.select_for_update().get(pk=scope["world_id"])
        if world.current_release_id!=scope["release_id"]:raise AdmissionConflict("native_release_changed")
        lock_dossier(scope)
        current=latest(scope)
        incoming=inspect_native(command["capsule"],lookup_reference_types)
        check_subject(incoming,bound_subject_ref=holder_ref(request.user,current))
        if command["preview_sha256"]!=incoming.sha256:raise ContractError("native_preview_digest_mismatch")
        prev=inspect_native(capsule(stored_document(current)),lookup_reference_types) if current else None
        try: transition=plan_revision(prev,incoming)
        except ContractError as e:raise AdmissionConflict(str(e)) from e
        revision=incoming.data["revision"]
        if revision>MAX_REVISION or revision!=command["expected_previous_revision"]+1:
            raise AdmissionConflict("native_expected_revision_mismatch")
        if transition=="replay":
            check_projection(scope,current.projection,[])
            return "replay",dto(current)
        if revision!=(current.revision+1 if current else 1):
            raise AdmissionConflict("native_revision_gap")
        if prev:
            for ref,e in incoming.data["experiences"].items():
                before=prev.data["experiences"].get(ref)
                if before and e["revision"] not in (before["revision"],before["revision"]+1):
                    raise AdmissionConflict("native_experience_revision_gap")
        planned=next_revisions(projection(incoming.data),current.projection if current else [])
        check_projection(scope,current.projection if current else [],planned)
        receipts=[]
        for p in planned:
            writer=write_experience if p["type"]=="experience" else write_competence
            operation,result=writer(request,p["id"],{"revision":p["revision"],"declaration":p["declaration"]})
            if operation not in ("created","advanced"):raise AdmissionConflict("native_projection_unexpected_operation")
            receipts.append({"type":p["type"],"id":p["id"],"revision":result["revision"],"payload_sha256":result["payload_sha256"]})
        row=NativeDossierRevision.objects.create(**scope,revision=revision,holder_ref=incoming.data["subject_ref"],
            state_ref=incoming.data["state_ref"],document=incoming.raw.decode("utf-8"),source_sha256=incoming.sha256,
            state_commitment=command["capsule"]["state"]["logical_commitment"],projection=receipts)
        return transition,dto(row)
