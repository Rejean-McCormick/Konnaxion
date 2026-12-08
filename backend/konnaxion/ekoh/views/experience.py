"""Authenticated private dossier API. Never mounted as a public profile read."""
from rest_framework.parsers import BaseParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from konnaxion.ekoh.catalog.storage import CatalogueUnavailable, UnknownCatalogueVersion
from konnaxion.ekoh.services.source_contracts import ContractError, MAX_BYTES, parse_json
from konnaxion.ekoh.services.experience_input import MAX_REVISION
from konnaxion.ekoh.services.experience_dossier import (
    DossierDenied, DossierUnavailable, ExperienceNotFound, get_experience, list_experiences, write_experience, personal_scope,
)


class StrictDossierJSONParser(BaseParser):
    """One bounded, strict parse, including when session CSRF reads request.POST."""
    media_type = 'application/json'

    def parse(self, stream, media_type=None, parser_context=None):
        return parse_json(stream.read(MAX_BYTES + 1))


def dossier_json(request):
    # DRF may already have parsed request.POST during session CSRF on POST.
    # Reuse its cached, strictly parsed data; never read the stream twice.
    # DRF skips parsers for an empty body, so retain the explicit empty guard.
    if request.stream is None:
        raise ContractError('json_size_limit')
    return request.data


class PrivateDossierView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [StrictDossierJSONParser]

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'private, no-store'
        return response

    def handle_exception(self, exc):
        if isinstance(exc, DossierDenied):
            return Response({'code': 'DOSSIER_SCOPE_REQUIRED'}, status=403)
        if isinstance(exc, DossierUnavailable):
            return Response({'code': 'DOSSIER_SCHEMA_UNAVAILABLE'}, status=503)
        if isinstance(exc, ExperienceNotFound):
            return Response({'code': 'EXPERIENCE_NOT_FOUND'}, status=404)
        if isinstance(exc, (CatalogueUnavailable, UnknownCatalogueVersion)):
            return Response({'code': 'EXPERIENCE_CATALOGUE_UNAVAILABLE'}, status=503)
        if isinstance(exc, ContractError):
            code = str(exc)
            conflict = code in {'revision_conflict', 'older_revision', 'revision_gap', 'experience_withdrawn', 'initial_revision_required'}
            return Response({'code': code}, status=409 if conflict else 400)
        return super().handle_exception(exc)


def _integer(request, key, default):
    raw = request.query_params.get(key)
    if raw is None:
        return default
    if len(raw) > 10 or not raw.isascii() or not raw.isdigit():
        raise ContractError('invalid_query')
    return int(raw)


class ExperienceListView(PrivateDossierView):
    def get(self, request):
        return Response(list_experiences(request, offset=_integer(request, 'offset', 0),
                                        limit=_integer(request, 'limit', 25)))


class ExperienceDetailView(PrivateDossierView):
    def get(self, request, experience_id):
        revision = _integer(request, 'revision', None)
        if revision is not None and not 1 <= revision <= MAX_REVISION:
            raise ContractError('invalid_revision')
        return Response(get_experience(request, experience_id, revision=revision))

    def put(self, request, experience_id):
        if request.content_type.split(';', 1)[0].strip().lower() != 'application/json':
            return Response({'code': 'JSON_REQUIRED'}, status=415)
        state, result = write_experience(request, experience_id, dossier_json(request))
        return Response({'operation': state, 'experience': result}, status=201 if state == 'created' else 200)


class DossierContextView(PrivateDossierView):
    """Only the authenticated subject and exact active scope; no directory."""
    def get(self, request):
        with personal_scope(request) as scope:
            return Response(scope)
