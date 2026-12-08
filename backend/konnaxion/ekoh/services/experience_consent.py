"""Single access gate for new dossier disclosures, never historical rating access.

World middleware establishes the real user's runtime. No caller-supplied
subject or World is trusted. Every use checks live consent; no derived cache.
"""
import hashlib
from uuid import UUID
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.core.exceptions import PermissionDenied
from konnaxion.worlds.models import Universe, UniverseMembership, World, WorldMembership, WorldRelease
from konnaxion.worlds.resolver import resolve_world_runtime, WorldUnavailable
from konnaxion.worlds.runtime import get_world_runtime
from django.utils import timezone
from konnaxion.ekoh.models.access import RatingAccessScope, RatingScopeSubject
from konnaxion.ekoh.models.privacy import ConfidentialitySetting
from konnaxion.ekoh.models.consent import ExperienceConsent
from konnaxion.ekoh.models.competence import CompetenceRevision
from konnaxion.ekoh.models.experience import ExperienceRevision
from .experience_dossier import personal_scope, lock_experience, DossierUnavailable
from .competence_dossier import lock_competence, link_state
from .consent_input import FORMAT, normalize_terms, temporal_state, project
from .source_contracts import ContractError

MODELS = (CompetenceRevision, ExperienceConsent, ConfidentialitySetting, RatingAccessScope, RatingScopeSubject)


class ConsentNotFound(Exception):
    """Same answer for absent, forbidden and no longer authorized grants."""


def consent_scope(request):
    return personal_scope(request, additional_models=MODELS)


def _world(scope):
    return {k: scope[k] for k in ('world_id', 'release_id')}


def _grant_lock(scope, grant_id):
    key = int.from_bytes(hashlib.sha256(
        f"ekoh-consent:{scope['world_id']}:{scope['release_id']}:{grant_id}".encode()
    ).digest()[:8], 'big', signed=True)
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s::bigint)', [key])


def _eligible_users(*ids):
    """Use global identities, checked by personal_scope; fixture auth exception only."""
    User = get_user_model()
    fields = {f.name for f in User._meta.fields}
    qs = User.objects.filter(pk__in=set(ids), is_active=True)
    if {'account_type', 'is_klone'} <= fields:
        qs = qs.filter(account_type='human', is_klone=False)
    elif not getattr(settings, 'EKOH_DOSSIER_QUALIFICATION', False):
        raise DossierUnavailable()
    users = {u.pk: u for u in qs}
    if set(users) != set(ids):
        return False
    # The existing resolver owns World/Universe membership and release validity.
    # Guard every global table it may touch against search_path shadowing.
    with connection.cursor() as cursor:
        for model in (Universe, UniverseMembership, World, WorldMembership, WorldRelease):
            cursor.execute("""SELECT n.nspname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                               WHERE c.oid=to_regclass(%s) AND c.relkind IN ('r','p')""", [model._meta.db_table])
            if cursor.fetchone() != ('public',):
                raise DossierUnavailable()
    runtime = get_world_runtime()
    for user in users.values():
        try:
            other = resolve_world_runtime(universe_key=runtime.universe_key, world_key=runtime.world_key, user=user)
        except (PermissionDenied, WorldUnavailable):
            return False
        if (other.universe_id, other.world_id, other.release_id, other.ekoh_schema, other.domain_schema) != (
                runtime.universe_id, runtime.world_id, runtime.release_id, runtime.ekoh_schema, runtime.domain_schema):
            return False
    return True


def _context_allowed(owner_id, recipient_id, scope_id):
    if not _eligible_users(owner_id, recipient_id):
        return False
    # Do not inherit historical public/staff rating grants. Respect the stronger
    # anonymous identity policy for all other-person disclosures. A pseudonym
    # grant never returns an identity in this API; discovery display is GC2e.
    if owner_id != recipient_id:
        level = ConfidentialitySetting.objects.filter(user_id=owner_id).values_list('level', flat=True).first()
        if level not in (None, ConfidentialitySetting.PUBLIC, ConfidentialitySetting.PSEUDONYM):
            return False
    if scope_id is not None:
        if not RatingAccessScope.objects.filter(pk=scope_id, active=True).exists():
            return False
        members = set(RatingScopeSubject.objects.filter(scope_id=scope_id, active=True,
            user_id__in={owner_id, recipient_id}).values_list('user_id', flat=True))
        if members != {owner_id, recipient_id}:
            return False
    return True


def _current(scope, kind, resource_id, revision, *, lock=False):
    """Current exact revision only, including any linked experience dependency."""
    uid = UUID(str(resource_id))
    if kind == 'experience':
        if lock:
            lock_experience(scope, uid)
        row = ExperienceRevision.objects.filter(**scope, experience_id=uid).order_by('-revision').first()
    elif kind == 'competence':
        if lock:
            lock_competence(scope, uid)
        row = CompetenceRevision.objects.filter(**scope, competence_id=uid).order_by('-revision').first()
    else:
        return None
    if row is None or row.withdrawn or row.revision != revision:
        return None
    if kind == 'competence' and row.payload.get('experience'):
        if lock:
            lock_experience(scope, row.payload['experience']['experience_id'])
        if link_state(scope, row.payload) != 'current_declared_experience':
            return None
    return row


def _owner_scope(grant):
    return {'owner_id': grant.owner_id, 'world_id': grant.world_id, 'release_id': grant.release_id}


def _state(grant, now, *, lock=False):
    status = temporal_state(grant.starts_at, grant.expires_at, grant.revoked_at, now)
    if status != 'active':
        return status, None
    if not _context_allowed(grant.owner_id, grant.recipient_id, grant.organization_scope_id):
        return 'context_unavailable', None
    row = _current(_owner_scope(grant), grant.resource_type, grant.resource_id, grant.resource_revision, lock=lock)
    return ('active', row) if row else ('resource_unavailable', None)


def _terms(grant):
    return {'resource_type': grant.resource_type, 'resource_id': str(grant.resource_id),
            'resource_revision': grant.resource_revision, 'recipient_id': grant.recipient_id,
            'purpose': grant.purpose, 'fields': grant.fields, 'starts_at': grant.starts_at,
            'expires_at': grant.expires_at, 'organization_scope_id': grant.organization_scope_id}


def _owner_dto(grant):
    terms = _terms(grant)
    status, _ = _state(grant, timezone.now())
    terms['revision'] = terms.pop('resource_revision')
    for field in ('starts_at', 'expires_at'):
        terms[field] = terms[field].isoformat()
    if terms['organization_scope_id'] is None:
        del terms['organization_scope_id']
    return {'format': FORMAT, 'grant_id': str(grant.grant_id), **terms,
            'state': status, 'created_at': grant.created_at.isoformat(),
            'revoked_at': grant.revoked_at.isoformat() if grant.revoked_at else None,
            'processing_activated': (status == 'active' and grant.purpose == 'calculation'
                and grant.resource_type == 'competence' and 'valuations' in grant.fields
                and grant.recipient_id == grant.owner_id),
            'processing_requires_discovery': (grant.purpose == 'calculation' and grant.recipient_id != grant.owner_id)}


def list_consents(request, *, offset=0, limit=25):
    if type(offset) is not int or type(limit) is not int or not 0 <= offset <= 100000 or not 1 <= limit <= 50:
        raise ContractError('invalid_pagination')
    with consent_scope(request) as scope:
        rows = list(ExperienceConsent.objects.filter(**scope).order_by('grant_id')[offset:offset+limit+1])
        return {'results': [_owner_dto(g) for g in rows[:limit]],
                'next_offset': offset+limit if len(rows) > limit else None}


def get_consent(request, grant_id):
    with consent_scope(request) as scope:
        grant = ExperienceConsent.objects.filter(**scope, grant_id=grant_id).first()
        if grant is None:
            raise ConsentNotFound()
        return _owner_dto(grant)


def write_consent(request, grant_id, command):
    terms = normalize_terms(command)
    with consent_scope(request) as scope:
        _grant_lock(scope, grant_id)
        grant = ExperienceConsent.objects.filter(**_world(scope), grant_id=grant_id).first()
        if grant is not None:
            if grant.owner_id != scope['owner_id']:
                raise ConsentNotFound()
            if _terms(grant) != terms:
                raise ContractError('consent_conflict')
            # Replay is read-only, even after expiration or revocation.
            return 'replay', _owner_dto(grant)
        if terms['expires_at'] <= timezone.now():
            raise ContractError('consent_expired')
        if (terms['recipient_id'] != scope['owner_id'] and
                (terms['purpose'] == 'smart_vote' or
                 (terms['purpose'] == 'calculation' and terms['resource_type'] != 'competence'))):
            raise ContractError('processing_recipient_must_be_owner')
        row = _current(scope, terms['resource_type'], terms['resource_id'], terms['resource_revision'], lock=True)
        if row is None or not _context_allowed(scope['owner_id'], terms['recipient_id'], terms['organization_scope_id']):
            raise ConsentNotFound()
        grant = ExperienceConsent.objects.create(**scope, grant_id=grant_id, **terms)
        return 'created', _owner_dto(grant)


def revoke_consent(request, grant_id):
    with consent_scope(request) as scope:
        _grant_lock(scope, grant_id)
        grant = ExperienceConsent.objects.filter(**scope, grant_id=grant_id).first()
        if grant is None:
            raise ConsentNotFound()
        if grant.revoked_at is None:
            grant.revoked_at = timezone.now()
            grant.save(update_fields=['revoked_at'])
        return _owner_dto(grant)


def authorized_projection(request, grant_id, *, purpose):
    """Purpose must be fixed by trusted application route, not caller data.

    Calculation is internal, and authorization alone never establishes evidence
    admissibility. Smart Vote processing is not activated in this version.
    """
    if purpose not in ('discovery', 'consultation', 'calculation'):
        raise ConsentNotFound()
    with consent_scope(request) as scope:
        _grant_lock(scope, grant_id)
        grant = ExperienceConsent.objects.filter(**_world(scope), grant_id=grant_id,
            recipient_id=scope['owner_id'], purpose=purpose).first()
        if grant is None:
            raise ConsentNotFound()
        state, row = _state(grant, timezone.now(), lock=True)
        # Recheck time after waiting for resource locks. Revocation shares the
        # grant lock; resource revision locks are shared with dossier writers.
        if (state != 'active' or not _context_allowed(grant.owner_id, grant.recipient_id, grant.organization_scope_id)
                or temporal_state(grant.starts_at, grant.expires_at, grant.revoked_at, timezone.now()) != 'active'):
            raise ConsentNotFound()
        return {'grant_id': str(grant.grant_id), 'purpose': purpose, 'resource_type': grant.resource_type,
                'revision': grant.resource_revision, 'qualification': 'self_declared',
                'content': project(row.payload, grant.resource_type, grant.fields),
                'source_verified': False, 'score_eligible': False}
