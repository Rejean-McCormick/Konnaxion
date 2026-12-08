"""On-demand private Lens, never a write to the existing score tables."""
from django.db import connection
from django.utils import timezone
from konnaxion.ekoh.catalog.navigation import resolve_domains, UnknownConcept
from konnaxion.ekoh.catalog.storage import require_control, _ready, select_version, CatalogueUnavailable
from konnaxion.ekoh.models.taxonomy import ExpertiseCategory
from konnaxion.ekoh.models.consent import ExperienceConsent
from .experience_dossier import personal_scope, DossierDenied
from .experience_consent import MODELS, authorized_projection, ConsentNotFound, _context_allowed
from .expertise_lens import READING, MAX_GRANTS, validate_lens, digest, read_profile
from .source_contracts import ContractError, RELEASE


def catalogue_identity():
    require_control()
    with connection.cursor() as c:
        _ready(c); select_version(c, RELEASE)
        c.execute('''SELECT version,archive_sha256,turtle_sha256,ontology_sha256,projection_format
                     FROM public.ekoh_catalog_release WHERE version=%s''', [RELEASE])
        return dict(zip(('version','archive_sha256','turtle_sha256','ontology_sha256','projection_format'), c.fetchone()))


def personal_reading(request, command):
    lens = validate_lens(command)
    with personal_scope(request, additional_models=(*MODELS, ExpertiseCategory)) as scope:
        if not _context_allowed(scope['owner_id'], scope['owner_id'], None):
            raise DossierDenied()
        now = timezone.now()
        # Read the full bounded selection; never interpret a truncated page.
        grants = list(ExperienceConsent.objects.filter(**scope, recipient_id=scope['owner_id'],
                    purpose='calculation', resource_type='competence', revoked_at__isnull=True,
                    starts_at__lte=now, expires_at__gt=now).order_by('grant_id').values_list('grant_id', 'resource_id', 'resource_revision')[:MAX_GRANTS+1])
        if len(grants) > MAX_GRANTS:
            raise ContractError('lens_selection_limit')
        projections = []
        sources = {}
        for gid, resource_id, revision in grants:
            try:
                p = authorized_projection(request, gid, purpose='calculation')
            except ConsentNotFound:
                continue
            if p['revision'] != revision:
                raise ContractError('lens_selection_changed')
            sources[str(gid)] = {'competence_id': str(resource_id), 'revision': revision}
            projections.append(p)
        installed = set(ExpertiseCategory.objects.values_list('code', flat=True))
        reference = catalogue_identity() if projections else None
        mode = {'published_direct':'direct', 'published_expanded':'expanded', 'enriched_single':'enriched'}[lens['mapping']]
        try:
            mappings = {uri: resolve_domains(uri=uri, version=RELEASE, mode=mode)
                        for uri in sorted({p['content']['uri'] for p in projections})}
        except UnknownConcept as exc:
            raise CatalogueUnavailable('Pinned competence missing from reference catalogue') from exc
        result = read_profile(lens, projections, mappings, installed, now.date())
        # Recheck selected permissions after calculation, retaining transaction
        # locks from the same World scope. Never return a stale cached profile.
        for p in projections:
            try:
                if authorized_projection(request, p['grant_id'], purpose='calculation') != p:
                    raise ContractError('lens_selection_changed')
            except ConsentNotFound as exc:
                raise ContractError('lens_selection_changed') from exc
        if not _context_allowed(scope['owner_id'], scope['owner_id'], None):
            raise DossierDenied()
        snapshot = {'format': READING, 'scope': scope, 'as_of': now.date().isoformat(),
                    'lens': lens, 'lens_sha256': digest(lens), 'catalogue': reference,
                    'taxonomy': 'installed ISCED-F 2013', 'installed_codes_sha256': digest(sorted(installed)),
                    'aggregation': 'latest-per-uri-axis; same-day-conflicts-excluded; complete-axes; equal-uri-mean/1',
                    'inputs': [{**p, **sources[p['grant_id']]} for p in projections], **result, 'qualification': 'self_assessed_interpretation',
                    'native_admission': False, 'score_eligible': False, 'persisted': False, 'smart_vote_eligible': False}
        return {**snapshot, 'reading_sha256': digest(snapshot), 'computed_at': now.isoformat()}
