"""Owner-only scope and preview of a C01 native capsule, with no DB writes."""
from rest_framework.response import Response
from konnaxion.ekoh.catalog.catalogue_refs import lookup_reference_types
from konnaxion.ekoh.services.experience_dossier import personal_scope
from konnaxion.ekoh.services.source_contracts import ContractError
from konnaxion.ekoh.services.native_preview import bind_blank, holder_preview
from .experience import PrivateDossierView, dossier_json
from konnaxion.ekoh.services.native_admission import holder_ref, latest, guard, MODELS

def public_scope(scope):
    return {"world_id": scope["world_id"], "release_id": scope["release_id"]}

class NativeContextView(PrivateDossierView):
    def get(self, request):
        guard()
        with personal_scope(request,additional_models=MODELS) as scope:
            row=latest(scope)
            return Response({"format":"ekoh.native-context/1", **public_scope(scope),
                             "subject_ref":holder_ref(request.user,row), "native_admission":row is not None})

class NativePreviewView(PrivateDossierView):
    def post(self, request):
        if request.content_type.split(";", 1)[0].strip().lower() != "application/json":
            return Response({"code":"JSON_REQUIRED"}, status=415)
        guard()
        with personal_scope(request,additional_models=MODELS) as scope:
            obj = dossier_json(request)
            if (not isinstance(obj, dict) or set(obj) != {"scope","operation","capsule"}
                or obj["operation"] not in ("bind_blank","preview") or not isinstance(obj["scope"], dict)
                or any(type(v) is not int for v in obj["scope"].values())
                or obj["scope"] != public_scope(scope)):
                raise ContractError("native_preview_scope_or_command_invalid")
            row=latest(scope)
            if row is not None and obj["operation"]=="bind_blank":raise ContractError("native_dossier_already_admitted")
            action = bind_blank if obj["operation"] == "bind_blank" else holder_preview
            result = action(obj["capsule"], holder_ref=holder_ref(request.user,row), lookup=lookup_reference_types)
            return Response({"scope":public_scope(scope), **result})
