"""Batch read of recipient-scoped grants under the existing World transaction.

No shared cache, no policy substitution, no raw candidate cap. Exact physical
schema guard belongs to personal_scope in discover; this private helper is
never mounted as an API. Holds the same advisory locks as single disclosure.
"""
from collections import defaultdict
from hashlib import sha256
from uuid import UUID
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.db.models import Q
from django.utils import timezone
from konnaxion.worlds.models import Universe,UniverseMembership,World,WorldMembership,WorldRelease
from konnaxion.worlds.resolver import _runtime_for_world,WorldUnavailable
from konnaxion.worlds.runtime import get_world_runtime
from konnaxion.ekoh.models.access import RatingAccessScope,RatingScopeSubject
from konnaxion.ekoh.models.privacy import ConfidentialitySetting
from konnaxion.ekoh.models.consent import ExperienceConsent
from konnaxion.ekoh.models.competence import CompetenceRevision
from konnaxion.ekoh.models.experience import ExperienceRevision
from .experience_dossier import DossierUnavailable,experience_lock_key
from .competence_dossier import competence_lock_key,link_state_from_row
from .consent_input import temporal_state,project

def _lock_many(keys):
    keys=list(dict.fromkeys(keys))
    if not keys:return
    # ORDER BY ordinality preserves caller's deterministic lock ordering.
    with connection.cursor() as c:
        c.execute("SELECT pg_advisory_xact_lock(k) FROM unnest(%s::bigint[]) WITH ORDINALITY AS q(k,ord) ORDER BY ord",[keys])
        c.fetchall()
def _grant_key(scope,gid):
    return int.from_bytes(sha256(f"ekoh-consent:{scope['world_id']}:{scope['release_id']}:{gid}".encode()).digest()[:8],"big",signed=True)
def _scope(scope,owner):
    return {"owner_id":owner,"world_id":scope["world_id"],"release_id":scope["release_id"]}
def _world(scope):
    return {"world_id":scope["world_id"],"release_id":scope["release_id"]}
def _runtime_tuple(r):
    return (r.universe_id,r.world_id,r.release_id,r.ekoh_schema,r.domain_schema)
def eligible_users(ids):
    """Same resolver policy and physical control-table checks as _eligible_users."""
    ids=set(ids);User=get_user_model()
    fields={f.name for f in User._meta.fields}
    qs=User.objects.filter(pk__in=ids,is_active=True)
    if {"account_type","is_klone"}<=fields:qs=qs.filter(account_type="human",is_klone=False)
    elif not getattr(settings,"EKOH_DOSSIER_QUALIFICATION",False):raise DossierUnavailable()
    users=list(qs)
    with connection.cursor() as c:
        c.execute("""SELECT n.nspname FROM unnest(%s::text[]) WITH ORDINALITY AS q(t,ord)
            LEFT JOIN pg_class cl ON cl.oid=to_regclass(q.t)
            LEFT JOIN pg_namespace n ON n.oid=cl.relnamespace ORDER BY q.ord""",
            [[m._meta.db_table for m in (Universe,UniverseMembership,World,WorldMembership,WorldRelease)]])
        if c.fetchall()!=[("public",)]*5:raise DossierUnavailable()
    runtime=get_world_runtime()
    try:world=World.objects.select_related("universe","current_release").get(pk=runtime.world_id,key=runtime.world_key,universe__key=runtime.universe_key)
    except World.DoesNotExist:return set()
    result=set()
    for u in users:
        try:other=_runtime_for_world(world,user=u)
        except (PermissionDenied,WorldUnavailable):continue
        if _runtime_tuple(other)==_runtime_tuple(runtime):result.add(u.pk)
    return result

def _context_ids(grants,viewer):
    if not grants:return set()
    owners={g.owner_id for g in grants}
    users=eligible_users(owners|{viewer})
    if viewer not in users:return set()
    levels=dict(ConfidentialitySetting.objects.filter(user_id__in=owners).values_list("user_id","level"))
    scope_ids={g.organization_scope_id for g in grants if g.organization_scope_id is not None}
    enabled=set(RatingAccessScope.objects.filter(pk__in=scope_ids,active=True).values_list("pk",flat=True)) if scope_ids else set()
    memberships=defaultdict(set)
    if enabled:
        for sid,uid in RatingScopeSubject.objects.filter(scope_id__in=enabled,user_id__in=owners|{viewer},active=True).values_list("scope_id","user_id"):
            memberships[sid].add(uid)
    return {g.grant_id for g in grants if g.owner_id in users and
        (g.owner_id==viewer or levels.get(g.owner_id) in (None,ConfidentialitySetting.PUBLIC,ConfidentialitySetting.PSEUDONYM)) and
        (g.organization_scope_id is None or (g.organization_scope_id in enabled and {g.owner_id,viewer}<=memberships[g.organization_scope_id]))}

def _current_rows(scope,model,field,pairs):
    """Exact owner/resource pair filter, then latest revision (including withdrawal)."""
    by_owner=defaultdict(set)
    for owner,rid in pairs:by_owner[owner].add(rid)
    if not by_owner:return {}
    condition=Q()
    for owner,ids in by_owner.items():condition|=Q(owner_id=owner,**{field+"__in":ids})
    qs=model.objects.filter(**_world(scope)).filter(condition).order_by("owner_id",field,"-revision").distinct("owner_id",field)
    return {(r.owner_id,str(getattr(r,field))):r for r in qs}

def batch_authorized_projections(request,scope,grant_ids,*,purpose):
    """Equivalent to repeated authorized_projection for these exact grant IDs.

    Caller holds personal_scope; the request argument deliberately remains
    for parity and makes it impossible to expose this as an unscoped endpoint.
    """
    if purpose not in ("discovery","consultation","calculation"):return {}
    runtime=get_world_runtime()
    if runtime is None or (scope["world_id"],scope["release_id"])!=(runtime.world_id,runtime.release_id) or scope["owner_id"]!=request.user.pk or not connection.in_atomic_block:raise DossierUnavailable()
    ids=sorted({UUID(str(x)) for x in grant_ids},key=str)
    if not ids:return {}
    _lock_many(_grant_key(scope,gid) for gid in ids)
    grants=list(ExperienceConsent.objects.filter(**_world(scope),grant_id__in=ids,recipient_id=scope["owner_id"],purpose=purpose).order_by("grant_id"))
    now=timezone.now()
    active=[g for g in grants if g.resource_type in ("experience","competence") and temporal_state(g.starts_at,g.expires_at,g.revoked_at,now)=="active"]
    allowed=_context_ids(active,scope["owner_id"])
    active=[g for g in active if g.grant_id in allowed]
    competences={(g.owner_id,str(g.resource_id)) for g in active if g.resource_type=="competence"}
    experiences={(g.owner_id,str(g.resource_id)) for g in active if g.resource_type=="experience"}
    # Competence before linked experience matches the existing native writer.
    _lock_many(competence_lock_key(_scope(scope,owner),rid) for owner,rid in sorted(competences))
    crows=_current_rows(scope,CompetenceRevision,"competence_id",competences)
    for g in active:
        if g.resource_type!="competence":continue
        r=crows.get((g.owner_id,str(g.resource_id)))
        if r and not r.withdrawn and r.revision==g.resource_revision and r.payload.get("experience"):
            experiences.add((g.owner_id,str(r.payload["experience"]["experience_id"])))
    _lock_many(experience_lock_key(_scope(scope,owner),rid) for owner,rid in sorted(experiences))
    erows=_current_rows(scope,ExperienceRevision,"experience_id",experiences)
    # Fresh eligibility pass AFTER waiting on all resource locks. No context
    # or identity cache crosses this boundary.
    allowed=_context_ids(active,scope["owner_id"])
    result={}
    for g in active:
        if g.grant_id not in allowed or temporal_state(g.starts_at,g.expires_at,g.revoked_at,timezone.now())!="active":continue
        key=(g.owner_id,str(g.resource_id));row=(crows if g.resource_type=="competence" else erows).get(key)
        if row is None or row.withdrawn or row.revision!=g.resource_revision:continue
        if g.resource_type=="competence" and row.payload.get("experience"):
            exp=erows.get((g.owner_id,str(row.payload["experience"]["experience_id"])))
            if link_state_from_row(row.payload,exp)!="current_declared_experience":continue
        gid=str(g.grant_id)
        result[gid]={"grant_id":gid,"purpose":purpose,"resource_type":g.resource_type,"revision":g.resource_revision,
                     "qualification":"self_declared","content":project(row.payload,g.resource_type,g.fields),"source_verified":False,"score_eligible":False}
    return result
