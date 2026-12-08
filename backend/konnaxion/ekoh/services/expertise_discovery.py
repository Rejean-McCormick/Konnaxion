"""Recipient-specific discovery; no public/person-wide index, score writes or cache."""
from collections import defaultdict
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.crypto import salted_hmac

from konnaxion.ekoh.catalog.catalogue_refs import lookup_reference_types
from konnaxion.ekoh.catalog.navigation import resolve_domains, UnknownConcept
from konnaxion.ekoh.catalog.storage import search_catalogue, CatalogueUnavailable
from konnaxion.ekoh.models.taxonomy import ExpertiseCategory
from konnaxion.ekoh.models.privacy import ConfidentialitySetting
from konnaxion.ekoh.models.consent import ExperienceConsent
from .experience_dossier import personal_scope, DossierDenied
from .experience_consent import MODELS, authorized_projection, ConsentNotFound, _context_allowed
from .expertise_lens import read_profile, digest
from .expertise_reading import catalogue_identity
from .source_contracts import ContractError, RELEASE, FIELDS, inspect_orgo_annotation
from .discovery_query import (FORMAT, MAX_VISIBLE_GRANTS, validate_query, reference_matches,
                              pair_key, domain_matches, paginate)


def _identity(scope, owner_id):
    level = ConfidentialitySetting.objects.filter(user_id=owner_id).values_list('level', flat=True).first()
    if level not in (None, ConfidentialitySetting.PUBLIC, ConfidentialitySetting.PSEUDONYM):
        return None
    key = salted_hmac('ekoh.discovery.person/1',
        f"{scope['world_id']}:{scope['release_id']}:{scope['owner_id']}:{owner_id}", algorithm='sha256').hexdigest()
    if level == ConfidentialitySetting.PSEUDONYM:
        # Do not expose username or uid (including to staff). Alias is scoped
        # to this audience and release, not a new user/account identity.
        return {'person_key': key, 'identity': {'level': 'pseudonym', 'alias': key[:20]}}
    user = get_user_model().objects.filter(pk=owner_id, is_active=True).first()
    if user is None:
        return None
    name = (getattr(user, 'name', '') or '').strip()
    full = (user.get_full_name() or '').strip()
    label = name or (full if full and all(p.casefold() != 'none' for p in full.split()) else user.get_username())
    return {'person_key': key, 'identity': {'level': 'public', 'user_id': owner_id, 'display_name': label}}


def discover(request, command):
    query = validate_query(command)
    with personal_scope(request, additional_models=(*MODELS, ExpertiseCategory)) as scope:
        viewer = scope['owner_id']
        if not _context_allowed(viewer, viewer, None):
            raise DossierDenied()
        reference = catalogue_identity()
        refs = inspect_orgo_annotation({'esco_release': RELEASE, **query['refs']}, lookup_reference_types)
        if refs['state'] not in ('catalogue_resolved', 'unclassified'):
            raise ContractError('unresolved_discovery_reference')
        installed = set(ExpertiseCategory.objects.values_list('code', flat=True))
        if not set(query['domains']) <= installed:
            raise ContractError('unknown_discovery_domain')
        now = timezone.now()
        grants = ExperienceConsent.objects.filter(world_id=scope['world_id'], release_id=scope['release_id'],
            recipient_id=viewer, revoked_at__isnull=True, starts_at__lte=now, expires_at__gt=now).exclude(owner_id=viewer)
        if query['scope_id'] is not None:
            grants = grants.filter(organization_scope_id=query['scope_id'])
        # Do not cap or paginate raw candidates: a stale/forbidden grant must
        # not influence the count, order, or displace a visible person.
        checked = []
        discovery = defaultdict(list)
        discovery_sources = defaultdict(list)
        calculation = defaultdict(list)
        calculation_keys = {}

        def authorized(g):
            try:
                p = authorized_projection(request, g.grant_id, purpose=g.purpose)
            except ConsentNotFound:
                return None
            if p['revision'] != g.resource_revision or p['resource_type'] != g.resource_type:
                raise ContractError('discovery_selection_changed')
            checked.append(p)
            if len(checked) > MAX_VISIBLE_GRANTS:
                # Explicit operational boundary on authorized input only, not
                # a partial page or a count of private/denied rows.
                raise ContractError('discovery_visible_selection_limit')
            return p

        for g in grants.filter(purpose='discovery').order_by('grant_id').iterator(chunk_size=128):
            p = authorized(g)
            if p is not None:
                discovery[g.owner_id].append(p)
                discovery_sources[pair_key(g)].append(p['grant_id'])
        matches = {owner: m for owner, rows in discovery.items()
                   if (m := reference_matches(query, rows)) is not None}
        lens = query['lens']
        mappings = {}
        if lens and matches:
            for g in grants.filter(purpose='calculation', resource_type='competence',
                    owner_id__in=matches).order_by('grant_id').iterator(chunk_size=128):
                key = pair_key(g)
                if key not in discovery_sources:
                    continue
                p = authorized(g)
                if p is not None and 'valuations' in p['content']:
                    calculation[g.owner_id].append(p)
                    calculation_keys[p['grant_id']] = key
            mode = {'published_direct': 'direct', 'published_expanded': 'expanded', 'enriched_single': 'enriched'}[lens['mapping']]
            try:
                mappings = {uri: resolve_domains(uri=uri, version=RELEASE, mode=mode)
                            for uri in sorted({p['content']['uri'] for rows in calculation.values() for p in rows})}
            except UnknownConcept as exc:
                raise CatalogueUnavailable('Pinned competence missing from reference catalogue') from exc
        people = []
        identities = {}
        for owner, refs in sorted(matches.items()):
            identity = _identity(scope, owner)
            if identity is None:
                continue
            domains = []
            if lens:
                reading = read_profile(lens, calculation[owner], mappings, installed, now.date())
                domains = domain_matches(query, reading, discovery_sources, calculation_keys)
                if domains is None:
                    continue
            identities[owner] = identity
            people.append({**identity, 'matches': refs, 'domains': domains})
        # Locale affects reference labels only, never identity, access or rank.
        labels = []
        for field, uris in query['refs'].items():
            for uri in uris:
                rows = search_catalogue(query=uri, locale=query['locale'], version=RELEASE,
                                       kind=FIELDS[field], limit=1)['results']
                labels.append({'kind': FIELDS[field], 'uri': uri,
                               'label': rows[0]['label'] if rows else None,
                               'label_locale': rows[0]['label_locale'] if rows else None})
        # Revalidate even off-page selected inputs so a revocation cannot
        # affect total/rank through a stale projection. Existing grant/resource
        # locks are held by the outer World transaction; no derived storage.
        for p in checked:
            try:
                if authorized_projection(request, p['grant_id'], purpose=p['purpose']) != p:
                    raise ContractError('discovery_selection_changed')
            except ConsentNotFound as exc:
                raise ContractError('discovery_selection_changed') from exc
        for owner, identity in identities.items():
            if _identity(scope, owner) != identity:
                raise ContractError('discovery_selection_changed')
        if not _context_allowed(viewer, viewer, None):
            raise DossierDenied()
        return {'format': FORMAT, 'catalogue': reference, 'locale': query['locale'],
                'as_of': now.date().isoformat(), 'lens': lens, 'lens_sha256': digest(lens) if lens else None,
                'taxonomy': 'installed ISCED-F 2013', 'reference_labels': labels,
                'ranking': 'mean_requested_domain_scores_then_person_key/1' if lens else 'person_key/1',
                **paginate(query, people), 'native_admission': False, 'score_eligible': False,
                'smart_vote_eligible': False, 'persisted': False}
