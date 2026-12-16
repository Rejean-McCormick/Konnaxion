"""Private append-only competence declarations. No derived score or grant."""
import hashlib
from django.db import connection
from konnaxion.ekoh.models.competence import CompetenceRevision
from konnaxion.ekoh.models.experience import ExperienceRevision
from konnaxion.ekoh.catalog.catalogue_refs import lookup_reference_types
from .experience_dossier import personal_scope, lock_experience
from .experience_input import content_digest, plan_update
from .competence_input import validate_command, check_catalogue
from .source_contracts import ContractError


class CompetenceNotFound(Exception):
    pass


def link_state(scope, data):
    link = data.get('experience')
    if link is None:
        return 'not_linked'
    row = ExperienceRevision.objects.filter(**scope, experience_id=link['experience_id']).order_by('-revision').first()
    return link_state_from_row(data, row)


def link_state_from_row(data, row):
    link = data.get('experience')
    if link is None:
        return 'not_linked'
    if row is None:
        return 'unavailable'
    if row.withdrawn:
        return 'withdrawn'
    if row.revision != link['revision']:
        return 'revision_changed'
    field = 'skill_refs' if data['kind'] == 'know-how' else 'knowledge_refs'
    if data['uri'] not in row.payload['semantic_refs'][field]:
        return 'competence_not_in_experience'
    return 'current_declared_experience'


def dto(scope, row):
    data = row.payload
    cited = bool(data.get('candidate_citation') or any(data.get(k) for k in
        ('assertion_refs', 'provenance_refs', 'evidence_refs', 'validation_refs')) or
        any(v.get('evidence_refs') or v.get('validation_refs') for v in data.get('valuations', [])))
    return {'competence_id': str(row.competence_id), 'revision': row.revision,
            'state': 'withdrawn' if row.withdrawn else 'declared',
            'declaration': None if row.withdrawn else data,
            'payload_sha256': row.payload_sha256, 'created_at': row.created_at.isoformat(),
            'qualification': 'self_declared',
            'experience_state': 'not_applicable' if row.withdrawn else link_state(scope, data),
            'citation_state': 'cited_unverified' if cited else 'not_cited',
            'valuation_state': 'self_assessed' if data.get('valuations') else 'not_measured',
            'native_admission': False, 'source_verified': False,
            'share_authorized': False, 'score_eligible': False}


def list_competences(request, *, offset=0, limit=25):
    if type(offset) is not int or type(limit) is not int or not 0 <= offset <= 100000 or not 1 <= limit <= 50:
        raise ContractError('invalid_pagination')
    with personal_scope(request, additional_models=(CompetenceRevision,)) as scope:
        qs = CompetenceRevision.objects.filter(**scope).order_by('competence_id', '-revision').distinct('competence_id')
        rows = list(qs[offset:offset+limit+1])
        return {'results': [dto(scope, r) for r in rows[:limit]],
                'next_offset': offset+limit if len(rows) > limit else None}


def get_competence(request, competence_id, *, revision=None):
    with personal_scope(request, additional_models=(CompetenceRevision,)) as scope:
        qs = CompetenceRevision.objects.filter(**scope, competence_id=competence_id)
        if revision is not None:
            qs = qs.filter(revision=revision)
        row = qs.order_by('-revision').first()
        if row is None:
            raise CompetenceNotFound()
        return dto(scope, row)


def competence_lock_key(scope, competence_id):
    return int.from_bytes(hashlib.sha256(
        f"ekoh-competence:{scope['owner_id']}:{scope['world_id']}:{scope['release_id']}:{competence_id}".encode()
    ).digest()[:8], 'big', signed=True)
def lock_competence(scope, competence_id):
    with connection.cursor() as cursor:
        cursor.execute('SELECT pg_advisory_xact_lock(%s::bigint)', [competence_lock_key(scope, competence_id)])


def write_competence(request, competence_id, command):
    revision, withdrawn, payload = validate_command(command)
    digest = content_digest(withdrawn, payload)
    with personal_scope(request, additional_models=(CompetenceRevision,)) as scope:
        lock_competence(scope, competence_id)
        current = CompetenceRevision.objects.filter(**scope, competence_id=competence_id).order_by('-revision').first()
        state = plan_update(current.revision if current else None, current.withdrawn if current else False,
                            current.payload_sha256 if current else None, revision, withdrawn, digest)
        if state == 'replay':
            return state, dto(scope, current)
        if not withdrawn:
            check_catalogue(payload, lookup_reference_types)
            if current and any(current.payload[k] != payload[k] for k in ('kind', 'uri', 'esco_release')):
                raise ContractError('competence_identity_conflict')
            if payload.get('experience'):
                lock_experience(scope, payload['experience']['experience_id'])
                if link_state(scope, payload) != 'current_declared_experience':
                    raise ContractError('experience_link_unavailable')
        row = CompetenceRevision.objects.create(**scope, competence_id=competence_id,
            revision=revision, withdrawn=withdrawn, payload=payload, payload_sha256=digest)
        return state, dto(scope, row)
