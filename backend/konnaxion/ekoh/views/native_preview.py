"""Owner-only scope and preview of a C01 native capsule, with no DB writes."""
from django.utils.crypto import salted_hmac
from rest_framework.response import Response
from konnaxion.ekoh.catalog.catalogue_refs import lookup_reference_types
from konnaxion.ekoh.services.experience_dossier import personal_scope
from konnaxion.ekoh.services.source_contracts import ContractError
from konnaxion.ekoh.services.native_preview import bind_blank, holder_preview
from .experience import PrivateDossierView, dossier_json

def holder_ref(user):
    # Private deployment-specific identifier: not a portable Kristal identity.
    # Include join date to distinguish recycled numeric account IDs.
    value = f"{user.pk}:{user.date_joined.isoformat()}"
    return "urn:konnaxion:ekoh:holder:" + salted_hmac("ekoh-native-holder-v1", value, algorithm="sha256").hexdigest()

def public_scope(scope):
    return {"world_id": scope["world_id"], "release_id": scope["release_id"]}

class NativeContextView(PrivateDossierView):
    def get(self, request):
        with personal_scope(request) as scope:
            return Response({"format":"ekoh.native-context/1", **public_scope(scope),
                             "subject_ref":holder_ref(request.user), "native_admission":False})

class NativePreviewView(PrivateDossierView):
    def post(self, request):
        if request.content_type.split(";", 1)[0].strip().lower() != "application/json":
            return Response({"code":"JSON_REQUIRED"}, status=415)
        with personal_scope(request) as scope:
            obj = dossier_json(request)
            if (not isinstance(obj, dict) or set(obj) != {"scope","operation","capsule"}
                or obj["operation"] not in ("bind_blank","preview") or not isinstance(obj["scope"], dict)
                or any(type(v) is not int for v in obj["scope"].values())
                or obj["scope"] != public_scope(scope)):
                raise ContractError("native_preview_scope_or_command_invalid")
            action = bind_blank if obj["operation"] == "bind_blank" else holder_preview
            result = action(obj["capsule"], holder_ref=holder_ref(request.user), lookup=lookup_reference_types)
            return Response({"scope":public_scope(scope), **result})
