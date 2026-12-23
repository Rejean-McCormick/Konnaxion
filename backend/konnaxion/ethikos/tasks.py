from __future__ import annotations

from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from konnaxion.integrations.interaction_kernel.delivery import (
    delivery_due, matches_intent, matches_receipt,
)
from konnaxion.integrations.interaction_kernel.transport import deliver_to_orgo, read_orgo_receipt
from konnaxion.worlds.services.tasks import world_release_scope
from .models import InteractionEmission


def _retry_seconds(attempts: int) -> int:
    base = max(1, int(getattr(settings, "IK_DELIVERY_RETRY_BASE_SECONDS", 5) or 5))
    maximum = max(base, int(getattr(settings, "IK_DELIVERY_RETRY_MAX_SECONDS", 15 * 60) or 15 * 60))
    return min(maximum, base * (2 ** min(30, max(0, attempts - 1))))


def _outside_transaction():
    connection = transaction.get_connection()
    if connection.in_atomic_block or not connection.get_autocommit():
        raise RuntimeError("IK transport requires an independent committed World transaction.")


def process_emission(emission_id: int, *, world_id: int, release_id: int, reconcile: bool = False):
    """Claim, exchange, then commit. Both DB phases pin the exact queued release."""
    _outside_transaction()
    max_attempts = max(1, int(getattr(settings, "IK_DELIVERY_MAX_ATTEMPTS", 8) or 8))
    timeout = float(getattr(settings, "IK_HTTP_TIMEOUT_SECONDS", 10) or 10)
    lease = timedelta(seconds=max(60, timeout * 3))
    scope = {"world_id": world_id, "release_id": release_id}
    result = {"emission_id": emission_id}
    # Never hold a WorldRelease lock over HTTP. Do not wrap this entry point in
    # PinnedWorldTask, which holds the lock until the whole Celery call returns.
    with world_release_scope(**scope) as release:
        emission = InteractionEmission.objects.select_for_update().filter(pk=emission_id).first()
        if emission is None:
            return {**result, "status": "missing"}
        now = timezone.now()
        if not delivery_due(emission.status, emission.next_attempt_at, now, reconcile=reconcile):
            return {**result, "status": emission.status}
        if not matches_intent(emission, release.world.key, release.release_number):
            return {**result, "status": "blocked", "error": "IK_CONTEXT_MISMATCH"}
        envelope = dict(emission.envelope_json)
        acceptance = emission.acceptance_receipt_json
        if reconcile:
            if (not matches_receipt(envelope, acceptance) or acceptance["status"] != "accepted"):
                return {**result, "status": "blocked", "error": "IK_RECEIPT_INVALID"}
        else:
            # Retain the owner's explicit manual retry path for historical
            # failures marked retryable, never for an accepted command.
            historical_retry = (
                isinstance(emission.final_receipt_json, dict)
                and emission.final_receipt_json.get("status") == "failed"
                and emission.final_receipt_json.get("retryable") is True
            )
            if acceptance or (emission.final_receipt_json and not historical_retry):
                return {**result, "status": "blocked", "error": "IK_RECEIPT_EXISTS"}
            if emission.attempts >= max_attempts and emission.status != InteractionEmission.STATUS_QUEUED:
                emission.status = InteractionEmission.STATUS_DEAD
                emission.last_error_code = "IK_ATTEMPTS_EXHAUSTED"
                emission.next_attempt_at = None
                emission.save(update_fields=["status", "last_error_code", "next_attempt_at", "updated_at"])
                return {**result, "status": emission.status, "error": emission.last_error_code}
            emission.attempts += 1
            emission.status = InteractionEmission.STATUS_SENDING
        attempts = emission.attempts
        expected = emission.status
        expires = emission.next_attempt_at = now + lease
        emission.save(update_fields=["attempts", "status", "next_attempt_at", "updated_at"])

    _outside_transaction()
    delivery = read_orgo_receipt(envelope, acceptance) if reconcile else deliver_to_orgo(envelope)
    with world_release_scope(**scope) as release:
        emission = InteractionEmission.objects.select_for_update().filter(pk=emission_id).first()
        if (emission is None or emission.status != expected or emission.attempts != attempts
                or emission.next_attempt_at != expires or emission.envelope_json != envelope
                or emission.acceptance_receipt_json != acceptance
                or not matches_intent(emission, release.world.key, release.release_number)):
            return {**result, "status": "superseded"}
        receipt = delivery.receipt
        valid = delivery.ok and matches_receipt(envelope, receipt, accepted=acceptance if reconcile else None)
        emission.next_attempt_at = None
        if valid:
            emission.status = receipt["status"]
            emission.receipt_json = receipt
            emission.last_retryable = False
            emission.last_error_code = str(receipt.get("code") or "")[:120]
            emission.last_error_detail = ""
            if not reconcile:
                emission.delivered_at = timezone.now()
            if emission.status == InteractionEmission.STATUS_ACCEPTED:
                emission.acceptance_receipt_json = receipt
                emission.final_receipt_json = {}
                emission.next_attempt_at = timezone.now() + timedelta(minutes=1)
            else:
                emission.final_receipt_json = receipt
        else:
            code = "IK_RECEIPT_INVALID" if delivery.ok else delivery.code
            emission.last_error_code = code[:120]
            emission.last_error_detail = "Receipt did not match the command." if delivery.ok else delivery.detail
            emission.last_retryable = delivery.retryable
            result["error"] = code
            if reconcile:
                # A lookup failure never revokes acceptance and never repeats a command.
                emission.next_attempt_at = timezone.now() + timedelta(minutes=1)
            elif delivery.ok and not receipt.get("status"):
                emission.status = InteractionEmission.STATUS_DELIVERED
                emission.receipt_json = receipt
                emission.delivered_at = timezone.now()
            elif delivery.retryable and attempts < max_attempts:
                delay = _retry_seconds(attempts)
                emission.status = InteractionEmission.STATUS_RETRYING
                emission.next_attempt_at = timezone.now() + timedelta(seconds=delay)
                result["retry_seconds"] = delay
            else:
                emission.status = InteractionEmission.STATUS_DEAD
            if not reconcile:
                emission.receipt_json = receipt
        emission.save(update_fields=[
            "status", "delivered_at", "last_error_code", "last_error_detail",
            "last_retryable", "next_attempt_at", "receipt_json",
            "acceptance_receipt_json", "final_receipt_json", "updated_at",
        ])
        return {**result, "status": emission.status}


@shared_task(
    bind=True,
    name="konnaxion.ethikos.deliver_interaction_emission",
    max_retries=None,
    acks_late=True,
    reject_on_worker_lost=True,
)
def deliver_interaction_emission_task(self, emission_id: int, *, world_id: int, release_id: int):
    result = process_emission(emission_id, world_id=world_id, release_id=release_id)
    if "retry_seconds" in result:
        raise self.retry(countdown=result["retry_seconds"])
    return result
