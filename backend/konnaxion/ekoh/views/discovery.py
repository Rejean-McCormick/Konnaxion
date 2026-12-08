"""Private, purpose-bound discovery. No arbitrary subject lookup."""
from rest_framework.response import Response
from konnaxion.ekoh.services.source_contracts import ContractError
from konnaxion.ekoh.services.expertise_discovery import discover
from .experience import PrivateDossierView, dossier_json


class ExpertiseDiscoveryView(PrivateDossierView):
    def handle_exception(self, exc):
        if isinstance(exc, ContractError) and str(exc) == 'discovery_selection_changed':
            return Response({'code': 'discovery_selection_changed'}, status=409)
        return super().handle_exception(exc)

    def post(self, request):
        if request.content_type.split(';', 1)[0].strip().lower() != 'application/json':
            return Response({'code': 'JSON_REQUIRED'}, status=415)
        return Response(discover(request, dossier_json(request)))
