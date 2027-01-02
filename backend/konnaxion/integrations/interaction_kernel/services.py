from __future__ import annotations

from typing import Any, Mapping

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from konnaxion.ethikos.models import DecisionRecord, InteractionEmission
from konnaxion.worlds.runtime import get_world_runtime, require_world_runtime

from .contracts import build_decision_execute_envelope, legacy_decision_key
from .fingerprint import request_fingerprint
from .jcs import sha256_jcs
from .organization_scope import delegated_organization


class DecisionLifecycleError(ValueError):
    pass


class IKIdempotencyConflict(ValueError):
    pass


def _iso(value) -> str | None:
    if value is None:
        return None
    return value.isoformat().replace("+00:00", "Z")


def _source_world_release() -> tuple[str | None, str | None]:
    """Return explicit World provenance for IK exports/emissions.

    In strict multi-World mode, World-owned IK operations may not fall back to
    process settings because that would become hidden cross-request authority.
    The settings fallback remains only for explicit legacy/single-World mode.
    """
    runtime = get_world_runtime()
    if runtime is not None:
        return runtime.world_key, str(runtime.release_number)

    if bool(getattr(settings, "KONNAXION_WORLDS_ENFORCE_SCOPED_API", False)):
        require_world_runtime()  # raises a clear fail-closed error

    source_world = str(getattr(settings, "IK_KONNAXION_WORLD", "") or "").strip() or None
    source_release = str(getattr(settings, "IK_KONNAXION_RELEASE", "") or "").strip() or None
    return source_world, source_release


def decision_artifact_payload(record: DecisionRecord) -> dict[str, Any]:
    return {
        "artifact_type": "konnaxion.decision_record",
        "artifact_id": record.artifact_id,
        "revision": str(record.revision),
        "decision": {
            "id": str(record.pk), "topic": record.topic_id, "protocol": record.protocol_id,
            "title": record.title, "description": record.description, "status": DecisionRecord.STATUS_PUBLISHED,
            "baseline_result": record.baseline_result_json or {},
            "reading_result_refs": list(record.reading_result_refs or []),
            "opened_at": _iso(record.opened_at), "closed_at": _iso(record.closed_at), "published_at": _iso(record.published_at),
        },
    }


def publish_decision_record(*, decision_id: int, actor=None) -> DecisionRecord:
    # Trust boundary: source state is World-owned.
    require_world_runtime()
    with transaction.atomic():
        record = DecisionRecord.objects.select_for_update().get(pk=decision_id)
        if record.status == DecisionRecord.STATUS_PUBLISHED:
            return record
        if record.status != DecisionRecord.STATUS_CLOSED:
            raise DecisionLifecycleError("Only a closed decision can be published.")
        if record.closed_at is None:
            raise DecisionLifecycleError("A closed decision requires closed_at before publication.")
        baseline = record.baseline_result_json
        if actor is not None and isinstance(baseline, dict) and baseline.get("authority") == "delegated":
            from konnaxion.ethikos.permissions import is_ethikos_admin
            if not is_ethikos_admin(actor) or not baseline.get("target_organization"):
                raise DecisionLifecycleError("A delegated publication requires approval and a bound target.")
            try:
                delegated_organization(baseline["target_organization"], getattr(settings, "IK_ORGO_TARGET_ORGANIZATION", ""))
            except ValueError as exc:
                raise DecisionLifecycleError(str(exc)) from exc
        record.published_at = timezone.now()
        record.status = DecisionRecord.STATUS_PUBLISHED
        payload = decision_artifact_payload(record)
        record.published_payload = payload
        record.artifact_digest = sha256_jcs(payload)
        record.save(update_fields=["status", "published_at", "published_payload", "artifact_digest", "updated_at"])
        return record


def enqueue_decision_execution(*, decision_id: int, target_organization: str, target_world: str | None = None, execution_scope: Mapping[str, Any] | None = None) -> InteractionEmission:
    runtime = require_world_runtime()
    source_world, source_release = _source_world_release()
    with transaction.atomic():
        record = DecisionRecord.objects.select_for_update().get(pk=decision_id)
        if record.status != DecisionRecord.STATUS_PUBLISHED:
            raise DecisionLifecycleError("Decision must be published before execution is requested.")
        if not record.artifact_digest or not record.published_payload:
            raise DecisionLifecycleError("Published decision artifact is incomplete.")
        if sha256_jcs(record.published_payload) != record.artifact_digest:
            raise DecisionLifecycleError("The published artifact no longer matches its digest.")
        frozen = record.published_payload.get("decision", {})
        baseline = frozen.get("baseline_result", {})
        if not isinstance(baseline, dict) or baseline.get("authority") not in (None, "delegated"):
            raise DecisionLifecycleError("An advisory report cannot create mandatory work.")
        destination = baseline.get("target_organization")
        if destination:
            try:
                resolved = delegated_organization(destination, getattr(settings, "IK_ORGO_TARGET_ORGANIZATION", ""))
            except ValueError as exc:
                raise DecisionLifecycleError(str(exc)) from exc
            if resolved != str(target_organization).lower():
                raise DecisionLifecycleError("This delegation is bound to another organization.")
        if execution_scope is not None and execution_scope.get("mode") not in (None, "delegated", "execution"):
            raise DecisionLifecycleError("The requested scope does not authorize execution.")
        envelope = build_decision_execute_envelope(
            decision_id=str(record.pk), revision=str(record.revision), artifact_digest=record.artifact_digest,
            source_world=source_world, source_release=source_release, target_organization=target_organization,
            target_world=target_world, effective_at=_iso(record.published_at), execution_scope=execution_scope,
        )
        fingerprint = request_fingerprint(envelope)
        key = envelope["idempotency_key"]
        # The decision row lock serializes lookups across the two formats.
        # Never rewrite an old envelope, even when still queued or in flight.
        legacy = legacy_decision_key(str(record.pk), str(record.revision), target_organization,
                                     envelope["target"].get("world") or "default")
        matches = list(InteractionEmission.objects.select_for_update().filter(
            idempotency_key__in=[key, legacy]
        ))
        if len(matches) > 1:
            raise IKIdempotencyConflict("Both historical and scoped IK intents exist. Reconcile before retry.")
        if matches:
            existing = matches[0]
            if (existing.request_fingerprint != fingerprint
                    or request_fingerprint(existing.envelope_json) != fingerprint
                    or existing.envelope_json.get("idempotency_key") != existing.idempotency_key
                    or str(existing.interaction_id) != existing.envelope_json.get("id")):
                raise IKIdempotencyConflict("Same IK idempotency key already exists with divergent semantic content.")
            return existing
        if baseline.get("authority") != "delegated":
            raise DecisionLifecycleError("An explicit delegation is required for new execution.")
        emission = InteractionEmission.objects.create(
            interaction_id=envelope["id"], profile_id=envelope["profile"]["id"], profile_version=envelope["profile"]["version"],
            target_system=envelope["target"]["system"], target_organization=envelope["target"].get("organization") or "",
            target_world=envelope["target"].get("world") or "", subject_type=envelope["subject"]["type"],
            subject_id=envelope["subject"]["id"], idempotency_key=key, request_fingerprint=fingerprint,
            envelope_json=envelope, status=InteractionEmission.STATUS_QUEUED,
        )

        def _schedule() -> None:
            from konnaxion.ethikos.tasks import deliver_interaction_emission_task
            deliver_interaction_emission_task.delay(
                emission.pk,
                world_id=runtime.world_id,
                release_id=runtime.release_id,
            )

        # A broker outage must not turn a committed decision into an apparent
        # submission failure. The pinned recovery command also scans queued rows.
        transaction.on_commit(_schedule, robust=True)
        return emission


def build_konnaxion_export(*, decision: DecisionRecord) -> dict[str, Any]:
    runtime = require_world_runtime()
    if decision.status != DecisionRecord.STATUS_PUBLISHED or not decision.artifact_digest:
        raise DecisionLifecycleError("Only a fully published decision can be exported.")
    source_world, source_release = _source_world_release()
    scope = {"universe": runtime.universe_key}
    if source_world:
        scope["world"] = source_world
    if source_release:
        scope["release"] = source_release
    return {
        "id": f"kx-export:decision:{decision.pk}:r{decision.revision}", "profile": "konnaxion.export/1.0.0",
        "producer": {"system": "konnaxion"}, "snapshot_at": _iso(decision.published_at),
        "source_revision": str(decision.revision), "scope": scope, "subjects": [{"type": "decision", "id": str(decision.pk)}],
        "items": [{"type": "canonical_decision_artifact", "ref": decision.artifact_id, "digest": f"sha256:{decision.artifact_digest}"}],
        "intended_use": ["kristal_compilation"], "provenance": scope,
        "integrity": {"algorithm": "sha256", "digest": sha256_jcs(decision.published_payload)},
    }
