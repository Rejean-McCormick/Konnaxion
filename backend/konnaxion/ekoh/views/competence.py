"""Owner-only competence API; no external authority admission endpoint."""
from rest_framework.response import Response
from konnaxion.ekoh.services.source_contracts import ContractError
from konnaxion.ekoh.services.experience_input import MAX_REVISION
from konnaxion.ekoh.services.competence_dossier import (
    CompetenceNotFound, list_competences, get_competence, write_competence,
)
from .experience import PrivateDossierView, _integer, dossier_json


class PrivateCompetenceView(PrivateDossierView):
    def handle_exception(self, exc):
        if isinstance(exc, CompetenceNotFound):
            return Response({'code': 'COMPETENCE_NOT_FOUND'}, status=404)
        if isinstance(exc, ContractError) and str(exc) in {'competence_identity_conflict', 'experience_link_unavailable'}:
            return Response({'code': str(exc)}, status=409)
        return super().handle_exception(exc)


class CompetenceListView(PrivateCompetenceView):
    def get(self, request):
        return Response(list_competences(request, offset=_integer(request, 'offset', 0), limit=_integer(request, 'limit', 25)))


class CompetenceDetailView(PrivateCompetenceView):
    def get(self, request, competence_id):
        revision = _integer(request, 'revision', None)
        if revision is not None and not 1 <= revision <= MAX_REVISION:
            raise ContractError('invalid_revision')
        return Response(get_competence(request, competence_id, revision=revision))

    def put(self, request, competence_id):
        if request.content_type.split(';', 1)[0].strip().lower() != 'application/json':
            return Response({'code': 'JSON_REQUIRED'}, status=415)
        state, result = write_competence(request, competence_id, dossier_json(request))
        return Response({'operation': state, 'competence': result}, status=201 if state == 'created' else 200)
