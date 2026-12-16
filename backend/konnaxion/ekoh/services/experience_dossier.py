"""Self-only private dossier. WorldRouteMiddleware is the host access gate."""
from contextlib import contextmanager
import hashlib

from django.conf import settings
from django.db import connection
from konnaxion.worlds.runtime import get_world_runtime
from konnaxion.worlds.services import schema as worlds_schema
from konnaxion.worlds.db import world_db_scope, validate_schema_name
from konnaxion.ekoh.models.experience import ExperienceRevision
from konnaxion.ekoh.catalog.catalogue_refs import lookup_reference_types
from .source_contracts import ContractError
from .experience_input import validate_command, content_digest, plan_update, verify_catalogue


class DossierDenied(Exception):
    pass


class DossierUnavailable(Exception):
    pass


class ExperienceNotFound(Exception):
    pass


@contextmanager
def personal_scope(request, *, additional_models=()):
    user = request.user
    if (not getattr(user, 'is_authenticated', False) or not getattr(user, 'is_active', False)
            or getattr(user, 'account_type', None) != 'human' or getattr(user, 'is_klone', True)
            or not user.pk or getattr(request, 'world_actor_user', None) is not None
            or getattr(request, 'world_persona', None) is not None):
        raise DossierDenied()
    runtime = get_world_runtime()
    if runtime is None or getattr(request, 'world_runtime', None) != runtime:
        raise DossierDenied()
    if connection.vendor != 'postgresql' or getattr(settings, 'KONNAXION_CONTROL_SCHEMA', 'public') != 'public':
        raise DossierUnavailable()
    try:
        schema = validate_schema_name(runtime.ekoh_schema)
    except ValueError as exc:
        raise DossierUnavailable() from exc
    if schema in {'public', 'ekoh_smartvote', runtime.domain_schema}:
        raise DossierUnavailable()
    # A host running an older Worlds engine must not admit new private rows.
    policy = getattr(worlds_schema, "non_clonable_tables", None)
    if not callable(policy) or not {
        "ekoh_experience_revision", "ekoh_competence_revision", "ekoh_experience_consent"
    } <= policy():
        raise DossierUnavailable()
    with world_db_scope(runtime):
        # search_path fallback is never acceptable for personal data. Verify
        # exact physical table and the global user table before querying ORM.
        with connection.cursor() as cursor:
            for table, expected in [(m._meta.db_table, schema) for m in (ExperienceRevision, *additional_models)] + [(user._meta.db_table, 'public')]:
                cursor.execute('''SELECT n.nspname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                                  WHERE c.oid=to_regclass(%s) AND c.relkind IN ('r','p')''', [table])
                if cursor.fetchone() != (expected,):
                    raise DossierUnavailable()
        # This is an actual user id, never an imported subject ref or persona.
        yield {'owner_id': user.pk, 'world_id': runtime.world_id, 'release_id': runtime.release_id}


def _dto(row):
    return {'experience_id': str(row.experience_id), 'revision': row.revision,
            'state': 'withdrawn' if row.withdrawn else 'declared',
            'declaration': None if row.withdrawn else row.payload,
            'payload_sha256': row.payload_sha256, 'created_at': row.created_at.isoformat(),
            'qualification': 'self_declared', 'source_verified': False,
            'share_authorized': False, 'score_eligible': False}


def list_experiences(request, *, offset=0, limit=25):
    if type(offset) is not int or type(limit) is not int or not 0 <= offset <= 100000 or not 1 <= limit <= 50:
        raise ContractError('invalid_pagination')
    with personal_scope(request) as scope:
        qs = ExperienceRevision.objects.filter(**scope).order_by('experience_id', '-revision').distinct('experience_id')
        rows = list(qs[offset:offset+limit+1])
        return {'results': [_dto(r) for r in rows[:limit]],
                'next_offset': offset+limit if len(rows) > limit else None}


def get_experience(request, experience_id, *, revision=None):
    with personal_scope(request) as scope:
        qs = ExperienceRevision.objects.filter(**scope, experience_id=experience_id)
        if revision is not None:
            qs = qs.filter(revision=revision)
        row = qs.order_by('-revision').first()
        if row is None:
            raise ExperienceNotFound()
        return _dto(row)



def experience_lock_key(scope, experience_id):
    return int.from_bytes(hashlib.sha256(
        f"ekoh-experience:{scope['owner_id']}:{scope['world_id']}:{scope['release_id']}:{experience_id}".encode()
    ).digest()[:8], 'big', signed=True)
def lock_experience(scope, experience_id):
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s::bigint)', [experience_lock_key(scope, experience_id)])

def write_experience(request, experience_id, command):
    revision, withdrawn, payload = validate_command(command)
    digest = content_digest(withdrawn, payload)
    with personal_scope(request) as scope:
        # Transaction-scoped lock also serializes concurrent initial creation.
        # Hash collisions only serialize unrelated operations, never merge them.
        lock_experience(scope, experience_id)
        qs = ExperienceRevision.objects.filter(**scope, experience_id=experience_id)
        current = qs.order_by('-revision').first()
        state = plan_update(current.revision if current else None,
                            current.withdrawn if current else False,
                            current.payload_sha256 if current else None,
                            revision, withdrawn, digest)
        if state == 'replay':
            return state, _dto(current)
        if not withdrawn:
            verify_catalogue(payload, lookup_reference_types)
        row = ExperienceRevision.objects.create(**scope, experience_id=experience_id,
                 revision=revision, withdrawn=withdrawn, payload=payload, payload_sha256=digest)
        return state, _dto(row)
