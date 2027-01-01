"""Admit operational advice without changing the originating decision or mandate."""
from contextlib import contextmanager
from uuid import UUID

from django.conf import settings
from django.db import transaction
from django.db.models import Q

from konnaxion.integrations.interaction_kernel.contracts import (
    GOVERNANCE_DECISION_EXECUTE, IKContractError, success_receipt, validate_reconsideration,
)
from konnaxion.integrations.interaction_kernel.delivery import matches_receipt
from konnaxion.integrations.interaction_kernel.fingerprint import request_fingerprint
from konnaxion.integrations.interaction_kernel.jcs import JCSError, sha256_jcs
from konnaxion.integrations.interaction_kernel.organization_scope import matches_expected_organization
from konnaxion.worlds.models import Universe, World, WorldRelease
from konnaxion.worlds.runtime import get_world_runtime
from konnaxion.worlds.services.schema import WorldSchemaNotReady, assert_runtime_schema_ready
from konnaxion.worlds.services.tasks import WorldTaskContextError, world_release_scope
from .models import DecisionRecord, InteractionEmission, OrgoReconsideration


def _deny():
    raise IKContractError("IK_UNAUTHORIZED", "recommendation outside the admitted organization or mandate")


@contextmanager
def _scope(target):
    """Use a trusted deployment binding, never a World selected by the sender."""
    current = get_world_runtime()
    if current is not None:
        if (target.get("world"), target.get("release")) != (current.world_key, str(current.release_number)):
            _deny()
        if settings.IK_KONNAXION_UNIVERSE and settings.IK_KONNAXION_UNIVERSE != current.universe_key:
            _deny()
        if settings.IK_KONNAXION_WORLD and settings.IK_KONNAXION_WORLD != current.world_key:
            _deny()
        if settings.IK_KONNAXION_RELEASE and settings.IK_KONNAXION_RELEASE != str(current.release_number):
            _deny()
        yield
        return
    universe = settings.IK_KONNAXION_UNIVERSE
    world = settings.IK_KONNAXION_WORLD
    number = settings.IK_KONNAXION_RELEASE
    if not any((universe, world, number)) and not settings.KONNAXION_WORLDS_ENFORCE_SCOPED_API:
        if "world" in target or "release" in target:
            _deny()
        yield
        return
    if not all((universe, world, number)) or not number.isascii() or not number.isdecimal() or len(number) > 9:
        _deny()
    if (target.get("world"), target.get("release")) != (world, number):
        _deny()
    try:
        release = WorldRelease.objects.get(
            world__universe__key=universe, world__key=world, release_number=number,
            world__status=World.STATUS_ACTIVE, world__universe__status=Universe.STATUS_ACTIVE,
        )
        with world_release_scope(world_id=release.world_id, release_id=release.pk, require_current=True):
            assert_runtime_schema_ready(get_world_runtime())
            yield
    except (WorldRelease.DoesNotExist, WorldRelease.MultipleObjectsReturned, WorldTaskContextError):
        _deny()
    except WorldSchemaNotReady as exc:
        raise IKContractError("IK_TARGET_NOT_READY", "World schema unavailable") from exc


def _mandate(envelope):
    try:
        interaction = UUID(envelope["causation_id"])
    except ValueError:
        _deny()
    emission = InteractionEmission.objects.select_for_update().filter(
        interaction_id=interaction, profile_id=GOVERNANCE_DECISION_EXECUTE[0],
        profile_version=GOVERNANCE_DECISION_EXECUTE[1], target_system="orgo",
        subject_type="decision", subject_id=envelope["subject"]["id"],
    ).first()
    if not emission:
        _deny()
    original = emission.envelope_json
    if not isinstance(original, dict) or original.get("id") != envelope["causation_id"]:
        _deny()
    source = original.get("source", {})
    target = original.get("target", {})
    if not isinstance(source, dict) or not isinstance(target, dict):
        _deny()
    org = envelope["source"]["organization"]
    if (original.get("class") != "command" or original.get("subject") != envelope["subject"]
            or original.get("profile") != {"id": GOVERNANCE_DECISION_EXECUTE[0], "version": GOVERNANCE_DECISION_EXECUTE[1]}
            or original.get("correlation_id") != envelope["correlation_id"]
            or original.get("idempotency_key") != emission.idempotency_key
            or request_fingerprint(original) != emission.request_fingerprint
            or source.get("system") != "konnaxion" or source.get("organization", org) != org
            or target != envelope["source"] or emission.target_organization != org
            or any(source.get(k) != envelope["target"].get(k) for k in ("world", "release"))):
        _deny()
    if emission.status in (emission.STATUS_QUEUED, emission.STATUS_SENDING, emission.STATUS_RETRYING):
        raise IKContractError("IK_TARGET_NOT_READY", "execution receipt pending")
    if emission.status not in (emission.STATUS_ACCEPTED, emission.STATUS_SUCCEEDED):
        _deny()
    acceptance = emission.acceptance_receipt_json
    if acceptance and (not matches_receipt(original, acceptance) or acceptance.get("status") != "accepted"):
        _deny()
    if emission.status == emission.STATUS_ACCEPTED and not acceptance:
        _deny()
    if emission.status == emission.STATUS_SUCCEEDED and (
        not matches_receipt(original, emission.final_receipt_json, accepted=acceptance or None)
        or emission.final_receipt_json.get("status") != "succeeded"
    ):
        _deny()
    if not emission.subject_id.isascii() or not emission.subject_id.isdecimal() or len(emission.subject_id) > 18:
        _deny()
    decision = DecisionRecord.objects.filter(
        pk=emission.subject_id, status=DecisionRecord.STATUS_PUBLISHED,
    ).first()
    if not decision or not decision.artifact_digest or sha256_jcs(decision.published_payload) != decision.artifact_digest:
        _deny()
    artifacts = original.get("artifact_refs")
    if not isinstance(artifacts, list) or len(artifacts) != 1 or not isinstance(artifacts[0], dict):
        _deny()
    ref = artifacts[0]
    if (ref.get("owner") != source or ref.get("artifact_type") != "konnaxion.decision_record"
            or ref.get("artifact_id") != decision.artifact_id or ref.get("version") != str(decision.revision)
            or ref.get("integrity") != {"algorithm": "sha256", "digest": decision.artifact_digest}):
        _deny()
    return emission


def receive_reconsideration(envelope, expected_org, header_key):
    validate_reconsideration(envelope)
    source = envelope["source"]
    target = envelope["target"]
    if (not expected_org or not matches_expected_organization(expected_org, source["organization"])
            or target["organization"] != source["organization"]):
        _deny()
    event_id = envelope["id"]
    key = envelope.get("idempotency_key", event_id)
    if header_key is not None and header_key != key:
        raise IKContractError("IK_IDEMPOTENCY_CONFLICT", "header and envelope idempotency keys differ")
    try:
        fingerprint = request_fingerprint(envelope)
        # Check all transmitted string values, including non-semantic identifiers.
        sha256_jcs(envelope)
    except JCSError as exc:
        raise IKContractError("IK_INVALID_ENVELOPE", "invalid event representation") from exc
    with transaction.atomic(), _scope(target):
        mandate = _mandate(envelope)
        existing = list(OrgoReconsideration.objects.select_for_update().filter(
            Q(interaction_id=event_id) | Q(idempotency_key=key)
        ))
        if existing:
            row = existing[0]
            if (len(existing) != 1 or row.emission_id != mandate.pk or row.idempotency_key != key
                    or row.interaction_id != event_id or row.request_fingerprint != fingerprint):
                raise IKContractError("IK_IDEMPOTENCY_CONFLICT", "conflicting reconsideration identity")
            return row.receipt_json
        receipt = success_receipt(
            envelope, external_reference="orgo:reconsideration:" + event_id,
            data={"authority_effect": "none"},
        )
        receipt.update(status="accepted", source=target)
        OrgoReconsideration.objects.create(
            emission=mandate, interaction_id=event_id, idempotency_key=key,
            request_fingerprint=fingerprint, request_json=envelope, receipt_json=receipt,
        )
        return receipt
