"""Public ESCO vocabulary. This endpoint exposes no personal data."""
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from konnaxion.ekoh.catalog.storage import CatalogueUnavailable, UnknownCatalogueVersion, search_catalogue


class CatalogueView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        try:
            result = search_catalogue(query=request.query_params.get('q', ''), locale=request.query_params.get('locale', 'fr'), version=request.query_params.get('version'), limit=int(request.query_params.get('limit', '25')), offset=int(request.query_params.get('offset', '0')))
        except UnknownCatalogueVersion as exc:
            return Response({'code': 'ESCO_VERSION_UNKNOWN', 'detail': str(exc)}, status=404)
        except CatalogueUnavailable as exc:
            return Response({'code': 'ESCO_CATALOGUE_UNAVAILABLE', 'detail': str(exc)}, status=503)
        except ValueError as exc:
            return Response({'code': 'ESCO_INVALID_QUERY', 'detail': str(exc)}, status=400)
        return Response(result)
