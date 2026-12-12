"""Private C03 admission endpoint, independent of disclosure and scoring."""
from rest_framework.response import Response
from konnaxion.ekoh.services.native_admission import accept_dossier, current_dossier, AdmissionConflict
from .experience import PrivateDossierView, dossier_json

class NativeAdmissionView(PrivateDossierView):
    def handle_exception(self,exc):
        if isinstance(exc,AdmissionConflict):
            return Response({"code":str(exc)},status=409)
        return super().handle_exception(exc)
    def get(self,request):
        return Response(current_dossier(request))
    def post(self,request):
        if request.content_type.split(";",1)[0].strip().lower()!="application/json":
            return Response({"code":"JSON_REQUIRED"},status=415)
        operation,result=accept_dossier(request,dossier_json(request))
        return Response({"operation":operation,"admission":result},status=201 if operation=="new" else 200)
