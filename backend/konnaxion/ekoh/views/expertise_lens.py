"""Private POST: explicit Lens, no change to scores or source material."""
from rest_framework.response import Response
from konnaxion.ekoh.services.expertise_reading import personal_reading
from .experience import PrivateDossierView, dossier_json


class ExpertiseReadingView(PrivateDossierView):
    def post(self, request):
        if request.content_type.split(';', 1)[0].strip().lower() != 'application/json':
            return Response({'code': 'JSON_REQUIRED'}, status=415)
        return Response(personal_reading(request, dossier_json(request)))
