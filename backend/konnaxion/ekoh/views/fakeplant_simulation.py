"""World-scoped, authenticated read of the explicitly fictitious scenario."""
from rest_framework.response import Response
from .experience import PrivateDossierView
from konnaxion.ekoh.services.fakeplant_simulation import discover_simulation
from konnaxion.ekoh.services.source_contracts import ContractError


class FakePlantSimulationDiscoveryView(PrivateDossierView):
    def get(self, request):
        if set(request.query_params) != {'uri','locale','phase'} or any(
            len(request.query_params.getlist(k)) != 1 for k in request.query_params
        ):
            raise ContractError('invalid_simulation_query')
        return Response(discover_simulation(request,uri=request.query_params['uri'],
            locale=request.query_params['locale'],phase=request.query_params['phase']))
