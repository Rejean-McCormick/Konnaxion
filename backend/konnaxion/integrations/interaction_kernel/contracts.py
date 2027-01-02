from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping
from uuid import NAMESPACE_URL, uuid4, uuid5

from .jcs import sha256_jcs

IK_SPEC_VERSION = "ik/1.1"
GOVERNANCE_DECISION_EXECUTE = ("governance.decision.execute", "1.0.0")
ACCOUNTABILITY_IMPACT_PUBLISH = ("accountability.impact.publish", "1.0.0")
OPERATIONAL_RECONSIDERATION = ("operational.reconsideration.recommended", "1.0.0")


class IKContractError(ValueError):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _participant(system: str, *, organization: str | None = None, world: str | None = None, release: str | int | None = None) -> dict[str, str]:
    value = {"system": system}
    if organization:
        value["organization"] = str(organization)
    if world:
        value["world"] = str(world)
    if release not in (None, ""):
        value["release"] = str(release)
    return value


def legacy_decision_key(subject: str, revision: str, organization: str, route: str) -> str:
    return f"decision:{subject}:r{revision}:orgo:{organization}:{route}:execute:v1"


def build_decision_execute_envelope(
    *,
    decision_id: str,
    revision: str,
    artifact_digest: str,
    target_organization: str,
    source_world: str | None = None,
    source_release: str | int | None = None,
    target_world: str | None = None,
    effective_at: str | None = None,
    execution_scope: Mapping[str, Any] | None = None,
    interaction_id: str | None = None,
) -> dict[str, Any]:
    """Build the canonical Konnaxion -> Orgo governed-work command.

    World/release metadata is optional. Konnaxion owns the decision regardless
    of whether a deployment also uses the standalone Konnaxion_Worlds router.
    """
    if execution_scope is not None:
        mode = execution_scope.get("mode")
        if mode is not None and mode not in ("delegated", "execution"):
            raise IKContractError("IK_NON_EXECUTABLE", "The scope does not authorize execution.")
    if not target_organization:
        raise IKContractError("IK_TARGET_NOT_CONFIGURED", "target organization is required")
    if len(artifact_digest) != 64 or any(c not in "0123456789abcdef" for c in artifact_digest):
        raise IKContractError("IK_INVALID_ARTIFACT", "artifact digest must be lowercase sha256 hex")

    subject_id = str(decision_id)
    target_world_value = target_world or source_world
    route_identity = target_world_value or "default"
    identity = legacy_decision_key(subject_id, str(revision), target_organization, route_identity)
    correlation = f"decision:{subject_id}"
    if source_world and source_release not in (None, ""):
        # This tuple identifies an intent. Content belongs to the separate
        # semantic fingerprint so an altered payload is still a conflict.
        scope = [source_world, str(source_release), subject_id, str(revision),
                 target_organization, route_identity]
        identity = "decision:v2:" + sha256_jcs(scope)
        correlation = identity.replace(":", ".")
    data: dict[str, Any] = {"decision_revision": str(revision), "effective_at": effective_at}
    if execution_scope is not None:
        data["execution_scope"] = dict(execution_scope)

    source = _participant("konnaxion", world=source_world, release=source_release)
    target = _participant("orgo", organization=target_organization, world=target_world_value)
    return {
        "specversion": IK_SPEC_VERSION,
        "id": interaction_id or str(uuid4()),
        "class": "command",
        "time": _utc_now(),
        "profile": {"id": GOVERNANCE_DECISION_EXECUTE[0], "version": GOVERNANCE_DECISION_EXECUTE[1]},
        "source": source,
        "target": target,
        "subject": {"type": "decision", "id": subject_id},
        "correlation_id": correlation,
        "idempotency_key": identity,
        "authority": {"kind": "governance-mandate", "claims": [f"authority://konnaxion/decision/{subject_id}"]},
        "data": data,
        "artifact_refs": [{
            "owner": source,
            "artifact_type": "konnaxion.decision_record",
            "artifact_id": f"konnaxion:decision_record:{subject_id}",
            "version": str(revision),
            "integrity": {"algorithm": "sha256", "digest": artifact_digest},
        }],
        "response": {"acceptance_receipt": True, "final_receipt": True},
    }


def validate_reconsideration(envelope: Mapping[str, Any]) -> None:
    """Check the adopted event and the narrower decision-feedback ingress."""
    def require(condition: bool, detail: str) -> None:
        if not condition:
            raise IKContractError("IK_INVALID_ENVELOPE", detail)

    def text(value: Any, limit: int) -> bool:
        return isinstance(value, str) and 0 < len(value) <= limit and bool(value.strip()) and "\x00" not in value

    require(envelope.get("specversion") == IK_SPEC_VERSION and envelope.get("class") == "event", "expected IK event")
    name, version = OPERATIONAL_RECONSIDERATION
    require(envelope.get("profile") == {"id": name, "version": version}, "unsupported profile")
    require(set(envelope) <= {
        "specversion", "id", "class", "time", "profile", "source", "target", "subject", "causation_id",
        "correlation_id", "idempotency_key", "operation", "data", "artifact_refs", "response",
    }, "unexpected envelope field")
    require(text(envelope.get("id"), 200) and len(envelope["id"]) >= 8, "invalid event id")
    for field in ("correlation_id", "causation_id", "idempotency_key"):
        if field != "idempotency_key" or field in envelope:
            require(text(envelope.get(field), 500), f"invalid {field}")
    if "operation" in envelope:
        require(text(envelope["operation"], 160), "invalid operation")
    try:
        timestamp = datetime.fromisoformat(envelope["time"])
        require(timestamp.utcoffset() is not None and "T" in envelope["time"], "timestamp requires timezone")
    except (ValueError, TypeError, KeyError) as exc:
        raise IKContractError("IK_INVALID_ENVELOPE", "invalid event timestamp") from exc
    for field, system in (("source", "orgo"), ("target", "konnaxion")):
        participant = envelope.get(field)
        require(isinstance(participant, dict) and participant.get("system") == system, f"invalid {field}")
        require(set(participant) <= {"system", "organization", "world", "release"}, f"unsupported {field} field")
        require(all(text(value, 200) for value in participant.values()), f"invalid {field} value")
        require("organization" in participant, f"missing {field} organization")
    subject = envelope.get("subject")
    require(isinstance(subject, dict) and set(subject) == {"type", "id"} and subject["type"] == "decision"
            and text(subject["id"], 500), "expected a decision reference")
    data = envelope.get("data")
    require(isinstance(data, dict) and set(data) <= {"reason_codes", "summary", "authority_effect"}
            and data.get("authority_effect") == "none", "reconsideration has no authority effect")
    codes = data.get("reason_codes")
    require(isinstance(codes, list) and 1 <= len(codes) <= 100 and all(text(code, 160) for code in codes),
            "invalid reason codes")
    if "summary" in data:
        require(text(data["summary"], 5000), "invalid summary")
    response = envelope.get("response", {})
    require(isinstance(response, dict) and set(response) <= {"acceptance_receipt", "final_receipt"}
            and type(response.get("acceptance_receipt", True)) is bool
            and response.get("final_receipt", False) is False, "final receipt forbidden")
    require(envelope.get("artifact_refs", []) == [], "unexpected artifacts")


def validate_impact_publish_envelope(envelope: Mapping[str, Any]) -> None:
    if envelope.get("specversion") != IK_SPEC_VERSION:
        raise IKContractError("IK_UNSUPPORTED_PROTOCOL", "expected ik/1.1")
    if envelope.get("class") != "command":
        raise IKContractError("IK_INVALID_ENVELOPE", "impact publish must be a command")
    if envelope.get("profile") != {"id": ACCOUNTABILITY_IMPACT_PUBLISH[0], "version": ACCOUNTABILITY_IMPACT_PUBLISH[1]}:
        raise IKContractError("IK_UNKNOWN_PROFILE", "unsupported Konnaxion inbound profile")
    source = envelope.get("source")
    target = envelope.get("target")
    subject = envelope.get("subject")
    data = envelope.get("data")
    if not isinstance(source, Mapping) or source.get("system") != "orgo":
        raise IKContractError("IK_UNAUTHORIZED", "profile requires source.system=orgo")
    if not isinstance(target, Mapping) or target.get("system") != "konnaxion":
        raise IKContractError("IK_TARGET_NOT_FOUND", "profile requires target.system=konnaxion")
    if not isinstance(subject, Mapping) or not subject.get("type"):
        raise IKContractError("IK_INVALID_ENVELOPE", "subject.type and subject.id are required")
    subject_id = subject.get("id")
    if not isinstance(subject_id, str) or not subject_id or len(subject_id) > 500:
        raise IKContractError(
            "IK_SCHEMA_VALIDATION_FAILED",
            "subject.id must be a non-empty string of at most 500 characters",
        )
    if not isinstance(data, Mapping):
        raise IKContractError("IK_SCHEMA_VALIDATION_FAILED", "data must be an object")
    if data.get("artifact_type") != "impact_update":
        raise IKContractError("IK_SCHEMA_VALIDATION_FAILED", "data.artifact_type must be impact_update")
    external_reference = data.get("external_reference")
    if not isinstance(external_reference, str) or not external_reference.strip():
        raise IKContractError(
            "IK_SCHEMA_VALIDATION_FAILED",
            "data.external_reference is required and must be a non-empty string",
        )
    if not isinstance(data.get("summary"), Mapping):
        raise IKContractError("IK_SCHEMA_VALIDATION_FAILED", "data.summary is required and must be an object")
    if not envelope.get("idempotency_key"):
        raise IKContractError("IK_INVALID_ENVELOPE", "idempotency_key is required")
    if not source.get("organization"):
        raise IKContractError("IK_INVALID_ENVELOPE", "source.organization is required")


def impact_publish_to_publication(envelope: Mapping[str, Any]) -> dict[str, Any]:
    validate_impact_publish_envelope(envelope)
    source = envelope["source"]
    subject = envelope["subject"]
    data = dict(envelope.get("data") or {})
    external_reference = str(data["external_reference"]).strip()
    return {
        "operation_id": str(uuid5(NAMESPACE_URL, f"interaction-kernel:{envelope['id']}")),
        "organization_id": str(source["organization"]),
        "idempotency_key": str(envelope["idempotency_key"]),
        "correlation_id": str(envelope.get("correlation_id") or envelope["id"]),
        "subject_type": str(subject["type"]),
        "subject_id": str(subject["id"]),
        "artifact_type": "impact_update",
        "external_reference": external_reference,
        "checkpoint": str(data.get("checkpoint") or ""),
        "demo_id": str(data.get("demo_id") or ""),
        "epistemic_status": str(data.get("epistemic_status") or ""),
        "request_json": dict(envelope),
    }


def success_receipt(envelope: Mapping[str, Any], *, external_reference: str | None, data: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return {
        "specversion": IK_SPEC_VERSION, "record_type": "receipt", "id": str(uuid4()), "time": _utc_now(),
        "interaction_id": str(envelope.get("id") or "unknown"), "source": {"system": "konnaxion"},
        "target": dict(envelope.get("source") or {"system": "orgo"}), "status": "succeeded", "code": None,
        "retryable": False, "external_reference": external_reference, "data": dict(data or {}),
        "correlation_id": envelope.get("correlation_id"),
    }


def error_receipt(envelope: Mapping[str, Any] | None, *, status: str, code: str, retryable: bool, detail: str) -> dict[str, Any]:
    source = dict((envelope or {}).get("source") or {"system": "unknown"})
    return {
        "specversion": IK_SPEC_VERSION, "record_type": "receipt", "id": str(uuid4()), "time": _utc_now(),
        "interaction_id": str((envelope or {}).get("id") or "unknown"), "source": {"system": "konnaxion"},
        "target": source, "status": status, "code": code, "retryable": retryable, "external_reference": None,
        "data": {"detail": detail}, "correlation_id": (envelope or {}).get("correlation_id"),
    }


def receipt_phase(receipt: Mapping[str, Any] | None) -> str:
    """Classify the lifecycle phase of an IK receipt without claiming schema conformance.

    Canonical JSON Schema validation remains a separate gate. This helper exists so
    transport HTTP success is not conflated with final business success.
    """
    if not isinstance(receipt, Mapping):
        return "transport_only"
    status = str(receipt.get("status") or "").strip().lower()
    if status == "accepted":
        return "acceptance"
    if status in {"succeeded", "failed", "rejected"}:
        return "final"
    return "transport_only"
