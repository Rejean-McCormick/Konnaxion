"""C01/C03 private native preview, no import or verification of external claims."""
from hashlib import sha256
import json
from konnaxion.integrations.interaction_kernel.jcs import canonicalize, JCSError
from .source_contracts import ContractError, inspect_candidate, check_subject, plan_revision, MAX_BYTES, _bounds

CONTRACT = {"id": "konnaxion.ekoh.native-dossier", "version": "1.0"}
FMT = "konnaxion.ekoh.native-dossier/1"
LP = "kristal.logical/jcs-sha256-v1"
SP = "kristal.state-commitment/jcs-sha256-v1"

def need(ok, code):
    if not ok:
        raise ContractError(code)

def compact(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")

def commit(domain, profile, value):
    try:
        raw = ("\0".join(domain + [""]) + canonicalize(value)).encode("utf-8")
    except (JCSError, ValueError, TypeError, UnicodeError, OverflowError) as exc:
        raise ContractError("native_canonicalization_failed") from exc
    return {"profile": profile, "digest": "sha256:" + sha256(raw).hexdigest()}

def capsule(document):
    payload = {"format": FMT, "source_candidate_sha256": sha256(compact(document)).hexdigest(), "document": document}
    a = {"schema_version": "9.0", "artifact_type": "kristal_logical_artifact",
         "artifact_id": document["state_ref"] + ":experience-dossier", "logical_contract": CONTRACT, "payload": payload,
         "logical_commitment": commit(["KRISTAL", "LOGICAL-COMMITMENT", LP, CONTRACT["id"], CONTRACT["version"]], LP, {"payload": payload})}
    members = [{k:a[k] for k in ("artifact_id", "logical_contract", "logical_commitment")}]
    s = {"schema_version": "9.0", "artifact_type": "kristal_state_snapshot", "state_ref": document["state_ref"],
         "members": members, "references": [], "parents": [],
         "logical_commitment": commit(["KRISTAL", "STATE-COMMITMENT", SP], SP, {"members": members, "references": []})}
    return {"artifact": a, "state": s}

def inspect_native(obj, lookup):
    _bounds(obj)
    need(isinstance(obj, dict) and set(obj) == {"artifact", "state"}, "native_envelope_invalid")
    a,s = obj["artifact"],obj["state"]
    need(isinstance(a, dict) and isinstance(s, dict), "native_envelope_invalid")
    p = a.get("payload")
    need(isinstance(p, dict) and set(p) == {"format", "source_candidate_sha256", "document"}
         and p["format"] == FMT and isinstance(p["document"], dict), "native_payload_invalid")
    raw = compact(p["document"])
    need(len(raw) <= MAX_BYTES, "json_size_limit")
    # Schema and semantic validation precede constructing any native commitment.
    doc = inspect_candidate(raw, lookup)
    need(len(doc.data["state_ref"]) <= 128, "state_reference_limit")
    need(obj == capsule(doc.data), "native_commitment_or_shape_mismatch")
    return doc

def holder_preview(obj, *, holder_ref, lookup):
    doc = inspect_native(obj, lookup)
    check_subject(doc, bound_subject_ref=holder_ref)
    # A first admission preview is not a revision registry. Do not claim lineage
    # readiness for a later revision before a persisted predecessor exists.
    initial = doc.data["revision"] == 1 and all(e["revision"] == 1 for e in doc.data["experiences"].values())
    if initial:
        plan_revision(None, doc)
    return {"format": "ekoh.native-preview/1", "state_ref": doc.data["state_ref"],
            "revision": doc.data["revision"], "source_candidate_sha256": doc.sha256,
            "state_commitment": obj["state"]["logical_commitment"], "experience_count": len(doc.data["experiences"]),
            "reference_count": len(doc.resolutions), "catalogue_resolved": True,
            "lineage": "initial_candidate" if initial else "predecessor_required",
            "subject_binding": "authenticated_self_declaration", "native_admission": False,
            "issuer_verified": False, "share_authorized": False, "score_eligible": False}

def bind_blank(obj, *, holder_ref, lookup):
    doc = inspect_native(obj, lookup)
    d = doc.data
    need(d["synthetic"] is False and d["experiences"] == {} and d["revision"] == 1
         and d["subject_ref"] == "urn:kristal:unbound:" + d["state_ref"].removeprefix("urn:kristal:state:"),
         "unbound_blank_required")
    # This is creation of a new owner-authored candidate, not a transfer of a
    # populated source. Original capsule remains unchanged.
    result = capsule({**d, "subject_ref": holder_ref})
    return {"capsule": result, "preview": holder_preview(result, holder_ref=holder_ref, lookup=lookup)}
