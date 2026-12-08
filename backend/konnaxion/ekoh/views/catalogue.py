"""Public ESCO vocabulary. This endpoint exposes no personal data."""
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from konnaxion.ekoh.catalog.navigation import UnknownConcept, relations, resolve_domains
from konnaxion.ekoh.catalog.storage import CatalogueUnavailable, UnknownCatalogueVersion, search_catalogue


class CatalogueView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        try:
            result = search_catalogue(query=request.query_params.get('q', ''), locale=request.query_params.get('locale', 'fr'), version=request.query_params.get('version'), limit=int(request.query_params.get('limit', '25')), offset=int(request.query_params.get('offset', '0')), kind=request.query_params.get('kind', 'skill'))
        except UnknownCatalogueVersion as exc:
            return Response({'code': 'ESCO_VERSION_UNKNOWN', 'detail': str(exc)}, status=404)
        except CatalogueUnavailable as exc:
            return Response({'code': 'ESCO_CATALOGUE_UNAVAILABLE', 'detail': str(exc)}, status=503)
        except ValueError as exc:
            return Response({'code': 'ESCO_INVALID_QUERY', 'detail': str(exc)}, status=400)
        return Response(result)


class CatalogueRelationsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return _navigation_response(request, relations, paginated=True)


class CatalogueDomainsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return _navigation_response(request, resolve_domains, domain_mode=True)


def _navigation_response(request, service, *, paginated=False, domain_mode=False):
    try:
        params = {'uri': request.query_params.get('uri', ''), 'version': request.query_params.get('version')}
        if domain_mode:
            params['mode'] = request.query_params.get('mode', 'direct')
            if 'occupation_uri' in request.query_params:
                params['occupation_uri'] = request.query_params.get('occupation_uri')
                if not params['occupation_uri']:
                    raise ValueError('Empty occupation URI')
        if paginated:
            params.update(limit=int(request.query_params.get('limit', '25')), offset=int(request.query_params.get('offset', '0')))
        return Response(service(**params))
    except UnknownConcept as exc:
        return Response({'code': 'ESCO_CONCEPT_UNKNOWN', 'detail': str(exc)}, status=404)
    except UnknownCatalogueVersion as exc:
        return Response({'code': 'ESCO_VERSION_UNKNOWN', 'detail': str(exc)}, status=404)
    except CatalogueUnavailable as exc:
        return Response({'code': 'ESCO_CATALOGUE_UNAVAILABLE', 'detail': str(exc)}, status=503)
    except ValueError as exc:
        return Response({'code': 'ESCO_INVALID_QUERY', 'detail': str(exc)}, status=400)
