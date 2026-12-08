"""Owner consent management and strictly purpose-bound, minimal direct reads."""
from rest_framework.response import Response
from konnaxion.ekoh.services.source_contracts import ContractError
from konnaxion.ekoh.services.experience_consent import (ConsentNotFound, list_consents, get_consent,
    write_consent, revoke_consent, authorized_projection)
from .experience import PrivateDossierView, _integer, dossier_json


class ConsentView(PrivateDossierView):
    def handle_exception(self, exc):
        if isinstance(exc, ConsentNotFound):
            return Response({'code': 'CONSENT_NOT_FOUND'}, status=404)
        if isinstance(exc, ContractError) and str(exc) == 'consent_conflict':
            return Response({'code': 'consent_conflict'}, status=409)
        return super().handle_exception(exc)


class ConsentListView(ConsentView):
    def get(self, request):
        return Response(list_consents(request, offset=_integer(request, 'offset', 0), limit=_integer(request, 'limit', 25)))


class ConsentDetailView(ConsentView):
    def get(self, request, grant_id):
        return Response(get_consent(request, grant_id))

    def put(self, request, grant_id):
        if request.content_type.split(';', 1)[0].strip().lower() != 'application/json':
            return Response({'code': 'JSON_REQUIRED'}, status=415)
        state, result = write_consent(request, grant_id, dossier_json(request))
        return Response({'operation': state, 'consent': result}, status=201 if state == 'created' else 200)

    def delete(self, request, grant_id):
        return Response(revoke_consent(request, grant_id))


class SharedDiscoveryView(ConsentView):
    def get(self, request, grant_id):
        return Response(authorized_projection(request, grant_id, purpose='discovery'))


class SharedConsultationView(ConsentView):
    def get(self, request, grant_id):
        return Response(authorized_projection(request, grant_id, purpose='consultation'))
