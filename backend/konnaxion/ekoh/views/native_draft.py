from django.utils import timezone
from rest_framework.response import Response
from konnaxion.ekoh.catalog.catalogue_refs import lookup_reference_types
from konnaxion.ekoh.services.experience_dossier import personal_scope
from konnaxion.ekoh.services.native_admission import guard,MODELS,latest,stored_document,holder_ref
from konnaxion.ekoh.services.native_draft import draft
from konnaxion.ekoh.services.source_contracts import ContractError
from .experience import PrivateDossierView,dossier_json

class NativeDraftView(PrivateDossierView):
    def post(self,request):
        if request.content_type.split(";",1)[0].strip().lower()!="application/json":
            return Response({"code":"JSON_REQUIRED"},status=415)
        guard()
        with personal_scope(request,additional_models=MODELS) as scope:
            expected={k:scope[k] for k in ("world_id","release_id")}
            command=dossier_json(request)
            if (not isinstance(command,dict) or not isinstance(command.get("scope"),dict)
                or any(type(v) is not int for v in command["scope"].values()) or command["scope"]!=expected):
                raise ContractError("native_draft_scope_invalid")
            row=latest(scope)
            result=draft(stored_document(row) if row else None,holder_ref(request.user,row),
                {k:v for k,v in command.items() if k!="scope"},lookup_reference_types,
                today=timezone.localdate().isoformat(),previous_projection=row.projection if row else ())
            return Response({"scope":expected,**result})
